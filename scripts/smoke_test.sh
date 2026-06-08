#!/usr/bin/env bash
# Smoke test for coding-agent-D (CLI-only, in-place edits).
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
VENV="${VENV:-$ROOT/.venv}"
export PATH="$VENV/bin:$PATH"

TMP=$(mktemp -d)
trap 'rm -rf "$TMP"' EXIT

mkdir -p "$TMP/demo"
echo 'print("hello")' > "$TMP/demo/app.py"
echo 'flask>=2.0' > "$TMP/demo/requirements.txt"

echo "== Install =="
pip install -q -e "$ROOT"

echo "== Workspace =="
python -c "
from pathlib import Path
from coding_agent_d.workspace import build_auto_ingest_context, is_editable_relative
p = Path('$TMP/demo')
ctx = build_auto_ingest_context(p)
assert 'stack' in ctx
assert is_editable_relative('app.py')
assert not is_editable_relative('coding_agent_d/foo.py')
print('workspace OK')
"

echo "== CLI help =="
coding-agent-D --help | grep -q change_request

echo "== venv guard =="
if python -c "
from pathlib import Path
from coding_agent_d.workspace import resolve_project_root
resolve_project_root(Path('$TMP/demo/.venv/lib'))
" 2>/dev/null; then
  echo "venv guard FAILED"
  exit 1
else
  echo "venv guard OK"
fi

echo "== All smoke checks passed =="
