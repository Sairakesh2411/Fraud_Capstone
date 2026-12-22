from pathlib import Path
from typing import Any

from fraudcapstone.policy_rag import PolicyRetriever
from fraudcapstone.storage import CaseStore
from fraudcapstone.workflow import InvestigationWorkflow


def create_readonly_mcp_server(
    db_path: str = "./fraudcapstone.db",
    policy_dir: str | Path = "./data/policies",
):
    """Create an MCP server exposing only read-only investigation tools.

    No refund, freeze, case-mutation, or final-decision tools are registered.
    """
    from mcp.server.fastmcp import FastMCP

    store = CaseStore(db_path)
    retriever = PolicyRetriever(policy_dir)
    workflow = InvestigationWorkflow(policy_retriever=retriever)
    server = FastMCP(
        name="fintrust-readonly-investigation-tools",
        instructions=(
            "Read-only synthetic fraud investigation evidence and policy retrieval tools. "
            "They must not be used to make final fraud decisions."
        ),
    )

    @server.tool()
    def get_case_status(case_id: str) -> dict[str, Any]:
        """Return the status and human-review state for a stored synthetic case."""
        case = store.get_case(case_id)
        if case is None:
            return {"found": False, "case_id": case_id}
        return {
            "found": True,
            "case_id": case.case_id,
            "status": case.status.value,
            "human_review_required": case.report.recommendation.human_review_required
            if case.report
            else True,
            "has_analyst_disposition": case.analyst_decision is not None,
        }

    @server.tool()
    def get_case_evidence(case_id: str) -> dict[str, Any]:
        """Return the read-only evidence bundle for a stored synthetic case."""
        case = store.get_case(case_id)
        if case is None:
            return {"found": False, "case_id": case_id}
        evidence = case.report.evidence if case.report else workflow.gather_evidence(case.submission)
        return {"found": True, "case_id": case_id, "evidence": evidence.model_dump(mode="json")}

    @server.tool()
    def search_policy(query: str, document: str | None = None, version: str | None = None) -> dict[str, Any]:
        """Search synthetic policy passages and return citations or explicit abstention."""
        return retriever.retrieve(query, document=document, version=version).model_dump(mode="json")

    return server
