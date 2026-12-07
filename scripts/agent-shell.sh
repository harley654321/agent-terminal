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
#   agent-shell.sh logs               muestra el log de creacion
#   agent-shell.sh recreate           borra y vuelve a crear el codespace
#   agent-shell.sh status | stop | delete
set -euo pipefail

REPO="${AGENT_REPO:-harley654321/agent-terminal}"
NAME_TAG="${AGENT_CS_TAG:-agent-terminal}"
MACHINE="${AGENT_MACHINE:-basicLinux32gb}"   # 2 cores; usa standardLinux32gb para 4 cores
IDLE="${AGENT_IDLE_TIMEOUT:-30m}"
WAIT_TRIES="${AGENT_WAIT_TRIES:-90}"          # x5s = 7.5 min

cs_name() {
  gh codespace list -R "$REPO" --json name,displayName \
    | jq -r --arg t "$NAME_TAG" '[.[] | select(.displayName==$t)][0].name // empty'
}

get_name() { local n; n="$(cs_name)"; [ -n "$n" ] || { echo "No hay codespace. Corre: $0 up" >&2; exit 1; }; echo "$n"; }

ensure_up() {
  local name i
  name="$(cs_name)"
  if [ -z "$name" ]; then
    echo ">> Creando codespace en $REPO ($MACHINE)..." >&2
    name="$(gh codespace create -R "$REPO" -m "$MACHINE" -d "$NAME_TAG" --idle-timeout "$IDLE" --default-permissions)"
  fi
  for i in $(seq 1 "$WAIT_TRIES"); do
    if gh codespace ssh -c "$name" -- 'test -f /tmp/agent-ready' 2>/dev/null; then
      echo "$name"; return 0
    fi
    sleep 5
  done
  echo "!! El codespace no quedo listo (posible modo recuperacion). Ultimas lineas del log:" >&2
  gh codespace logs -c "$name" 2>&1 | tail -40 >&2 || true
  echo "!! Corrige el devcontainer y corre: $0 recreate" >&2
  return 1
}

# Ejecuta un comando arbitrario sin problemas de comillas: viaja en base64
remote_exec() {
  local n payload
  n="$(get_name)"
  payload="$(printf '%s' "$*" | base64 | tr -d '\n')"
  gh codespace ssh -c "$n" -- "echo $payload | base64 -d | bash -l"
}

case "${1:-}" in
  up)       ensure_up ;;
  exec)     shift; remote_exec "$@" ;;
  tmux)     n="$(get_name)"; gh codespace ssh -c "$n" -- -t tmux new -A -s agent ;;
  push)     n="$(get_name)"; gh codespace cp -c "$n" -e "$2" "remote:$3" ;;
  pull)     n="$(get_name)"; gh codespace cp -c "$n" -e "remote:$2" "$3" ;;
  logs)     gh codespace logs -c "$(get_name)" ;;
  recreate) n="$(cs_name)"; [ -z "$n" ] || gh codespace delete -c "$n" -f; ensure_up ;;
  status)   gh codespace list -R "$REPO" ;;
  stop)     gh codespace stop -c "$(get_name)" ;;
  delete)   gh codespace delete -c "$(get_name)" -f ;;
  *)        sed -n '2,14p' "$0"; exit 1 ;;
esac
