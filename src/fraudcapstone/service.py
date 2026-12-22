from pathlib import Path
from uuid import uuid4

from fraudcapstone.llm import build_extractor
from fraudcapstone.models import (
    AnalystDecision,
    CaseRecord,
    CaseStatus,
    ComplaintSubmission,
    InvestigationReport,
    RuntimeType,
)
from fraudcapstone.orchestration import AdkInvestigationRuntime, LangGraphInvestigationRuntime
from fraudcapstone.orchestration.base import InvestigationRuntime
from fraudcapstone.policy_rag import PolicyRetriever
from fraudcapstone.storage import CaseStore
from fraudcapstone.workflow import InvestigationWorkflow


class InvestigationService:
    def __init__(self, store: CaseStore, policy_retriever: PolicyRetriever) -> None:
        self.store = store
        self.workflow = InvestigationWorkflow(
            extractor=build_extractor(), policy_retriever=policy_retriever
        )
        checkpoint_path = None
        if store.db_path != ":memory:":
            db_path = Path(store.db_path)
            checkpoint_path = str(db_path.with_name(f"{db_path.stem}-checkpoints.db"))
        self.runtimes: dict[RuntimeType, InvestigationRuntime] = {
            RuntimeType.LANGGRAPH: LangGraphInvestigationRuntime(
                self.workflow, checkpoint_path=checkpoint_path
            ),
            RuntimeType.GOOGLE_ADK: AdkInvestigationRuntime(self.workflow),
        }

    def create_case(self, submission: ComplaintSubmission, actor: str) -> CaseRecord:
        if submission.case_id is None:
            submission.case_id = f"BFS-FRD-{uuid4().hex[:8].upper()}"
        case = CaseRecord(case_id=submission.case_id, submission=submission)
        return self.store.create_case(case, actor=actor)

    def list_cases(self) -> list[CaseRecord]:
        return self.store.list_cases()

    def get_case(self, case_id: str) -> CaseRecord:
        case = self.store.get_case(case_id)
        if case is None:
            raise KeyError(f"case {case_id} not found")
        return case

    def investigate(
        self, case_id: str, runtime: RuntimeType, actor: str
    ) -> tuple[CaseRecord, InvestigationReport]:
        case = self.get_case(case_id)
        if case.analyst_decision is not None:
            raise ValueError("case already has an analyst disposition and cannot be reinvestigated")
        case.status = CaseStatus.EVIDENCE_GATHERING
        self.store.save_case(
            case,
            actor=actor,
            event_type="investigation_started",
            payload={"runtime": runtime.value},
        )
        report = self.runtimes[runtime].investigate(case.submission)
        report.case_id = case.case_id
        case.extraction = report.extraction
        case.report = report
        case.status = CaseStatus.PENDING_HUMAN_REVIEW
        self.store.record_audit(
            case.case_id,
            actor,
            "evidence_collected",
            {"evidence_ids": report.evidence.all_ids(), "runtime": runtime.value},
        )
        self.store.record_audit(
            case.case_id,
            actor,
            "policy_retrieved",
            {
                "citation_ids": [citation.chunk_id for citation in report.policy.citations],
                "abstained": report.policy.abstained,
                "abstention_reason": report.policy.abstention_reason,
            },
        )
        self.store.save_case(
            case,
            actor=actor,
            event_type="recommendation_generated",
            payload={
                "report_id": report.report_id,
                "runtime": runtime.value,
                "review_priority": report.recommendation.review_priority,
                "recommended_route": report.recommendation.recommended_route.value,
                "human_review_required": True,
            },
        )
        return case, report

    def compare_runtimes(
        self, case_id: str, actor: str
    ) -> dict[str, InvestigationReport]:
        case = self.get_case(case_id)
        reports: dict[str, InvestigationReport] = {}
        for runtime, implementation in self.runtimes.items():
            report = implementation.investigate(case.submission)
            report.case_id = case.case_id
            reports[runtime.value] = report
        self.store.record_audit(
            case.case_id,
            actor,
            "runtime_comparison_generated",
            payload={
                runtime: {
                    "review_priority": report.recommendation.review_priority,
                    "recommended_route": report.recommendation.recommended_route.value,
                    "risk_score": report.risk.risk_score,
                }
                for runtime, report in reports.items()
            },
        )
        return reports

    def record_review(self, case_id: str, decision: AnalystDecision, actor: str) -> CaseRecord:
        case = self.get_case(case_id)
        if case.report is None or case.status != CaseStatus.PENDING_HUMAN_REVIEW:
            raise ValueError("case is not awaiting human review")
        if decision.analyst_id != actor:
            raise ValueError("analyst_id must match the authenticated analyst identity")
        case.analyst_decision = decision
        case.status = CaseStatus.ROUTED
        self.store.save_case(
            case,
            actor=actor,
            event_type="analyst_disposition_recorded",
            payload={
                "approved_recommendation": decision.approved,
                "final_route": decision.final_route.value,
                "rationale": decision.rationale,
                "decided_at": decision.decided_at.isoformat(),
            },
        )
        return case
