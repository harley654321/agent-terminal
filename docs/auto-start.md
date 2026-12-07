# Encender el Codespace desde el agente

El MCP de GitHub **no tiene herramientas de Codespaces**, y poner un token con scope `codespace` en su header no las crea. Lo que si tiene es el grupo `actions`, con `actions_run_trigger` (metodo `run_workflow`). Asi que el agente dispara el workflow `codespace`, y el workflow (que si tiene el token) enciende el Codespace.

```
Agente --MCP de GitHub (actions_run_trigger)--> workflow "codespace" --gh con CODESPACE_PAT--> Codespace encendido
Agente --Codespace Terminal (terminal_*)-----> shell real
```

## Configuracion (una vez)

1. **Crear un PAT clasico** con scope `codespace`: GitHub > Settings > Developer settings > Personal access tokens > Tokens (classic).
2. **Guardarlo como secreto de Actions** del repo (no de Codespaces): repo > Settings > Secrets and variables > **Actions** > New repository secret, nombre `CODESPACE_PAT`.
3. **Probar a mano:** pestana Actions > `codespace` > Run workflow > `start`. Al final debe imprimir `LISTO: https://...-8000.app.github.dev/mcp`.
4. **Activar Actions en el MCP de GitHub:** en el header `X-MCP-Toolsets` de tu app agrega `actions` a la lista que ya tienes. El token de ese MCP necesita scope `repo` para disparar workflows.
5. **Instruccion para el agente:**
   > Si las herramientas `terminal_*` fallan o no responden, ejecuta el workflow `codespace.yml` en `harley654321/agent-terminal` (ref `main`, input `action=start`) con la herramienta de Actions, espera a que termine con exito (1-3 min) y vuelve a intentar. Cuando termines una tarea larga, ejecuta el mismo workflow con `action=stop`.

## Que hace el workflow

- `start`: crea el Codespace si no existe, o lo inicia; espera el estado `Available`, hace publico el puerto 8000 y comprueba `/health`. Falla con un mensaje claro si algo no esta listo.
- `stop`: lo detiene (deja de gastar horas).
- `status`: lista el Codespace y su estado.

## Ojo

- **No pongas el scope `codespace` en el token del MCP de GitHub:** no le da herramientas y ensancha lo que un token filtrado podria hacer. El PAT con `codespace` vive solo como secreto de Actions.
- El workflow solo lo puede ejecutar quien tenga permiso de escritura en el repo.
- Si `/health` no responde tras el inicio, lo mas probable es que falte el secreto de Codespaces `MCP_TOKEN` (sin el, el servidor no arranca).
- Un Codespace nuevo creado por el workflow tarda mas (construye el contenedor). Si falla por tiempo, vuelve a ejecutarlo.
