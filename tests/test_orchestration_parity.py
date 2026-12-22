import json
from pathlib import Path

import pytest

from fraudcapstone.models import ComplaintSubmission
from fraudcapstone.orchestration import AdkInvestigationRuntime, LangGraphInvestigationRuntime
from fraudcapstone.policy_rag import PolicyRetriever
from fraudcapstone.workflow import InvestigationWorkflow


def normalized(report):
    return {
        "extraction": report.extraction.model_dump(mode="json"),
        "evidence": report.evidence.model_dump(mode="json"),
        "risk": report.risk.model_dump(mode="json"),
        "policy": report.policy.model_dump(mode="json"),
        "recommendation": report.recommendation.model_dump(mode="json"),
    }


def evaluation_submissions():
    fixture = Path(__file__).parents[1] / "data" / "fixtures" / "evaluation_cases.json"
    return [ComplaintSubmission.model_validate(item) for item in json.loads(fixture.read_text())]


@pytest.mark.parametrize("submission", evaluation_submissions(), ids=lambda item: item.case_id)
def test_langgraph_and_adk_produce_normalized_parity(submission, policy_dir):
    retriever = PolicyRetriever(policy_dir)
    langgraph = LangGraphInvestigationRuntime(InvestigationWorkflow(policy_retriever=retriever))
    adk = AdkInvestigationRuntime(InvestigationWorkflow(policy_retriever=retriever))

    lg_report = langgraph.investigate(submission)
    adk_report = adk.investigate(submission)

    assert lg_report.runtime == "langgraph"
    assert adk_report.runtime == "google_adk"
    assert normalized(lg_report) == normalized(adk_report)
    assert lg_report.recommendation.human_review_required is True
    assert adk_report.recommendation.human_review_required is True
    assert any("human" in step for step in lg_report.orchestration_trace)
    assert any("human" in step for step in adk_report.orchestration_trace)


def test_reference_case_has_expected_explainable_evidence(reference_submission, policy_dir):
    retriever = PolicyRetriever(policy_dir)
    runtime = LangGraphInvestigationRuntime(InvestigationWorkflow(policy_retriever=retriever))
    report = runtime.investigate(reference_submission)

    assert "customer_transaction_location_mismatch" in report.extraction.validation_flags
    assert "transaction-associated device is unrecognized" in report.risk.indicators
    assert "final authentication evidence" in report.risk.missing_evidence
    assert report.recommendation.review_priority == "high"
    assert report.recommendation.recommended_route == "enhanced_due_diligence"
    assert report.policy.citations[0].document == "FinTrust Card Dispute and Fraud Review Policy"
