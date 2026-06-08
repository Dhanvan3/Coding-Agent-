"""Fetch documentation from allowlisted domains."""

from __future__ import annotations

import json
import logging
import re
from typing import Any
from urllib.parse import urlparse

import httpx

logger = logging.getLogger(__name__)

DEFAULT_ALLOWLIST = [
    "docs.python.org",
    "langchain.com",
    "python.langchain.com",
    "langchain-ai.github.io",
    "react.dev",
    "nextjs.org",
    "fastapi.tiangolo.com",
    "pypi.org",
    "docs.anthropic.com",
    "docs.streamlit.io",
    "docs.trychroma.com",
    "docs.pinecone.io",
    "platform.openai.com",
    "developer.mozilla.org",
]

_QUERY_DOC_URLS: list[tuple[str, str]] = [
    ("streamlit", "https://docs.streamlit.io/"),
    ("langgraph", "https://langchain-ai.github.io/langgraph/"),
    ("langchain", "https://python.langchain.com/docs/introduction/"),
    ("chromadb", "https://docs.trychroma.com/"),
    ("chroma", "https://docs.trychroma.com/"),
    ("fastapi", "https://fastapi.tiangolo.com/"),
    ("anthropic", "https://docs.anthropic.com/"),
    ("openai", "https://platform.openai.com/docs/"),
    ("pinecone", "https://docs.pinecone.io/"),
    ("react", "https://react.dev/learn"),
    ("nextjs", "https://nextjs.org/docs"),
    ("next.js", "https://nextjs.org/docs"),
]

MAX_BYTES = 80_000


def domains_for_stack(stack: dict) -> list[str]:
    domains = list(DEFAULT_ALLOWLIST)
    fw = (stack.get("framework") or "").lower()
    lang = (stack.get("language") or "").lower()
    if "react" in fw:
        domains.append("react.dev")
    if "next" in fw:
        domains.append("nextjs.org")
    if lang in ("python", "javascript"):
        domains.append("docs.python.org")
    return list(dict.fromkeys(domains))


def is_allowed(url: str, allowlist: list[str] | None = None) -> bool:
    allowlist = allowlist or DEFAULT_ALLOWLIST
    host = urlparse(url).netloc.lower()
    return any(host == d or host.endswith("." + d) for d in allowlist)


def citation_label(url: str) -> str:
    host = urlparse(url).netloc.lower()
    return host.removeprefix("www.") or url


def urls_for_stack_and_query(stack: dict, query: str) -> list[str]:
    """Choose documentation URLs from stack metadata and change-request text."""
    lang = (stack.get("language") or "unknown").lower()
    fw = (stack.get("framework") or "unknown").lower()
    versions = stack.get("versions") or {}
    manifests = " ".join(stack.get("manifest_files") or []).lower()
    deps = " ".join(stack.get("dependencies") or []).lower()
    blob = f"{query} {lang} {fw} {manifests} {deps} {json.dumps(versions)}".lower()

    urls: list[str] = []

    if lang == "python" or "requirements.txt" in manifests or "pyproject.toml" in manifests:
        urls.append("https://docs.python.org/3/")
    if lang == "javascript" or "package.json" in manifests:
        urls.append("https://developer.mozilla.org/en-US/docs/Web/JavaScript")
    if fw in ("react", "nextjs") or "react" in fw:
        urls.append("https://react.dev/learn")
    if "next" in fw or "nextjs" in fw:
        urls.append("https://nextjs.org/docs")

    for needle, doc_url in _QUERY_DOC_URLS:
        if needle in blob:
            urls.append(doc_url)

    if "langgraph" in blob or "langchain" in blob:
        urls.append("https://python.langchain.com/docs/introduction/")

    return list(dict.fromkeys(urls))[:5]


async def fetch_url(url: str, allowlist: list[str] | None = None) -> str:
    allowlist = allowlist or DEFAULT_ALLOWLIST
    if not is_allowed(url, allowlist):
        return f"URL not allowlisted: {url}"
    try:
        async with httpx.AsyncClient(timeout=20.0, follow_redirects=True) as client:
            resp = await client.get(url)
            resp.raise_for_status()
            text = resp.text[:MAX_BYTES]
            text = re.sub(r"<[^>]+>", " ", text)
            text = re.sub(r"\s+", " ", text).strip()
            return text[:4000]
    except Exception as exc:
        logger.warning("fetch_url failed: %s", exc)
        return f"Failed to fetch {url}: {exc}"


async def search_docs(query: str, stack: dict) -> tuple[str, list[dict[str, Any]]]:
    """Build guidance from stack-specific doc URLs. Returns body text and citations."""
    domains = domains_for_stack(stack)
    snippets: list[str] = []
    citations: list[dict[str, Any]] = []
    lang = stack.get("language", "unknown")
    fw = stack.get("framework", "unknown")
    versions = stack.get("versions", {})

    urls = urls_for_stack_and_query(stack, query)

    for url in urls:
        label = citation_label(url)
        citations.append(
            {"url": url, "title": label, "source": "allowlisted_fetch"}
        )
        content = await fetch_url(url, domains)
        snippets.append(f"Source: {url}\n{content[:1500]}")

    header = (
        f"Stack: {lang}/{fw} versions={versions}\n"
        f"Query: {query}\n"
        f"Fetched URLs: {', '.join(urls) if urls else '(none)'}\n\n"
    )
    body = header + ("\n\n---\n\n".join(snippets) if snippets else "")
    return body, citations
