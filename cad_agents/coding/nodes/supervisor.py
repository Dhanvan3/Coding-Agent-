"""Orchestrator supervisor — spawns one sub-agent per graph step."""

import logging

from cad_agents.coding.subagents.registry import PIPELINE_WITH_DOCS, run_subagent
from cad_agents.coding.state import CodingAgentState
from cad_agents.docs.runner import run_docs
from cad_agents.shared.contracts import AgentHandoff, StackSummary
from cad_agents.shared.docs_payload import emit_docs_citations
from cad_agents.shared.event_bus import GLOBAL_EVENT_BUS
from cad_config.settings import get_settings

logger = logging.getLogger(__name__)


def _next_step(completed: list[str]) -> str | None:
    for step in PIPELINE_WITH_DOCS:
        if step not in completed:
            return step
    return None


async def orchestrator_node(state: CodingAgentState) -> dict:
    settings = get_settings()
    completed = list(state.get("completed_agents") or [])
    round_count = state.get("round_count", 0) + 1
    handoffs = list(state.get("handoffs") or [])
    new_handoffs: list = []
    updates: dict = {
        "round_count": round_count,
        "completed_agents": completed,
    }

    if round_count > settings.max_orchestrator_rounds:
        updates["final_result"] = state.get("final_result") or "Max orchestrator rounds exceeded."
        updates["active_agent"] = None
        updates["pending_agent"] = None
        return updates

    step = _next_step(completed)
    if step is None:
        for h in reversed(handoffs):
            if h.get("source_agent") == "synthesizer":
                updates["final_result"] = h.get("payload", {}).get("result", h.get("summary"))
                break
        updates["active_agent"] = None
        updates["pending_agent"] = None
        return updates

    updates["active_agent"] = step
    updates["pending_agent"] = step

    if step == "_docs_":
        stack_data = state.get("stack_summary") or {}
        if not stack_data:
            for h in handoffs:
                if h.get("source_agent") == "stack_detector":
                    stack_data = h.get("payload", {})
        stack = stack_data if stack_data else StackSummary().model_dump()
        GLOBAL_EVENT_BUS.emit(
            "spawn",
            "Running internal docs agent",
            agent_id="docs_agent",
        )
        try:
            docs_handoff = await run_docs(stack, state.get("change_request", ""))
        except Exception as exc:
            logger.exception("Docs agent failed")
            docs_handoff = AgentHandoff(
                source_agent="docs_agent",
                status="error",
                summary=str(exc),
                payload={},
                target_agent=None,
            )
        new_handoffs.append(docs_handoff.to_dict())
        completed.append(step)

        if docs_handoff.status == "error":
            updates["final_result"] = f"Error in docs step: {docs_handoff.summary}"
            updates["active_agent"] = None
            updates["pending_agent"] = None
        else:
            updates["docs_context"] = docs_handoff.payload.get(
                "full_response", docs_handoff.summary
            )
            cites = docs_handoff.payload.get("citations") or []
            emit_docs_citations(
                cites,
                content_fallback=docs_handoff.payload.get("full_response", ""),
            )
            cite_note = f" · {len(cites)} source(s)" if cites else ""
            GLOBAL_EVENT_BUS.emit(
                "handoff",
                f"docs step complete ({docs_handoff.status}){cite_note}",
                agent_id="docs_agent",
                citations=cites,
            )
    else:
        run_state = {**dict(state), "handoffs": handoffs}
        handoff = await run_subagent(step, run_state)
        new_handoffs.append(handoff.to_dict())
        handoffs.append(handoff.to_dict())
        completed.append(step)

        if handoff.source_agent == "stack_detector" and handoff.status == "ok":
            updates["stack_summary"] = handoff.payload
        if handoff.source_agent == "planner" and handoff.status == "ok":
            updates["task_plan"] = handoff.payload
        if handoff.source_agent == "coder" and handoff.status == "ok":
            updates["file_changes"] = handoff.payload.get("file_changes", [])
        if handoff.source_agent == "reviewer" and handoff.status == "ok":
            updates["file_changes"] = handoff.payload.get(
                "file_changes", state.get("file_changes", [])
            )
        if handoff.source_agent == "synthesizer" and handoff.status == "ok":
            updates["final_result"] = handoff.payload.get("result", handoff.summary)
            updates["active_agent"] = None
            updates["pending_agent"] = None

        if handoff.status == "error":
            updates["final_result"] = f"Error in {step}: {handoff.summary}"
            updates["active_agent"] = None
            updates["pending_agent"] = None

    if new_handoffs:
        updates["handoffs"] = new_handoffs
    updates["completed_agents"] = completed
    return updates


def should_continue(state: CodingAgentState) -> str:
    if state.get("final_result"):
        return "end"
    completed = state.get("completed_agents") or []
    if _next_step(completed) is None:
        return "end"
    if state.get("round_count", 0) >= get_settings().max_orchestrator_rounds:
        return "end"
    return "orchestrator"
