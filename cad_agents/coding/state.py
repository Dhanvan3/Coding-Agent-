"""Coding orchestrator graph state."""

from typing import Annotated, Any

from langchain_core.messages import BaseMessage
from langgraph.graph.message import add_messages
from typing_extensions import TypedDict

from cad_agents.shared.contracts import AgentHandoff, StackSummary, TaskPlan


def merge_handoffs(
    existing: list[dict[str, Any]], new: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    return existing + new


class CodingAgentState(TypedDict, total=False):
    messages: Annotated[list[BaseMessage], add_messages]
    repo_root: str
    change_request: str
    session_id: str
    context_id: str
    stack_summary: dict[str, Any]
    task_plan: dict[str, Any]
    docs_context: str
    handoffs: Annotated[list[dict[str, Any]], merge_handoffs]
    active_agent: str | None
    round_count: int
    final_result: str
    pending_agent: str | None
    completed_agents: list[str]
    verbose: bool
    file_changes: list[dict[str, Any]]
    auto_ingest: dict[str, Any]
