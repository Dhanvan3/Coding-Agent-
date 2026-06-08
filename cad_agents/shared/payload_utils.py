"""Parse CLI / graph task payloads."""

from __future__ import annotations

import json
from typing import Any


def parse_user_payload(text: str) -> dict[str, Any]:
    """Parse JSON or plain-text user message into task payload."""
    text = text.strip()
    if text.startswith("{"):
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            pass
    return {"change_request": text}
