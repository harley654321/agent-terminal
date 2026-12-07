#!/usr/bin/env python3
"""Servidor MCP (Streamable HTTP, sin dependencias) que corre DENTRO del Codespace.

Le da al agente una terminal real: ejecutar comandos y leer/escribir archivos en el Codespace.
Pensado para apps que solo aceptan MCP por URL + headers (sin stdio).

Seguridad: exige SIEMPRE un token Bearer (variable MCP_TOKEN). Sin token no arranca.
Quien tenga ese token tiene shell completa en el Codespace: usa uno largo y aleatorio.
"""
import hmac
import json
import os
import signal
import subprocess
import sys
import time
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

TOKEN = os.environ.get("MCP_TOKEN", "")
HOST = os.environ.get("MCP_HOST", "127.0.0.1")
PORT = int(os.environ.get("MCP_PORT", "8000"))
WORKDIR = os.environ.get("AGENT_HOME") or os.path.expanduser("~")
MAX_OUT = 100_000
MAX_BODY = 8_000_000
DEFAULT_TIMEOUT = 120
MAX_TIMEOUT = 3600


def clip(s):
    if len(s) <= MAX_OUT:
        return s
    return s[:20_000] + f"\n...[recortados {len(s) - MAX_OUT} caracteres]...\n" + s[-80_000:]


def run_local(cmd, cwd=None, timeout=DEFAULT_TIMEOUT):
    p = subprocess.Popen(
        ["bash", "-lc", cmd], cwd=os.path.expanduser(cwd) if cwd else WORKDIR,
        stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        text=True, errors="replace", start_new_session=True)
    try:
        out, err = p.communicate(timeout=timeout)
        return p.returncode, out, err
    except subprocess.TimeoutExpired:
        try:
            os.killpg(p.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        out, err = p.communicate()
        return 124, out, err + f"\n[timeout tras {timeout}s: proceso terminado]"


# ---------------------------------------------------------------- tools
def t_exec(a):
    timeout = max(1, min(int(a.get("timeout_seconds", DEFAULT_TIMEOUT)), MAX_TIMEOUT))
    if a.get("cwd") and not os.path.isdir(os.path.expanduser(a["cwd"])):
        return f"cwd no existe: {a['cwd']}", True
    rc, out, err = run_local(a["command"], a.get("cwd"), timeout)
    return f"exit_code: {rc}\n--- stdout ---\n{clip(out)}\n--- stderr ---\n{clip(err)}", False


def t_read(a):
    path = os.path.expanduser(a["path"])
    mb = int(a.get("max_bytes", 200_000))
    try:
        with open(path, "rb") as f:
            return f.read(mb).decode("utf-8", "replace"), False
    except OSError as e:
        return f"error: {e}", True


def t_write(a):
    path = os.path.expanduser(a["path"])
    try:
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        data = a["content"].encode()
        with open(path, "ab" if a.get("append") else "wb") as f:
            f.write(data)
        return f"escrito: {a['path']} ({len(data)} bytes)", False
    except OSError as e:
        return f"error: {e}", True


def schema(props, required=()):
    return {"type": "object", "properties": props, "required": list(required)}


S = {"type": "string"}
TOOLS = {
    "terminal_exec": (t_exec,
        "Ejecuta un comando bash en la terminal real del Codespace (Ubuntu con red rapida, herramientas ya instaladas). "
        "Usala para TODO el trabajo de shell: instalar, compilar, git clone, curl, tests. "
        "Devuelve exit_code, stdout y stderr. Los procesos largos o en segundo plano deben redirigir su salida: "
        "'setsid nohup cmd > /tmp/job.log 2>&1 &' y luego leer el log.",
        schema({"command": S, "cwd": S, "timeout_seconds": {"type": "integer"}}, ["command"])),
    "terminal_read_file": (t_read, "Lee un archivo de texto del Codespace.",
        schema({"path": S, "max_bytes": {"type": "integer"}}, ["path"])),
    "terminal_write_file": (t_write, "Escribe (o agrega con append) un archivo de texto en el Codespace; crea carpetas.",
        schema({"path": S, "content": S, "append": {"type": "boolean"}}, ["path", "content"])),
}


# ---------------------------------------------------------------- JSON-RPC
def handle(req):
    """Devuelve la respuesta JSON-RPC, o None si era una notificacion."""
    if not isinstance(req, dict):
        return {"jsonrpc": "2.0", "id": None, "error": {"code": -32600, "message": "peticion invalida"}}
    method, id_, params = req.get("method"), req.get("id"), req.get("params") or {}
    if method is None or id_ is None:
        return None
    if method == "initialize":
        result = {"protocolVersion": params.get("protocolVersion", "2025-03-26"),
                  "capabilities": {"tools": {}},
                  "serverInfo": {"name": "codespace-terminal", "version": "2.0.0"}}
    elif method == "ping":
        result = {}
    elif method == "tools/list":
        result = {"tools": [{"name": n, "description": d, "inputSchema": s} for n, (_f, d, s) in TOOLS.items()]}
    elif method == "tools/call":
        name, args = params.get("name"), params.get("arguments") or {}
        if name not in TOOLS:
            return {"jsonrpc": "2.0", "id": id_, "error": {"code": -32602, "message": f"tool desconocida: {name}"}}
        try:
            text, is_err = TOOLS[name][0](args)
        except Exception as e:  # noqa: BLE001
            text, is_err = f"{type(e).__name__}: {e}", True
        result = {"content": [{"type": "text", "text": text}], "isError": is_err}
    else:
        return {"jsonrpc": "2.0", "id": id_, "error": {"code": -32601, "message": f"metodo no soportado: {method}"}}
    return {"jsonrpc": "2.0", "id": id_, "result": result}


# ---------------------------------------------------------------- HTTP
class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server_version = "codespace-terminal"

    def log_message(self, fmt, *args):
        sys.stderr.write("%s %s\n" % (self.address_string(), fmt % args))

    def _send(self, code, body=b"", ctype="application/json", extra=None):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        if body:
            self.wfile.write(body)

    def _authorized(self):
        auth = self.headers.get("Authorization", "")
        scheme, _, value = auth.partition(" ")
        ok = scheme.lower() == "bearer" and hmac.compare_digest(value.strip().encode(), TOKEN.encode())
        if not ok:
            time.sleep(1)  # frena fuerza bruta
            self._send(401, b'{"error":"unauthorized"}', extra={"WWW-Authenticate": "Bearer"})
        return ok

    def _is_mcp(self):
        return self.path.split("?")[0].rstrip("/") == "/mcp"

    def do_GET(self):
        if self.path.split("?")[0] == "/health":
            return self._send(200, b'{"status":"ok"}')
        if self._is_mcp():
            if not self._authorized():
                return
            return self._send(405, b'{"error":"use POST"}', extra={"Allow": "POST"})
        self._send(404, b'{"error":"not found"}')

    def do_DELETE(self):
        if self._is_mcp() and self._authorized():
            self._send(200, b"{}")
        elif not self._is_mcp():
            self._send(404, b'{"error":"not found"}')

    def do_POST(self):
        if not self._is_mcp():
            return self._send(404, b'{"error":"not found"}')
        if not self._authorized():
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            length = 0
        if length <= 0 or length > MAX_BODY:
            return self._send(413 if length > MAX_BODY else 400, b'{"error":"cuerpo invalido"}')
        try:
            payload = json.loads(self.rfile.read(length))
        except ValueError:
            return self._send(400, b'{"jsonrpc":"2.0","id":null,"error":{"code":-32700,"message":"JSON invalido"}}')
        is_batch = isinstance(payload, list)
        responses = [r for r in (handle(x) for x in (payload if is_batch else [payload])) if r is not None]
        if not responses:
            return self._send(202)
        body = json.dumps(responses if is_batch else responses[0]).encode()
        extra = {}
        if not is_batch and isinstance(payload, dict) and payload.get("method") == "initialize":
            extra["Mcp-Session-Id"] = uuid.uuid4().hex
        self._send(200, body, extra=extra)


def main():
    if len(TOKEN) < 24:
        sys.stderr.write("MCP_TOKEN no definido o demasiado corto (minimo 24 caracteres). "
                         "No se inicia el servidor. Genera uno con: openssl rand -hex 32\n")
        sys.exit(2)
    srv = ThreadingHTTPServer((HOST, PORT), Handler)
    srv.daemon_threads = True
    sys.stderr.write(f"MCP terminal escuchando en {HOST}:{PORT} (workdir {WORKDIR})\n")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
