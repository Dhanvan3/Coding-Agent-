"""LangChain tools wrapping repo MCP operations (direct import for reliability)."""

import json
from pathlib import Path

from langchain_core.tools import tool

from cad_services import repo_tools


def make_repo_tools(repo_root: str) -> list:
    root = str(Path(repo_root).resolve())

    @tool
    def list_directory(path: str = ".", max_depth: int = 2) -> str:
        """List files and directories in the repository."""
        return repo_tools.list_directory(root, path, max_depth)

    @tool
    def read_file(path: str, start_line: int | None = None, end_line: int | None = None) -> str:
        """Read a file from the repository."""
        return repo_tools.read_file(root, path, start_line, end_line)

    @tool
    def write_file(path: str, content: str) -> str:
        """Write content to a file in the repository."""
        return repo_tools.write_file(root, path, content)

    @tool
    def search_code(pattern: str, glob: str = "**/*") -> str:
        """Search code with regex pattern."""
        return repo_tools.search_code(root, pattern, glob)

    @tool
    def detect_stack() -> str:
        """Detect project stack and versions."""
        return repo_tools.detect_stack(root)

    return [list_directory, read_file, write_file, search_code, detect_stack]
