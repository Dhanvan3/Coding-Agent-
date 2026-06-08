"""CLI entry point for coding-agent-D."""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
import uuid

from coding_agent_d.diff_report import unified_tree_diff
from coding_agent_d.terminal_trace import on_progress, reset_trace
from coding_agent_d.user_config import (
    apply_config,
    load_user_config,
    merge_env_into_config,
    prompt_user_config,
)
from coding_agent_d.workspace import (
    build_auto_ingest_context,
    resolve_project_root,
    snapshot_project,
)


def _bootstrap_config(args: argparse.Namespace) -> dict:
    cfg = load_user_config()
    needs_prompt = args.reconfigure or not cfg.get("anthropic_api_key")
    import os

    if needs_prompt and not args.reconfigure and os.environ.get("ANTHROPIC_API_KEY"):
        needs_prompt = False
    if needs_prompt:
        cfg = prompt_user_config(cfg if args.reconfigure else None)
        cfg = merge_env_into_config(cfg)
    apply_config(cfg)
    if not cfg.get("anthropic_api_key"):
        print("Error: Anthropic API key is required.", file=sys.stderr)
        sys.exit(1)
    return cfg


def _run_cli_task(args: argparse.Namespace) -> None:
    from cad_config.logging import setup_logging
    from cad_config.settings import get_settings
    from coding_agent_d.tracer import setup_observability

    get_settings.cache_clear()
    setup_logging()
    setup_observability()

    project_root = resolve_project_root()
    print(f"Project (in-place): {project_root}")

    backup = snapshot_project(project_root, full_backup=args.full_backup)
    print(f"Backup: {backup}")

    auto_ingest = build_auto_ingest_context(project_root)
    session_id = str(uuid.uuid4())
    payload = {
        "repo_root": str(project_root),
        "change_request": args.change_request,
        "session_id": session_id,
        "verbose": True,
        "auto_ingest": auto_ingest,
    }

    from cad_agents.coding.graph import run_coding_task

    reset_trace()
    print("\n--- Agent trace ---\n")

    try:
        result = asyncio.run(
            run_coding_task(
                json.dumps(payload),
                context_id=session_id,
                stream=True,
                on_progress=on_progress,
            )
        )
    except KeyboardInterrupt:
        print("\nInterrupted.", file=sys.stderr)
        sys.exit(2)
    except Exception as exc:
        print(f"\nError: {exc}", file=sys.stderr)
        sys.exit(1)

    on_progress()

    final = result.get("final_result", "") if isinstance(result, dict) else ""
    print("\n--- Final report ---\n")
    print(final or "(no final report)")

    print("\n--- Full diff (backup vs project) ---\n")
    print(unified_tree_diff(backup, project_root))

    print(f"\nBackup preserved at: {backup}")
    print(f"Files were modified in-place under: {project_root}")


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        description="coding-agent-D: run a multi-agent coding task in-place on the current directory."
    )
    parser.add_argument(
        "change_request",
        help="Natural-language change request",
    )
    parser.add_argument("--reconfigure", action="store_true", help="Re-prompt for API keys")
    parser.add_argument(
        "--full-backup",
        action="store_true",
        help="Include node_modules, .git in snapshot (slow)",
    )
    args = parser.parse_args(argv)

    _bootstrap_config(args)
    _run_cli_task(args)


if __name__ == "__main__":
    main()
