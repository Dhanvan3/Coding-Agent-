"""Repository file tools (shared by MCP server and agents)."""

from __future__ import annotations

import json
import re
from pathlib import Path

from cad_config.tracing import get_trace_session, trace_tool_call

MAX_READ_BYTES = 100_000
MAX_WRITE_BYTES = 200_000

MANIFESTS = [
    "package.json",
    "pyproject.toml",
    "requirements.txt",
    "go.mod",
    "Cargo.toml",
    "pom.xml",
    "Gemfile",
]


def _normalize_root(repo_root: str | Path) -> Path:
    """Return absolute resolved repo root."""
    return Path(repo_root).expanduser().resolve()


def _within_root(root: Path, path: Path) -> bool:
    try:
        path.resolve().relative_to(root.resolve())
        return True
    except ValueError:
        return False


def resolve_path(repo_root: Path | str, rel: str) -> Path:
    root = _normalize_root(repo_root)
    target = (root / rel).resolve()
    if not _within_root(root, target):
        raise ValueError(f"Path escapes repo root: {rel}")
    return target


def list_directory(repo_root: str, path: str = ".", max_depth: int = 2) -> str:
    with trace_tool_call(
        "list_directory",
        session_id=get_trace_session(),
        path=path,
    ):
        return _list_directory_impl(repo_root, path, max_depth)


def _list_directory_impl(repo_root: str, path: str, max_depth: int) -> str:
    root = _normalize_root(repo_root)
    base = resolve_path(root, path)

    def walk(p: Path, depth: int) -> list[dict]:
        if depth > max_depth or not p.is_dir():
            return []
        entries = []
        for child in sorted(p.iterdir()):
            if child.name == ".git":
                continue
            if child.name.startswith(".") and child.name not in (".env",):
                continue
            rel = str(child.resolve().relative_to(root))
            if child.is_dir():
                entries.append({"path": rel, "type": "dir"})
                entries.extend(walk(child, depth + 1))
            else:
                entries.append({"path": rel, "type": "file"})
        return entries

    return json.dumps(walk(base, 0)[:200], indent=2)


def read_file(
    repo_root: str,
    path: str,
    start_line: int | None = None,
    end_line: int | None = None,
) -> str:
    with trace_tool_call(
        "read_file",
        session_id=get_trace_session(),
        path=path,
    ):
        return _read_file_impl(repo_root, path, start_line, end_line)


def _read_file_impl(
    repo_root: str,
    path: str,
    start_line: int | None,
    end_line: int | None,
) -> str:
    root = _normalize_root(repo_root)
    fp = resolve_path(root, path)
    if not fp.is_file():
        return json.dumps({"error": "Not a file"})
    data = fp.read_bytes()
    if len(data) > MAX_READ_BYTES:
        data = data[:MAX_READ_BYTES]
    text = data.decode("utf-8", errors="replace")
    lines = text.splitlines()
    if start_line is not None or end_line is not None:
        s = (start_line or 1) - 1
        e = end_line or len(lines)
        lines = lines[s:e]
    return json.dumps({"path": path, "content": "\n".join(lines), "lines": len(lines)})


def write_file(repo_root: str, path: str, content: str) -> str:
    with trace_tool_call(
        "write_file",
        session_id=get_trace_session(),
        path=path,
    ):
        return _write_file_impl(repo_root, path, content)


def _write_file_impl(repo_root: str, path: str, content: str) -> str:
    if len(content.encode()) > MAX_WRITE_BYTES:
        return json.dumps({"error": "Content too large"})
    root = _normalize_root(repo_root)
    fp = resolve_path(root, path)
    fp.parent.mkdir(parents=True, exist_ok=True)
    fp.write_text(content, encoding="utf-8")
    return json.dumps({"ok": True, "path": path})


def search_code(repo_root: str, pattern: str, glob: str = "**/*") -> str:
    with trace_tool_call(
        "search_code",
        session_id=get_trace_session(),
        pattern=pattern,
    ):
        return _search_code_impl(repo_root, pattern, glob)


def _search_code_impl(repo_root: str, pattern: str, glob: str) -> str:
    root = _normalize_root(repo_root)
    regex = re.compile(pattern)
    matches: list[dict] = []
    for fp in root.glob(glob):
        if not fp.is_file() or fp.stat().st_size > MAX_READ_BYTES:
            continue
        if any(part.startswith(".") for part in fp.parts):
            continue
        try:
            text = fp.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        for i, line in enumerate(text.splitlines(), 1):
            if regex.search(line):
                matches.append(
                    {
                        "path": str(fp.resolve().relative_to(root)),
                        "line": i,
                        "text": line[:200],
                    }
                )
            if len(matches) >= 50:
                break
        if len(matches) >= 50:
            break
    return json.dumps(matches, indent=2)


def detect_stack(repo_root: str) -> str:
    root = _normalize_root(repo_root)
    result = {
        "language": "unknown",
        "framework": "unknown",
        "versions": {},
        "manifest_files": [],
    }
    for name in MANIFESTS:
        for fp in root.rglob(name):
            if fp.is_file():
                rel = str(fp.resolve().relative_to(root))
                result["manifest_files"].append(rel)
                if name == "package.json":
                    result["language"] = "javascript"
                    try:
                        data = json.loads(fp.read_text())
                        result["versions"]["node"] = "unknown"
                        deps = {**data.get("dependencies", {}), **data.get("devDependencies", {})}
                        if "react" in deps:
                            result["framework"] = "react"
                            result["versions"]["react"] = deps["react"]
                        if "next" in deps:
                            result["framework"] = "nextjs"
                            result["versions"]["next"] = deps["next"]
                    except json.JSONDecodeError:
                        pass
                elif name == "pyproject.toml":
                    result["language"] = "python"
                    result["framework"] = "python"
                    text = fp.read_text()
                    for line in text.splitlines():
                        if line.startswith("version"):
                            result["versions"]["project"] = line.split("=", 1)[-1].strip().strip('"')
                elif name == "requirements.txt":
                    result["language"] = "python"
                elif name == "go.mod":
                    result["language"] = "go"
                    result["framework"] = "go"
            if len(result["manifest_files"]) >= 10:
                break
    return json.dumps(result, indent=2)


def diff_preview(repo_root: str, path: str, new_content: str) -> str:
    root = _normalize_root(repo_root)
    fp = resolve_path(root, path)
    old = fp.read_text(encoding="utf-8", errors="replace") if fp.exists() else ""
    old_lines = old.splitlines()
    new_lines = new_content.splitlines()
    preview = {
        "path": path,
        "old_lines": len(old_lines),
        "new_lines": len(new_lines),
        "changed": old != new_content,
    }
    return json.dumps(preview, indent=2)
