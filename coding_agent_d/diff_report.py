"""Diff project state vs pre-run backup (in-place workflow)."""

from __future__ import annotations

import difflib
from pathlib import Path

from coding_agent_d.workspace import iter_project_files, is_non_project_relative


def unified_tree_diff(backup_root: Path, project_root: Path) -> str:
    """Unified diffs for app files that changed between backup and current cwd."""
    backup_root = backup_root.resolve()
    project_root = project_root.resolve()
    chunks: list[str] = []

    rels: set[Path] = set()
    for rel, _ in iter_project_files(backup_root):
        rels.add(rel)
    for rel, _ in iter_project_files(project_root):
        rels.add(rel)

    for rel in sorted(rels):
        if is_non_project_relative(rel):
            continue
        bp = backup_root / rel
        cp = project_root / rel
        old = bp.read_text(encoding="utf-8", errors="replace") if bp.is_file() else ""
        new = cp.read_text(encoding="utf-8", errors="replace") if cp.is_file() else ""
        if old == new:
            continue
        diff = difflib.unified_diff(
            old.splitlines(keepends=True),
            new.splitlines(keepends=True),
            fromfile=f"backup/{rel}",
            tofile=f"project/{rel}",
            lineterm="",
        )
        block = "".join(diff)
        if block:
            chunks.append(block)

    if not chunks:
        return "(no file changes detected vs backup)\n"
    return "\n".join(chunks)
