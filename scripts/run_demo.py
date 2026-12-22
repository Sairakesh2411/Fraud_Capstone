import json
from pathlib import Path

from fraudcapstone.models import ComplaintSubmission
from fraudcapstone.orchestration import AdkInvestigationRuntime, LangGraphInvestigationRuntime
from fraudcapstone.policy_rag import PolicyRetriever
from fraudcapstone.workflow import InvestigationWorkflow

root = Path(__file__).parents[1]
payload = json.loads((root / "data" / "fixtures" / "reference_case.json").read_text())
submission = ComplaintSubmission.model_validate(payload)
retriever = PolicyRetriever(root / "data" / "policies")

for name, runtime_cls in {
    "langgraph": LangGraphInvestigationRuntime,
    "google_adk": AdkInvestigationRuntime,
}.items():
    report = runtime_cls(InvestigationWorkflow(policy_retriever=retriever)).investigate(submission)
    print(f"\n=== {name} ===")
    print("priority:", report.recommendation.review_priority)
    print("route:", report.recommendation.recommended_route)
    print("risk_score:", report.risk.risk_score)
    print("human_review_required:", report.recommendation.human_review_required)
    print("missing_evidence:", report.risk.missing_evidence)
    print("citations:", [c.chunk_id for c in report.policy.citations])
    print("trace:", " -> ".join(report.orchestration_trace))
