# FinTrust AI-Assisted Fraud Investigation and Dispute Resolution

A synthetic capstone project implementing an explainable, human-governed investigation system for card-payment and digital-transfer disputes. The system organizes evidence, retrieves versioned policy passages with citations, recommends a review route, and pauses for an authorized analyst. It **does not** issue refunds, freeze accounts, or make final fraud decisions.

> All customers, transactions, policies, API keys, and evidence in this repository are fictional training data.

## Architecture

```text
Streamlit UI
    |
FastAPI case-management API -- validation, authn/authz, persistence, audit views
    |
Investigation service
    |-- Complaint extraction (deterministic local adapter, optional Gemini adapter)
    |-- Read-only synthetic evidence services
    |-- Policy retrieval/RAG with citations and abstention
    |
    |-- LangGraph runtime: explicit graph state, checkpoints, interrupt before human review
    |-- Google ADK runtime: SequentialAgent/custom specialists, application approval gate
    |
SQLite case/checkpoint stores + append-only audit events
```

### Agent responsibilities

1. **Complaint Intake / GenAI Assistant** — constrained allegation category, facts, summary, unknowns, validation flags.
2. **Transaction and Device Evidence Agent** — transaction details, device recognition, authentication state, source IDs.
3. **Risk Indicator / Customer History Agent** — indicators, prior dispute history, contradictions, missing evidence; no verdict.
4. **Banking Policy Retrieval Agent** — versioned policy citations or explicit abstention.
5. **Reporting and Recommendation Agent** — normalized report, priority, route, evidence IDs, human-review flag.
6. **Human Review and Compliance Control** — analyst identity, approval/rejection, final route, rationale, timestamp, audit events.

## Quickstart

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
pip install -e . --no-deps

# Terminal 1: API
uvicorn fraudcapstone.api.asgi:app --reload --port 8000

# Terminal 2: UI
streamlit run src/fraudcapstone/ui/streamlit_app.py
```

Open <http://localhost:8501> for Streamlit and <http://localhost:8000/docs> for OpenAPI.

### Demo credentials

Local development keys are intentionally simple and are not secrets:

| Role | Header |
|---|---|
| Customer (`CUST-1024`) | `X-API-Key: demo-customer-key` |
| Analyst | `X-API-Key: demo-analyst-key` |
| Admin | `X-API-Key: demo-admin-key` |

Override them with `FRAUDCAPSTONE_CUSTOMER_API_KEY`, `FRAUDCAPSTONE_ANALYST_API_KEY`, and `FRAUDCAPSTONE_ADMIN_API_KEY` before any shared deployment.

## Reference case flow

The fixture `data/fixtures/reference_case.json` represents `BFS-FRD-1001 / CUST-1024 / TXN-98765`: a disputed ₹45,000 online card payment, customer-reported Bengaluru location, transaction-associated Mumbai location, unrecognized device, and pending authentication evidence.

```bash
# Create the case
curl -X POST http://localhost:8000/cases \
  -H 'Content-Type: application/json' \
  -H 'X-API-Key: demo-customer-key' \
  --data @data/fixtures/reference_case.json

# Run LangGraph investigation
curl -X POST 'http://localhost:8000/cases/BFS-FRD-1001/investigate?runtime=langgraph' \
  -H 'X-API-Key: demo-analyst-key'

# Run the ADK alternative on a fresh copy of the fixture/case ID
curl -X POST 'http://localhost:8000/cases/BFS-FRD-1001/investigate?runtime=google_adk' \
  -H 'X-API-Key: demo-analyst-key'

# Inspect audit events
curl http://localhost:8000/cases/BFS-FRD-1001/audit \
  -H 'X-API-Key: demo-analyst-key'
```

Expected normalized outcome for the reference fixture:

- `review_priority`: `high`
- `recommended_route`: `enhanced_due_diligence`
- `human_review_required`: `true`
- missing evidence includes final authentication evidence
- citations identify document, version, section, chunk, and passage text

An analyst records the consequential disposition through `POST /cases/{case_id}/review` with identity, approval/rejection, final route, and rationale.

## Runtime comparison and parity tests

Both runtimes share the same specialist workflow and normalized output contract. `tests/test_orchestration_parity.py` compares extraction, evidence, risk, policy retrieval, and recommendation while permitting runtime-specific orchestration traces.

- **LangGraph** uses `StateGraph`, persistent SQLite checkpoints when served by the API, and `interrupt_before=["human_review_gate"]`.
- **Google ADK** uses custom `BaseAgent` specialists coordinated by `SequentialAgent` and `Runner`, with an explicit application-level human approval gate. The capstone executes deterministic local specialist tools so no synthetic banking data is sent to an external model during tests.

## GenAI configuration

The default extractor is deterministic and offline-safe. It implements the same constrained-output contract expected from a GenAI endpoint. To use the optional Gemini adapter:

```bash
export FRAUDCAPSTONE_ENABLE_LLM=true
export GOOGLE_API_KEY=<approved-key-from-secrets-manager>
# optional
export FRAUDCAPSTONE_LLM_MODEL=gemini-2.0-flash
export FRAUDCAPSTONE_EMBEDDING_MODEL=gemini-embedding-001
```

The extraction adapter requests strict JSON output, validates it with Pydantic, and preserves unknown fields rather than inferring unsupported facts. Policy retrieval uses a pluggable embedder and vector scoring; the default is a deterministic offline hashed embedder, while the optional Gemini embedder is enabled by the same `FRAUDCAPSTONE_ENABLE_LLM` flag. Do not enable external model calls unless your organization has approved the data flow.

## API endpoints

| Method | Endpoint | Role | Purpose |
|---|---|---|---|
| `GET` | `/health` | public | liveness |
| `POST` | `/cases` | customer/analyst | validate and create complaint case |
| `GET` | `/cases` | analyst | list cases |
| `GET` | `/review-queue` | analyst | list cases paused for human review |
| `GET` | `/cases/{case_id}` | customer/analyst | inspect case with customer ownership enforcement |
| `POST` | `/cases/{case_id}/investigate?runtime=...` | analyst | run LangGraph or ADK investigation |
| `POST` | `/cases/{case_id}/compare` | analyst | compare both runtimes on the same case without mutating it |
| `GET` | `/cases/{case_id}/report` | analyst | retrieve normalized report |
| `POST` | `/cases/{case_id}/review` | analyst | record human disposition |
| `GET` | `/cases/{case_id}/audit` | analyst | view append-only audit events |
| `GET` | `/evidence/cases/{case_id}` | analyst | read-only evidence bundle |
| `GET` | `/policies/search?q=...` | analyst | policy retrieval with citations/abstention |

## Verification

```bash
source .venv/bin/activate
pytest
ruff check src tests
```

A demo script is available:

```bash
python scripts/run_demo.py
```

## Optional MCP adapter

A read-only FastMCP adapter exposes case status, evidence retrieval, and policy search to MCP-compatible agent clients. It intentionally registers no mutation tools.

```bash
PYTHONPATH=src python scripts/run_mcp_server.py
```

## Security and governance controls

- API-key authentication and role-based authorization for analyst actions.
- Pydantic input validation and constrained extraction output.
- Read-only evidence adapter; no refund, freeze, payment, or customer-account mutation tools exist.
- Human review is mandatory before consequential routing.
- SQLite audit table uses triggers rejecting `UPDATE` and `DELETE`.
- Policy retrieval returns document/version/section/chunk citations or explicitly abstains.
- Runtime recommendations contain evidence IDs and rationale.

## Controlled Devin engineering workflow

Devin can maintain this project using the following controlled loop:

1. Make small API/orchestration changes on a branch.
2. Run `pytest` and `ruff check src tests`.
3. Inspect audit-related tests before modifying human-review behavior.
4. Never weaken authentication, schema validation, audit immutability, or the human approval gate to make tests pass.
5. Request human review for changes affecting consequential decision logic or external LLM data flows.

## Repository layout

```text
data/fixtures/                  synthetic input cases
data/policies/                  synthetic versioned policy corpus
scripts/run_demo.py             offline orchestration demo
src/fraudcapstone/api/          FastAPI application
src/fraudcapstone/orchestration LangGraph and Google ADK runtimes
src/fraudcapstone/ui/           Streamlit UI
src/fraudcapstone/*.py          models, evidence, extraction, policy RAG, service, storage
tests/                          API, parity, and retrieval tests
```
