# agent-terminal

Codespace de GitHub configurado como **terminal remota real** para un agente de IA (tipo Claude Code / OpenCode), para no cargar el CPU del telefono.

```
[App del agente]  --HTTPS + Bearer-->  https://<codespace>-8000.app.github.dev/mcp  -->  [Codespace: Ubuntu 24.04, red rapida]
```

La app solo necesita **URL + headers** (Streamable HTTP). No hay que instalar nada en el telefono.

## Que hay en el repo

| Ruta | Para que sirve |
|---|---|
| `.devcontainer/` | Entorno del Codespace (Ubuntu 24.04, Node, gh, tmux, ripgrep, uv...). `start.sh` arranca el servidor MCP en cada inicio |
| `mcp/terminal_http_server.py` | **Servidor MCP HTTP** (solo python3). Corre dentro del Codespace |
| `mcp/codespace_terminal.py` | Variante stdio (corre fuera y entra por `gh codespace ssh`) para agentes que si aceptan comandos locales |
| `scripts/agent-shell.sh` | Control manual por linea de comandos (`up`, `exec`, `tmux`, `logs`, `recreate`) |
| `scripts/bootstrap-agent-sandbox.sh` | Solo para la variante stdio |

## Puesta en marcha

### 1. Secreto del servidor (una vez)

Genera un token largo y aleatorio (p. ej. `openssl rand -hex 32`) y guardalo en **GitHub > Settings > Codespaces > Secrets** con el nombre `MCP_TOKEN`, con acceso a este repo. Sin este secreto el servidor **no arranca**.

### 2. Arrancar en el Codespace

En la terminal del Codespace:

```bash
git pull
export MCP_TOKEN="el-mismo-token"      # solo para probar sin reiniciar
bash .devcontainer/start.sh
curl -s localhost:8000/health          # {"status":"ok"}
```

A partir de ahi, en cada arranque del Codespace (con el secreto ya guardado) se inicia solo.

### 3. Hacer publico el puerto 8000

Un puerto privado exige el `GITHUB_TOKEN` del Codespace, que **cambia en cada reinicio**, asi que no sirve como header fijo. La proteccion es el `MCP_TOKEN` del servidor.

- Pestana **Ports** > clic derecho en el puerto 8000 > **Port Visibility > Public**, o
- `gh codespace ports visibility 8000:public -c NOMBRE`.
- Automatico (opcional): guarda un PAT con scope `codespace` como secreto `GH_PAT`; `start.sh` lo intenta en cada arranque. Si tras un reinicio el puerto vuelve a privado, repite el paso manual.

Copia la URL del puerto (columna *Forwarded Address*).

### 4. Configurar la app

| Campo | Valor |
|---|---|
| Name | `Codespace Terminal` |
| Transport Type | **Streamable HTTP** |
| Server URL | `https://<codespace>-8000.app.github.dev/mcp` |
| Header | `Authorization` = `Bearer <MCP_TOKEN>` |

Usa un servidor **nuevo**; no modifiques el de GitHub (ese no da acceso a shell).

Prueba rapida: `curl -s -X POST URL/mcp -H "Authorization: Bearer TOKEN" -H "Content-Type: application/json" -d '{"jsonrpc":"2.0","id":1,"method":"tools/list"}'`

### 5. Instruccion para el agente (system prompt)

> Para cualquier trabajo de shell (instalar, compilar, clonar, descargar, tests) usa SIEMPRE las herramientas `terminal_*`; corren en un Codespace con red rapida. No uses tu terminal local salvo que falle el Codespace.

## Herramientas

`terminal_exec` (command, cwd, timeout_seconds) · `terminal_read_file` · `terminal_write_file`

`terminal_exec` devuelve `exit_code`, `stdout` y `stderr`; al vencer el timeout mata el proceso. Procesos largos o en segundo plano: `setsid nohup cmd > /tmp/job.log 2>&1 &` y leer el log (o la sesion `tmux` llamada `agent`). Para mover archivos grandes, que el propio Codespace los descargue (`curl`, `git clone`, `gh`).

## Seguridad

- Quien tenga `MCP_TOKEN` tiene **shell completa** en el Codespace. Token de 32+ bytes aleatorios, nunca en el repo, y rotalo si se filtra (cambia el secreto y reinicia).
- El servidor compara el token en tiempo constante y responde 1 s mas lento a cada intento fallido.
- El Codespace tiene tus secretos de Codespaces como variables de entorno: no guardes ahi nada que el agente no deba ver.
- Este repo es publico: no agregues nada sensible.

## Limites

- Plan gratuito: horas/mes limitadas. El Codespace se suspende por inactividad (ajustable en *Settings > Codespaces > Default idle timeout*, maximo 240 min). Suspendido, la URL no responde hasta que lo reanudes (no lo he comprobado: puede o no despertarlo).
- Todo lo instalado en el Codespace persiste mientras exista, aunque se suspenda.

## Variante stdio / uso manual

Si tu agente acepta comandos locales (`mcpServers` con `command`), `mcp/codespace_terminal.py` hace lo mismo entrando por `gh codespace ssh` (requiere `gh`, `ssh` y `GH_TOKEN` con scope `codespace` donde corre el agente; ver `scripts/bootstrap-agent-sandbox.sh`). Control manual: `./scripts/agent-shell.sh up | exec "cmd" | tmux | logs | recreate`.
