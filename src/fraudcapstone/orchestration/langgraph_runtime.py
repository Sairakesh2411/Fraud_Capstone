import sqlite3
import threading
from pathlib import Path
from typing import Any, TypedDict
from uuid import uuid4

from fraudcapstone.models import ComplaintSubmission, InvestigationReport, RuntimeType
from fraudcapstone.workflow import InvestigationWorkflow


class GraphState(TypedDict, total=False):
    submission: ComplaintSubmission
    extraction: Any
    evidence: Any
    risk: Any
    policy: Any
    report: InvestigationReport
    trace: list[str]
    human_gate: str
    thread_id: str


class LangGraphInvestigationRuntime:
    """LangGraph implementation with explicit state, checkpoints, and a human-review interrupt."""

    def __init__(
        self, workflow: InvestigationWorkflow, checkpoint_path: str | None = None
    ) -> None:
        self.workflow = workflow
        self._graph = None
        self._import_error: str | None = None
        self._checkpoint_conn: sqlite3.Connection | None = None
        self._invoke_lock = threading.RLock()
        try:
            from langgraph.checkpoint.memory import MemorySaver
            from langgraph.graph import END, StateGraph

            checkpointer = MemorySaver()
            if checkpoint_path is not None:
                from langgraph.checkpoint.sqlite import SqliteSaver

                Path(checkpoint_path).parent.mkdir(parents=True, exist_ok=True)
                self._checkpoint_conn = sqlite3.connect(checkpoint_path, check_same_thread=False)
                checkpointer = SqliteSaver(self._checkpoint_conn)

            builder = StateGraph(GraphState)
            builder.add_node("complaint_intake", self._intake_node)
            builder.add_node("evidence_agents", self._evidence_node)
            builder.add_node("risk_history_agent", self._risk_node)
            builder.add_node("policy_retrieval_agent", self._policy_node)
            builder.add_node("reporting_agent", self._report_node)
            builder.add_node("human_review_gate", self._human_review_node)
            builder.set_entry_point("complaint_intake")
            builder.add_edge("complaint_intake", "evidence_agents")
            builder.add_edge("evidence_agents", "risk_history_agent")
            builder.add_edge("risk_history_agent", "policy_retrieval_agent")
            builder.add_edge("policy_retrieval_agent", "reporting_agent")
            builder.add_edge("reporting_agent", "human_review_gate")
            builder.add_edge("human_review_gate", END)
            self._graph = builder.compile(
                checkpointer=checkpointer, interrupt_before=["human_review_gate"]
            )
        except Exception as exc:  # pragma: no cover - exercised only when optional import is absent
            self._import_error = str(exc)

    @staticmethod
    def _append(state: GraphState, label: str) -> list[str]:
        return [*state.get("trace", []), label]

    def _intake_node(self, state: GraphState) -> GraphState:
        return {
            "extraction": self.workflow.intake(state["submission"]),
            "trace": self._append(state, "complaint_intake_agent"),
        }

    def _evidence_node(self, state: GraphState) -> GraphState:
        return {
            "evidence": self.workflow.gather_evidence(state["submission"]),
            "trace": self._append(state, "transaction_device_evidence_agent"),
        }

    def _risk_node(self, state: GraphState) -> GraphState:
        return {
            "risk": self.workflow.assess_risk(state["submission"], state["evidence"]),
            "trace": self._append(state, "risk_indicator_customer_history_agent"),
        }

    def _policy_node(self, state: GraphState) -> GraphState:
        return {
            "policy": self.workflow.retrieve_policy(state["submission"], state["risk"]),
            "trace": self._append(state, "banking_policy_retrieval_agent"),
        }

    def _report_node(self, state: GraphState) -> GraphState:
        trace = self._append(state, "reporting_recommendation_agent")
        report = self.workflow.normalize_report(
            submission=state["submission"],
            runtime=RuntimeType.LANGGRAPH,
            extraction=state["extraction"],
            evidence=state["evidence"],
            risk=state["risk"],
            policy=state["policy"],
            trace=[*trace, "interrupted_before_human_review_gate"],
            runtime_notes=[
                "LangGraph checkpoint retained under thread "
                f"{state.get('thread_id', 'unknown')}; consequential routing waits for analyst input."
            ],
        )
        return {"report": report, "trace": trace}

    def _human_review_node(self, state: GraphState) -> GraphState:
        return {"human_gate": "analyst_decision_required"}

    def investigate(self, submission: ComplaintSubmission) -> InvestigationReport:
        if self._graph is not None:
            case_part = submission.case_id or "unassigned-case"
            thread_id = f"{case_part}:{uuid4().hex[:10]}"
            try:
                with self._invoke_lock:
                    result = self._graph.invoke(
                        {"submission": submission, "trace": [], "thread_id": thread_id},
                        config={"configurable": {"thread_id": thread_id}},
                    )
                report = result.get("report")
                if report:
                    return report
            except Exception as exc:
                self._import_error = f"graph execution failed: {exc}"
        return self._sequential_fallback(submission)

    def _sequential_fallback(self, submission: ComplaintSubmission) -> InvestigationReport:
        trace = [
            "complaint_intake_agent",
            "transaction_device_evidence_agent",
            "risk_indicator_customer_history_agent",
            "banking_policy_retrieval_agent",
            "reporting_recommendation_agent",
            "interrupted_before_human_review_gate",
        ]
        extraction = self.workflow.intake(submission)
        evidence = self.workflow.gather_evidence(submission)
        risk = self.workflow.assess_risk(submission, evidence)
        policy = self.workflow.retrieve_policy(submission, risk)
        notes = ["LangGraph package unavailable or graph execution failed; deterministic fallback used."]
        if self._import_error:
            notes.append(f"Import detail: {self._import_error}")
        return self.workflow.normalize_report(
            submission, RuntimeType.LANGGRAPH, extraction, evidence, risk, policy, trace, notes
        )
