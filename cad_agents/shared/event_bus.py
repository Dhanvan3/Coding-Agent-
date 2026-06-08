"""In-process event bus for Streamlit and verbose tracing."""

from collections import deque
from dataclasses import dataclass, field
from datetime import datetime, timezone
from threading import Lock
from typing import Any


@dataclass
class AgentEvent:
    ts: str
    kind: str
    agent_id: str | None
    message: str
    data: dict[str, Any] = field(default_factory=dict)

    @property
    def external(self) -> bool:
        return bool(self.data.get("external"))


class EventBus:
    """Thread-safe ring buffer of agent events."""

    def __init__(self, max_size: int = 500) -> None:
        self._events: deque[AgentEvent] = deque(maxlen=max_size)
        self._lock = Lock()

    def emit(
        self,
        kind: str,
        message: str,
        agent_id: str | None = None,
        **data: Any,
    ) -> None:
        event = AgentEvent(
            ts=datetime.now(timezone.utc).isoformat(),
            kind=kind,
            agent_id=agent_id,
            message=message,
            data=data,
        )
        with self._lock:
            self._events.append(event)

    def get_events(self, limit: int = 200) -> list[AgentEvent]:
        with self._lock:
            return list(self._events)[-limit:]

    def clear(self) -> None:
        with self._lock:
            self._events.clear()


# Global bus used when running in-process (Streamlit direct invoke)
GLOBAL_EVENT_BUS = EventBus()
