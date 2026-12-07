#!/usr/bin/env python3
"""Servidor MCP (stdio, sin dependencias) que usa un GitHub Codespace como terminal remota del agente.

Requiere donde corre el agente: python3, gh (con GH_TOKEN con scope 'codespace') y openssh-client.
Todo el trabajo pesado (instalar, compilar, clonar, descargar) ocurre dentro del Codespace.
"""
import base64
import json
import os
import shlex
import subprocess
import sys
import time

REPO = os.environ.get("AGENT_REPO", "harley654321/agent-terminal")
TAG = os.environ.get("AGENT_CS_TAG", "agent-terminal")
FIXED_NAME = os.environ.get("AGENT_CS_NAME", "")
MACHINE = os.environ.get("AGENT_MACHINE", "basicLinux32gb")
IDLE = os.environ.get("AGENT_IDLE_TIMEOUT", "30m")
MAX_OUT = 100_000
SSH_OPTS = ["-o", "LogLevel=ERROR"]
_cache = {"name": FIXED_NAME or None}


def _txt(x):
    if x is None:
        return ""
    return x.decode("utf-8", "replace") if isinstance(x, bytes) else x


def run(cmd, stdin=None, timeout=60):
    try:
        p = subprocess.run(cmd, input=stdin, capture_output=True, text=True, timeout=timeout)
        return p.returncode, p.stdout, p.stderr
    except subprocess.TimeoutExpired as e:
        return 124, _txt(e.stdout), _txt(e.stderr) + f"\n[timeout tras {timeout}s]"
    except FileNotFoundError as e:
        return 127, "", f"No se encontro el binario '{e.filename}'. Instala gh y openssh-client."


def clip(s):
    if len(s) <= MAX_OUT:
        return s
    return s[:20_000] + f"\n...[recortados {len(s) - MAX_OUT} caracteres]...\n" + s[-80_000:]


def cs_name(refresh=False):
    if _cache["name"] and not refresh:
        return _cache["name"]
    rc, out, err = run(["gh", "codespace", "list", "-R", REPO, "--json", "name,displayName,state"])
    if rc != 0:
        raise RuntimeError(f"gh codespace list fallo: {err.strip() or out.strip()}")
    for c in json.loads(out or "[]"):
        if c.get("displayName") == TAG:
            _cache["name"] = c["name"]
            return c["name"]
    return None


def need_name():
    n = cs_name()
    if not n:
        raise RuntimeError("No hay codespace. Usa terminal_up primero.")
    return n


def ssh(name, remote_cmd, stdin=None, timeout=60):
    return run(["gh", "codespace", "ssh", "-c", name, "--", *SSH_OPTS, remote_cmd], stdin=stdin, timeout=timeout)


def rpath(p):
    """Cita una ruta remota, respetando ~ y ~/..."""
    if p == "~":
        return '"$HOME"'
    if p.startswith("~/"):
        return '"$HOME"' + shlex.quote(p[1:])
    return shlex.quote(p)


# ---------------------------------------------------------------- tools
def t_status(a):
    rc, out, err = run(["gh", "codespace", "list", "-R", REPO, "--json", "name,displayName,state,machineName"])
    return (out if rc == 0 else f"error: {err.strip()}"), rc != 0


def t_up(a):
    name = cs_name(refresh=True)
    if not name:
        rc, out, err = run(
            ["gh", "codespace", "create", "-R", REPO, "-m", MACHINE, "-d", TAG,
             "--idle-timeout", IDLE, "--default-permissions"], timeout=900)
        if rc != 0:
            return f"No se pudo crear el codespace: {err.strip() or out.strip()}", True
        name = out.strip().splitlines()[-1]
        _cache["name"] = name
    for _ in range(60):
        rc, _o, _e = ssh(name, "test -f /tmp/agent-ready", timeout=120)
        if rc == 0:
            return f"listo: {name}", False
        time.sleep(5)
    rc, out, err = run(["gh", "codespace", "logs", "-c", name], timeout=60)
    return "No quedo listo (posible modo recuperacion). Log:\n" + clip(out)[-4000:], True


def t_exec(a):
    name = need_name()
    cmd = a["command"]
    if a.get("cwd"):
        cmd = f"cd {rpath(a['cwd'])} || exit 1\n{cmd}"
    timeout = int(a.get("timeout_seconds", 120))
    payload = base64.b64encode(cmd.encode()).decode()
    rc, out, err = ssh(name, f"echo {payload} | base64 -d | bash -l", timeout=timeout + 30)
    text = f"exit_code: {rc}\n--- stdout ---\n{clip(out)}\n--- stderr ---\n{clip(err)}"
    return text, False


def t_read(a):
    name = need_name()
    mb = int(a.get("max_bytes", 200_000))
    rc, out, err = ssh(name, f"head -c {mb} {rpath(a['path'])} | base64 -w0", timeout=90)
    if rc != 0 or (err.strip() and not out.strip()):
        return f"error ({rc}): {err.strip()}", True
    return base64.b64decode(out.strip() or "").decode("utf-8", "replace"), False


def t_write(a):
    name = need_name()
    p = a["path"]
    op = ">>" if a.get("append") else ">"
    data = base64.b64encode(a["content"].encode()).decode()
    rc, out, err = ssh(name, f'mkdir -p "$(dirname {rpath(p)})" && base64 -d {op} {rpath(p)}', stdin=data, timeout=120)
    if rc != 0:
        return f"error ({rc}): {err.strip()}", True
    return f"escrito: {p} ({len(a['content'].encode())} bytes)", False


def t_upload(a):
    name = need_name()
    cmd = ["gh", "codespace", "cp", "-c", name] + (["-r"] if a.get("recursive") else []) + [a["local_path"], "remote:" + a["remote_path"]]
    rc, out, err = run(cmd, timeout=600)
    return (f"subido a {a['remote_path']}" if rc == 0 else f"error ({rc}): {err.strip()}"), rc != 0


def t_download(a):
    name = need_name()
    cmd = ["gh", "codespace", "cp", "-c", name] + (["-r"] if a.get("recursive") else []) + ["remote:" + a["remote_path"], a["local_path"]]
    rc, out, err = run(cmd, timeout=600)
    return (f"descargado a {a['local_path']}" if rc == 0 else f"error ({rc}): {err.strip()}"), rc != 0


def t_stop(a):
    name = need_name()
    rc, out, err = run(["gh", "codespace", "stop", "-c", name], timeout=120)
    return (f"detenido: {name}" if rc == 0 else f"error: {err.strip()}"), rc != 0


def schema(props, required=()):
    return {"type": "object", "properties": props, "required": list(required)}


S = {"type": "string"}
TOOLS = {
    "terminal_exec": (t_exec,
        "Ejecuta un comando bash en el Codespace (terminal real remota, Ubuntu con red rapida). "
        "Usala para TODO el trabajo de shell: instalar, compilar, git clone, curl, tests. "
        "Devuelve exit_code, stdout y stderr. Para procesos largos usa nohup o tmux (sesion 'agent') y consulta el log.",
        schema({"command": S, "cwd": S, "timeout_seconds": {"type": "integer"}}, ["command"])),
    "terminal_read_file": (t_read, "Lee un archivo de texto del Codespace.",
        schema({"path": S, "max_bytes": {"type": "integer"}}, ["path"])),
    "terminal_write_file": (t_write, "Escribe (o agrega con append) un archivo de texto en el Codespace; crea carpetas.",
        schema({"path": S, "content": S, "append": {"type": "boolean"}}, ["path", "content"])),
    "terminal_upload": (t_upload, "Copia un archivo local del agente al Codespace.",
        schema({"local_path": S, "remote_path": S, "recursive": {"type": "boolean"}}, ["local_path", "remote_path"])),
    "terminal_download": (t_download, "Copia un archivo del Codespace al equipo local del agente.",
        schema({"remote_path": S, "local_path": S, "recursive": {"type": "boolean"}}, ["remote_path", "local_path"])),
    "terminal_up": (t_up, "Crea el Codespace si no existe, lo reanuda si esta apagado y espera a que este listo.", schema({})),
    "terminal_status": (t_status, "Muestra el estado del Codespace.", schema({})),
    "terminal_stop": (t_stop, "Detiene el Codespace para ahorrar horas.", schema({})),
}


# ---------------------------------------------------------------- JSON-RPC
def send(msg):
    sys.stdout.write(json.dumps(msg) + "\n")
    sys.stdout.flush()


def main():
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
        except ValueError:
            continue
        method, id_, params = req.get("method"), req.get("id"), req.get("params") or {}
        if method == "initialize":
            send({"jsonrpc": "2.0", "id": id_, "result": {
                "protocolVersion": params.get("protocolVersion", "2024-11-05"),
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "codespace-terminal", "version": "1.0.0"}}})
        elif method == "ping":
            send({"jsonrpc": "2.0", "id": id_, "result": {}})
        elif method == "tools/list":
            tools = [{"name": n, "description": d, "inputSchema": s} for n, (_f, d, s) in TOOLS.items()]
            send({"jsonrpc": "2.0", "id": id_, "result": {"tools": tools}})
        elif method == "tools/call":
            name, args = params.get("name"), params.get("arguments") or {}
            if name not in TOOLS:
                send({"jsonrpc": "2.0", "id": id_, "error": {"code": -32602, "message": f"tool desconocida: {name}"}})
                continue
            try:
                text, is_err = TOOLS[name][0](args)
            except Exception as e:  # noqa: BLE001
                text, is_err = f"{type(e).__name__}: {e}", True
            send({"jsonrpc": "2.0", "id": id_, "result": {"content": [{"type": "text", "text": text}], "isError": is_err}})
        elif id_ is not None:
            send({"jsonrpc": "2.0", "id": id_, "error": {"code": -32601, "message": f"metodo no soportado: {method}"}})
        # notificaciones (sin id), p. ej. notifications/initialized: se ignoran


if __name__ == "__main__":
    main()
