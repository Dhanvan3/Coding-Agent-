"""Docs agent LangGraph ReAct-style graph."""

from __future__ import annotations

import json
import logging
from typing import Any

from langchain_core.messages import HumanMessage, SystemMessage
from langgraph.graph import END, START, StateGraph
from typing_extensions import TypedDict

from cad_agents.docs.fetchers import search_docs
from cad_agents.shared.docs_payload import merge_citations
from cad_agents.shared.llm import get_chat_model

logger = logging.getLogger(__name__)


class DocsState(TypedDict, total=False):
    query: str
    stack: dict
    raw_docs: str
    doc_citations: list
    result: str


async def fetch_node(state: DocsState) -> dict:
    stack = state.get("stack") or {}
    query = state.get("query", "")
    raw, citations = await search_docs(query, stack)
    return {"raw_docs": raw, "doc_citations": citations}


async def summarize_node(state: DocsState) -> dict:
    llm = get_chat_model()
    resp = await llm.ainvoke(
        [
            SystemMessage(
                content=(
                    "Summarize documentation for a coding agent. "
                    "Include version-specific notes and bullet-point API guidance. "
                    "Reference the provided source URLs when relevant."
                )
            ),
            HumanMessage(
                content=(
                    f"Query: {state.get('query')}\n\n"
                    f"Documentation excerpts:\n{state.get('raw_docs', '')}"
                )
            ),
        ]
    )
    summary = str(resp.content)
    citations = state.get("doc_citations") or []
    if citations:
        source_lines = "\n".join(
            f"- {c.get('url')}" for c in citations if c.get("url")
        )
        if source_lines and source_lines not in summary:
            summary = f"{summary.rstrip()}\n\n## Documentation sources\n{source_lines}"
    return {"result": summary}


def build_docs_graph():
    g = StateGraph(DocsState)
    g.add_node("fetch", fetch_node)
    g.add_node("summarize", summarize_node)
    g.add_edge(START, "fetch")
    g.add_edge("fetch", "summarize")
    g.add_edge("summarize", END)
    return g.compile()


_docs_graph = None


def get_docs_graph():
    global _docs_graph
    if _docs_graph is None:
        _docs_graph = build_docs_graph()
    return _docs_graph


def _parse_stack_from_prompt(user_text: str) -> tuple[dict, str]:
    stack: dict = {}
    query = user_text
    if user_text.strip().startswith("{"):
        try:
            data = json.loads(user_text)
            stack = data.get("stack") or data.get("stack_context") or {}
            if isinstance(stack, str):
                stack = json.loads(stack)
            query = data.get("question") or data.get("query") or user_text
        except json.JSONDecodeError:
            pass
    elif "Stack context:" in user_text:
        parts = user_text.split("Question:", 1)
        if len(parts) == 2:
            query = parts[1].strip()
            try:
                stack_part = parts[0].replace("Stack context:", "").strip()
                stack = json.loads(stack_part)
            except json.JSONDecodeError:
                pass
    return stack, query


async def run_docs_query(user_text: str) -> dict[str, Any]:
    """Run docs graph; returns summary text and fetched source citations."""
    stack, query = _parse_stack_from_prompt(user_text)

    result = await get_docs_graph().ainvoke(
        {
            "query": query,
            "stack": stack,
            "raw_docs": "",
            "doc_citations": [],
            "result": "",
        }
    )
    summary = result.get("result", "")
    raw_docs = result.get("raw_docs", "")
    fetched = result.get("doc_citations") or []
    citations = merge_citations(
        fetched,
        content=f"{raw_docs}\n\n{summary}",
    )
    return {
        "result": summary,
        "citations": citations,
        "raw_docs": raw_docs,
    }


def format_docs_response(summary: str, citations: list[dict[str, Any]]) -> str:
    """JSON payload for docs results (summary + structured citations)."""
    return json.dumps(
        {"summary": summary, "citations": citations},
        indent=2,
    )
