r"""A tiny local command server for an open editor (Blender or Unreal). Python 3 standard library only.

It listens on 127.0.0.1 ONLY (never another address), takes one JSON line per request
    {"token": "<secret>", "code": "<python>"}
runs the code in the editor's own Python (in a namespace that persists between requests) and answers one JSON line
    {"ok": true/false, "out": "<printed text>", "result": "<repr of the last expression>", "err": "<traceback>"}
The token is a random secret in %LOCALAPPDATA%/MakeAlive/mcp_token (made by tools/mcp/ma_mcp.py --init); a request
without it is refused. The editor calls Server.poll() from its own timer or tick, so the code always runs on the
editor's main thread. Nothing is installed, downloaded or opened to the network."""
import ast
import contextlib
import io
import json
import os
import socket
import traceback
from pathlib import Path

HOST = "127.0.0.1"
TOKEN_FILE = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "MakeAlive" / "mcp_token"
MAX_LINE = 4_000_000


def read_token():
    return TOKEN_FILE.read_text().strip()


class Server:
    def __init__(self, port, namespace):
        self.port = port
        self.ns = namespace
        self.token = read_token()
        self.srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.srv.bind((HOST, port))          # 127.0.0.1 only
        self.srv.listen(4)
        self.srv.setblocking(False)
        self.clients = {}                    # socket -> bytes received so far

    def close(self):
        for c in list(self.clients):
            c.close()
        self.srv.close()

    def poll(self):
        """Call often (every 20 to 100 ms) from the editor's main thread. Never blocks."""
        try:
            while True:
                c, _ = self.srv.accept()
                c.setblocking(False)
                self.clients[c] = b""
        except (BlockingIOError, OSError):
            pass
        for c in list(self.clients):
            try:
                data = c.recv(65536)
                if data == b"":
                    c.close()
                    del self.clients[c]
                    continue
                self.clients[c] += data
            except (BlockingIOError, InterruptedError):
                pass
            except OSError:
                c.close()
                self.clients.pop(c, None)
                continue
            buf = self.clients.get(c, b"")
            if len(buf) > MAX_LINE:
                c.close()
                self.clients.pop(c, None)
                continue
            while b"\n" in buf:
                line, buf = buf.split(b"\n", 1)
                self.clients[c] = buf
                reply = self.handle(line)
                try:
                    c.setblocking(True)
                    c.sendall((json.dumps(reply) + "\n").encode())
                    c.setblocking(False)
                except OSError:
                    c.close()
                    self.clients.pop(c, None)
                    break

    def handle(self, line):
        try:
            req = json.loads(line.decode())
        except ValueError:
            return {"ok": False, "err": "bad json"}
        if req.get("token") != self.token:
            return {"ok": False, "err": "bad token"}
        code = req.get("code", "")
        out = io.StringIO()
        result = None
        try:
            tree = ast.parse(code, mode="exec")
            last = None
            if tree.body and isinstance(tree.body[-1], ast.Expr):
                last = ast.Expression(tree.body.pop().value)
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
                exec(compile(tree, "<mcp>", "exec"), self.ns)
                if last is not None:
                    value = eval(compile(last, "<mcp>", "eval"), self.ns)
                    result = repr(value)
            return {"ok": True, "out": out.getvalue(), "result": result}
        except BaseException:
            return {"ok": False, "out": out.getvalue(), "err": traceback.format_exc()}
