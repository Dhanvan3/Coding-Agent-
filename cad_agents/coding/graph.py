"""Main coding orchestrator LangGraph."""

import json
import logging
import time
import uuid
from collections.abc import Callable

from langgraph.graph import END, START, StateGraph

from cad_agents.coding.nodes.supervisor import orchestrator_node, should_continue
from cad_agents.coding.state import CodingAgentState
from cad_agents.shared.payload_utils import parse_user_payload
from cad_agents.shared.memory import get_checkpointer, get_store
from cad_agents.shared.event_bus import GLOBAL_EVENT_BUS
from cad_config.tracing import langsmith_run_metadata, trace_session
from langchain_core.messages import HumanMessage

logger = logging.getLogger(__name__)


def _init_state(payload: dict, context_id: str) -> CodingAgentState:
    return {
        "messages": [HumanMessage(content=json.dumps(payload))],
        "repo_root": payload.get("repo_root", ""),
        "change_request": payload.get("change_request", ""),
        "session_id": payload.get("session_id", context_id),
        "context_id": context_id,
        "handoffs": [],
        "completed_agents": [],
        "round_count": 0,
        "stack_summary": {},
        "task_plan": {},
        "docs_context": "",
        "final_result": "",
        "active_agent": "orchestrator",
        "pending_agent": "repo_ingest",
        "verbose": payload.get("verbose", True),
        "file_changes": [],
        "auto_ingest": payload.get("auto_ingest") or {},
    }


def build_coding_graph():
    graph = StateGraph(CodingAgentState)
    graph.add_node("orchestrator", orchestrator_node)
    graph.add_edge(START, "orchestrator")
    graph.add_conditional_edges(
        "orchestrator",
        should_continue,
        {"orchestrator": "orchestrator", "end": END},
    )
    return graph.compile(
        checkpointer=get_checkpointer(),
        store=get_store(),
    )


_compiled = None


def get_coding_graph():
    global _compiled
    if _compiled is None:
        _compiled = build_coding_graph()
    return _compiled


async def run_coding_task(
    user_text: str,
    context_id: str | None = None,
    stream: bool = False,
    on_progress: Callable[[], None] | None = None,
):
    """Run the coding orchestrator for a user message."""
    payload = parse_user_payload(user_text)
    if not payload.get("repo_root"):
        raise ValueError("repo_root is required in the task payload")
    if not payload.get("change_request"):
        payload["change_request"] = user_text

    ctx = context_id or payload.get("session_id") or str(uuid.uuid4())
    payload["session_id"] = ctx
    repo_root = payload.get("repo_root", "")
    config = {
        "configurable": {"thread_id": ctx},
        "metadata": langsmith_run_metadata(ctx, repo_root),
        "run_name": f"coding_session_{ctx[:8]}",
    }

    graph = get_coding_graph()
    initial = _init_state(payload, ctx)

    def _notify() -> None:
        if on_progress:
            on_progress()

    GLOBAL_EVENT_BUS.emit(
        "task",
        f"Starting task for {payload.get('repo_root')}",
        agent_id="orchestrator",
    )
    _notify()

    with trace_session(ctx, change_request=payload.get("change_request", "")):
        if stream:
            last = initial
            t0 = time.perf_counter()
            async for event in graph.astream(
                initial, config=config, stream_mode="updates"
            ):
                for node, update in event.items():
                    elapsed_ms = int((time.perf_counter() - t0) * 1000)
                    GLOBAL_EVENT_BUS.emit(
                        "graph",
                        f"Node {node} updated ({elapsed_ms}ms)",
                        agent_id=node,
                    )
                    if isinstance(update, dict):
                        last = {**last, **update}
                        if update.get("active_agent"):
                            GLOBAL_EVENT_BUS.emit(
                                "active",
                                f"Active: {update['active_agent']}",
                                agent_id=update["active_agent"],
                            )
                    _notify()
            return last
        result = await graph.ainvoke(initial, config=config)
        _notify()
        return result
