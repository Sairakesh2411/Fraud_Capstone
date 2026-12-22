import json
from pathlib import Path

import requests
import streamlit as st

st.set_page_config(page_title="FinTrust Fraud Investigation", layout="wide")
st.title("FinTrust AI-Assisted Fraud Investigation")
st.caption(
    "Synthetic training system. AI organizes evidence and recommends routing only; "
    "an authorized analyst makes consequential decisions."
)

api_url = st.sidebar.text_input("API URL", "http://localhost:8000")
api_key = st.sidebar.text_input("API key", type="password", value="demo-analyst-key")
headers = {"X-API-Key": api_key}

fixture_path = Path(__file__).parents[3] / "data" / "fixtures" / "reference_case.json"
if "submission" not in st.session_state and fixture_path.exists():
    st.session_state.submission = json.loads(fixture_path.read_text())

submission = st.session_state.get("submission", {})


def show_report(report: dict) -> None:
    st.subheader("Investigation report")
    col1, col2, col3 = st.columns(3)
    col1.metric("Priority", report["recommendation"]["review_priority"])
    col2.metric("Recommended route", report["recommendation"]["recommended_route"])
    col3.metric("Risk score", report["risk"]["risk_score"])
    st.info(report["recommendation"]["rationale"])
    st.write("**Summary:**", report["extraction"]["summary"])
    st.write("**Unknown fields:**", ", ".join(report["extraction"]["unknown_fields"]) or "None")
    st.write("**Indicators:**")
    for item in report["risk"]["indicators"]:
        st.write(f"- {item}")
    st.write("**Contradictions:**")
    for item in report["risk"]["contradictions"]:
        st.write(f"- {item}")
    st.write("**Missing evidence:**")
    for item in report["risk"]["missing_evidence"]:
        st.write(f"- {item}")
    st.write("**Policy citations:**")
    if report["policy"]["abstained"]:
        st.warning(report["policy"]["abstention_reason"])
    for citation in report["policy"]["citations"]:
        with st.expander(f"{citation['section']} ({citation['chunk_id']}, score {citation['score']})"):
            st.write(citation["text"])
            st.caption(f"{citation['document']} v{citation['version']}")
    with st.expander("Orchestration trace"):
        st.json(report["orchestration_trace"])
    with st.expander("Evidence"):
        st.json(report["evidence"])


tab_submit, tab_case, tab_review = st.tabs(["Submit complaint", "Case status", "Analyst review"])

with tab_submit:
    st.subheader("Complaint intake")
    with st.form("complaint_form"):
        case_id = st.text_input("Case ID", submission.get("case_id", "BFS-FRD-1001"))
        customer_id = st.text_input("Customer ID", submission.get("customer_id", "CUST-1024"))
        transaction_id = st.text_input("Transaction ID", submission.get("transaction_id", "TXN-98765"))
        complaint_text = st.text_area("Complaint text", submission.get("complaint_text", ""), height=130)
        allegation_type = st.selectbox(
            "Allegation type", ["unauthorized", "duplicate", "suspicious_payment"], index=0
        )
        amount = st.number_input("Amount", min_value=0.01, value=float(submission.get("transaction_amount", 45000)))
        currency = st.text_input("Currency", submission.get("currency", "INR"))
        channel = st.text_input("Channel", submission.get("channel", "online_card"))
        merchant = st.text_input(
            "Merchant/beneficiary", submission.get("merchant_or_beneficiary", "Metro Electronics Mumbai")
        )
        timestamp = st.text_input(
            "Transaction timestamp", submission.get("transaction_timestamp", "2026-12-20T14:35:00+05:30")
        )
        status = st.text_input("Transaction status", submission.get("transaction_status", "settled"))
        customer_location = st.text_input("Customer-reported location", submission.get("customer_location", "Bengaluru"))
        transaction_location = st.text_input("Transaction-associated location", submission.get("transaction_location", "Mumbai"))
        device_recognized = st.selectbox("Device recognized?", ["false", "true", "unknown"], index=0)
        auth_status = st.selectbox("Authentication evidence", ["pending", "confirmed", "failed", "unavailable"], index=0)
        prior_disputes = st.number_input("Prior disputes", min_value=0, value=int(submission.get("prior_disputes", 0)))
        customer_confirmed = st.selectbox("Customer confirmation", ["false", "true", "unknown"], index=0)
        submitted = st.form_submit_button("Create case")

    if submitted:
        payload = {
            "case_id": case_id,
            "customer_id": customer_id,
            "transaction_id": transaction_id,
            "complaint_text": complaint_text,
            "allegation_type": allegation_type,
            "transaction_amount": amount,
            "currency": currency,
            "channel": channel,
            "merchant_or_beneficiary": merchant,
            "transaction_timestamp": timestamp,
            "transaction_status": status,
            "customer_location": customer_location,
            "transaction_location": transaction_location or None,
            "device_recognized": {"true": True, "false": False, "unknown": None}[device_recognized],
            "auth_evidence_status": auth_status,
            "prior_disputes": prior_disputes,
            "customer_confirmed": {"true": True, "false": False, "unknown": None}[customer_confirmed],
            "policy_document": "FinTrust Card Dispute and Fraud Review Policy",
            "policy_version": "1.0",
        }
        response = requests.post(f"{api_url}/cases", json=payload, headers=headers, timeout=10)
        if response.ok:
            st.success(f"Created case {response.json()['case_id']}")
            st.json(response.json())
        else:
            st.error(f"{response.status_code}: {response.text}")

with tab_case:
    st.subheader("Investigate and inspect")
    lookup_id = st.text_input("Case ID to inspect", submission.get("case_id", "BFS-FRD-1001"))
    runtime = st.radio("Runtime", ["langgraph", "google_adk"], horizontal=True)
    cols = st.columns(4)
    if cols[0].button("Run investigation"):
        response = requests.post(
            f"{api_url}/cases/{lookup_id}/investigate",
            params={"runtime": runtime},
            headers=headers,
            timeout=20,
        )
        if response.ok:
            st.session_state.latest_report = response.json()
        else:
            st.error(f"{response.status_code}: {response.text}")
    if cols[1].button("Refresh case"):
        response = requests.get(f"{api_url}/cases/{lookup_id}", headers=headers, timeout=10)
        if response.ok:
            st.session_state.latest_case = response.json()
        else:
            st.error(f"{response.status_code}: {response.text}")
    if cols[2].button("Load audit"):
        response = requests.get(f"{api_url}/cases/{lookup_id}/audit", headers=headers, timeout=10)
        if response.ok:
            st.session_state.latest_audit = response.json()
        else:
            st.error(f"{response.status_code}: {response.text}")
    if cols[3].button("Compare runtimes"):
        response = requests.post(f"{api_url}/cases/{lookup_id}/compare", headers=headers, timeout=45)
        if response.ok:
            st.session_state.latest_comparison = response.json()
        else:
            st.error(f"{response.status_code}: {response.text}")

    if "latest_comparison" in st.session_state:
        st.write("**Runtime comparison**")
        comparison_cols = st.columns(2)
        for col, (runtime_name, runtime_report) in zip(
            comparison_cols, st.session_state.latest_comparison.items(), strict=True
        ):
            col.write(f"**{runtime_name}**")
            col.metric("Priority", runtime_report["recommendation"]["review_priority"])
            col.write(f"Route: `{runtime_report['recommendation']['recommended_route']}`")
            col.caption(" -> ".join(runtime_report["orchestration_trace"]))
    if "latest_report" in st.session_state:
        show_report(st.session_state.latest_report)
    if "latest_case" in st.session_state:
        with st.expander("Case record"):
            st.json(st.session_state.latest_case)
    if "latest_audit" in st.session_state:
        with st.expander("Append-only audit events"):
            st.json(st.session_state.latest_audit)

with tab_review:
    st.subheader("Human approval gate")
    review_case_id = st.text_input("Case ID for review", submission.get("case_id", "BFS-FRD-1001"))
    approved = st.checkbox("Approve AI-recommended route", value=True)
    final_route = st.selectbox(
        "Final route",
        ["standard_review", "priority_review", "enhanced_due_diligence", "insufficient_evidence"],
        index=2,
    )
    rationale = st.text_area(
        "Analyst rationale",
        "Evidence supports enhanced due diligence pending final authentication confirmation.",
    )
    if st.button("Record analyst disposition"):
        payload = {
            "analyst_id": "analyst-demo",
            "approved": approved,
            "final_route": final_route,
            "rationale": rationale,
        }
        response = requests.post(
            f"{api_url}/cases/{review_case_id}/review", json=payload, headers=headers, timeout=10
        )
        if response.ok:
            st.success("Analyst disposition recorded")
            st.json(response.json())
        else:
            st.error(f"{response.status_code}: {response.text}")
