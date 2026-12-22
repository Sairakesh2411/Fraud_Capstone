from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, Query, status

from fraudcapstone.config import get_settings
from fraudcapstone.models import (
    AnalystDecision,
    AuditEvent,
    CaseRecord,
    CaseStatus,
    ComplaintSubmission,
    EvidenceBundle,
    InvestigationReport,
    PolicyRetrievalResult,
    RuntimeType,
)
from fraudcapstone.policy_rag import PolicyRetriever
from fraudcapstone.security import Principal, require_roles
from fraudcapstone.service import InvestigationService
from fraudcapstone.storage import CaseStore

RuntimeQuery = Annotated[RuntimeType, Query()]


def create_app(db_path: str | None = None, policy_dir: str | None = None) -> FastAPI:
    settings = get_settings()
    store = CaseStore(db_path or settings.db_path)
    retriever = PolicyRetriever(policy_dir or settings.policy_dir)
    service = InvestigationService(store, retriever)

    app = FastAPI(
        title="FinTrust Fraud Investigation API",
        version="0.1.0",
        description=(
            "Synthetic case-study API for explainable, human-governed fraud dispute investigation. "
            "The system never automatically refunds, freezes, or makes final fraud decisions."
        ),
    )
    app.state.store = store
    app.state.policy_retriever = retriever
    app.state.service = service

    analyst_or_customer = Annotated[Principal, Depends(require_roles("customer", "analyst"))]
    analyst_only = Annotated[Principal, Depends(require_roles("analyst"))]

    def enforce_case_access(case: CaseRecord, principal: Principal) -> None:
        if principal.role == "customer" and case.submission.customer_id != principal.actor_id:
            raise HTTPException(status_code=403, detail="customer cannot access this case")

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok", "service": "fintrust-fraud-investigation"}

    @app.post("/cases", response_model=CaseRecord, status_code=status.HTTP_201_CREATED)
    def create_case(
        submission: ComplaintSubmission,
        principal: analyst_or_customer,
    ) -> CaseRecord:
        if principal.role == "customer" and submission.customer_id != principal.actor_id:
            raise HTTPException(status_code=403, detail="customer cannot create a case for another customer")
        try:
            return service.create_case(submission, actor=principal.actor_id)
        except ValueError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc

    @app.get("/cases", response_model=list[CaseRecord])
    def list_cases(principal: analyst_only) -> list[CaseRecord]:
        return service.list_cases()

    @app.get("/review-queue", response_model=list[CaseRecord])
    def review_queue(principal: analyst_only) -> list[CaseRecord]:
        return [
            case
            for case in service.list_cases()
            if case.status == CaseStatus.PENDING_HUMAN_REVIEW
        ]

    @app.get("/cases/{case_id}", response_model=CaseRecord)
    def get_case(case_id: str, principal: analyst_or_customer) -> CaseRecord:
        try:
            case = service.get_case(case_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        enforce_case_access(case, principal)
        return case

    @app.post("/cases/{case_id}/investigate", response_model=InvestigationReport)
    def investigate(
        case_id: str,
        principal: analyst_only,
        runtime: RuntimeQuery = RuntimeType.LANGGRAPH,
    ) -> InvestigationReport:
        try:
            _, report = service.investigate(case_id, runtime, actor=principal.actor_id)
            return report
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc

    @app.post("/cases/{case_id}/compare", response_model=dict[str, InvestigationReport])
    def compare_runtimes(case_id: str, principal: analyst_only) -> dict[str, InvestigationReport]:
        try:
            return service.compare_runtimes(case_id, actor=principal.actor_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @app.get("/cases/{case_id}/report", response_model=InvestigationReport)
    def get_report(case_id: str, principal: analyst_only) -> InvestigationReport:
        try:
            report = service.get_case(case_id).report
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        if report is None:
            raise HTTPException(status_code=404, detail="case does not have an investigation report")
        return report

    @app.post("/cases/{case_id}/review", response_model=CaseRecord)
    def review_case(
        case_id: str,
        decision: AnalystDecision,
        principal: analyst_only,
    ) -> CaseRecord:
        try:
            return service.record_review(case_id, decision, actor=principal.actor_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc

    @app.get("/cases/{case_id}/audit", response_model=list[AuditEvent])
    def get_audit(case_id: str, principal: analyst_only) -> list[AuditEvent]:
        try:
            service.get_case(case_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        return store.list_audit(case_id)

    @app.get("/evidence/cases/{case_id}", response_model=EvidenceBundle)
    def get_case_evidence(case_id: str, principal: analyst_only) -> EvidenceBundle:
        try:
            case = service.get_case(case_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        if case.report is not None:
            return case.report.evidence
        return service.workflow.gather_evidence(case.submission)

    @app.get("/policies/search", response_model=PolicyRetrievalResult)
    def search_policy(
        principal: analyst_only,
        q: str = Query(min_length=3),
        document: str | None = None,
        version: str | None = None,
    ) -> PolicyRetrievalResult:
        return retriever.retrieve(q, document=document, version=version)

    return app
