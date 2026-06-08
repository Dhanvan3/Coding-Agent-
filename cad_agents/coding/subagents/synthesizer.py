"""synthesizer sub-agent — final artifact."""

import logging

from cad_agents.shared.contracts import AgentHandoff
from cad_services.diff_utils import summarize_diff

logger = logging.getLogger(__name__)


async def run(state: dict) -> AgentHandoff:
    file_changes: list[dict] = list(state.get("file_changes") or [])
    if not file_changes:
        for h in state.get("handoffs", []):
            if h.get("source_agent") == "coder":
                file_changes = h.get("payload", {}).get("file_changes", [])

    review = ""
    for h in state.get("handoffs", []):
        if h.get("source_agent") == "reviewer":
            review = h.get("payload", {}).get("review", h.get("summary", ""))

    change_lines = []
    for ch in file_changes:
        path = ch.get("path", "?")
        diff = ch.get("unified_diff", "")
        change_lines.append(f"### `{path}`\n```diff\n{summarize_diff(diff, 15)}\n```")

    files_list = ", ".join(f"`{ch['path']}`" for ch in file_changes) or "_none_"

    final = (
        f"## Implementation complete\n\n"
        f"**Request:** {state.get('change_request', '')}\n\n"
        f"**Files changed ({len(file_changes)}):** {files_list}\n\n"
        f"### Review\n{review}\n\n"
        f"### Change summary\n"
        + ("\n\n".join(change_lines) if change_lines else "_No diffs recorded._\n")
    )

    return AgentHandoff(
        source_agent="synthesizer",
        status="ok",
        summary=f"Applied changes to {len(file_changes)} file(s).",
        payload={"result": final, "file_changes": file_changes},
        target_agent=None,
    )
