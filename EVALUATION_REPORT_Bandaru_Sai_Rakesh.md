#### GEN-AI Case Study – Executive Summary Report

#### Details of Submission
- Participant: Bandaru Sai Rakesh
- Case Study: AI-Powered Banking Fraud Investigation and Dispute Resolution
- Date: 2026-12-22
- Overall Score: 81/100
- Grade: Good
- Status: Pass

Submission completeness: **Yes**. The submission contains a working Streamlit presentation layer, FastAPI microservice layer, constrained complaint-extraction layer, policy retrieval with citations/abstention, both LangGraph and Google ADK orchestration implementations, read-only evidence handling, an MCP adapter, analyst review controls, SQLite persistence, append-only audit controls, synthetic fixtures, automated tests, and documentation. The original reference case `BFS-FRD-1001 / CUST-1024 / TXN-98765` is implemented and additional evaluation fixtures are supplied.

Critical-failure check: **none triggered**. Both required orchestration frameworks are implemented; the human decision gate is present and technically enforced through case status and the review endpoint; no automatic refund, account-freeze, or final-fraud-decision capability was found; and four read-only evidence capabilities are represented: transaction details, device recognition, customer history, and authentication evidence. However, these evidence capabilities are consolidated inside one synthetic evidence adapter rather than exposed as independently invocable tool APIs, which is an architectural improvement area rather than a critical failure in this submission.

Evaluation evidence included inspection of the code and documentation plus execution of:

- `.venv/bin/pytest` — **11 passed, 5 warnings in 29.67 seconds**
- `.venv/bin/ruff check src tests scripts` — **all checks passed**
- `.venv/bin/python scripts/run_demo.py` — both LangGraph and Google ADK produced `high` priority, `enhanced_due_diligence`, risk score `83`, `human_review_required: True`, missing evidence `final authentication evidence`, and the same three policy citations for the reference case

#### Evaluation Summary Table

| Submission Complete (Yes/No) | Business Understanding | Architecture Quality | Agent Design Quality | Workflow & Orchestration | GenAI & Policy RAG | Explainability, Audit & Human Governance | API, Security & Testing | Devin Workflow | Implementation Readiness | Score (out of 100) | Key Remarks |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Yes | 9/10 | 13/15 | 13/15 | 13/15 | 6/10 | 14/15 | 7/10 | 2/5 | 4/5 | 81/100 | Technically sound, working, human-governed implementation with strong auditability and dual-runtime parity. Main gaps are limited actual GenAI usage in the default path, non-semantic local embeddings, missing prompt-injection and tool-outage tests, consolidated evidence tools, and thin Devin review evidence. |

Detailed dimension rationale:

- **Business Understanding — 9/10.** The README correctly frames fragmented evidence, manual review effort, consistency, policy grounding, auditability, LangGraph/ADK comparison, and human governance. The reference Bengaluru/Mumbai contradiction, unrecognized device, and pending authentication evidence are implemented. One mark is withheld because operational objectives are not quantified and production privacy/threat-model considerations are only partially developed.
- **Architecture Quality — 13/15.** The solution has clear presentation, API, knowledge, orchestration, evidence, persistence, review, and audit layers. `src/fraudcapstone/api/main.py`, `service.py`, `workflow.py`, `orchestration/`, `evidence.py`, `policy_rag.py`, and `storage.py` show good separation of concerns, and both runtimes use the same normalized workflow. Deductions are for consolidating all evidence retrieval in one synthetic adapter and for development-grade SQLite/API-key choices that would need replacement in an enterprise architecture.
- **Agent Design Quality — 13/15.** The expected outputs are represented: structured intake facts and unknowns (`extraction.py`), transaction/device/history/authentication evidence (`evidence.py`), risk indicators without verdicts (`workflow.py`), policy citations (`policy_rag.py`), normalized recommendations (`models.py`), and analyst disposition (`AnalystDecision`). Google ADK uses distinct custom specialist agents, while LangGraph uses explicit graph nodes. Deductions reflect partial merging of tool boundaries and limited independently callable evidence tools.
- **Workflow and Orchestration — 13/15.** The eight-step workflow is implemented end to end. LangGraph uses `StateGraph`, SQLite checkpoints, and `interrupt_before=["human_review_gate"]` in `langgraph_runtime.py`. Google ADK uses custom `BaseAgent` specialists, `SequentialAgent`, and `Runner` in `adk_runtime.py`. Parity tests cover three shared fixtures. Deductions are for limited explicit tool-outage simulation and broad runtime fallback behavior that could mask orchestration errors without sufficient alerting.
- **GenAI and Policy RAG — 6/10.** The optional Gemini extractor uses a strict JSON schema and Pydantic validation (`llm.py`), and policy retrieval returns document/version/section/chunk citations or abstains (`policy_rag.py`). Nevertheless, the default extractor is deterministic rather than generative, the default hashed embedder is lexical rather than semantic, the optional Gemini paths are not evidenced by tests or sample output, and prompt-injection mitigation is limited to general instructions rather than a tested control.
- **Explainability, Auditability and Human Governance — 14/15.** Recommendations include evidence IDs, policy citations, rationale, missing evidence, contradictions, and `human_review_required=True`. Analyst identity, approval/rejection, final route, rationale, and timestamp are captured. SQLite triggers reject audit updates and deletes (`storage.py`), and tests verify append-only behavior. No automatic refund, freeze, or final fraud verdict was found. One mark is withheld because the audit trail is not hash-chained or backed by enterprise WORM storage, and identities are demo-level.
- **API, Security and Testing — 7/10.** The FastAPI application supports case creation, status, investigation, comparison, review, evidence, policy search, review queue, and audit endpoints. Pydantic validation, API-key authentication, role authorization, and customer ownership checks are implemented and tested. The pytest suite covers the end-to-end human-governed flow, validation, access control, audit immutability, abstention, and multi-fixture runtime parity. Deductions are for missing explicit tool-outage and prompt-injection scenario tests and for demo-grade static API keys.
- **Devin Workflow — 2/5.** README lines 167–175 document a controlled Devin maintenance loop, the Git commit identifies Devin-generated work, and test evidence exists. However, the submission does not include the original Devin assignment with task scope/constraints, reviewed diffs or pull-request-style review notes, or a clear mapping from Devin-produced changes to review outcomes. This is the weakest evidenced area.
- **Implementation Readiness — 4/5.** The project is installable, runs locally, exposes OpenAPI and Streamlit interfaces, includes dependencies and fixtures, and passes automated checks. The implementation is suitable for a live walkthrough. One mark is withheld for development-grade storage/auth, heavy third-party dependency warnings, and the need to harden deployment configuration before enterprise use.

#### Final Recommendations for Participant

- Strengths to Highlight
  - Strong end-to-end implementation rather than a design-only submission: FastAPI, Streamlit, LangGraph, Google ADK, SQLite persistence, policy retrieval, MCP tools, tests, and fixtures are all present.
  - Both orchestration frameworks run the same synthetic cases and produce normalized, comparable outputs. `tests/test_orchestration_parity.py` parameterizes three fixtures across LangGraph and Google ADK.
  - Human governance is well represented: investigation output is a routing recommendation only, cases enter `pending_human_review`, and consequential routing requires `POST /cases/{case_id}/review` with authenticated analyst identity and rationale.
  - Auditability is stronger than typical capstone work: audit events are append-only at the database level, with tests attempting prohibited mutation.
  - Policy grounding is explainable: citations include document, version, section, chunk ID, text, and score; missing policy evidence triggers explicit abstention.
  - The reference-case contradictions are handled clearly: Bengaluru versus Mumbai, unrecognized device, and pending authentication evidence contribute to enhanced due diligence rather than a final fraud conclusion.
  - Security awareness is visible in read-only evidence adapters, absence of refund/freeze tools, role checks, object-level customer access control, validation tests, and the offline-safe default mode.

- Areas for Improvement
  - Make the GenAI implementation operational rather than primarily optional. Provide a governed LLM configuration path, recorded sample output, schema-validation failure handling, and tests using a mocked or approved model endpoint.
  - Replace or supplement the deterministic hashed embedder with an approved semantic embedding/vector-search service in the documented production path. The current hashed vectors are useful for offline reproducibility but do not demonstrate meaningful semantic retrieval.
  - Add explicit prompt-injection controls and tests. Examples include treating complaint text strictly as data, delimiter/encoding strategies, instruction hierarchy tests, retrieval-content sanitization, and cases where malicious text attempts to bypass the human gate or demand a refund.
  - Add tool-outage and degraded-mode scenario tests. Simulate transaction, device, authentication, history, and policy-tool failures; verify that the system records missing evidence, abstains where appropriate, and does not fabricate evidence.
  - Separate evidence capabilities into independently callable read-only tool functions or endpoints, for example `get_transaction_details`, `get_device_recognition`, `get_authentication_evidence`, and `get_customer_dispute_history`. This would make the approved-tool boundary clearer and stronger.
  - Narrow fallback behavior in both runtimes. Broad fallback to deterministic execution can conceal real orchestration defects; log structured errors, expose health/degradation status, and fail closed where evidence completeness is required.
  - Strengthen audit assurance with hash chaining, event signatures, monotonic sequence verification, retention policy, and enterprise immutable storage. Include actor type, authentication context, correlation IDs, and runtime/checkpoint identifiers.
  - Improve authentication/authorization for a realistic banking deployment: integrate OIDC or enterprise identity, use scoped service accounts, rotate secrets, avoid static demo keys outside local development, and define analyst entitlements.
  - Expand test coverage for negative LLM output, malformed JSON, policy-version mismatch, unavailable checkpoint store, concurrent reviews, duplicate case IDs, and attempt-to-bypass-review requests.
  - Provide complete Devin evidence: original assignment, constraints, branch/diff or pull-request reference, reviewer comments, resolution notes, and test results linked to each Devin-produced change.

- Learning Outcomes Demonstrated
  - Ability to decompose a banking investigation problem into layered services, specialist agents, read-only tools, policy retrieval, and human review.
  - Ability to implement two distinct agentic orchestration approaches behind a common normalized contract.
  - Understanding of explainable recommendations, evidence references, policy citations, contradiction handling, missing-evidence handling, and abstention.
  - Understanding of human-in-the-loop controls and the difference between investigative routing recommendations and consequential fraud decisions.
  - Ability to build and validate a working Python/FastAPI/Streamlit system with automated tests and reproducible synthetic fixtures.
  - Awareness of secure engineering practices, including read-only tools, access control, input validation, audit immutability, and offline-safe handling of banking-like data.

- Final Verdict on Solution Quality
  - This is a **good, technically credible capstone submission** with a working dual-runtime implementation and strong attention to human governance, explainability, and auditability. It is suitable for a live code walkthrough and demonstrates meaningful understanding of agentic investigation design.
  - The solution is **not yet enterprise-ready** because the default GenAI path is deterministic, embeddings are not semantic, evidence tools are consolidated, security remains demo-grade, outage/prompt-injection scenarios are untested, and Devin workflow evidence is incomplete.
  - Recommended final score: **81/100 — Good — Pass**. No critical failure was identified. The most valuable next step is to evidence a governed end-to-end LLM/RAG path with adversarial and outage testing while preserving the enforced human decision gate.
