"""repo_analyst sub-agent."""

import json
import logging

from cad_agents.shared.contracts import AgentHandoff
from cad_agents.shared.llm import get_chat_model
from cad_config.settings import get_settings
from langchain_core.messages import HumanMessage, SystemMessage
from cad_services import repo_tools

logger = logging.getLogger(__name__)


async def run(state: dict) -> AgentHandoff:
    repo_root = state.get("repo_root", "")
    listing = repo_tools.list_directory(repo_root, ".", 2)
    stack = state.get("stack_summary") or {}
    auto_ingest = state.get("auto_ingest") or {}
    settings = get_settings()
    llm = get_chat_model()

    if settings.anthropic_api_key:
        resp = await llm.ainvoke(
            [
                SystemMessage(
                    content=(
                        "You are a repository analyst. Summarize structure, "
                        "entrypoints, and patterns in 5-8 bullet points. "
                        "Agents edit the application in-place at project_root. "
                        "Never modify .venv, coding_agent_d, or docs_agent_d."
                    )
                ),
                HumanMessage(
                    content=(
                        f"Stack: {json.dumps(stack)}\n"
                        f"Auto-ingest context:\n{json.dumps(auto_ingest, indent=2)[:8000]}\n"
                        f"Directory listing:\n{listing}\n"
                        f"Change request: {state.get('change_request', '')}"
                    )
                ),
            ]
        )
        analysis = resp.content
    else:
        entries = json.loads(listing)
        analysis = (
            f"Repository has {len(entries)} top-level entries. "
            f"Stack: {stack.get('language', 'unknown')}/{stack.get('framework', 'unknown')}."
        )

    return AgentHandoff(
        source_agent="repo_analyst",
        status="ok",
        summary=analysis[:300],
        payload={"analysis": analysis, "listing": listing},
        target_agent="planner",
    )
