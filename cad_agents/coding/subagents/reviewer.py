"""reviewer sub-agent."""

import json
import logging

from cad_agents.shared.contracts import AgentHandoff
from cad_agents.shared.llm import get_chat_model
from cad_config.settings import get_settings
from langchain_core.messages import HumanMessage, SystemMessage
from cad_services.diff_utils import summarize_diff

logger = logging.getLogger(__name__)


async def run(state: dict) -> AgentHandoff:
    file_changes: list[dict] = list(state.get("file_changes") or [])
    if not file_changes:
        for h in state.get("handoffs", []):
            if h.get("source_agent") == "coder":
                file_changes = h.get("payload", {}).get("file_changes", [])

    if not file_changes:
        return AgentHandoff(
            source_agent="reviewer",
            status="ok",
            summary="No code changes to review.",
            payload={"review": "No modifications were applied."},
            target_agent="synthesizer",
        )

    blocks = []
    for ch in file_changes[:6]:
        path = ch.get("path", "?")
        diff = ch.get("unified_diff", "")
        blocks.append(f"### {path}\n```diff\n{summarize_diff(diff, 40)}\n```\n")
        blocks.append(f"New file preview (first 80 lines):\n```\n")
        preview = ch.get("new_content", "").splitlines()[:80]
        blocks.append("\n".join(preview))
        blocks.append("```")

    review_input = "\n".join(blocks)

    llm = get_chat_model()
    settings = get_settings()
    if settings.anthropic_api_key:
        resp = await llm.ainvoke(
            [
                SystemMessage(
                    content=(
                        "Review the applied code changes in exactly 3 bullet points. "
                        "Focus on correctness, migration completeness, and risks."
                    )
                ),
                HumanMessage(content=review_input),
            ]
        )
        review_text = str(resp.content)
    else:
        paths = [ch["path"] for ch in file_changes]
        review_text = f"• Updated {len(paths)} file(s): {', '.join(paths)}\n• Diff applied on disk\n• Re-run tests locally"

    return AgentHandoff(
        source_agent="reviewer",
        status="ok",
        summary=review_text[:400],
        payload={"review": review_text, "file_changes": file_changes},
        target_agent="synthesizer",
    )
