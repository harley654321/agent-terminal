#!/usr/bin/env bash
# Wrapper local (telefono / Ubuntu / Termux) para usar un Codespace como terminal remota.
# Requiere: gh (autenticado con scope 'codespace'), jq y base64.
#
# Uso:
#   agent-shell.sh up                 crea (si no existe) o inicia el codespace y espera a que este listo
#   agent-shell.sh exec "comando"     ejecuta un comando; devuelve stdout/stderr y el exit code real
#   agent-shell.sh tmux               sesion interactiva persistente
#   agent-shell.sh push ORIG DEST     copia archivo local -> codespace
#   agent-shell.sh pull ORIG DEST     copia archivo codespace -> local
#   agent-shell.sh status | stop | delete
set -euo pipefail

REPO="${AGENT_REPO:-harley654321/agent-terminal}"
NAME_TAG="${AGENT_CS_TAG:-agent-terminal}"
MACHINE="${AGENT_MACHINE:-basicLinux32gb}"   # 2 cores; usa standardLinux32gb para 4 cores
IDLE="${AGENT_IDLE_TIMEOUT:-30m}"

cs_name() {
  gh codespace list -R "$REPO" --json name,displayName \
    | jq -r --arg t "$NAME_TAG" '[.[] | select(.displayName==$t)][0].name // empty'
}

ensure_up() {
  local name; name="$(cs_name)"
  if [ -z "$name" ]; then
    echo ">> Creando codespace en $REPO ($MACHINE)..." >&2
    name="$(gh codespace create -R "$REPO" -m "$MACHINE" -d "$NAME_TAG" --idle-timeout "$IDLE" --default-permissions)"
  fi
  # Un SSH arranca el codespace si esta apagado; esperamos la marca de listo
  for i in $(seq 1 60); do
    if gh codespace ssh -c "$name" -- 'test -f /tmp/agent-ready' 2>/dev/null; then
      echo "$name"; return 0
    fi
    sleep 5
  done
  echo "Timeout esperando al codespace" >&2; return 1
}

get_name() { local n; n="$(cs_name)"; [ -n "$n" ] || { echo "No hay codespace. Corre: $0 up" >&2; exit 1; }; echo "$n"; }

# Ejecuta un comando arbitrario sin problemas de comillas: viaja en base64
remote_exec() {
  local n payload
  n="$(get_name)"
  payload="$(printf '%s' "$*" | base64 | tr -d '\n')"
  gh codespace ssh -c "$n" -- "echo $payload | base64 -d | bash -l"
}

case "${1:-}" in
  up)      ensure_up ;;
  exec)    shift; remote_exec "$@" ;;
  tmux)    n="$(get_name)"; gh codespace ssh -c "$n" -- -t tmux new -A -s agent ;;
  push)    n="$(get_name)"; gh codespace cp -c "$n" -e "$2" "remote:$3" ;;
  pull)    n="$(get_name)"; gh codespace cp -c "$n" -e "remote:$2" "$3" ;;
  status)  gh codespace list -R "$REPO" ;;
  stop)    gh codespace stop -c "$(get_name)" ;;
  delete)  gh codespace delete -c "$(get_name)" -f ;;
  *)       sed -n '2,12p' "$0"; exit 1 ;;
esac
