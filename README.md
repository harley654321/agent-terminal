# agent-terminal

Convierte un **Codespace de GitHub** en la **terminal remota real** de tu agente de IA (tipo Claude Code / OpenCode). El agente ejecuta sus comandos en una VM Ubuntu en la nube, con CPU y red rapidas, en vez de usar tu telefono o PC.

```
[App del agente] --HTTPS + token--> https://<codespace>-8000.app.github.dev/mcp --> [Codespace: Ubuntu 24.04]
```

La app del agente solo necesita **URL + un header** (MCP "Streamable HTTP"). No se instala nada en tu dispositivo.

**Herramientas que recibe el agente:**

| Herramienta | Que hace |
|---|---|
| `terminal_exec` | Ejecuta un comando bash. Devuelve `exit_code`, `stdout` y `stderr`. Admite `cwd` y `timeout_seconds` |
| `terminal_read_file` | Lee un archivo de texto del Codespace |
| `terminal_write_file` | Escribe o agrega (`append`) un archivo; crea las carpetas |

> Verificado de punta a punta: app del agente -> URL publica -> Codespace -> comando ejecutado.

---

## Que necesitas

- Una cuenta de GitHub con acceso a Codespaces (el plan gratuito incluye horas al mes, ver [Cuota](#cuota-y-costos)).
- Una app de agente que permita agregar un servidor MCP por **URL** con **headers personalizados** (transporte *Streamable HTTP*).

---

## Puesta en marcha desde cero (otra cuenta)

Hazlo en este orden. Total: unos 10 minutos.

### Paso 1. Copia el repo a tu cuenta

En la pagina de este repo pulsa **Fork** (arriba a la derecha) y luego **Create fork**. El nombre del repo puede ser cualquiera.

### Paso 2. Genera un token secreto

Este token es la **unica proteccion** de tu terminal: quien lo tenga controla el Codespace. Debe ser largo y aleatorio (minimo 24 caracteres, sin espacios ni comillas). Elige una forma:

```bash
openssl rand -hex 32
```

o, si no tienes `openssl`:

```bash
python3 -c "import secrets; print(secrets.token_hex(32))"
```

(O usa el generador de contrasenas de tu gestor, con 40+ letras y numeros.) Copia el resultado y guardalo: lo usaras dos veces (paso 3 y paso 7).

### Paso 3. Guarda el token como secreto de Codespaces

**Hazlo ANTES de crear el Codespace.**

1. Abre https://github.com/settings/codespaces
2. En *Codespaces secrets* pulsa **New secret**.
3. **Name:** `MCP_TOKEN` (exactamente asi, en mayusculas).
4. **Value:** pega el token del paso 2.
5. **Repository access:** elige *Selected repositories* y marca **tu fork**.
6. **Add secret**.

### Paso 4. Crea el Codespace

1. En tu fork pulsa el boton verde **Code** > pestana **Codespaces** > **Create codespace on main**.
2. Espera 2 a 5 minutos mientras construye el contenedor. Al terminar se abre un VS Code en el navegador.
3. Si prefieres elegir la maquina: boton **...** > *New with options* > tipo **2-core** (gasta menos cuota).

### Paso 5. Comprueba que el servidor esta vivo

En el VS Code del Codespace abre una terminal (menu de las tres lineas > Terminal > New Terminal) y ejecuta:

```bash
curl -s localhost:8000/health
```

Debe responder exactamente:

```json
{"status":"ok"}
```

Si no responde, mira [Solucion de problemas](#solucion-de-problemas) (casi siempre es el secreto `MCP_TOKEN`).

### Paso 6. Haz publico el puerto 8000

Un puerto privado exige el `GITHUB_TOKEN` del Codespace, que **cambia en cada reinicio**, asi que no sirve como header fijo. Por eso el puerto va publico y la proteccion es tu `MCP_TOKEN`.

1. En VS Code abre la pestana **Ports** (panel inferior, junto a Terminal).
2. Busca la fila del puerto **8000** (si no esta: *Forward a Port* y escribe `8000`).
3. Clic derecho (o mantener pulsado) sobre la fila > **Port Visibility** > **Public**.
4. Copia la **Forwarded Address**. Tiene este formato:

   ```
   https://NOMBRE-DEL-CODESPACE-8000.app.github.dev
   ```

Alternativa por comando, desde la terminal del Codespace: `gh codespace ports visibility 8000:public -c $CODESPACE_NAME` (si falla por permisos, usa el metodo de la pestana Ports).

Prueba que es accesible desde fuera (en tu PC o telefono):

```bash
curl -s https://NOMBRE-DEL-CODESPACE-8000.app.github.dev/health
```

### Paso 7. Conecta la app del agente

En la app, ve a la seccion de servidores MCP y crea uno **nuevo** con estos valores:

| Campo | Valor |
|---|---|
| Name | `Codespace Terminal` |
| Transport Type | **Streamable HTTP** (no SSE) |
| Server URL | La URL del paso 6 **mas `/mcp` al final**: `https://NOMBRE-DEL-CODESPACE-8000.app.github.dev/mcp` |
| Header Name | `Authorization` |
| Header Value | `Bearer TU_TOKEN` (la palabra `Bearer`, un espacio y el token del paso 2) |

Guarda. Si la app tiene aprobacion por herramienta (*Needs approval*), aprueba las tres: `terminal_exec`, `terminal_read_file`, `terminal_write_file`.

### Paso 8. Prueba

Pidele al agente: *"Ejecuta terminal_exec con command=`echo hola && uname -a`"*. Debe devolver `hola` y la informacion de un Linux x86_64.

Tambien puedes probar el servidor con curl, sin la app:

```bash
curl -s -X POST 'https://NOMBRE-DEL-CODESPACE-8000.app.github.dev/mcp' \
  -H 'Authorization: Bearer TU_TOKEN' \
  -H 'Content-Type: application/json' \
  -d '{"jsonrpc":"2.0","id":1,"method":"tools/list"}'
```

### Paso 9. Dile al agente que lo use

Agrega esto a su prompt de sistema o instrucciones:

> Para cualquier trabajo de shell (instalar, compilar, clonar, descargar, ejecutar tests) usa SIEMPRE las herramientas `terminal_*`; corren en un Codespace con red rapida. No uses tu terminal local salvo que el Codespace falle. Para procesos largos o en segundo plano redirige la salida: `setsid nohup CMD > /tmp/job.log 2>&1 &` y lee el log despues.

---

## Uso diario

El Codespace **no se enciende solo**. El flujo es:

1. **Encender:** entra a https://github.com/codespaces, pulsa los tres puntos del Codespace > **Open in browser** (o abrelo desde tu fork > Code > Codespaces). El servidor MCP arranca solo al iniciar.
2. **Revisar el puerto:** pestana **Ports** > el 8000 debe seguir en *Public*. Si volvio a *Private*, repite el paso 6. La URL no cambia mientras el Codespace exista.
3. **Usar:** ya puedes cerrar el navegador; el Codespace sigue corriendo en los servidores de GitHub. Trabaja con el agente.
4. **Apagar al terminar:** https://github.com/codespaces > tres puntos > **Stop codespace**. Cerrar la pestana **no** lo apaga: seguiria gastando horas hasta el idle timeout.

**Idle timeout:** el Codespace se suspende solo tras un rato sin actividad (30 min por defecto). Puedes cambiarlo en https://github.com/settings/codespaces > *Default idle timeout*. Suspendido, la URL no responde hasta que lo vuelvas a abrir.

Todo lo que instales dentro (paquetes, repos clonados, `node_modules`) **persiste** mientras el Codespace exista, aunque se suspenda.

---

## Solucion de problemas

| Sintoma | Causa probable | Solucion |
|---|---|---|
| `curl localhost:8000/health` no responde | El servidor no arranco: falta `MCP_TOKEN` | Mira `cat /tmp/mcp-server.log`. Si dice que no esta definido, revisa el paso 3 (nombre exacto y que el secreto incluya tu fork) y reinicia el Codespace (Stop y volver a abrir). Parche rapido: `export MCP_TOKEN="tu-token" && bash .devcontainer/start.sh` |
| Cambie el secreto y no hace efecto | Los secretos se leen al iniciar | Stop codespace y volver a abrirlo |
| La app da **401** | Token distinto o header mal escrito | El valor debe ser `Bearer ` + token, igual al secreto. Sin comillas ni saltos de linea |
| La app da **404** | Falta `/mcp` al final de la URL | Usa `https://...app.github.dev/mcp` |
| La app no conecta o da 502/timeout | Codespace apagado o puerto en *Private* | Enciendelo (ver *Uso diario*) y pon el puerto 8000 en *Public* |
| El Codespace abre en **modo recuperacion** | Fallo la configuracion del contenedor | Paleta de comandos > *Codespaces: View Creation Log*; luego *Codespaces: Full Rebuild Container*. O borra el Codespace y crea otro |
| Un comando largo se corta | `terminal_exec` espera 120 s por defecto | Sube `timeout_seconds` (maximo 3600) o ejecutalo en segundo plano con `setsid nohup ... > /tmp/job.log 2>&1 &` |
| `terminal_exec` se queda colgado con un `&` | El proceso en segundo plano retiene la salida | Redirige siempre stdout y stderr a un archivo |
| Falla instalar algo en `setup.sh` | Un paquete no se pudo descargar | No rompe el Codespace; revisa `/tmp/agent-setup.log` e instalalo a mano |

---

## Cuota y costos

Segun la [documentacion de GitHub](https://docs.github.com/en/billing/managing-billing-for-your-products/managing-billing-for-github-codespaces/about-billing-for-github-codespaces), las cuentas personales incluyen al mes **120 horas de computo (plan Free)** o **180 (plan Pro)**, mas almacenamiento. El consumo es proporcional al numero de nucleos: una maquina de 2 nucleos gasta menos que una de 4. Sin metodo de pago registrado, GitHub bloquea el uso al agotar la cuota y no cobra; avisa por correo al 90% y al 100%. Revisa tu consumo en *Settings > Billing and plans*.

Para ahorrar horas: usa 2 nucleos y apaga el Codespace al terminar.

---

## Seguridad

- Quien tenga `MCP_TOKEN` y la URL tiene **shell completa** en el Codespace. Usa un token aleatorio largo, no lo pegues en chats ni lo subas al repo.
- Para rotarlo: genera uno nuevo, actualiza el secreto `MCP_TOKEN`, reinicia el Codespace y cambia el header en la app.
- El servidor compara el token en tiempo constante, responde 1 s mas lento a cada intento fallido y **se niega a arrancar** sin token (nunca queda una shell abierta).
- El Codespace tiene tus secretos de Codespaces como variables de entorno y el agente puede leerlos: no guardes ahi nada que el agente no deba ver.
- Si el fork es publico, no subas nada sensible.

---

## Personalizar

- **Herramientas del Codespace:** edita `.devcontainer/setup.sh` (paquetes `apt`, `uv`, y una linea comentada para instalar un agente CLI). Cada paso se reintenta y, si falla, no rompe el entorno.
- **Maquina:** al crear el Codespace elige 2 o 4 nucleos.
- **Puerto del servidor:** variable `MCP_PORT` (por defecto 8000); si lo cambias, actualiza `forwardPorts` en `.devcontainer/devcontainer.json`.

---

## Estructura del repo

| Ruta | Para que sirve |
|---|---|
| `.devcontainer/devcontainer.json` | Imagen Ubuntu 24.04, Node LTS, `gh` y reenvio del puerto 8000 |
| `.devcontainer/setup.sh` | Instala herramientas al crear el Codespace (tolerante a fallos) |
| `.devcontainer/start.sh` | En cada arranque: sesion `tmux` y servidor MCP (si hay `MCP_TOKEN`) |
| `mcp/terminal_http_server.py` | Servidor MCP HTTP, solo `python3`. **Es el que usa la app** |
| `mcp/codespace_terminal.py` | Variante stdio (opcional, ver abajo) |
| `scripts/agent-shell.sh` | Control manual por linea de comandos (opcional) |
| `scripts/bootstrap-agent-sandbox.sh` | Prepara el entorno para la variante stdio (opcional) |

---

## Opcional: variante stdio y scripts manuales

Solo para agentes que aceptan lanzar un comando local como servidor MCP (config tipo `mcpServers` con `command`). Corre fuera del Codespace y entra por `gh codespace ssh`. Requiere `gh`, `ssh`, `python3` y un `GH_TOKEN` (PAT clasico con scope `codespace`) donde corre el agente.

**Importante:** estos archivos traen como repo por defecto `harley654321/agent-terminal`. En otra cuenta define siempre tu repo:

```bash
export AGENT_REPO="TU-USUARIO/agent-terminal"
export GH_TOKEN="ghp_..."
bash scripts/bootstrap-agent-sandbox.sh
```

Config del agente:

```json
{
  "mcpServers": {
    "codespace-terminal": {
      "command": "python3",
      "args": ["/ruta/a/agent-terminal/mcp/codespace_terminal.py"],
      "env": { "GH_TOKEN": "ghp_...", "AGENT_REPO": "TU-USUARIO/agent-terminal" }
    }
  }
}
```

Control manual: `./scripts/agent-shell.sh up | exec "cmd" | tmux | logs | recreate | status | stop | delete`.

**Hacer publico el puerto automaticamente (opcional, sin probar):** guarda un PAT con scope `codespace` como secreto de Codespaces `GH_PAT`; `start.sh` intentara fijar el puerto 8000 como publico en cada arranque. Si no funciona, usa el paso 6.
