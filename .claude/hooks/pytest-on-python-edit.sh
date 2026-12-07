#!/usr/bin/env bash
# PostToolUse: após editar um .py do runtime Python, roda a suíte de testes e devolve o resultado ao agente.
# Não bloqueia (exit 0): a falha aparece como feedback, e a decisão de corrigir fica com o agente.

ROOT="${CLAUDE_PROJECT_DIR:-$(cd "$(dirname "$0")/../.." && pwd)}"

input="$(cat)"
file_path="$(printf '%s' "$input" | python3 -c 'import json,sys; print(json.load(sys.stdin).get("tool_input",{}).get("file_path",""))' 2>/dev/null)"

case "$file_path" in
  *"/agent-runtime-python/"*.py) ;;
  *) exit 0 ;;
esac

cd "$ROOT/agent-runtime-python" || exit 0
summary="$(uv run pytest -q 2>&1 | grep -E 'passed|failed|error' | tail -n 1)"
echo "[hook pytest] $summary"
exit 0
