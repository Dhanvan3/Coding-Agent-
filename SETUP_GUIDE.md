# coding-agent-D — Setup Guide

Step-by-step instructions to install, configure, and run **coding-agent-D** on your machine.

---

## What you need

| Requirement | Details |
|-------------|---------|
| **OS** | Linux or macOS (Windows WSL works) |
| **Python** | 3.11 or newer |
| **API key** | Anthropic API key ([console.anthropic.com](https://console.anthropic.com)) |
| **Your app** | A project folder with source code (e.g. `app.py`, `chatbot.py`) |
| **Network** | Internet for LLM calls and documentation fetching |

---

## 1. Get the package

Copy or clone the `coding_agent_d` folder to a permanent location, for example:

```text
/home/you/Coding_Agent/coding_agent_d/
```

This folder is the **tool install** — not your application.

---

## 2. Create a virtual environment

```bash
cd /home/laptop-obs-332/Coding_Agent/coding_agent_d

python3 -m venv .venv
source .venv/bin/activate
```

On Windows (PowerShell):

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

---

## 3. Install coding-agent-D

```bash
pip install -U pip
pip install -e .
```

Verify the command exists:

```bash
which coding-agent-D
coding-agent-D --help
```

Expected help output includes `change_request`, `--reconfigure`, and `--full-backup`.

---

## 4. First-time configuration

On the first run (or with `--reconfigure`), you are prompted for:

- **Anthropic API key** (required)
- **Model name** (default: `claude-sonnet-4-20250514`)
- **LangSmith API key** (optional — press Enter to skip)

Settings are saved to:

```text
~/.coding-agent-d/config.json
```

Example file:

```json
{
  "anthropic_api_key": "sk-ant-...",
  "anthropic_model": "claude-sonnet-4-20250514",
  "langsmith_api_key": "",
  "langsmith_project": "coding-agent-d"
}
```

### Alternative: environment variables

```bash
export ANTHROPIC_API_KEY="sk-ant-..."
export ANTHROPIC_MODEL="claude-sonnet-4-20250514"
```

---

## 5. Prepare your application project

Create or use an existing app folder. Example:

```text
~/test1/spice-garden-chatbot-main/
├── app.py
├── chatbot.py
├── requirements.txt
└── ...
```

**Important:**

- Do **not** put your only copy of the app inside `coding_agent_d/.venv/`
- You do **not** need to copy `coding_agent_d` into your app folder
- If `coding_agent_d` sits beside your app, agents ignore it automatically

---

## 6. Run a coding task

```bash
# 1. Activate the tool venv
source /home/laptop-obs-332/Coding_Agent/coding_agent_d/.venv/bin/activate

# 2. Go to YOUR application root
cd ~/test1/spice-garden-chatbot-main

# 3. Run
coding-agent-D "describe the change you want in plain English"
```

Example:

```bash
coding-agent-D "convert vectordb from PineconeVectorStore to chromadb"
```

### What happens

1. Validates you are not inside `.venv`
2. Creates a backup: `your-app__coding_agent_backup_YYYYMMDD_HHMMSS/` next to your app
3. Runs the multi-agent pipeline (ingest → stack → analyst → planner → docs → coder → reviewer → synthesizer)
4. Edits files **in place** in your app folder
5. Prints agent trace, final report, and full diff vs backup

---

## 7. CLI options

| Option | Description |
|--------|-------------|
| `change_request` | **Required.** Natural-language task description |
| `--reconfigure` | Re-prompt for API keys and save new config |
| `--full-backup` | Include `.git`, `node_modules` in backup (slower) |

Examples:

```bash
coding-agent-D --reconfigure "test"
coding-agent-D --full-backup "large refactor request"
```

---

## 8. Verify installation (smoke test)

```bash
cd /home/laptop-obs-332/Coding_Agent/coding_agent_d
VENV="$(pwd)/.venv" bash scripts/smoke_test.sh
```

Success ends with:

```text
== All smoke checks passed ==
```

The smoke test does **not** call the LLM (no API cost).

---

## 9. Folder layout (mental model)

```text
Coding_Agent/
└── coding_agent_d/              ← install tool here
    ├── .venv/                     ← Python env for coding-agent-D only
    ├── SETUP_GUIDE.md             ← this file
    └── DOCUMENTATION.md           ← full reference

~/your-app/                        ← run coding-agent-D from HERE
├── app.py
├── chatbot.py
└── your-app__coding_agent_backup_20260526.../   ← created on each run
```

---

## 10. Troubleshooting

| Problem | Solution |
|---------|----------|
| `coding-agent-D: command not found` | Run `source .venv/bin/activate` or use full path `.venv/bin/coding-agent-D` |
| `Current directory is inside a virtual environment` | `cd` to your app root, not inside `.venv` |
| `Anthropic API key is required` | Run once with valid key, or set `ANTHROPIC_API_KEY` |
| Agent changes nothing | Confirm API key is set; check trace for errors |
| `docs_agent_d` / old packages | `pip uninstall docs-agent-d` if still installed from v1 |
| Slow first run | Normal — multiple LLM calls across pipeline |
| Restore previous code | Copy files from `*__coding_agent_backup_*` folder |

---

## 11. Uninstall / cleanup

```bash
deactivate
rm -rf /path/to/coding_agent_d/.venv
pip uninstall coding-agent-d -y   # if installed editable elsewhere
rm -rf ~/.coding-agent-d          # removes saved API config (optional)
```

---

## 12. Quick reference card

```bash
# Install (once)
cd coding_agent_d && python3 -m venv .venv && source .venv/bin/activate && pip install -e .

# Run (every task)
source /path/to/coding_agent_d/.venv/bin/activate
cd /path/to/your-app
coding-agent-D "your task here"
```

For architecture, agent pipeline, and file-by-file reference, see **DOCUMENTATION.md**.
