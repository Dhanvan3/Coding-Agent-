"""repo_ingest sub-agent."""

import json
import logging
from pathlib import Path

from cad_agents.shared.contracts import AgentHandoff
from cad_services import ingest as ingest_svc

logger = logging.getLogger(__name__)


async def run(state: dict) -> AgentHandoff:
    repo_root = Path(state.get("repo_root", ""))
    result = ingest_svc.validate_workspace(repo_root)
    if not result.get("ok"):
        return AgentHandoff(
            source_agent="repo_ingest",
            status="error",
            summary=result.get("error", "Invalid workspace"),
            target_agent=None,
        )
    auto = state.get("auto_ingest") or {}
    stack_hint = (auto.get("stack") or {}).get("language", "")
    summary = f"Workspace valid: {result['file_count']} files"
    if stack_hint:
        summary += f" ({stack_hint})"
    payload = {**result, "auto_ingest": auto}
    return AgentHandoff(
        source_agent="repo_ingest",
        status="ok",
        summary=summary,
        payload=payload,
        target_agent="stack_detector",
    )
