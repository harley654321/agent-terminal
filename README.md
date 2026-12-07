# agent-terminal

Codespace de GitHub configurado para usarse como **terminal remota real** de un agente de IA (tipo Claude Code / OpenCode), para no cargar el CPU del telefono.

## Que hace

- `.devcontainer/` define el entorno: Ubuntu 24.04, Node LTS, Python 3.12, Docker, `gh`, `tmux`, `ripgrep`, `uv`, `jq`, `ffmpeg`...
- `setup.sh` instala todo al crear el codespace; `start.sh` deja una sesion `tmux` llamada `agent` y una marca `/tmp/agent-ready` en cada arranque.
- `scripts/agent-shell.sh` es el puente local: crea/arranca el codespace y ejecuta comandos por SSH.

## Puesta en marcha (una sola vez, en el telefono)

```bash
# 1. Instalar gh y jq (Ubuntu)
sudo apt install gh jq

# 2. Login con el scope codespace
gh auth login            # o: gh auth refresh -h github.com -s codespace

# 3. Traer el script
gh repo clone harley654321/agent-terminal && cd agent-terminal
chmod +x scripts/agent-shell.sh

# 4. Crear y esperar el codespace
./scripts/agent-shell.sh up
```

## Uso por el agente

Dale una unica herramienta `bash` que llame a:

```bash
./scripts/agent-shell.sh exec "cd /workspaces/agent-terminal && pytest -x"
```

Devuelve stdout, stderr y el exit code del comando remoto. Para tareas largas: `./scripts/agent-shell.sh tmux` (la sesion sobrevive a desconexiones).

Variables opcionales: `AGENT_REPO`, `AGENT_MACHINE` (`standardLinux32gb` = 4 cores), `AGENT_IDLE_TIMEOUT`.

## Secretos

Guardalos en *Settings > Codespaces > Secrets* (p. ej. `ANTHROPIC_API_KEY`). Llegan como variables de entorno dentro del codespace; nunca los pongas en el repo.

## Limites

- Plan gratuito: horas/mes limitadas. Se suspende tras el idle-timeout; `up` lo reanuda.
- El agente tiene shell completa: usa tokens con los permisos minimos.
