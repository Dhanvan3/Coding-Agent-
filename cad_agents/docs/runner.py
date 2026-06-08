"""In-process docs agent API for the coding orchestrator."""

from __future__ import annotations

from typing import Any

from cad_agents.docs.graph import run_docs_query
from cad_agents.shared.contracts import AgentHandoff


async def run_docs(stack: dict, question: str) -> AgentHandoff:
    """Fetch and summarize stack documentation (direct call, no HTTP)."""
    import json

    prompt = (
        f"Stack context:\n{json.dumps(stack, indent=2)}\n\n"
        f"Question:\n{question}\n\n"
        "Provide version-specific documentation guidance and official links."
    )
    out = await run_docs_query(prompt)
    summary = out.get("result", "")
    citations = out.get("citations") or []
    return AgentHandoff(
        source_agent="docs_agent",
        status="ok",
        summary=summary[:500] if summary else "Docs lookup complete",
        payload={
            "full_response": summary,
            "citations": citations,
            "raw_docs": out.get("raw_docs", ""),
        },
        target_agent="coder",
    )
