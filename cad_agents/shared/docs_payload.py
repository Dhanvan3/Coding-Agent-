"""Parse, merge, and log docs-agent citations for UI and handoffs."""

from __future__ import annotations

import json
import re
from typing import Any
from urllib.parse import urlparse

from cad_agents.shared.contracts import AgentHandoff
from cad_agents.shared.event_bus import GLOBAL_EVENT_BUS

# Match URLs in markdown, JSON, and "Source: …" lines
_URL_RE = re.compile(
    r"https?://[^\s\)\]\"'<>]+",
    re.IGNORECASE,
)
_SOURCE_LINE_RE = re.compile(
    r"^Source:\s*(https?://\S+)",
    re.IGNORECASE | re.MULTILINE,
)

# Prefer documentation / package hosts when extracting from free text
_DOC_HOST_HINTS = (
    "docs.",
    "python.org",
    "langchain",
    "react.dev",
    "nextjs.org",
    "fastapi",
    "streamlit",
    "anthropic",
    "openai",
    "chroma",
    "pinecone",
    "pypi.org",
    "readthedocs",
    "github.io",
    "tiangolo.com",
)


def citation_label(url: str) -> str:
    host = urlparse(url).netloc.lower()
    return host.removeprefix("www.") or url


def extract_urls_from_text(text: str) -> list[str]:
    """Pull unique URLs from prose, markdown links, and Source: lines."""
    if not text:
        return []
    seen: set[str] = set()
    ordered: list[str] = []
    for pattern in (_SOURCE_LINE_RE, _URL_RE):
        for match in pattern.finditer(text):
            url = match.group(1) if pattern is _SOURCE_LINE_RE else match.group(0)
            url = url.rstrip(".,;:")
            if url not in seen:
                seen.add(url)
                ordered.append(url)
    return ordered


def _url_to_citation(url: str, source: str) -> dict[str, Any]:
    return {
        "url": url,
        "title": citation_label(url),
        "source": source,
    }


def merge_citations(
    *citation_lists: list[dict[str, Any]] | None,
    content: str = "",
    prefer_doc_hosts: bool = False,
) -> list[dict[str, Any]]:
    """Dedupe structured citations and URLs found in text."""
    seen: set[str] = set()
    merged: list[dict[str, Any]] = []

    def add(cite: dict[str, Any]) -> None:
        url = (cite.get("url") or "").strip()
        if not url or url in seen:
            return
        seen.add(url)
        merged.append(
            {
                "url": url,
                "title": cite.get("title") or citation_label(url),
                "source": cite.get("source") or "merged",
            }
        )

    for lst in citation_lists:
        if not lst:
            continue
        for item in lst:
            if isinstance(item, dict):
                add(item)
            elif isinstance(item, str) and item.startswith("http"):
                add(_url_to_citation(item, "url_string"))

    for url in extract_urls_from_text(content):
        if url in seen:
            continue
        if prefer_doc_hosts and not any(h in url.lower() for h in _DOC_HOST_HINTS):
            continue
        add(_url_to_citation(url, "text_extract"))

    return merged


def parse_docs_artifact(content: str) -> tuple[str, list[dict[str, Any]]]:
    """Extract summary and citations from JSON or markdown docs artifact."""
    text = content.strip()
    if not text:
        return "", []

    summary = text
    structured: list[dict[str, Any]] = []

    try:
        data = json.loads(text)
        if isinstance(data, dict):
            summary = str(data.get("summary") or data.get("result") or text)
            structured = list(data.get("citations") or [])
    except json.JSONDecodeError:
        pass

    citations = merge_citations(structured, content=text)
    return summary, citations


def enrich_docs_handoff(handoff: AgentHandoff) -> AgentHandoff:
    """Ensure handoff payload always carries the best-available citation list."""
    payload = dict(handoff.payload or {})
    content = str(payload.get("full_response") or handoff.summary or "")
    raw_fetched = payload.get("raw_citations") or []
    citations = merge_citations(
        payload.get("citations"),
        raw_fetched,
        content=content,
    )
    payload["citations"] = citations
    payload["full_response"] = content
    return handoff.model_copy(update={"payload": payload})


def emit_docs_citations(
    citations: list[dict[str, Any]] | None,
    content_fallback: str = "",
) -> None:
    """Push citation lines to the live agent trace."""
    cites = merge_citations(citations, content=content_fallback)
    if not cites:
        GLOBAL_EVENT_BUS.emit(
            "docs_citations",
            "No documentation URLs found in fetch or response text.",
            agent_id="docs_agent",
            citations=[],
        )
        return

    url_list = ", ".join(c["url"] for c in cites if c.get("url"))
    GLOBAL_EVENT_BUS.emit(
        "docs_citations",
        f"Documentation sources ({len(cites)}): {url_list}",
        agent_id="docs_agent",
        citations=cites,
    )
    for cite in cites:
        url = cite.get("url", "")
        if not url:
            continue
        title = cite.get("title") or url
        GLOBAL_EVENT_BUS.emit(
            "citation",
            url,
            agent_id="docs_agent",
            external=True,
            url=url,
            title=title,
            source=cite.get("source", ""),
        )
