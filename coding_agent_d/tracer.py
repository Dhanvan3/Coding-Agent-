"""Observability facade for coding-agent-D."""

from __future__ import annotations

from cad_config.tracing import setup_tracing

__all__ = ["setup_observability"]


def setup_observability() -> None:
    """
  Enable LangSmith (when LANGSMITH_API_KEY is set) and OpenInference instrumentation.

  Optional: set OTEL_EXPORTER_OTLP_ENDPOINT for Phoenix / other OTLP backends.
  """
    setup_tracing()
