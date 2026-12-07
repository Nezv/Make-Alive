"""The Make Alive MCP server: lets Claude work in an OPEN Blender and an OPEN Unreal editor, no restart per try.
Python 3 standard library only (it speaks MCP's JSON-RPC over stdin/stdout itself). Nothing here downloads anything or
opens a port: it only connects out to 127.0.0.1, to the two bridges that run inside the editors (blender_bridge.py,
unreal_bridge.py), and only with the secret token in %LOCALAPPDATA%/MakeAlive/mcp_token.

  python tools/mcp/ma_mcp.py --init     make the secret token (once)
  python tools/mcp/ma_mcp.py --test     check which editors are open and answering
  (Claude starts it itself through .mcp.json: no argument = serve over stdio)

Tools: blender_exec(code), unreal_exec(code), bridges_status().  Code runs in the editor's own Python, in a namespace that
persists between calls (Blender: bpy; Unreal: unreal). The last expression's value is returned, plus anything printed."""
import json
import os
import secrets
import socket
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bridge_core  # noqa: E402

PORTS = {"blender": 47601, "unreal": 47602}
TIMEOUT = {"blender": 120.0, "unreal": 300.0}


def ask(app, code):
    try:
        s = socket.create_connection((bridge_core.HOST, PORTS[app]), timeout=3)
    except OSError:
        return {"ok": False, "err": "No %s is open with the bridge running (nothing listens on 127.0.0.1:%d). "
                                    "Start it: see tools/mcp/README.md." % (app, PORTS[app])}
    try:
        s.settimeout(TIMEOUT[app])
        s.sendall((json.dumps({"token": bridge_core.read_token(), "code": code}) + "\n").encode())
        buf = b""
        while b"\n" not in buf:
            chunk = s.recv(65536)
            if not chunk:
                break
            buf += chunk
        return json.loads(buf.decode()) if buf else {"ok": False, "err": "no answer"}
    except socket.timeout:
        return {"ok": False, "err": "%s did not answer in %d s (is it busy or showing a dialog?)" % (app, TIMEOUT[app])}
    except OSError as e:
        return {"ok": False, "err": str(e)}
    finally:
        s.close()


def render(r):
    parts = []
    if r.get("out"):
        parts.append(r["out"].rstrip())
    if r.get("result") is not None:
        parts.append("=> " + r["result"])
    if not r.get("ok"):
        parts.append("ERROR: " + str(r.get("err", "")).rstrip())
    return "\n".join(parts) or "(no output)", not r.get("ok")


TOOLS = [
    {"name": "blender_exec", "description": "Run Python in the OPEN Blender (bpy available; variables persist between calls). Returns printed text and the value of the last expression.",
     "inputSchema": {"type": "object", "properties": {"code": {"type": "string"}}, "required": ["code"]}},
    {"name": "unreal_exec", "description": "Run Python in the OPEN Unreal editor (the `unreal` module is available; variables persist between calls). Runs on the editor's main thread. Returns printed text and the value of the last expression.",
     "inputSchema": {"type": "object", "properties": {"code": {"type": "string"}}, "required": ["code"]}},
    {"name": "bridges_status", "description": "Which editors are open and answering.",
     "inputSchema": {"type": "object", "properties": {}}},
]


def status():
    lines = []
    for app in PORTS:
        r = ask(app, "'ok'")
        lines.append("%s: %s" % (app, "open and answering" if r.get("ok") else r.get("err")))
    return "\n".join(lines)


def call(name, args):
    if name == "blender_exec":
        return render(ask("blender", args.get("code", "")))
    if name == "unreal_exec":
        return render(ask("unreal", args.get("code", "")))
    if name == "bridges_status":
        return status(), False
    return "unknown tool " + name, True


def serve():
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except ValueError:
            continue
        mid, method = msg.get("id"), msg.get("method")
        if mid is None:
            continue   # a notification (initialized, cancelled): no answer
        if method == "initialize":
            res = {"protocolVersion": (msg.get("params") or {}).get("protocolVersion", "2025-06-18"),
                   "capabilities": {"tools": {}}, "serverInfo": {"name": "make-alive", "version": "1.0"}}
        elif method == "tools/list":
            res = {"tools": TOOLS}
        elif method == "tools/call":
            p = msg.get("params") or {}
            text, is_err = call(p.get("name", ""), p.get("arguments") or {})
            res = {"content": [{"type": "text", "text": text}], "isError": is_err}
        elif method == "ping":
            res = {}
        else:
            sys.stdout.write(json.dumps({"jsonrpc": "2.0", "id": mid, "error": {"code": -32601, "message": "no such method"}}) + "\n")
            sys.stdout.flush()
            continue
        sys.stdout.write(json.dumps({"jsonrpc": "2.0", "id": mid, "result": res}) + "\n")
        sys.stdout.flush()


if __name__ == "__main__":
    if "--init" in sys.argv:
        f = bridge_core.TOKEN_FILE
        f.parent.mkdir(parents=True, exist_ok=True)
        if f.exists():
            print("token already exists:", f)
        else:
            f.write_text(secrets.token_hex(24))
            print("token made:", f)
    elif "--test" in sys.argv:
        print(status())
    else:
        serve()
