#!/usr/bin/env bash
# Se ejecuta UNA vez al crear el codespace.
# Diseno: NINGUN paso debe romper el entorno. Cada paso se reintenta y, si falla,
# se registra en /tmp/agent-setup.log y se sigue adelante.
set -uo pipefail

export DEBIAN_FRONTEND=noninteractive
LOG=/tmp/agent-setup.log
FAILED=()
: > "$LOG"

retry() { local i; for i in 1 2 3; do "$@" && return 0; sleep 5; done; return 1; }

step() {
  local name="$1"; shift
  echo "==> $name"
  if "$@" >>"$LOG" 2>&1; then echo "    ok"; else echo "    FALLO: $name (ver $LOG)"; FAILED+=("$name"); fi
}

apt_base() {
  sudo apt-get update -y && sudo apt-get install -y --no-install-recommends \
    tmux ripgrep fd-find jq htop tree unzip zip curl wget git build-essential \
    ca-certificates openssh-client python3 python3-venv python3-pip sqlite3
}

install_uv() {
  command -v uv >/dev/null 2>&1 || curl -LsSf https://astral.sh/uv/install.sh | sh
}

link_fd() {
  mkdir -p "$HOME/.local/bin"
  ln -sf "$(command -v fdfind)" "$HOME/.local/bin/fd"
}

config_tmux() {
  cat > "$HOME/.tmux.conf" <<'EOF'
set -g mouse on
set -g history-limit 100000
set -g default-terminal "screen-256color"
set -sg escape-time 0
EOF
}

config_path() {
  grep -q 'local/bin' "$HOME/.bashrc" || echo 'export PATH="$HOME/.local/bin:$PATH"' >> "$HOME/.bashrc"
}

step "paquetes base"  retry apt_base
step "uv"             retry install_uv
step "alias fd"       link_fd
step "tmux"           config_tmux
step "PATH"           config_path

# --- Opcional: instala tu agente CLI aqui (descomenta) ---
# step "claude-code" retry npm i -g @anthropic-ai/claude-code

if [ ${#FAILED[@]} -eq 0 ]; then
  echo "==> Setup completo sin errores"
else
  echo "==> Setup termino con pasos fallidos: ${FAILED[*]}"
fi
exit 0
