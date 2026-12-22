from datetime import UTC, datetime
from decimal import Decimal
from enum import StrEnum
from typing import Any, Literal
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, field_validator


def utcnow() -> datetime:
    return datetime.now(UTC)


class AllegationType(StrEnum):
    UNAUTHORIZED = "unauthorized"
    DUPLICATE = "duplicate"
    SUSPICIOUS_PAYMENT = "suspicious_payment"


class CaseStatus(StrEnum):
    INTAKE = "intake"
    EVIDENCE_GATHERING = "evidence_gathering"
    PENDING_HUMAN_REVIEW = "pending_human_review"
    ROUTED = "routed"
    CLOSED = "closed"


class RuntimeType(StrEnum):
    LANGGRAPH = "langgraph"
    GOOGLE_ADK = "google_adk"


class ReviewRoute(StrEnum):
    STANDARD_REVIEW = "standard_review"
    PRIORITY_REVIEW = "priority_review"
    ENHANCED_DUE_DILIGENCE = "enhanced_due_diligence"
    INSUFFICIENT_EVIDENCE = "insufficient_evidence"


class ComplaintSubmission(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    case_id: str | None = None
    customer_id: str = Field(min_length=3, max_length=64)
    transaction_id: str = Field(min_length=3, max_length=64)
    complaint_text: str = Field(min_length=20, max_length=5000)
    allegation_type: AllegationType
    transaction_amount: Decimal = Field(gt=0)
    currency: str = Field(min_length=3, max_length=3)
    channel: str = Field(min_length=2, max_length=64)
    merchant_or_beneficiary: str = Field(min_length=2, max_length=128)
    transaction_timestamp: datetime
    transaction_status: str = Field(min_length=2, max_length=64)
    customer_location: str = Field(min_length=2, max_length=128)
    transaction_location: str | None = Field(default=None, max_length=128)
    device_recognized: bool | None = None
    auth_evidence_status: Literal["confirmed", "failed", "pending", "unavailable"] = "pending"
    prior_disputes: int = Field(default=0, ge=0, le=100)
    customer_confirmed: bool | None = None
    policy_document: str = "FinTrust Card Dispute and Fraud Review Policy"
    policy_version: str = "1.0"
    reviewer_identity: str | None = None

    @field_validator("currency")
    @classmethod
    def normalize_currency(cls, value: str) -> str:
        return value.upper()


class ComplaintExtraction(BaseModel):
    schema_version: str = "complaint-extraction/v1"
    allegation_category: AllegationType
    facts: dict[str, Any]
    summary: str
    unknown_fields: list[str] = Field(default_factory=list)
    validation_flags: list[str] = Field(default_factory=list)
    extractor: str = "deterministic-local"


class EvidenceItem(BaseModel):
    evidence_id: str
    source: str
    evidence_type: str
    summary: str
    observed_at: datetime = Field(default_factory=utcnow)
    attributes: dict[str, Any] = Field(default_factory=dict)


class EvidenceBundle(BaseModel):
    transaction: EvidenceItem
    device: EvidenceItem
    customer_history: EvidenceItem
    authentication: EvidenceItem

    def all_ids(self) -> list[str]:
        return [
            self.transaction.evidence_id,
            self.device.evidence_id,
            self.customer_history.evidence_id,
            self.authentication.evidence_id,
        ]


class RiskAssessment(BaseModel):
    indicators: list[str] = Field(default_factory=list)
    contradictions: list[str] = Field(default_factory=list)
    missing_evidence: list[str] = Field(default_factory=list)
    risk_score: int = Field(ge=0, le=100)
    rationale: str


class PolicyCitation(BaseModel):
    document: str
    version: str
    section: str
    chunk_id: str
    text: str
    score: float


class PolicyRetrievalResult(BaseModel):
    citations: list[PolicyCitation] = Field(default_factory=list)
    abstained: bool = False
    abstention_reason: str | None = None


class Recommendation(BaseModel):
    review_priority: Literal["low", "medium", "high", "urgent"]
    recommended_route: ReviewRoute
    rationale: str
    evidence_ids: list[str]
    human_review_required: bool = True


class InvestigationReport(BaseModel):
    report_id: str = Field(default_factory=lambda: f"RPT-{uuid4().hex[:10].upper()}")
    case_id: str
    runtime: RuntimeType
    extraction: ComplaintExtraction
    evidence: EvidenceBundle
    risk: RiskAssessment
    policy: PolicyRetrievalResult
    recommendation: Recommendation
    generated_at: datetime = Field(default_factory=utcnow)
    orchestration_trace: list[str] = Field(default_factory=list)
    runtime_notes: list[str] = Field(default_factory=list)


class AnalystDecision(BaseModel):
    analyst_id: str = Field(min_length=3, max_length=128)
    approved: bool
    final_route: ReviewRoute
    rationale: str = Field(min_length=10, max_length=3000)
    decided_at: datetime = Field(default_factory=utcnow)


class AuditEvent(BaseModel):
    event_id: int | None = None
    case_id: str
    actor: str
    event_type: str
    payload: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=utcnow)


class CaseRecord(BaseModel):
    case_id: str
    submission: ComplaintSubmission
    status: CaseStatus = CaseStatus.INTAKE
    extraction: ComplaintExtraction | None = None
    report: InvestigationReport | None = None
    analyst_decision: AnalystDecision | None = None
    created_at: datetime = Field(default_factory=utcnow)
    updated_at: datetime = Field(default_factory=utcnow)
