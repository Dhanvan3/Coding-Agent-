"""Unified diffs for modified files."""

from __future__ import annotations

import difflib


def unified_diff(old: str, new: str, path: str) -> str:
    old_lines = old.splitlines(keepends=True)
    new_lines = new.splitlines(keepends=True)
    if not old_lines and old:
        old_lines = [old]
    if not new_lines and new:
        new_lines = [new]
    return "".join(
        difflib.unified_diff(
            old_lines,
            new_lines,
            fromfile=f"a/{path}",
            tofile=f"b/{path}",
            lineterm="",
        )
    )


def summarize_diff(diff_text: str, max_lines: int = 12) -> str:
    lines = [ln for ln in diff_text.splitlines() if ln.startswith(("+", "-")) and not ln.startswith(("+++", "---"))]
    if not lines:
        return "No line changes detected."
    extra = len(lines) - max_lines
    head = "\n".join(lines[:max_lines])
    if extra > 0:
        head += f"\n... (+{extra} more changed lines)"
    return head
