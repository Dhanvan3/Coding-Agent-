# coding-agent-D — Complete Project Documentation

**Version:** 0.1.0  
**Package name:** coding-agent-d  
**CLI command:** coding-agent-D  
**Python:** 3.11+

---

## Table of Contents

1. [Overview](#1-overview)
2. [Architecture](#2-architecture)
3. [Technology Stack](#3-technology-stack)
4. [Project Structure](#4-project-structure)
5. [Installation and Usage](#5-installation-and-usage)
6. [Configuration](#6-configuration)
7. [Execution Flow](#7-execution-flow)
8. [Agent Pipeline](#8-agent-pipeline)
9. [Package Reference](#9-package-reference)
10. [State Model](#10-state-model)
11. [Safety and Exclusions](#11-safety-and-exclusions)
12. [Observability](#12-observability)
13. [Testing](#13-testing)
14. [Troubleshooting](#14-troubleshooting)
15. [Fork Lineage](#15-fork-lineage)

---

## 1. Overview

**coding-agent-D** is a terminal CLI multi-agent coding system. You run it from your application directory with a natural-language change request. The system:

- Backs up your project to a sibling folder
- Runs a fixed pipeline of specialized AI agents
- Fetches relevant documentation for your tech stack
- Edits application files in place
- Prints a live trace, final report, and diff versus the backup

### Key characteristics

| Feature | Description |
|---------|-------------|
| **CLI-only** | No HTTP server; run from terminal |
| **In-place edits** | Changes your app folder directly |
| **Internal docs** | Documentation agent runs in-process |
| **Backup** | Automatic snapshot before edits |
| **Multi-agent** | LangGraph orchestrator with 7 sub-agents + docs step |

### What is NOT included (removed in v2)

- A2A HTTP server (`--serve`)
- Separate `docs_agent_d` package
- `refactored_code/` copy workflow

---

## 2. Architecture

```
┌─────────────────────────────────────────────────────────────┐
│  User: cd my-app && coding-agent-D "change request"         │
└────────────────────────────┬────────────────────────────────┘
                             │
┌────────────────────────────▼────────────────────────────────┐
│  coding_agent_d/  — CLI layer                               │
│  config, backup, workspace guards, trace, diff report       │
└────────────────────────────┬────────────────────────────────┘
                             │
┌────────────────────────────▼────────────────────────────────┐
│  cad_agents/coding/  — LangGraph orchestrator               │
│  supervisor loops through pipeline steps                    │
└───────┬──────────────────────────────┬──────────────────────┘
        │                              │
        ▼                              ▼
┌───────────────┐              ┌──────────────────┐
│ cad_agents/   │              │ cad_services/    │
│ docs/         │              │ file I/O, stack  │
└───────────────┘              └──────────────────┘
        │                              │
        └──────────────┬───────────────┘
                       ▼
              Application files (in-place)
```

### Design principles

1. **Separation of concerns** — CLI (`coding_agent_d/`), intelligence (`cad_agents/`), filesystem (`cad_services/`), config (`cad_config/`)
2. **cad_* prefix** — Avoids import clashes when package is co-located with an app
3. **JSON handoffs** — Sub-agents return structured `AgentHandoff` objects
4. **Path sandbox** — Repo tools cannot read/write outside `repo_root`

---

## 3. Technology Stack

| Layer | Technology | Purpose |
|-------|------------|---------|
| Language | Python 3.11+ | Runtime |
| Orchestration | LangGraph | Multi-step agent graph |
| LLM | LangChain + Anthropic ChatAnthropic | Claude completions |
| Tools | LangChain @tool, MCP adapters | Repo operations as tools |
| HTTP | httpx | Documentation fetching |
| Config | pydantic-settings | Typed settings |
| Contracts | Pydantic | AgentHandoff, StackSummary, TaskPlan |
| Tracing | LangSmith, OpenTelemetry, OpenInference | Optional observability |
| CLI | argparse | Command-line interface |
| Packaging | hatchling | pip install -e . |

### Dependencies (pyproject.toml)

- langgraph, langchain-core, langchain-anthropic
- langchain-mcp-adapters, mcp, httpx
- pydantic-settings, pydantic, click
- langsmith, openinference-instrumentation-langchain
- opentelemetry-api, opentelemetry-sdk, opentelemetry-exporter-otlp-proto-http

---

## 4. Project Structure

```
coding_agent_d/
├── pyproject.toml           Package metadata and entry point
├── README.md                Short user guide
├── SETUP_GUIDE.md           Step-by-step setup
├── DOCUMENTATION.md         This document
├── FORK.md                  Upstream mapping
├── scripts/
│   └── smoke_test.sh        Automated sanity checks
├── .venv/                   Tool virtualenv (not your app)
│
├── coding_agent_d/          CLI product package
├── cad_agents/              AI agents (coding + docs)
├── cad_services/            Filesystem utilities
└── cad_config/              Settings, logging, tracing
```

---

## 5. Installation and Usage

See **SETUP_GUIDE.md** for detailed steps. Summary:

```bash
cd coding_agent_d
python3 -m venv .venv && source .venv/bin/activate
pip install -e .

cd /path/to/your-app
coding-agent-D "your change request"
```

### CLI arguments

| Argument | Required | Description |
|----------|----------|-------------|
| change_request | Yes | Natural-language task |
| --reconfigure | No | Re-prompt for API keys |
| --full-backup | No | Include .git, node_modules in backup |

---

## 6. Configuration

**File:** `~/.coding-agent-d/config.json`

```json
{
  "anthropic_api_key": "sk-ant-...",
  "anthropic_model": "claude-sonnet-4-20250514",
  "langsmith_api_key": "",
  "langsmith_project": "coding-agent-d"
}
```

**Environment variables:**

| Variable | Purpose |
|----------|---------|
| ANTHROPIC_API_KEY | LLM authentication |
| ANTHROPIC_MODEL | Model name override |
| LANGSMITH_API_KEY | Optional tracing |
| LANGSMITH_PROJECT | LangSmith project name |
| TRACING_ENABLED | true/false |
| OTEL_EXPORTER_OTLP_ENDPOINT | Optional OTLP export |

---

## 7. Execution Flow

### Phase 1 — CLI bootstrap

1. Load or prompt for config (`user_config.py`)
2. `resolve_project_root()` — reject cwd inside `.venv`
3. `snapshot_project()` — sibling backup folder
4. `build_auto_ingest_context()` — file tree, stack, manifests
5. Build JSON payload with `repo_root`, `change_request`, `session_id`, `auto_ingest`

### Phase 2 — LangGraph pipeline

1. `run_coding_task()` initializes `CodingAgentState`
2. Orchestrator runs one pipeline step per graph round
3. Events emitted to `GLOBAL_EVENT_BUS` for terminal trace
4. Streaming updates call `on_progress()` in CLI

### Phase 3 — Output

1. Final report from synthesizer
2. `unified_tree_diff(backup, project)` — all file changes
3. Backup path printed for manual restore

---

## 8. Agent Pipeline

### Pipeline order

```
repo_ingest → stack_detector → repo_analyst → planner → _docs_ → coder → reviewer → synthesizer
```

### Agent descriptions

| Step | Agent | Role |
|------|-------|------|
| 1 | repo_ingest | Validate workspace has files |
| 2 | stack_detector | Detect language/framework from manifests |
| 3 | repo_analyst | LLM analysis of repo vs change request |
| 4 | planner | LLM JSON plan with steps and rationale |
| 5 | _docs_ | Internal docs fetch + summarize |
| 6 | coder | Find files, LLM rewrite, write to disk |
| 7 | reviewer | LLM review of diffs |
| 8 | synthesizer | Final markdown report |

### Coder workflow (file changes)

1. `search_code()` and priority files → up to 8 targets
2. `read_file()` each target
3. LLM rewrites entire file using plan + docs + analyst notes
4. `write_file()` if content changed
5. `unified_diff()` stored in `file_changes`

### Docs agent workflow

1. Supervisor calls `run_docs(stack, change_request)`
2. `fetchers.search_docs()` — HTTP from allowlisted domains
3. LangGraph: fetch → summarize
4. Citations and summary stored as `docs_context`

**Allowlisted doc domains include:** docs.python.org, langchain.com, docs.trychroma.com, docs.pinecone.io, fastapi.tiangolo.com, react.dev, nextjs.org, and others.

---

## 9. Package Reference

### 9.1 coding_agent_d/ (CLI layer)

| File | Purpose |
|------|---------|
| cli.py | Main entry point |
| workspace.py | Project root, backup, auto-ingest, exclusions |
| user_config.py | ~/.coding-agent-d/config.json management |
| terminal_trace.py | Print live events to stdout |
| diff_report.py | Full tree diff backup vs project |
| tracer.py | Observability facade |
| pipeline.py | Re-exports run_coding_task |

### 9.2 cad_agents/coding/

| File | Purpose |
|------|---------|
| graph.py | LangGraph build and run_coding_task |
| state.py | CodingAgentState TypedDict |
| nodes/supervisor.py | Orchestrator node |
| subagents/registry.py | Pipeline order and dispatch |
| subagents/ingest.py | Workspace validation |
| subagents/stack.py | Stack detection |
| subagents/analyst.py | Repository analysis |
| subagents/planner.py | Implementation plan |
| subagents/coder.py | File edits |
| subagents/reviewer.py | Code review |
| subagents/synthesizer.py | Final report |
| tools/mcp_repo.py | LangChain tools for repo operations |

### 9.3 cad_agents/docs/

| File | Purpose |
|------|---------|
| runner.py | In-process API for supervisor |
| graph.py | fetch → summarize LangGraph |
| fetchers.py | HTTP documentation retrieval |

### 9.4 cad_agents/shared/

| File | Purpose |
|------|---------|
| contracts.py | AgentHandoff, StackSummary, TaskPlan |
| llm.py | ChatAnthropic or MockChatModel |
| memory.py | InMemorySaver checkpointer |
| event_bus.py | GLOBAL_EVENT_BUS for tracing |
| payload_utils.py | parse_user_payload |
| docs_payload.py | Citations and docs parsing |

### 9.5 cad_services/

| File | Purpose |
|------|---------|
| repo_tools.py | list, read, write, search, detect_stack |
| diff_utils.py | unified_diff, summarize_diff |
| ingest.py | validate_workspace (+ legacy git/zip) |
| export.py | zip_repository (legacy) |

**repo_tools limits:** read 100KB, write 200KB, path sandbox.

### 9.6 cad_config/

| File | Purpose |
|------|---------|
| settings.py | Pydantic Settings |
| logging.py | Log configuration |
| tracing.py | LangSmith + OpenTelemetry spans |

---

## 10. State Model

**CodingAgentState** fields:

| Field | Description |
|-------|-------------|
| repo_root | Application directory path |
| change_request | User task text |
| session_id / context_id | Run UUID |
| auto_ingest | Pre-scanned project context |
| stack_summary | From stack_detector |
| task_plan | From planner |
| docs_context | From docs agent |
| file_changes | Coder output with diffs |
| handoffs | Agent handoff history |
| completed_agents | Finished pipeline steps |
| round_count | Orchestrator iterations |
| final_result | Terminal output text |
| active_agent | Current step |

**AgentHandoff** fields: source_agent, target_agent, status, summary, payload, artifacts.

---

## 11. Safety and Exclusions

### Paths never scanned or edited

.venv, venv, coding_agent_d, docs_agent_d, refactored_code, node_modules, .git, __pycache__, .mypy_cache, .pytest_cache, dist, build, .eggs, .cursor

### Backup behavior

- Default: excludes heavy/ignored directories
- --full-backup: copies everything including .git

### Restore

Copy files from `project__coding_agent_backup_TIMESTAMP/` back to your app.

---

## 12. Observability

### Terminal trace events

| Kind | Meaning |
|------|---------|
| task | Run started |
| spawn | Sub-agent starting |
| handoff | Sub-agent completed |
| graph | LangGraph node update |
| active | Current agent |
| docs_citations | Documentation URLs |
| citation | Individual doc link |

### LangSmith (optional)

Set `langsmith_api_key` in config. Spans include: coding_session, agent.*, tool.*

---

## 13. Testing

```bash
VENV="$(pwd)/.venv" bash scripts/smoke_test.sh
```

Checks: install, workspace helpers, CLI help, venv guard. Does not call LLM.

---

## 14. Troubleshooting

| Issue | Fix |
|-------|-----|
| command not found | Activate venv |
| inside .venv error | cd to app root |
| No API key | Configure ~/.coding-agent-d/config.json |
| No file changes | Verify API key; read agent trace |
| Docs failure | Check network; docs errors stop pipeline |
| Wrong files edited | Run from app root, not tool directory |

---

## 15. Fork Lineage

Forked from **coding_agent** Streamlit monolith.

| coding_agent_d | Upstream |
|----------------|----------|
| cad_agents/coding/** | coding_agent/agents/coding/** |
| cad_agents/docs/** | coding_agent/agents/docs/** |
| cad_agents/shared/** | coding_agent/agents/shared/** |
| cad_services/** | coding_agent/services/** |
| cad_config/** | coding_agent/config/** |
| coding_agent_d/cli.py, workspace.py | New for CLI |

**v2 changes:** single package, internal docs, in-place edits, CLI-only, cad_* prefix.

---

## Document information

- Generated for: coding-agent-D v0.1.0
- Setup instructions: SETUP_GUIDE.md
- Short reference: README.md
