"""The tools of every chat that works on Make Alive (P371): compile, editor, blender, look.

Each does in one call what took a command, a wait and a few reads: it takes its place in the queue for Unreal or Blender
(tools/night/turn.py), waits however long that is, keeps the whole output in work/gated/tools/, and answers with what
matters of it and with the pictures the job made. Claude Code starts this file itself (.mcp.json) and speaks MCP with it
over stdin and stdout. Python's standard library, and Pillow to make pictures smaller. Nothing here opens a port.

  python tools/mcp/game_tools.py compile                        the same by hand, for a check
  python tools/mcp/game_tools.py editor '{"code": "print(1)"}'

A chat that ends or stops a call ends its job too; the editor that is kept open (tools/unreal/live.py) stays."""
import base64
import io
import json
import os
import re
import subprocess
import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TOOLS = ROOT / "tools"
OUT = ROOT / "work" / "gated" / "tools"
GATE = ROOT / "work" / "gated" / "GATE_CLOSED.txt"
TURNS = ROOT / ".ws" / "turns"
KEEP = 60            # logs and scripts kept in OUT
WIDE = 1400          # a picture's longer side in an answer
MOST_TEXT = 9000     # characters of output in an answer; the file has the rest

PICTURES = {"type": "integer", "description": "How many of the pictures it made to show you (0 to 8). Default 4."}
TOOLS_LIST = [
    {"name": "compile", "description": "Compile the game's C++ for the editor. Waits for Unreal to be free, however long, and answers with the errors alone.",
     "inputSchema": {"type": "object", "properties": {}}},
    {"name": "editor", "description": "Run Python in the Unreal editor (headless, kept open between calls; opened when it is not). print() and unreal.log() come back, and the pictures it made whose paths it printed. Never quit the editor.",
     "inputSchema": {"type": "object", "properties": {
         "code": {"type": "string", "description": "The Python to run; or `script`."},
         "script": {"type": "string", "description": "A file of the project instead."},
         "env": {"type": "object", "description": "Environment variables for the script.", "additionalProperties": {"type": "string"}},
         "minutes": {"type": "number", "description": "The longest it may run. Default 40."},
         "pictures": PICTURES}}},
    {"name": "blender", "description": "Run Python in Blender, headless, from a clean start. Its output comes back, and the pictures it made whose paths it printed.",
     "inputSchema": {"type": "object", "properties": {
         "code": {"type": "string", "description": "The Python to run; or `script`."},
         "script": {"type": "string", "description": "A file of the project instead."},
         "args": {"type": "array", "items": {"type": "string"}, "description": "What the script finds after `--`."},
         "blend": {"type": "string", "description": "A .blend to open first."},
         "pictures": PICTURES}}},
    {"name": "look", "description": "Play the game and see it: a new game in a rolled city, unattended, and its pictures on one sheet. This is how you check in the game what a player sees.",
     "inputSchema": {"type": "object", "properties": {
         "what": {"type": "string", "enum": ["city", "world", "cars", "combat"], "description": "world: the ground alone. cars: four vehicles. combat: a live shot, with frame times. Default city."},
         "city_seed": {"type": "integer"}, "group_seed": {"type": "integer", "description": "The same seeds give the same game."},
         "views": {"type": "array", "description": "Your own four cameras instead of the picked ones, in metres as in layout.json.", "items": {"type": "object", "properties": {
             "name": {"type": "string"}, "cam": {"type": "array", "items": {"type": "number"}, "description": "[x, z, height]"},
             "look": {"type": "array", "items": {"type": "number"}, "description": "[x, z, height]"},
             "stand": {"type": "array", "items": {"type": "number"}, "description": "[x, z] of the survivor"}, "stand_up": {"type": "number", "description": "The floor's height, indoors"},
             "fov": {"type": "number"}}, "required": ["name", "cam", "look"]}},
         "packaged": {"type": "boolean", "description": "The installed game, as Nez plays it, instead of the editor's build."}}}},
]


class Failed(Exception):
    pass


def tidy():
    OUT.mkdir(parents=True, exist_ok=True)
    old = sorted((f for f in OUT.iterdir() if f.is_file()), key=lambda f: f.stat().st_mtime)
    for f in old[:-KEEP]:
        try:
            f.unlink()
        except OSError:
            pass


def end(process):
    """Ends a job and what it started, and takes its name off the slot (a turn.py that is killed cannot)."""
    subprocess.call(["taskkill", "/F", "/T", "/PID", str(process.pid)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    info = TURNS / "ue0.info"
    try:
        if "pid=%d " % process.pid in info.read_text(encoding="utf-8"):
            info.unlink()
    except OSError:
        pass


def held_by():
    """What has Unreal now, in a few words."""
    try:
        info = (TURNS / "ue0.info").read_text(encoding="utf-8")
    except OSError:
        return ""
    names = re.findall(r"[\w.-]+\.(?:py|ps1|sh)\b", info.split("cmd=")[-1])
    since = re.search(r"started=\S+ (\d+:\d+)", info)
    return "%s since %s" % (names[-1] if names else "another run", since[1] if since else "?")


class Job:
    """One command, its output in a file, ended when the chat that asked for it stops waiting."""

    def __init__(self, name, tell):
        tidy()
        self.name, self.tell, self.process, self.stopped = name, tell, None, False
        self.stamp = "%s_%d_%s" % (time.strftime("%m-%d_%H%M%S"), os.getpid(), name)
        self.log = OUT / (self.stamp + ".log")
        self.began = time.time()
        self.waited = 0.0

    def script(self, args):
        """The file to run: the project's own, or the code given, kept beside the log."""
        if args.get("script"):
            path = (ROOT / args["script"]).resolve()
            if not path.is_file():
                raise Failed("there is no script %s" % args["script"])
            return path
        if not str(args.get("code") or "").strip():
            raise Failed("give code or script")
        path = OUT / (self.stamp + ".py")
        path.write_text(args["code"], encoding="utf-8")
        return path

    def run(self, cmd, queue="", env=None):
        """Runs it to its end; answers its exit code and its output."""
        slot = TURNS / "ue0.info"
        with open(self.log, "wb") as out:
            self.process = subprocess.Popen([str(c) for c in cmd], cwd=ROOT, stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.STDOUT,
                                            env={**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONUTF8": "1", **(env or {})}, creationflags=0x08000000)
        started, told = not queue, 0.0
        while self.process.poll() is None:
            if self.stopped:
                end(self.process)
                raise Failed("stopped")
            if not started:
                try:
                    started = "pid=%d " % self.process.pid in slot.read_text(encoding="utf-8")
                except OSError:
                    pass
                self.waited = time.time() - self.began
            if time.time() - told > 15:
                told = time.time()
                self.tell("%s: %s" % (self.name, "waits for Unreal, %s has it" % (held_by() or "another run") if not started else "%d s" % (told - self.began)))
            time.sleep(0.3)
        return self.process.returncode, self.log.read_text(encoding="utf-8", errors="replace").replace("\r\n", "\n")

    def took(self):
        whole = time.time() - self.began
        said = "%d s" % (whole - self.waited) if whole - self.waited < 120 else "%.0f min" % ((whole - self.waited) / 60)
        return said + (" (after %.0f min in the queue)" % (self.waited / 60) if self.waited > 60 else "")

    def pictures(self, text, most):
        """The pictures it named and made, in their order."""
        found = []
        for m in re.finditer(r"([A-Za-z]:[\\/][^\n\"'<>|*?]*?|[\w .\\/()-]*?)\.(png|jpe?g)\b", text, re.I):
            path = (ROOT / m[0].strip()).resolve()
            try:
                if path not in found and path.stat().st_mtime >= self.began - 2:
                    found.append(path)
            except OSError:
                continue
        return found[:max(0, min(8, int(4 if most is None else most)))], len(found)


def picture(path):
    from PIL import Image
    with Image.open(path) as im:
        im = im.convert("RGB")
        im.thumbnail((WIDE, WIDE))
        out = io.BytesIO()
        im.save(out, "JPEG", quality=82)
    return {"type": "image", "mimeType": "image/jpeg", "data": base64.b64encode(out.getvalue()).decode()}


def short(path):
    try:
        return str(Path(path).resolve().relative_to(ROOT))
    except ValueError:
        return str(path)


def cut(text):
    text = text.strip()
    return text if len(text) <= MOST_TEXT else text[:MOST_TEXT // 3] + "\n… (the whole is in the log) …\n" + text[-MOST_TEXT * 2 // 3:]


def answer(job, ok, text, most=0):
    shown, made = job.pictures(text, most)
    head = "%s, %s." % ("Done" if ok else "FAILED", job.took())
    said = "\n".join(p for p in (head, cut(text), "Log: " + short(job.log)) if p)
    if made > len(shown):
        said += "\nPictures: %d made, %d shown." % (made, len(shown))
    return [{"type": "text", "text": said}] + [picture(p) for p in shown], not ok


def gate():
    if GATE.exists():
        raise Failed("the gate is closed (work\\gated\\GATE_CLOSED.txt): a package is being made. Change nothing under unreal\\ and start no Unreal until the file is gone.")


def turn(*flags):
    return [sys.executable, TOOLS / "night" / "turn.py", *flags, "--"]


def compile_(job, args):
    gate()
    code, text = job.run(turn("--ue") + ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", TOOLS / "unreal.ps1", "-Compile"], queue="ue")
    lines = [re.sub(r"\s+\[[^\]]*\.vcxproj\]$", "", ln.strip()).replace(str(ROOT) + "\\", "") for ln in text.splitlines()]
    errors = list(dict.fromkeys(ln for ln in lines if re.search(r"\b(fatal )?error( [A-Z]+\d+)?\s*:|\berror LNK\d+|^ERROR|Unable to", ln, re.I)))
    warnings = list(dict.fromkeys(ln for ln in lines if re.search(r"\bwarning C\d+", ln)))
    ok = code == 0
    said = errors[:30] if not ok else []
    if not ok and not errors:
        said = lines[-25:]
    if len(errors) > 30:
        said.append("… %d more errors in the log" % (len(errors) - 30))
    if warnings:
        said.append("%d warnings%s" % (len(warnings), ":" if ok else " in the log"))
        said += warnings[:8] if ok else []
    return answer(job, ok, "\n".join(said) or ("Nothing to build." if "up to date" in text else ""))


def editor(job, args):
    gate()
    script = job.script(args)
    env = ["%s=%s" % (k, v) for k, v in (args.get("env") or {}).items()]
    code, text = job.run([sys.executable, TOOLS / "unreal" / "live.py", "run", script, *env, "--timeout", str(args.get("minutes") or 40)])
    text = re.sub(r"(?m)^LogPython: (?:Display: )?", "", text)
    text = "\n".join(ln for ln in text.splitlines() if not re.match(r"live: (editor open|headless editor|done in)|(Warning: )?LIVE (ready|game view|immersive|run|done)\b", ln))
    return answer(job, code == 0, text, args.get("pictures", 4))


def blender(job, args):
    script = job.script(args)
    sys.path.insert(0, str(TOOLS))
    import exe_paths
    first = [args["blend"]] if args.get("blend") else []
    code, text = job.run(turn() + [exe_paths.blender(), "-b", "--factory-startup", *first, "--python-exit-code", "1", "--python", script, "--", *(args.get("args") or [])])
    noise = r"Blender \d|Read prefs|Read blend|Fra:\d|Saved: '|\s*$|Blender quit|Time: "
    kept = "\n".join(ln for ln in text.splitlines() if not re.match(noise, ln))
    # Blender's own "Saved:" line names a render nobody printed.
    saved = [m for m in re.findall(r"Saved: '([^']+)'", text) if m not in kept]
    return answer(job, code == 0, "\n".join([kept] + ["Saved: " + s for s in saved[-8:]]), args.get("pictures", 4))


def look(job, args):
    if not args.get("packaged"):
        gate()
    cmd = [sys.executable, TOOLS / "verify.py", "--out", ROOT / "work" / "gated" / "verify" / job.stamp]
    what = args.get("what") or "city"
    if what not in ("city", "world", "cars", "combat"):
        raise Failed("what is city, world, cars or combat")
    cmd += ["--" + what] if what != "city" else []
    cmd += ["--packaged"] if args.get("packaged") else []
    for key in ("city_seed", "group_seed"):
        if args.get(key) is not None:
            cmd += ["--" + key.replace("_", "-"), int(args[key])]
    if args.get("views"):
        views = OUT / (job.stamp + "_views.json")
        views.write_text(json.dumps({"views": args["views"]}), encoding="utf-8")
        cmd += ["--views", views]
    code, text = job.run(cmd)
    return seen(job, code == 0, text)


def seen(job, ok, text):
    """The routine's own lines and the errors; the sheet, which has every picture, and where the single ones are."""
    kept = [ln for ln in text.splitlines() if ln.startswith("verify:") or re.search(r"error|fatal|FPS|frames", ln, re.I)]
    sheet = [ln for ln in kept if ln.endswith("sheet.png")]
    said = "\n".join([ln for ln in kept if ln not in sheet] + ["The single pictures, layout.json and game.log are beside " + ln[8:] for ln in sheet])
    return answer(job, ok, said if ok else said + "\n" + text[-3000:], 1)


CALLS = {"compile": compile_, "editor": editor, "blender": blender, "look": look}


def call(name, args, tell=lambda text: None, jobs=None, key=None):
    if name not in CALLS:
        return [{"type": "text", "text": "unknown tool " + name}], True
    job = Job(name, tell)
    if jobs is not None:
        jobs[key] = job
    try:
        return CALLS[name](job, args or {})
    except Failed as e:
        return [{"type": "text", "text": "Not done: %s" % e}], True
    except Exception as e:   # a tool that breaks says so; the server goes on
        return [{"type": "text", "text": "%s broke: %s: %s" % (name, type(e).__name__, e)}], True
    finally:
        if jobs is not None:
            jobs.pop(key, None)


def serve():
    lock, jobs = threading.Lock(), {}
    out = sys.stdout.buffer

    def write(message):
        with lock:
            out.write((json.dumps({"jsonrpc": "2.0", **message}) + "\n").encode())
            out.flush()

    def work(mid, params):
        token = (params.get("_meta") or {}).get("progressToken")
        begun = time.time()

        def tell(text):
            if token is not None:
                write({"method": "notifications/progress", "params": {"progressToken": token, "progress": round(time.time() - begun, 1), "message": text}})
        content, wrong = call(params.get("name", ""), params.get("arguments"), tell, jobs, mid)
        write({"id": mid, "result": {"content": content, "isError": wrong}})

    for line in sys.stdin.buffer:
        try:
            msg = json.loads(line)
        except ValueError:
            continue
        mid, method, params = msg.get("id"), msg.get("method"), msg.get("params") or {}
        if method == "notifications/cancelled":
            job = jobs.get(params.get("requestId"))
            if job:
                job.stopped = True
        elif mid is None or method is None:
            continue
        elif method == "initialize":
            write({"id": mid, "result": {"protocolVersion": params.get("protocolVersion", "2025-06-18"), "capabilities": {"tools": {}},
                                         "serverInfo": {"name": "game", "version": "2.0"}}})
        elif method == "tools/list":
            write({"id": mid, "result": {"tools": TOOLS_LIST}})
        elif method == "tools/call":
            threading.Thread(target=work, args=(mid, params), daemon=True).start()
        elif method == "ping":
            write({"id": mid, "result": {}})
        else:
            write({"id": mid, "error": {"code": -32601, "message": "no such method"}})
    for job in list(jobs.values()):   # the chat is gone: so is what it asked for
        if job.process and job.process.poll() is None:
            end(job.process)


if __name__ == "__main__":
    if len(sys.argv) > 1:
        said, bad = call(sys.argv[1], json.loads(sys.argv[2]) if len(sys.argv) > 2 else {}, lambda t: print("·", t, flush=True))
        sys.stdout.reconfigure(encoding="utf-8")
        for part in said:
            print(part["text"] if part["type"] == "text" else "[picture, %d kB]" % (len(part["data"]) * 3 // 4096))
        sys.exit(1 if bad else 0)
    serve()
