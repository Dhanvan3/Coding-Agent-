"""coder sub-agent — applies real file edits across the repo."""

from __future__ import annotations

import json
import logging
import re
from pathlib import Path

from cad_agents.shared.contracts import AgentHandoff
from cad_agents.shared.llm import get_chat_model
from cad_config.settings import get_settings
from langchain_core.messages import HumanMessage, SystemMessage
from cad_services import repo_tools
from cad_services.diff_utils import unified_diff
from coding_agent_d.workspace import is_editable_relative

logger = logging.getLogger(__name__)

CODE_EXTENSIONS = {".py", ".txt", ".toml", ".yaml", ".yml", ".json", ".md", ".env.example"}
PRIORITY_FILES = (
    "chatbot.py",
    "app.py",
    "main.py",
    "requirements.txt",
    "pyproject.toml",
    ".env.example",
)


def _strip_fences(text: str) -> str:
    text = text.strip()
    if not text.startswith("```"):
        return text
    lines = text.splitlines()
    if lines[0].startswith("```"):
        lines = lines[1:]
    if lines and lines[-1].strip() == "```":
        lines = lines[:-1]
    return "\n".join(lines)


def _discover_target_files(repo_root: str, change_request: str) -> list[str]:
    root = Path(repo_root)
    targets: set[str] = set()

    keywords = []
    for word in re.findall(r"[a-zA-Z][a-zA-Z0-9_-]*", change_request.lower()):
        if len(word) >= 4 and word not in ("change", "from", "with", "using", "the", "and"):
            keywords.append(word)

    search_terms = ["chroma", "chromadb", "pinecone", "vectorstore", "vector"]
    for term in search_terms:
        if term in change_request.lower() or any(term in k for k in keywords):
            raw = repo_tools.search_code(repo_root, re.escape(term), "**/*")
            try:
                for hit in json.loads(raw):
                    path = hit["path"]
                    if is_editable_relative(path):
                        targets.add(path)
            except json.JSONDecodeError:
                pass

    for name in PRIORITY_FILES:
        for fp in root.rglob(name):
            if not fp.is_file():
                continue
            rel = fp.relative_to(root.resolve())
            if is_editable_relative(rel):
                targets.add(str(rel))

    filtered = []
    for rel in sorted(targets):
        if not is_editable_relative(rel):
            continue
        if Path(rel).suffix.lower() in CODE_EXTENSIONS or rel.endswith("requirements.txt"):
            filtered.append(rel)
    return filtered[:8]


async def _rewrite_file(
    llm,
    rel_path: str,
    old_content: str,
    change_request: str,
    steps: list,
    docs_context: str,
    analyst_notes: str,
) -> str:
    resp = await llm.ainvoke(
        [
            SystemMessage(
                content=(
                    "You are an expert coding agent. Rewrite the ENTIRE file to apply the "
                    "requested change. Output ONLY the complete new file contents — no markdown "
                    "fences, no explanation. Preserve unrelated code. Use Pinecone instead of "
                    "Chroma when migrating vector DBs. Update imports and dependencies consistently."
                )
            ),
            HumanMessage(
                content=(
                    f"Change request: {change_request}\n"
                    f"Plan steps: {json.dumps(steps)}\n"
                    f"Documentation hints (for API usage):\n{docs_context[:6000]}\n"
                    f"Repo analysis:\n{analyst_notes[:2000]}\n"
                    f"File: {rel_path}\n\n"
                    f"--- CURRENT FILE ---\n{old_content}\n"
                    f"--- END FILE ---\n"
                )
            ),
        ]
    )
    return _strip_fences(str(resp.content))


async def run(state: dict) -> AgentHandoff:
    repo_root = state.get("repo_root", "")
    change_request = state.get("change_request", "")
    plan = state.get("task_plan") or {}
    docs_context = state.get("docs_context", "")
    steps = plan.get("steps", [change_request])

    analyst_notes = ""
    for h in state.get("handoffs", []):
        if h.get("source_agent") == "repo_analyst":
            analyst_notes = h.get("payload", {}).get("analysis", h.get("summary", ""))

    settings = get_settings()
    llm = get_chat_model()
    targets = _discover_target_files(repo_root, change_request)

    if not targets:
        return AgentHandoff(
            source_agent="coder",
            status="error",
            summary="No files found to modify for this request.",
            payload={"file_changes": []},
            target_agent="reviewer",
        )

    file_changes: list[dict] = []
    artifacts: list[str] = []

    for rel_path in targets:
        try:
            raw = json.loads(repo_tools.read_file(repo_root, rel_path))
        except Exception:
            continue
        old_content = raw.get("content", "")
        if not old_content and not rel_path.endswith(".txt"):
            continue

        if settings.anthropic_api_key:
            new_content = await _rewrite_file(
                llm,
                rel_path,
                old_content,
                change_request,
                steps,
                docs_context,
                analyst_notes,
            )
        else:
            new_content = old_content
            if "chroma" in old_content.lower():
                new_content = old_content.replace("Chroma", "Pinecone").replace(
                    "chromadb", "pinecone-client"
                )

        if new_content.strip() == old_content.strip():
            continue

        repo_tools.write_file(repo_root, rel_path, new_content)
        diff_text = unified_diff(old_content, new_content, rel_path)
        file_changes.append(
            {
                "path": rel_path,
                "old_content": old_content,
                "new_content": new_content,
                "unified_diff": diff_text,
            }
        )
        artifacts.append(rel_path)
        logger.info("Modified %s (%d -> %d bytes)", rel_path, len(old_content), len(new_content))

    if not file_changes:
        return AgentHandoff(
            source_agent="coder",
            status="ok",
            summary="No file content changed (files may already match request).",
            payload={"file_changes": [], "files_modified": []},
            target_agent="reviewer",
        )

    summary = "Modified: " + ", ".join(artifacts)
    return AgentHandoff(
        source_agent="coder",
        status="ok",
        summary=summary,
        payload={"file_changes": file_changes, "files_modified": artifacts},
        artifacts=artifacts,
        target_agent="reviewer",
    )
