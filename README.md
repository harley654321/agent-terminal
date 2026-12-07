# agent-terminal

Codespace de GitHub configurado como **terminal remota real** para un agente de IA (tipo Claude Code / OpenCode), para no cargar el CPU del telefono.

```
[Agente en tu telefono] --MCP stdio--> codespace_terminal.py --gh codespace ssh--> [Codespace: Ubuntu 24.04, red rapida]
```

## Que hay en el repo

| Ruta | Para que sirve |
|---|---|
| `.devcontainer/` | Entorno del Codespace: Ubuntu 24.04, Node LTS, `gh`; `setup.sh` instala tmux, ripgrep, uv, python3... de forma tolerante a fallos |
| `mcp/codespace_terminal.py` | **Servidor MCP** (sin dependencias, solo python3) que expone el Codespace como terminal |
| `scripts/bootstrap-agent-sandbox.sh` | Prepara el sandbox del agente (instala solo `gh`, `ssh`, `python3` si faltan) |
| `scripts/agent-shell.sh` | Alternativa manual por linea de comandos (`up`, `exec`, `tmux`, `logs`, `recreate`...) |

## Conectar el agente (una sola vez)

1. **Token:** crea un PAT en GitHub con scope `codespace` (clasico) o, si es fine-grained, permiso *Codespaces: read/write* sobre este repo. Exportalo como `GH_TOKEN` en el sandbox del agente. No lo subas al repo.
2. **Bootstrap** en el sandbox del agente:
   ```bash
   gh repo clone harley654321/agent-terminal && cd agent-terminal   # o git clone
   bash scripts/bootstrap-agent-sandbox.sh
   ```
3. **Registrar el servidor MCP** en la config de tu agente (formato estandar `mcpServers`):
   ```json
   {
     "mcpServers": {
       "codespace-terminal": {
         "command": "python3",
         "args": ["/ruta/a/agent-terminal/mcp/codespace_terminal.py"],
         "env": {
           "GH_TOKEN": "ghp_...",
           "AGENT_REPO": "harley654321/agent-terminal"
         }
       }
     }
   }
   ```
4. **Instruccion para el agente** (system prompt):
   > Para cualquier trabajo de shell (instalar, compilar, clonar, descargar, tests) usa SIEMPRE las herramientas `terminal_*`; corren en un Codespace con red rapida. No uses tu terminal local salvo que falle el Codespace. Si `terminal_exec` dice que no hay codespace, llama a `terminal_up`.

## Herramientas MCP

`terminal_exec` (comando, cwd, timeout) · `terminal_read_file` · `terminal_write_file` · `terminal_upload` · `terminal_download` · `terminal_up` · `terminal_status` · `terminal_stop`

`terminal_exec` devuelve `exit_code`, `stdout` y `stderr`. Para procesos largos: `nohup cmd > /tmp/job.log 2>&1 &` y leer el log, o usar la sesion `tmux` llamada `agent`.

## Que persiste y que no

- **Dentro del Codespace** todo persiste mientras exista (aunque se suspenda): paquetes, repos clonados, node_modules. No se reinstala nada al reanudar.
- **En el sandbox del agente** solo hace falta `gh` + `ssh` + `python3`. Si el sandbox se borra, vuelve a correr el bootstrap.

## Uso manual (sin MCP)

```bash
./scripts/agent-shell.sh up        # crear/reanudar y esperar
./scripts/agent-shell.sh exec "cd /workspaces/agent-terminal && ls"
./scripts/agent-shell.sh tmux      # sesion interactiva persistente
./scripts/agent-shell.sh logs      # log de creacion
./scripts/agent-shell.sh recreate  # borrar y crear de nuevo
```

Variables opcionales: `AGENT_REPO`, `AGENT_MACHINE` (`standardLinux32gb` = 4 cores), `AGENT_IDLE_TIMEOUT`, `AGENT_CS_NAME` (fijar un codespace concreto).

## Secretos y limites

- Las claves del agente (p. ej. `ANTHROPIC_API_KEY`) van en *Settings > Codespaces > Secrets*; llegan como variables de entorno dentro del Codespace. Nunca en el repo.
- Este repo es publico: no agregues nada sensible. Si lo haces privado, el token necesita acceso a el.
- Plan gratuito: horas/mes limitadas; el Codespace se suspende tras el idle-timeout y `terminal_up` lo reanuda.
- El agente tiene shell completa en el Codespace: usa tokens con los permisos minimos.
