# coding-agent-D

Terminal CLI for in-place coding tasks with an **internal** documentation agent (no separate docs server).

## Install

```bash
cd coding_agent_d
python3 -m venv .venv
source .venv/bin/activate
pip install -e .
```

## Usage

```bash
cd /path/to/your-app          # app root — not .venv/
source /path/to/.venv/bin/activate   # venv only for the CLI tool
coding-agent-D "add pagination to the API"
```

- Edits files **in-place** in the current directory
- Creates a sibling backup: `{project}__coding_agent_backup_{timestamp}/`
- Excludes from scan/edit: `.venv`, `coding_agent_d`, `docs_agent_d`, `refactored_code/`
- Docs agent runs **in-process** (no second terminal)

## Configuration

`~/.coding-agent-d/config.json` on first run:

```json
{
  "anthropic_api_key": "...",
  "anthropic_model": "claude-sonnet-4-20250514",
  "langsmith_api_key": "",
  "langsmith_project": "coding-agent-d"
}
```

## Smoke test

```bash
bash scripts/smoke_test.sh
```

## Troubleshooting

**`command not found`** — activate the venv or use `.venv/bin/coding-agent-D`.

**Inside `.venv`** — `cd` to the application root first.

**Legacy `refactored_code/` folder** — safe to delete; uses in-place edits only.

**Legacy `docs_agent_d/`** — not used; uninstall that package if still installed.

## Documentation

- **[SETUP_GUIDE.md](SETUP_GUIDE.md)** — step-by-step install and usage
- **[DOCUMENTATION.md](DOCUMENTATION.md)** — full project reference (Markdown)
- **[DOCUMENTATION.docx](DOCUMENTATION.docx)** — same reference as Word document

Regenerate the Word file after editing `DOCUMENTATION.md`:

```bash
python3 scripts/build_docx_stdlib.py
```

## Fork

See [FORK.md](FORK.md).
