#!/usr/bin/env bash
# Prepara el sandbox donde corre tu agente (Ubuntu) para usar el Codespace como terminal.
# Idempotente: solo instala lo que falta. Es lo UNICO que el agente instala localmente;
# todo lo demas (node, python, herramientas, proyectos) vive en el Codespace.
#
# Requiere la variable GH_TOKEN (PAT con scope 'codespace') o un 'gh auth login' previo.
set -uo pipefail

SUDO=""; [ "$(id -u)" -ne 0 ] && SUDO="sudo"
need() { command -v "$1" >/dev/null 2>&1; }

if ! need ssh || ! need python3 || ! need curl; then
  $SUDO apt-get update -y
  $SUDO apt-get install -y --no-install-recommends openssh-client python3 curl ca-certificates
fi

if ! need gh; then
  echo "==> Instalando gh"
  $SUDO mkdir -p -m 755 /etc/apt/keyrings
  curl -fsSL https://cli.github.com/packages/githubcli-archive-keyring.gpg \
    | $SUDO tee /etc/apt/keyrings/githubcli-archive-keyring.gpg >/dev/null
  $SUDO chmod go+r /etc/apt/keyrings/githubcli-archive-keyring.gpg
  echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/githubcli-archive-keyring.gpg] https://cli.github.com/packages stable main" \
    | $SUDO tee /etc/apt/sources.list.d/github-cli.list >/dev/null
  $SUDO apt-get update -y && $SUDO apt-get install -y gh
fi

if [ -z "${GH_TOKEN:-}" ] && ! gh auth status >/dev/null 2>&1; then
  echo "!! Falta autenticacion. Exporta GH_TOKEN (PAT con scope 'codespace') o corre: gh auth login" >&2
  exit 1
fi

echo "==> Sandbox listo. Codespaces visibles:"
gh codespace list -R "${AGENT_REPO:-harley654321/agent-terminal}" || true
