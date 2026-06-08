# Fork map (coding-agent-D → coding_agent)

| coding_agent_d | Upstream |
|----------------|----------|
| `cad_agents/coding/**` | `coding_agent/agents/coding/**` |
| `cad_agents/docs/**` | `coding_agent/agents/docs/**` (internal) |
| `cad_agents/shared/**` | `coding_agent/agents/shared/**` |
| `cad_services/**` | `coding_agent/services/**` |
| `cad_config/**` | `coding_agent/config/**` |
| `coding_agent_d/cli.py`, `workspace.py` | new |

**v2 changes vs v1 fork**

- Docs: in-process via `cad_agents/docs/runner.py`
- Output: in-place on `cwd` (removed `refactored_code/` workflow)
- CLI-only (removed A2A `--serve` mode)
- Packages use `cad_*` prefix to avoid import clashes
