#!/usr/bin/env bash
# Se ejecuta cada vez que el codespace arranca o se reanuda. Nunca falla.
set -u

command -v tmux >/dev/null 2>&1 && {
  tmux has-session -t agent 2>/dev/null || tmux new-session -d -s agent -c "${AGENT_HOME:-$HOME}"
}

# Marca de listo (la usa agent-shell.sh)
date -u +%FT%TZ > /tmp/agent-ready
exit 0
