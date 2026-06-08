"""Registry of spawnable sub-agents."""

from __future__ import annotations

import logging
from typing import Any, Callable, Awaitable

from cad_agents.coding.subagents import (
    analyst,
    coder,
    ingest,
    planner,
    reviewer,
    stack,
    synthesizer,
)
from cad_agents.shared.contracts import AgentHandoff
from cad_agents.shared.event_bus import GLOBAL_EVENT_BUS
from cad_config.tracing import record_handoff_event, trace_agent_run

logger = logging.getLogger(__name__)

SUBAGENT_IDS = [
    "repo_ingest",
    "repo_analyst",
    "stack_detector",
    "planner",
    "coder",
    "reviewer",
    "synthesizer",
]

_RUNNERS: dict[str, Callable[[dict[str, Any]], Awaitable[AgentHandoff]]] = {
    "repo_ingest": ingest.run,
    "repo_analyst": analyst.run,
    "stack_detector": stack.run,
    "planner": planner.run,
    "coder": coder.run,
    "reviewer": reviewer.run,
    "synthesizer": synthesizer.run,
}

# Default pipeline order for orchestrator
DEFAULT_PIPELINE = [
    "repo_ingest",
    "stack_detector",
    "repo_analyst",
    "planner",
    "coder",
    "reviewer",
    "synthesizer",
]

PIPELINE_WITH_DOCS: list[str] = []
for agent in DEFAULT_PIPELINE:
    PIPELINE_WITH_DOCS.append(agent)
    if agent == "planner":
        PIPELINE_WITH_DOCS.append("_docs_")


async def run_subagent(agent_id: str, state: dict[str, Any]) -> AgentHandoff:
    if agent_id not in _RUNNERS:
        return AgentHandoff(
            source_agent=agent_id,
            status="error",
            summary=f"Unknown sub-agent: {agent_id}",
        )
    logger.info("SPAWN agent=%s context_id=%s", agent_id, state.get("context_id"))
    session_id = state.get("session_id") or state.get("context_id")
    GLOBAL_EVENT_BUS.emit(
        "spawn",
        f"Spawning {agent_id}",
        agent_id=agent_id,
        external=False,
    )
    with trace_agent_run(agent_id, session_id=session_id):
        handoff = await _RUNNERS[agent_id](state)
    record_handoff_event(
        agent_id,
        handoff.summary,
        status=handoff.status,
        target="orchestrator",
    )
    GLOBAL_EVENT_BUS.emit(
        "handoff",
        f"{agent_id}: {handoff.summary[:200]}",
        agent_id=agent_id,
        status=handoff.status,
    )
    logger.info(
        "SPAWN done agent=%s status=%s",
        agent_id,
        handoff.status,
        extra={"agent_id": agent_id, "status": handoff.status},
    )
    return handoff
