import sqlite3

import pytest
from fastapi.testclient import TestClient

from fraudcapstone.api.main import create_app


def make_client(tmp_path, policy_dir) -> TestClient:
    app = create_app(str(tmp_path / "cases.db"), str(policy_dir))
    return TestClient(app)


def test_end_to_end_human_governed_flow(tmp_path, policy_dir, reference_submission):
    client = make_client(tmp_path, policy_dir)
    customer = {"X-API-Key": "demo-customer-key"}
    analyst = {"X-API-Key": "demo-analyst-key"}

    created = client.post(
        "/cases", json=reference_submission.model_dump(mode="json"), headers=customer
    )
    assert created.status_code == 201, created.text
    assert created.json()["status"] == "intake"

    comparison = client.post("/cases/BFS-FRD-1001/compare", headers=analyst)
    assert comparison.status_code == 200, comparison.text
    assert set(comparison.json()) == {"langgraph", "google_adk"}
    assert (
        comparison.json()["langgraph"]["recommendation"]["recommended_route"]
        == comparison.json()["google_adk"]["recommendation"]["recommended_route"]
    )

    investigated = client.post(
        "/cases/BFS-FRD-1001/investigate?runtime=langgraph", headers=analyst
    )
    assert investigated.status_code == 200, investigated.text
    report = investigated.json()
    assert report["recommendation"]["human_review_required"] is True
    assert report["recommendation"]["recommended_route"] == "enhanced_due_diligence"
    assert report["recommendation"]["review_priority"] == "high"
    assert report["policy"]["citations"]
    assert "authentication_evidence" in report["extraction"]["unknown_fields"]

    fetched = client.get("/cases/BFS-FRD-1001", headers=analyst)
    assert fetched.json()["status"] == "pending_human_review"
    queue = client.get("/review-queue", headers=analyst)
    assert queue.status_code == 200
    assert [case["case_id"] for case in queue.json()] == ["BFS-FRD-1001"]

    review = client.post(
        "/cases/BFS-FRD-1001/review",
        json={
            "analyst_id": "analyst-demo",
            "approved": True,
            "final_route": "enhanced_due_diligence",
            "rationale": "Evidence supports enhanced review until authentication is final.",
        },
        headers=analyst,
    )
    assert review.status_code == 200, review.text
    assert review.json()["status"] == "routed"
    assert review.json()["analyst_decision"]["analyst_id"] == "analyst-demo"

    audit = client.get("/cases/BFS-FRD-1001/audit", headers=analyst)
    assert audit.status_code == 200
    event_types = [event["event_type"] for event in audit.json()]
    assert "case_created" in event_types
    assert "runtime_comparison_generated" in event_types
    assert "evidence_collected" in event_types
    assert "policy_retrieved" in event_types
    assert "recommendation_generated" in event_types
    assert "analyst_disposition_recorded" in event_types


def test_api_requires_authentication_and_validates_input(
    tmp_path, policy_dir, reference_submission
):
    client = make_client(tmp_path, policy_dir)
    payload = reference_submission.model_dump(mode="json")
    assert client.post("/cases", json=payload).status_code == 401
    analyst = {"X-API-Key": "demo-analyst-key"}
    payload["transaction_amount"] = -1
    assert client.post("/cases", json=payload, headers=analyst).status_code == 422


def test_customer_cannot_investigate_or_review(tmp_path, policy_dir, reference_submission):
    client = make_client(tmp_path, policy_dir)
    customer = {"X-API-Key": "demo-customer-key"}
    created = client.post(
        "/cases", json=reference_submission.model_dump(mode="json"), headers=customer
    )
    assert created.status_code == 201
    response = client.post("/cases/BFS-FRD-1001/investigate", headers=customer)
    assert response.status_code == 403


def test_customer_cannot_create_case_for_another_customer(
    tmp_path, policy_dir, reference_submission
):
    client = make_client(tmp_path, policy_dir)
    customer = {"X-API-Key": "demo-customer-key"}
    payload = reference_submission.model_dump(mode="json")
    payload["customer_id"] = "CUST-9999"
    response = client.post("/cases", json=payload, headers=customer)
    assert response.status_code == 403


def test_audit_table_is_append_only(tmp_path, policy_dir, reference_submission):
    client = make_client(tmp_path, policy_dir)
    customer = {"X-API-Key": "demo-customer-key"}
    response = client.post(
        "/cases", json=reference_submission.model_dump(mode="json"), headers=customer
    )
    assert response.status_code == 201
    db_path = tmp_path / "cases.db"
    conn = sqlite3.connect(db_path)
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute("UPDATE audit_events SET actor='tampered' WHERE event_id=1")
        conn.commit()
    conn.close()
