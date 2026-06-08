"""Print live agent trace events to stdout."""

from __future__ import annotations

import sys
from typing import Any

from cad_agents.shared.event_bus import GLOBAL_EVENT_BUS

_seen: int = 0


def reset_trace() -> None:
    global _seen
    _seen = 0
    GLOBAL_EVENT_BUS.clear()


def _format_event(event: Any) -> str:
    agent = getattr(event, "agent_id", "") or "?"
    kind = getattr(event, "kind", "") or "?"
    msg = getattr(event, "message", "") or ""
    line = f"[{agent}] {kind}: {msg}"
    citations = getattr(event, "citations", None)
    if citations:
        for c in citations:
            url = c.get("url", "") if isinstance(c, dict) else ""
            title = c.get("title", url) if isinstance(c, dict) else ""
            if url:
                line += f"\n  → {title}: {url}"
    url = getattr(event, "url", None)
    title = getattr(event, "title", None)
    if url and kind == "citation":
        line = f"[{agent}] citation: {title or url}\n  → {url}"
    return line


def print_new_events() -> None:
    global _seen
    events = GLOBAL_EVENT_BUS.get_events(limit=500)
    for event in events[_seen:]:
        print(_format_event(event), flush=True)
    _seen = len(events)


def on_progress() -> None:
    print_new_events()
