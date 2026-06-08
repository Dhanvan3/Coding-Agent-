"""Shared ~/.coding-agent-d/config.json management."""

from __future__ import annotations

import json
import os
from getpass import getpass
from pathlib import Path
from typing import Any

CONFIG_DIR = Path.home() / ".coding-agent-d"
CONFIG_FILE = CONFIG_DIR / "config.json"

DEFAULT_CONFIG: dict[str, Any] = {
    "anthropic_api_key": "",
    "anthropic_model": "claude-sonnet-4-20250514",
    "langsmith_api_key": "",
    "langsmith_project": "coding-agent-d",
}


def load_user_config() -> dict[str, Any]:
    if not CONFIG_FILE.exists():
        cfg = dict(DEFAULT_CONFIG)
    else:
        try:
            data = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
            cfg = dict(DEFAULT_CONFIG)
            cfg.update(data)
        except (json.JSONDecodeError, OSError):
            cfg = dict(DEFAULT_CONFIG)
    return merge_env_into_config(cfg)


def merge_env_into_config(cfg: dict[str, Any]) -> dict[str, Any]:
    """Fill missing config fields from environment variables."""
    out = dict(cfg)
    if not out.get("anthropic_api_key") and os.environ.get("ANTHROPIC_API_KEY"):
        out["anthropic_api_key"] = os.environ["ANTHROPIC_API_KEY"]
    if not out.get("anthropic_model") and os.environ.get("ANTHROPIC_MODEL"):
        out["anthropic_model"] = os.environ["ANTHROPIC_MODEL"]
    return out


def save_user_config(cfg: dict[str, Any]) -> None:
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    out = {k: cfg.get(k, v) for k, v in DEFAULT_CONFIG.items()}
    CONFIG_FILE.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")


def prompt_user_config(existing: dict[str, Any] | None = None) -> dict[str, Any]:
    cfg = dict(existing or load_user_config())
    print("Configure coding-agent-D (stored in ~/.coding-agent-d/config.json)")
    key = getpass("Anthropic API key: ").strip()
    if key:
        cfg["anthropic_api_key"] = key
    model = input(f"Model name [{cfg['anthropic_model']}]: ").strip()
    if model:
        cfg["anthropic_model"] = model
    ls_key = getpass("LangSmith API key (optional, Enter to skip): ").strip()
    cfg["langsmith_api_key"] = ls_key
    if ls_key:
        proj = input(f"LangSmith project [{cfg['langsmith_project']}]: ").strip()
        if proj:
            cfg["langsmith_project"] = proj
    save_user_config(cfg)
    return cfg


def apply_config(cfg: dict[str, Any]) -> None:
    """Push config into environment before Settings/LLM import."""
    if cfg.get("anthropic_api_key"):
        os.environ["ANTHROPIC_API_KEY"] = cfg["anthropic_api_key"]
    if cfg.get("anthropic_model"):
        os.environ["ANTHROPIC_MODEL"] = cfg["anthropic_model"]
    ls = cfg.get("langsmith_api_key", "")
    if ls:
        os.environ["LANGSMITH_API_KEY"] = ls
        os.environ["LANGSMITH_PROJECT"] = cfg.get("langsmith_project", "coding-agent-d")
        os.environ["TRACING_ENABLED"] = "true"
    else:
        os.environ.pop("LANGSMITH_API_KEY", None)
        os.environ["TRACING_ENABLED"] = "false"
