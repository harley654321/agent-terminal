#!/usr/bin/env bash
# Se ejecuta cada vez que el codespace arranca o se reanuda.
set -u

# Sesion tmux 'agent' siempre disponible
tmux has-session -t agent 2>/dev/null || tmux new-session -d -s agent -c "${AGENT_HOME:-$HOME}"

# Marca de que el entorno esta listo (la usa agent-shell.sh)
date -u +%FT%TZ > /tmp/agent-ready
