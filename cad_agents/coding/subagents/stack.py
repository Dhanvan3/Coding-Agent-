"""stack_detector sub-agent."""

import json
import logging
import re
from pathlib import Path

from cad_agents.shared.contracts import AgentHandoff, StackSummary
from cad_services import repo_tools

logger = logging.getLogger(__name__)


def _read_requirement_names(repo_root: str) -> list[str]:
    names: list[str] = []
    req = Path(repo_root) / "requirements.txt"
    if not req.is_file():
        return names
    try:
        for line in req.read_text(encoding="utf-8", errors="ignore").splitlines():
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            pkg = re.split(r"[<>=!~\[]", line, maxsplit=1)[0].strip().lower()
            if pkg:
                names.append(pkg)
    except OSError:
        pass
    return names[:40]


async def run(state: dict) -> AgentHandoff:
    repo_root = state.get("repo_root", "")
    raw = repo_tools.detect_stack(repo_root)
    data = json.loads(raw)
    data["dependencies"] = _read_requirement_names(repo_root)
    stack = StackSummary(
        **{k: v for k, v in data.items() if k in StackSummary.model_fields}
    )
    payload = stack.model_dump()
    payload["dependencies"] = data["dependencies"]
    return AgentHandoff(
        source_agent="stack_detector",
        status="ok",
        summary=f"Detected {stack.language}/{stack.framework}",
        payload=payload,
        target_agent="repo_analyst",
    )
