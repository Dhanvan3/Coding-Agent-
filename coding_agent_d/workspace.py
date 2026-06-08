"""Snapshot backup, auto-ingest, and project-root guards for in-place edits."""

from __future__ import annotations

import json
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from cad_services import repo_tools

# Paths never scanned or edited (tooling co-located with the app).
NON_PROJECT_DIR_NAMES = {
    ".venv",
    "venv",
    "coding_agent_d",
    "docs_agent_d",
    "refactored_code",
    "node_modules",
    ".git",
    "__pycache__",
    ".mypy_cache",
    ".pytest_cache",
    "dist",
    "build",
    ".eggs",
    ".cursor",
}

SNAPSHOT_IGNORE_NAMES = set(NON_PROJECT_DIR_NAMES)

ENTRY_POINT_NAMES = (
    "main.py",
    "app.py",
    "manage.py",
    "chatbot.py",
    "wsgi.py",
    "asgi.py",
    "index.js",
    "index.ts",
)

TEST_DIR_NAMES = ("tests", "test", "__tests__", "spec")


def is_non_project_relative(rel: Path) -> bool:
    parts = rel.parts
    if not parts:
        return False
    if parts[0] in NON_PROJECT_DIR_NAMES:
        return True
    return any(part in NON_PROJECT_DIR_NAMES for part in parts)


def is_editable_relative(rel: str | Path) -> bool:
    """Whether the coder may modify this path under repo_root."""
    rel_path = Path(rel)
    return not is_non_project_relative(rel_path)


def _path_inside_venv(path: Path) -> bool:
    parts = {p.name for p in path.resolve().parents} | {path.resolve().name}
    return ".venv" in parts or "venv" in parts


def resolve_project_root(cwd: Path | None = None) -> Path:
    """Application root for in-place edits; rejects cwd inside a venv."""
    root = (cwd or Path.cwd()).resolve()
    if _path_inside_venv(root):
        print(
            "Error: Current directory is inside a virtual environment (.venv).\n"
            "Activate the venv for CLI tools only, then cd to your application root:\n"
            "  cd ~/path/to/your-app\n"
            '  coding-agent-D "your change request"',
            file=sys.stderr,
        )
        raise SystemExit(1)
    if not root.is_dir():
        print(f"Error: Not a directory: {root}", file=sys.stderr)
        raise SystemExit(1)
    return root


def _ignore_snapshot(_dir_name: str, names: list[str]) -> set[str]:
    ignored: set[str] = set()
    for name in names:
        if name in SNAPSHOT_IGNORE_NAMES:
            ignored.add(name)
        if name.endswith(".egg-info"):
            ignored.add(name)
    return ignored


def snapshot_project(project_root: Path, *, full_backup: bool = False) -> Path:
    """Copy project_root to sibling backup folder before in-place edits."""
    project_root = project_root.resolve()
    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    backup = project_root.parent / f"{project_root.name}__coding_agent_backup_{ts}"
    if backup.exists():
        shutil.rmtree(backup)
    if full_backup:
        shutil.copytree(project_root, backup)
    else:
        shutil.copytree(project_root, backup, ignore=_ignore_snapshot)
    return backup


def iter_project_files(project_root: Path):
    root = project_root.resolve()
    for fp in sorted(root.rglob("*")):
        if not fp.is_file():
            continue
        rel = fp.relative_to(root)
        if is_non_project_relative(rel):
            continue
        yield rel, fp


def _walk_file_tree(root: Path, max_entries: int = 500) -> list[str]:
    paths: list[str] = []
    for rel, _ in iter_project_files(root):
        paths.append(str(rel))
        if len(paths) >= max_entries:
            break
    return paths


def _read_manifest_snippets(root: Path, max_chars: int = 4000) -> dict[str, str]:
    snippets: dict[str, str] = {}
    for name in list(repo_tools.MANIFESTS) + ["Dockerfile", "docker-compose.yml", "Makefile"]:
        for fp in root.rglob(name):
            if not fp.is_file():
                continue
            rel = fp.relative_to(root)
            if is_non_project_relative(rel):
                continue
            try:
                snippets[str(rel)] = fp.read_text(encoding="utf-8", errors="replace")[:max_chars]
            except OSError:
                continue
            if len(snippets) >= 12:
                return snippets
    return snippets


def _entry_point_hints(root: Path) -> list[str]:
    hints: list[str] = []
    for name in ENTRY_POINT_NAMES:
        for fp in root.rglob(name):
            if not fp.is_file():
                continue
            rel = fp.relative_to(root)
            if is_non_project_relative(rel):
                continue
            if fp.parent == root or len(rel.parts) <= 3:
                hints.append(str(rel))
    return sorted(set(hints))[:20]


def _test_dirs(root: Path) -> list[str]:
    found: list[str] = []
    for name in TEST_DIR_NAMES:
        p = root / name
        if p.is_dir() and not is_non_project_relative(Path(name)):
            found.append(name)
    return found


def _dependency_hints(root: Path) -> dict[str, Any]:
    hints: dict[str, Any] = {}
    req = root / "requirements.txt"
    if req.is_file():
        lines = [
            ln.strip()
            for ln in req.read_text(encoding="utf-8", errors="replace").splitlines()
            if ln.strip() and not ln.startswith("#")
        ]
        hints["requirements"] = lines[:40]
    pkg = root / "package.json"
    if pkg.is_file():
        try:
            data = json.loads(pkg.read_text(encoding="utf-8"))
            hints["npm_dependencies"] = list(data.get("dependencies", {}).keys())[:30]
            hints["npm_dev_dependencies"] = list(data.get("devDependencies", {}).keys())[:20]
        except json.JSONDecodeError:
            pass
    return hints


def build_auto_ingest_context(project_root: Path) -> dict[str, Any]:
    root = project_root.resolve()
    stack_raw = repo_tools.detect_stack(str(root))
    try:
        stack = json.loads(stack_raw)
    except json.JSONDecodeError:
        stack = {}
    return {
        "layout": {
            "project_root": str(root),
            "mode": "in_place",
            "note": (
                "Agents edit files in project_root in place. "
                "Excluded from scan/edit: .venv, coding_agent_d, docs_agent_d, refactored_code."
            ),
        },
        "file_tree": _walk_file_tree(root),
        "stack": stack,
        "manifest_snippets": _read_manifest_snippets(root),
        "entry_point_hints": _entry_point_hints(root),
        "test_dirs": _test_dirs(root),
        "dependency_hints": _dependency_hints(root),
    }
