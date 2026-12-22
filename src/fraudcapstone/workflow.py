from fraudcapstone.evidence import EvidenceService
from fraudcapstone.extraction import ComplaintExtractor, DeterministicComplaintExtractor
from fraudcapstone.models import (
    ComplaintSubmission,
    EvidenceBundle,
    InvestigationReport,
    PolicyRetrievalResult,
    Recommendation,
    ReviewRoute,
    RiskAssessment,
    RuntimeType,
)
from fraudcapstone.policy_rag import PolicyRetriever


class InvestigationWorkflow:
    """Shared specialist-agent business logic used by both orchestration runtimes."""

    def __init__(
        self,
        extractor: ComplaintExtractor | None = None,
        evidence_service: EvidenceService | None = None,
        policy_retriever: PolicyRetriever | None = None,
    ) -> None:
        self.extractor = extractor or DeterministicComplaintExtractor()
        self.evidence_service = evidence_service or EvidenceService()
        self.policy_retriever = policy_retriever

    def intake(self, submission: ComplaintSubmission):
        return self.extractor.extract(submission)

    def gather_evidence(self, submission: ComplaintSubmission) -> EvidenceBundle:
        return self.evidence_service.collect(submission)

    def assess_risk(self, submission: ComplaintSubmission, evidence: EvidenceBundle) -> RiskAssessment:
        indicators: list[str] = []
        contradictions: list[str] = []
        missing: list[str] = []
        score = 0

        tx_location = (submission.transaction_location or "").strip().lower()
        customer_location = submission.customer_location.strip().lower()
        if submission.transaction_location is None:
            missing.append("transaction-associated location")
            score += 1
        elif tx_location != customer_location:
            indicators.append("customer-reported and transaction-associated locations differ")
            contradictions.append(
                f"customer reports {submission.customer_location}, while transaction is associated with "
                f"{submission.transaction_location}"
            )
            score += 3

        if submission.device_recognized is False:
            indicators.append("transaction-associated device is unrecognized")
            score += 3
        elif submission.device_recognized is None:
            missing.append("device recognition evidence")
            score += 1

        if submission.auth_evidence_status == "failed":
            indicators.append("authentication evidence failed")
            score += 4
        elif submission.auth_evidence_status in {"pending", "unavailable"}:
            missing.append("final authentication evidence")
            indicators.append("authentication evidence is not yet confirmed")
            score += 2

        if submission.transaction_amount >= 25000:
            indicators.append("transaction amount is material")
            score += 2
        if submission.prior_disputes >= 2:
            indicators.append("multiple prior disputes observed")
            score += 1
        if submission.customer_confirmed is True:
            contradictions.append("customer previously verified or confirmed the transaction")
            score -= 3
        if submission.allegation_type.value == "duplicate":
            missing.append("paired transaction and independent authorization comparison")
            score += 2
        if submission.allegation_type.value == "suspicious_payment":
            missing.append("beneficiary reputation and verification evidence")
            score += 1

        score = max(0, min(100, round(score / 12 * 100)))
        rationale = (
            "Risk indicators are investigative signals only; they are reconciled for routing and do "
            "not constitute a fraud determination."
        )
        return RiskAssessment(
            indicators=indicators,
            contradictions=contradictions,
            missing_evidence=missing,
            risk_score=score,
            rationale=rationale,
        )

    def retrieve_policy(self, submission: ComplaintSubmission, risk: RiskAssessment) -> PolicyRetrievalResult:
        if self.policy_retriever is None:
            return PolicyRetrievalResult(
                abstained=True,
                abstention_reason="Policy retriever is not configured; policy evidence is unavailable.",
            )
        query = " ".join(
            [
                submission.allegation_type.value.replace("_", " "),
                "transaction dispute review routing human review evidence sufficiency",
                "location mismatch unrecognized device authentication pending" if risk.indicators else "standard review",
                "duplicate payment" if submission.allegation_type.value == "duplicate" else "",
            ]
        )
        return self.policy_retriever.retrieve(
            query=query,
            document=submission.policy_document,
            version=submission.policy_version,
        )

    def recommend(self, submission: ComplaintSubmission, risk: RiskAssessment) -> Recommendation:
        strong_missing = bool(risk.missing_evidence)
        if risk.risk_score >= 75 and submission.auth_evidence_status == "failed":
            priority = "urgent"
            route = ReviewRoute.ENHANCED_DUE_DILIGENCE
        elif risk.risk_score >= 55:
            priority = "high"
            route = (
                ReviewRoute.ENHANCED_DUE_DILIGENCE
                if strong_missing
                else ReviewRoute.PRIORITY_REVIEW
            )
        elif risk.risk_score >= 30:
            priority = "medium"
            route = ReviewRoute.STANDARD_REVIEW if not strong_missing else ReviewRoute.ENHANCED_DUE_DILIGENCE
        elif len(risk.missing_evidence) >= 3:
            priority = "medium"
            route = ReviewRoute.INSUFFICIENT_EVIDENCE
        else:
            priority = "low"
            route = ReviewRoute.STANDARD_REVIEW

        rationale = (
            f"Recommended {route.value} at {priority} priority based on {len(risk.indicators)} "
            f"indicator(s), {len(risk.contradictions)} contradiction(s), and "
            f"{len(risk.missing_evidence)} missing evidence item(s). This is a routing recommendation "
            "only; an authorized analyst must make the consequential disposition."
        )
        return Recommendation(
            review_priority=priority,
            recommended_route=route,
            rationale=rationale,
            evidence_ids=[],
            human_review_required=True,
        )

    def normalize_report(
        self,
        submission: ComplaintSubmission,
        runtime: RuntimeType,
        extraction,
        evidence: EvidenceBundle,
        risk: RiskAssessment,
        policy: PolicyRetrievalResult,
        trace: list[str],
        runtime_notes: list[str] | None = None,
    ) -> InvestigationReport:
        recommendation = self.recommend(submission, risk)
        recommendation.evidence_ids = [
            *evidence.all_ids(),
            *(citation.chunk_id for citation in policy.citations),
        ]
        return InvestigationReport(
            case_id=submission.case_id or "UNASSIGNED",
            runtime=runtime,
            extraction=extraction,
            evidence=evidence,
            risk=risk,
            policy=policy,
            recommendation=recommendation,
            orchestration_trace=trace,
            runtime_notes=runtime_notes or [],
        )
