"""OpenInference + LangSmith tracing for agents and tools."""

from __future__ import annotations

import contextvars
import logging
import os
from contextlib import contextmanager
from functools import lru_cache
from typing import Any, Iterator

from opentelemetry.trace import Status, StatusCode

from cad_config.settings import get_settings

_current_session_id: contextvars.ContextVar[str | None] = contextvars.ContextVar(
    "trace_session_id", default=None
)

logger = logging.getLogger(__name__)

_TRACING_INITIALIZED = False


def _apply_langsmith_env(settings) -> None:
    """Enable LangSmith when API key is configured."""
    if not settings.langsmith_api_key:
        return
    os.environ["LANGCHAIN_TRACING_V2"] = "true"
    os.environ["LANGSMITH_TRACING"] = "true"
    os.environ["LANGSMITH_API_KEY"] = settings.langsmith_api_key
    if settings.langsmith_project:
        os.environ["LANGSMITH_PROJECT"] = settings.langsmith_project
        os.environ["LANGCHAIN_PROJECT"] = settings.langsmith_project
    if settings.langsmith_endpoint:
        os.environ["LANGSMITH_ENDPOINT"] = settings.langsmith_endpoint


def _setup_otel_exporter(settings) -> None:
    """Optional OTLP export for standard observability backends."""
    endpoint = settings.otel_exporter_otlp_endpoint
    if not endpoint:
        return
    try:
        from opentelemetry import trace
        from opentelemetry.exporter.otlp.proto.http.trace_exporter import (
            OTLPSpanExporter,
        )
        from opentelemetry.sdk.resources import Resource
        from opentelemetry.sdk.trace import TracerProvider
        from opentelemetry.sdk.trace.export import BatchSpanProcessor

        resource = Resource.create(
            {
                "service.name": settings.otel_service_name,
                "service.version": "0.1.0",
            }
        )
        provider = TracerProvider(resource=resource)
        provider.add_span_processor(
            BatchSpanProcessor(OTLPSpanExporter(endpoint=endpoint))
        )
        trace.set_tracer_provider(provider)
        logger.info("OTLP trace exporter configured: %s", endpoint)
    except Exception as exc:
        logger.warning("OTLP exporter setup failed: %s", exc)


def setup_tracing(force: bool = False) -> bool:
    """Initialize OpenInference LangChain instrumentation + LangSmith env."""
    global _TRACING_INITIALIZED
    if _TRACING_INITIALIZED and not force:
        return True

    settings = get_settings()
    if not settings.tracing_enabled:
        return False

    _apply_langsmith_env(settings)
    _setup_otel_exporter(settings)

    try:
        from openinference.instrumentation.langchain import LangChainInstrumentor

        LangChainInstrumentor().instrument()
        logger.info(
            "OpenInference LangChain instrumentation enabled (LangSmith=%s)",
            bool(settings.langsmith_api_key),
        )
    except Exception as exc:
        logger.warning("OpenInference instrumentation failed: %s", exc)
        if not settings.langsmith_api_key:
            return False

    _TRACING_INITIALIZED = True
    return True


@lru_cache(maxsize=1)
def get_tracer():
    from opentelemetry import trace

    return trace.get_tracer(get_settings().otel_service_name)


def set_trace_session(session_id: str | None) -> None:
    _current_session_id.set(session_id)


def get_trace_session() -> str | None:
    return _current_session_id.get()


def record_handoff_event(
    source_agent: str,
    summary: str,
    status: str = "ok",
    **metadata: Any,
) -> None:
    """Add span event for inter-agent handoff (OpenInference-compatible metadata)."""
    if not get_settings().tracing_enabled:
        return
    from opentelemetry import trace as otel_trace

    span = otel_trace.get_current_span()
    if not span.is_recording():
        return
    span.add_event(
        "agent.handoff",
        attributes={
            "handoff.source_agent": source_agent,
            "handoff.summary": summary[:500],
            "handoff.status": status,
            **metadata,
        },
    )


def _set_span_error(span: Any, exc: BaseException) -> None:
    if span is not None and span.is_recording():
        span.record_exception(exc)
        span.set_status(Status(StatusCode.ERROR, str(exc)))


def _oi_attributes(
    *,
    span_kind: str,
    session_id: str | None = None,
    agent_id: str | None = None,
    extra: dict[str, Any] | None = None,
) -> dict[str, Any]:
    try:
        from openinference.semconv.trace import (
            OpenInferenceSpanKindValues,
            SpanAttributes,
        )
    except ImportError:
        attrs: dict[str, Any] = {"span.kind": span_kind}
        if session_id:
            attrs["session.id"] = session_id
        if agent_id:
            attrs["agent.name"] = agent_id
        if extra:
            attrs.update(extra)
        return attrs

    kind_map = {
        "agent": OpenInferenceSpanKindValues.AGENT,
        "chain": OpenInferenceSpanKindValues.CHAIN,
        "tool": OpenInferenceSpanKindValues.TOOL,
        "llm": OpenInferenceSpanKindValues.LLM,
    }
    oi_kind = kind_map.get(span_kind, OpenInferenceSpanKindValues.CHAIN)

    attrs = {
        SpanAttributes.OPENINFERENCE_SPAN_KIND: oi_kind.value,
    }
    if session_id:
        attrs["session.id"] = session_id
    if agent_id:
        attrs[SpanAttributes.AGENT_NAME] = agent_id
    if extra:
        attrs.update(extra)
    return attrs


@contextmanager
def trace_agent_run(
    agent_id: str,
    session_id: str | None = None,
    **metadata: Any,
) -> Iterator[Any]:
    """OpenInference AGENT span for sub-agent execution."""
    if not get_settings().tracing_enabled:
        yield None
        return

    tracer = get_tracer()
    attrs = _oi_attributes(
        span_kind="agent",
        session_id=session_id,
        agent_id=agent_id,
        extra=metadata,
    )
    with tracer.start_as_current_span(f"agent.{agent_id}", attributes=attrs) as span:
        try:
            yield span
        except Exception as exc:
            _set_span_error(span, exc)
            raise


@contextmanager
def trace_tool_call(
    tool_name: str,
    session_id: str | None = None,
    **metadata: Any,
) -> Iterator[Any]:
    """OpenInference TOOL span for repo/MCP operations."""
    if not get_settings().tracing_enabled:
        yield None
        return

    tracer = get_tracer()
    attrs = _oi_attributes(
        span_kind="tool",
        session_id=session_id,
        extra={"tool.name": tool_name, **metadata},
    )
    with tracer.start_as_current_span(f"tool.{tool_name}", attributes=attrs) as span:
        try:
            yield span
        except Exception as exc:
            _set_span_error(span, exc)
            raise


@contextmanager
def trace_session(session_id: str, change_request: str = "") -> Iterator[Any]:
    """Root span for an end-to-end coding session."""
    if not get_settings().tracing_enabled:
        yield None
        return

    tracer = get_tracer()
    attrs = _oi_attributes(
        span_kind="chain",
        session_id=session_id,
        extra={"change_request": change_request[:500]},
    )
    set_trace_session(session_id)
    with tracer.start_as_current_span("coding_session", attributes=attrs) as span:
        try:
            yield span
        except Exception as exc:
            _set_span_error(span, exc)
            raise
        finally:
            set_trace_session(None)


def langsmith_run_metadata(session_id: str, repo_root: str = "") -> dict[str, Any]:
    """Metadata attached to LangGraph configurable for LangSmith runs."""
    return {
        "session_id": session_id,
        "repo_root": repo_root,
    }
