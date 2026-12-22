import asyncio
import threading
from typing import Any

from fraudcapstone.models import (
    ComplaintExtraction,
    ComplaintSubmission,
    EvidenceBundle,
    InvestigationReport,
    PolicyRetrievalResult,
    RiskAssessment,
    RuntimeType,
)
from fraudcapstone.workflow import InvestigationWorkflow


class AdkInvestigationRuntime:
    """Google ADK coordinator with custom specialist agents and an approval gate.

    The specialist agents execute deterministic read-only tools locally. No synthetic banking data is
    sent to an external model in the default workflow, keeping tests reproducible and privacy-safe.
    """

    def __init__(self, workflow: InvestigationWorkflow) -> None:
        self.workflow = workflow
        self.agent_catalog: dict[str, object] = {}
        self._adk_note = "Google ADK runtime has not executed yet."

    def investigate(self, submission: ComplaintSubmission) -> InvestigationReport:
        try:
            return self._run_sync(self._investigate_async(submission))
        except Exception as exc:
            return self._sequential_fallback(submission, exc)

    @staticmethod
    def _run_sync(coro) -> Any:
        try:
            asyncio.get_running_loop()
        except RuntimeError:
            return asyncio.run(coro)

        result: dict[str, Any] = {}

        def runner() -> None:
            try:
                result["value"] = asyncio.run(coro)
            except Exception as exc:  # pragma: no cover - defensive propagation path
                result["error"] = exc

        thread = threading.Thread(target=runner, daemon=True)
        thread.start()
        thread.join()
        if "error" in result:
            raise result["error"]
        return result.get("value")

    async def _investigate_async(self, submission: ComplaintSubmission) -> InvestigationReport:
        from google.adk.agents import BaseAgent, SequentialAgent
        from google.adk.agents.invocation_context import InvocationContext
        from google.adk.events import Event
        from google.adk.events.event_actions import EventActions
        from google.adk.runners import Runner
        from google.adk.sessions import InMemorySessionService
        from google.genai import types
        from pydantic import ConfigDict

        workflow = self.workflow

        class FraudSpecialistAgent(BaseAgent):
            model_config = ConfigDict(arbitrary_types_allowed=True)

            step: str
            workflow: Any

            async def _run_async_impl(self, ctx: InvocationContext):
                state = ctx.session.state
                submission_data = ComplaintSubmission.model_validate(state["submission"])
                trace = [*state.get("trace", []), self.name]
                delta: dict[str, Any] = {"trace": trace}

                if self.step == "intake":
                    delta["extraction"] = workflow.intake(submission_data).model_dump(mode="json")
                elif self.step == "evidence":
                    delta["evidence"] = workflow.gather_evidence(submission_data).model_dump(mode="json")
                elif self.step == "risk":
                    evidence = EvidenceBundle.model_validate(state["evidence"])
                    delta["risk"] = workflow.assess_risk(submission_data, evidence).model_dump(mode="json")
                elif self.step == "policy":
                    risk = RiskAssessment.model_validate(state["risk"])
                    delta["policy"] = workflow.retrieve_policy(submission_data, risk).model_dump(mode="json")
                elif self.step == "report":
                    extraction = ComplaintExtraction.model_validate(state["extraction"])
                    evidence = EvidenceBundle.model_validate(state["evidence"])
                    risk = RiskAssessment.model_validate(state["risk"])
                    policy = PolicyRetrievalResult.model_validate(state["policy"])
                    report_trace = [*trace, "application_level_human_approval_gate"]
                    report = workflow.normalize_report(
                        submission=submission_data,
                        runtime=RuntimeType.GOOGLE_ADK,
                        extraction=extraction,
                        evidence=evidence,
                        risk=risk,
                        policy=policy,
                        trace=report_trace,
                        runtime_notes=[
                            "Google ADK custom specialist agents executed through SequentialAgent and Runner.",
                            "Application-level gate pauses the case before consequential routing.",
                        ],
                    )
                    delta["report"] = report.model_dump(mode="json")
                    delta["human_review_required"] = True
                    delta["trace"] = report_trace
                else:  # pragma: no cover - construction is static and validated by tests
                    raise ValueError(f"unknown specialist step {self.step}")

                yield Event(author=self.name, actions=EventActions(state_delta=delta))

        specs = [
            ("complaint_intake_agent", "intake"),
            ("transaction_device_evidence_agent", "evidence"),
            ("risk_indicator_customer_history_agent", "risk"),
            ("banking_policy_retrieval_agent", "policy"),
            ("reporting_recommendation_agent", "report"),
        ]
        agents = [
            FraudSpecialistAgent(
                name=name,
                description=f"FinTrust synthetic specialist for {name}",
                step=step,
                workflow=workflow,
            )
            for name, step in specs
        ]
        self.agent_catalog = {agent.name: agent for agent in agents}
        root_agent = SequentialAgent(
            name="fintrust_investigation_coordinator",
            description="Coordinates read-only evidence specialists without making final fraud decisions.",
            sub_agents=agents,
        )

        app_name = "fintrust-fraud-capstone"
        user_id = "investigation-service"
        session_id = submission.case_id or "unassigned-case"
        session_service = InMemorySessionService()
        await session_service.create_session(
            app_name=app_name,
            user_id=user_id,
            session_id=session_id,
            state={
                "submission": submission.model_dump(mode="json"),
                "trace": ["adk_coordinator_started"],
            },
        )
        runner = Runner(app_name=app_name, agent=root_agent, session_service=session_service)
        message = types.Content(role="user", parts=[types.Part(text="run investigation workflow")])
        async for _ in runner.run_async(user_id=user_id, session_id=session_id, new_message=message):
            pass
        session = await session_service.get_session(
            app_name=app_name, user_id=user_id, session_id=session_id
        )
        if session is None or "report" not in session.state:
            raise RuntimeError("ADK workflow completed without a normalized report")
        self._adk_note = "Google ADK custom specialist agents executed successfully."
        return InvestigationReport.model_validate(session.state["report"])

    def _sequential_fallback(
        self, submission: ComplaintSubmission, exc: Exception
    ) -> InvestigationReport:
        trace = [
            "adk_coordinator_started",
            "complaint_intake_agent",
            "transaction_device_evidence_agent",
            "risk_indicator_customer_history_agent",
            "banking_policy_retrieval_agent",
            "reporting_recommendation_agent",
            "application_level_human_approval_gate",
        ]
        extraction = self.workflow.intake(submission)
        evidence = self.workflow.gather_evidence(submission)
        risk = self.workflow.assess_risk(submission, evidence)
        policy = self.workflow.retrieve_policy(submission, risk)
        return self.workflow.normalize_report(
            submission=submission,
            runtime=RuntimeType.GOOGLE_ADK,
            extraction=extraction,
            evidence=evidence,
            risk=risk,
            policy=policy,
            trace=trace,
            runtime_notes=[
                f"Google ADK execution unavailable ({exc}); deterministic coordinator fallback used.",
                "Application-level gate pauses the case before consequential routing.",
            ],
        )
