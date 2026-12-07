#!/usr/bin/env bash
# Se ejecuta UNA vez al crear el codespace. Idempotente.
set -euo pipefail

echo "==> Paquetes base"
sudo apt-get update -y
sudo apt-get install -y --no-install-recommends \
  tmux ripgrep fd-find jq htop tree unzip zip curl wget git build-essential \
  ca-certificates openssh-client sqlite3 ffmpeg

# fd se instala como fdfind en Ubuntu
mkdir -p "$HOME/.local/bin"
ln -sf "$(command -v fdfind)" "$HOME/.local/bin/fd" 2>/dev/null || true

echo "==> uv (Python rapido)"
if ! command -v uv >/dev/null; then
  curl -LsSf https://astral.sh/uv/install.sh | sh
fi

echo "==> Configuracion de tmux (sesiones persistentes, scroll con mouse)"
cat > "$HOME/.tmux.conf" <<'EOF'
set -g mouse on
set -g history-limit 100000
set -g default-terminal "screen-256color"
set -sg escape-time 0
EOF

echo "==> PATH"
grep -q 'local/bin' "$HOME/.bashrc" || echo 'export PATH="$HOME/.local/bin:$PATH"' >> "$HOME/.bashrc"

# --- Opcional: instala tu agente CLI aqui ---
# npm i -g @anthropic-ai/claude-code

echo "==> Listo"
