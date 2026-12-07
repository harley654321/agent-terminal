#!/usr/bin/env bash
# Se ejecuta cada vez que el codespace arranca o se reanuda. Nunca falla.
set -u
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
export AGENT_HOME="${AGENT_HOME:-$ROOT}"

command -v tmux >/dev/null 2>&1 && {
  tmux has-session -t agent 2>/dev/null || tmux new-session -d -s agent -c "$AGENT_HOME"
}

# --- Servidor MCP HTTP (la app del agente se conecta por URL + header Authorization) ---
# Requiere el secreto de Codespaces MCP_TOKEN. Sin el, NO arranca (nunca queda una shell abierta).
pkill -f terminal_http_server.py 2>/dev/null || true
if [ -n "${MCP_TOKEN:-}" ]; then
  setsid nohup python3 "$ROOT/mcp/terminal_http_server.py" >/tmp/mcp-server.log 2>&1 &
  # Opcional: hacer publico el puerto 8000 con un PAT (scope 'codespace') guardado como secreto GH_PAT.
  if [ -n "${GH_PAT:-}" ] && [ -n "${CODESPACE_NAME:-}" ]; then
    ( sleep 10; GH_TOKEN="$GH_PAT" gh codespace ports visibility 8000:public -c "$CODESPACE_NAME" >>/tmp/mcp-server.log 2>&1 ) &
  fi
else
  echo "MCP_TOKEN no definido: servidor MCP no iniciado" >/tmp/mcp-server.log
fi

# Marca de listo (la usa agent-shell.sh)
date -u +%FT%TZ > /tmp/agent-ready
exit 0
