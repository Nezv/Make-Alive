"""The one door of every chat that works on Make Alive (P377): Epic's own AI tools of the Unreal editor, and ours beside them.

Claude Code starts this file (.mcp.json) and speaks MCP with it over stdin and stdout. Behind it:
  list_toolsets, describe_toolsets, describe_tools, call_tool   Epic's Unreal MCP server, names and answers unchanged. It runs in
      the headless editor that tools/unreal/live.py keeps open and listens on 127.0.0.1 only.
  editor, look, check, compile, blender, package                ours: a script in that editor, or a run that needs Unreal for itself.
  save_to                                                       where this chat may save assets. Nowhere until it says so.
A call waits for the one Unreal slot (tools/night/turn.py) as long as it takes, opens the editor when there is none, keeps its log in
work/gated/tools/ and brings the pictures back. Python's standard library, and Pillow to make pictures smaller. This file opens no port.

  python tools/mcp/door.py                                      (no arguments) the server
  python tools/mcp/door.py compile                              one call by hand, for a check
  python tools/mcp/door.py call_tool '{"tool_name": "..."}' ... several calls, one after the other, as one chat"""
import atexit
import base64
import http.client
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
HERE = TOOLS / "mcp"
OUT = ROOT / "work" / "gated" / "tools"
GATE = ROOT / "work" / "gated" / "GATE_CLOSED.txt"
TURNS = ROOT / ".ws" / "turns"
LIVE = ROOT / "unreal" / "Saved" / "Live"
UE_LOG = ROOT / "unreal" / "Saved" / "Logs" / "MakeAlive.log"
UNDO = OUT / "undo"
SHOTS = OUT / "pictures"
EPIC_LIST = HERE / "epic_tools.json"   # Epic's four tools as their server describes them, so that a chat has them with no editor open
CATALOG = OUT / "catalog.json"         # what list_toolsets and describe_* answered, for the same engine and rules
KEEP = 60            # logs and scripts kept in OUT, and pictures in SHOTS
UNDO_MOST = 1500     # MB of old assets kept
WIDE = 1400          # a picture's longer side in an answer
MOST_TEXT = 9000     # characters of output in an answer; the file has the rest
MOST_EPIC = 40000    # the same for an answer of Epic's (their JSON is of use only whole)

PICTURES = {"type": "integer", "description": "How many of the pictures it made to show you (0 to 8). Default 4."}
TOOLS_LIST = [
    {"name": "compile", "description": "Compile the game's C++ for the editor. Waits for Unreal to be free, however long, and answers with the errors alone.",
     "inputSchema": {"type": "object", "properties": {}}},
    {"name": "editor", "description": "Run Python in the Unreal editor (headless, kept open between calls; opened when it is not), for what Epic's tools (list_toolsets) do not do in a few calls. print() and unreal.log() come back, and the pictures it made whose paths it printed. It saves only where save_to allows. Never quit the editor.",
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
         "views": {"type": "array", "description": "Your own four cameras instead of the picked ones, in metres as in layout.json. For a room take them from the editor tool PythonTypes.MakeAliveTools.room_views.", "items": {"type": "object", "properties": {
             "name": {"type": "string"}, "cam": {"type": "array", "items": {"type": "number"}, "description": "[x, z, height]"},
             "look": {"type": "array", "items": {"type": "number"}, "description": "[x, z, height]"},
             "stand": {"type": "array", "items": {"type": "number"}, "description": "[x, z] of the survivor"}, "stand_up": {"type": "number", "description": "The floor's height, indoors"},
             "fov": {"type": "number"}, "cmd": {"type": "string", "description": "A console command of the game first, e.g. MA.Flashlight 1"}}, "required": ["name", "cam", "look"]}},
         "packaged": {"type": "boolean", "description": "The installed game, as Nez plays it, instead of the editor's build."}}}},
    {"name": "check", "description": "One of the project's checks, played in the game and measured; needs Unreal for itself for minutes. gaits: do feet stay where they are put. companions: do they follow and fight as they should. save: a saved game comes back as it was. loot: search, take, doors, cars, all by E. camera: the camera at its places. new_games: New Game again and again from a cold start.",
     "inputSchema": {"type": "object", "properties": {
         "which": {"type": "string", "enum": ["gaits", "companions", "save", "loot", "camera", "new_games"]},
         "args": {"type": "array", "items": {"type": "string"}, "description": "More for the check's own command line (its file says what)."},
         "pictures": PICTURES}, "required": ["which"]}},
    {"name": "package", "description": "Build the standalone game Nez plays and install it, checked first. Half an hour and more, and everyone's Unreal work stops meanwhile: only when your task says to package.",
     "inputSchema": {"type": "object", "properties": {"sure": {"type": "boolean", "description": "true: the task says to package."}}, "required": ["sure"]}},
    {"name": "save_to", "description": "Say where this chat may save assets, before the first save: by Epic's tools or by a script in `editor`. Until then, and outside these paths, every save is refused. The file from before is kept, and PythonTypes.MakeAliveTools.undo_save brings it back.",
     "inputSchema": {"type": "object", "properties": {
         "paths": {"type": "array", "items": {"type": "string"}, "description": "Assets or folders of your task, as narrow as they can be: /Game/Props/Barrel, /Game/Authored/Loot. Replaces what was said before; empty: nowhere."},
         "who": {"type": "string", "description": "Your task in a few words, for the record: P377 doors."},
         "delete": {"type": "boolean", "description": "true: may also delete assets in these paths (their files are kept). Only when the task says so."}}, "required": ["paths", "who"]}},
]


class Failed(Exception):
    pass


def tidy():
    for folder in (OUT, SHOTS, UNDO):
        folder.mkdir(parents=True, exist_ok=True)
    gone = []
    for folder in (OUT, SHOTS):
        gone += sorted((f for f in folder.iterdir() if f.is_file() and f != CATALOG), key=lambda f: f.stat().st_mtime)[:-KEEP]
    kept = sorted((f for f in UNDO.iterdir() if f.name != "saves.jsonl"), key=lambda f: f.stat().st_mtime, reverse=True)
    size = 0
    for f in kept:
        size += f.stat().st_size
        if size > UNDO_MOST * 1e6:
            gone.append(f)
    for f in gone:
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


class Chat:
    """What this chat has said and holds: where it may save, and its hold on the editor."""

    def __init__(self):
        self.paths, self.who, self.delete = [], "", False
        self.lock = threading.Lock()   # Epic's server wants one call at a time
        self.base = self.holder = self.said = self.port = self.session = self.editor = None
        self.number = 0

    def rules(self):
        """For the save guard in the editor (MASaveGuard.cpp)."""
        return {"MA_SAVE_PATHS": ";".join(self.paths) or "none", "MA_SAVE_WHO": self.who or "a chat that gave no name",
                "MA_UNDO_DIR": UNDO.as_posix(), "MA_ALLOW_DELETE": "1" if self.delete else "0"}

    def mark(self, end):
        return Path(str(self.base) + end)

    def give_back(self):
        if self.base and self.mark(".on").exists():
            self.mark(".off").write_text("")
        self.base = None

    def hold(self, job):
        """The editor for this chat's next call; opened if there is none. True if it is another editor than last time."""
        if self.base:
            self.mark(".busy").write_text("")
            if self.mark(".on").exists() and self.holder.poll() is None:
                return False
            self.mark(".busy").unlink(missing_ok=True)
        gate()
        folder = LIVE / "lease"
        folder.mkdir(parents=True, exist_ok=True)
        for old in folder.iterdir():
            if time.time() - old.stat().st_mtime > 86400:
                old.unlink(missing_ok=True)
        self.base = folder / ("%d_%d" % (os.getpid(), time.time() * 1000))
        self.mark(".busy").write_text("")
        rules = {"LEASE": self.base.as_posix(), "LEASE_PID": os.getpid(), **self.rules()}
        self.said = job.log.with_name(job.stamp + "_editor_opening.log")   # its own file: the child writes at its own place in it
        with open(self.said, "wb") as out:
            self.holder = subprocess.Popen([sys.executable, str(TOOLS / "unreal" / "live.py"), "run", str(HERE / "lease.py"), *("%s=%s" % r for r in rules.items()), "--timeout", "600"],
                                           cwd=ROOT, stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.STDOUT, creationflags=0x08000000)
        told = 0.0
        while not self.mark(".on").exists():
            if job.stopped:
                end(self.holder)
                self.mark(".off").write_text("")
                self.base = None
                raise Failed("stopped")
            if self.holder.poll() is not None:
                self.base = None
                raise Failed("the editor did not open:\n" + cut(self.said.read_text(encoding="utf-8", errors="replace")[-3000:]))
            if time.time() - told > 15:
                told = time.time()
                other = held_by()
                job.tell("%s: %s" % (job.name, "waits for the editor" + (" (%s)" % other if other else "")))
            time.sleep(0.1)
        job.waited = time.time() - job.began
        before, self.editor = self.editor, self.mark(".on").read_text().strip()
        self.port = int((LIVE / "mcp.port").read_text())
        if before != self.editor:
            self.session = None
        return before not in (None, self.editor)

    def post(self, body, holder=None):
        """One message to Epic's server (Streamable HTTP, JSON answers)."""
        link = http.client.HTTPConnection("127.0.0.1", self.port)
        if holder is not None:
            holder.append(link)
        try:
            headers = {"Content-Type": "application/json", "Accept": "application/json"}
            if self.session:
                headers["Mcp-Session-Id"] = self.session
            link.request("POST", "/mcp", json.dumps({"jsonrpc": "2.0", **body}).encode(), headers)
            answer_ = link.getresponse()
            text = answer_.read().decode("utf-8", "replace")
            return answer_.status, answer_.getheader("Mcp-Session-Id"), json.loads(text) if text.strip() else {}
        finally:
            link.close()

    def begin(self):
        """A session of Epic's server, and its tools as it describes them today."""
        _, self.session, said = self.post({"id": 0, "method": "initialize", "params": {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "door", "version": "1"}}})
        if not self.session:
            raise Failed("Epic's server gave no session: %s" % str(said)[:300])
        self.post({"method": "notifications/initialized"})
        tools = self.post({"id": 1, "method": "tools/list"})[2]["result"]["tools"]
        tools = sorted(({k: t[k] for k in ("name", "description", "inputSchema", "annotations") if k in t} for t in tools), key=lambda t: t["name"])
        text = json.dumps(tools, indent=1, ensure_ascii=False) + "\n"
        if not EPIC_LIST.is_file() or EPIC_LIST.read_text(encoding="utf-8") != text:
            EPIC_LIST.write_text(text, encoding="utf-8", newline="\n")

    def ask(self, job, name, args):
        """One of Epic's tools; answers its result and what the editor logged meanwhile."""
        anew = self.hold(job)
        try:
            seen = UE_LOG.stat().st_size
            if not self.session:
                self.begin()
            self.number += 1
            mine, box, links = self.number + 1, [], []

            def go():
                try:
                    box.append(self.post({"id": mine, "method": "tools/call", "params": {"name": name, "arguments": args}}, links))
                except Exception as e:
                    box.append(e)
            thread = threading.Thread(target=go, daemon=True)
            thread.start()
            told = time.time()
            while thread.is_alive():
                thread.join(0.05)
                if job.stopped:
                    self.post({"method": "notifications/cancelled", "params": {"requestId": mine}})
                    raise Failed("stopped")
                if self.holder.poll() is not None:
                    raise Failed("the editor closed during the call (log: %s)" % short(UE_LOG))
                if time.time() - told > 15:
                    told = time.time()
                    job.tell("%s: %d s" % (job.name, told - job.began))
            if isinstance(box[0], Exception):
                raise box[0]
            status, _, said = box[0]
            if status == 404:   # the session is gone (the server was started again)
                self.session = None
                raise Failed("Epic's server forgot this session: call again")
            if "result" not in said:
                raise Failed((said.get("error") or {}).get("message") or "Epic's server answered %d" % status)
            time.sleep(0.05)
            with open(UE_LOG, "rb") as f:
                f.seek(min(seen, UE_LOG.stat().st_size))
                logged = f.read().decode("utf-8", "replace")
            return said["result"], logged, anew
        finally:
            if self.base:
                self.mark(".busy").unlink(missing_ok=True)


CHAT = Chat()


def signature():
    """What the catalog of Epic's tools depends on."""
    sys.path.insert(0, str(TOOLS))
    import exe_paths
    files = [exe_paths.unreal_dir() / "Engine/Build/Build.version", HERE / "policy.json", HERE / "make_alive_tools.py", ROOT / "unreal/MakeAlive.uproject"]
    return "|".join("%s:%d" % (f.name, f.stat().st_mtime) for f in files)


def epic(job, args):
    """Epic's four, passed through. What only lists or describes is remembered, so that looking for a tool opens no editor."""
    remembered = job.name != "call_tool"
    if not remembered and not args.get("toolset_name") and "." in str(args.get("tool_name")):   # Epic's server wants the full name in two parts
        toolset, _, tool = args["tool_name"].rpartition(".")
        args = {**args, "toolset_name": toolset, "tool_name": tool}
    key, known = json.dumps([job.name, args], sort_keys=True), {}
    if remembered:
        try:
            known = json.loads(CATALOG.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            pass
        if known.get("for") != signature():
            known = {"for": signature(), "said": {}}
        if key in known["said"]:
            return [{"type": "text", "text": known["said"][key]}], False
    with CHAT.lock:
        result, logged, anew = CHAT.ask(job, job.name, args)
    content, pictures, wrong = [], [], bool(result.get("isError"))
    for part in result.get("content", []):
        if part.get("type") == "image":
            path = SHOTS / ("%s_%d.%s" % (job.stamp, len(pictures) + 1, part["mimeType"].split("/")[-1]))
            path.write_bytes(base64.b64decode(part["data"]))
            pictures.append(path)
        elif part.get("type") == "text":
            content.append(part["text"])
    whole = "\n".join(content)
    with open(job.log, "a", encoding="utf-8") as f:
        f.write("%s\n%s\n--- the editor's log\n%s" % (key, whole, logged))
    if job.name == "list_toolsets" and not wrong:   # 118 of them: a line each, or a chat pays 12,000 tokens to find one
        whole = "\n".join(ln[:220] for ln in whole.splitlines() if ln.startswith("- ")) + "\n(One line each; describe_toolsets says the rest.)"
    if remembered and not wrong:
        known["said"][key] = whole
        CATALOG.write_text(json.dumps(known), encoding="utf-8")
    said = [whole if len(whole) <= MOST_EPIC else whole[:MOST_EPIC] + "\n… (cut; the whole is in %s)" % short(job.log)]
    lines = [re.sub(r"^\[[^\]]*\]\[[^\]]*\]", "", ln) for ln in logged.splitlines()]
    lines = [ln for ln in lines if "MASAVE" in ln or re.search(r"LogPython: (?!.*LIVE )|: Error: ", ln)]
    if lines:
        said.append("Editor log:\n" + cut("\n".join(ln[:300] for ln in lines)))
    if pictures:
        said.append("Pictures: " + ", ".join(short(p) for p in pictures))
    if anew:
        said.append("Note: the editor was closed since your last call (another run needed Unreal, or it was idle). Changes you had not saved are gone.")
    return [{"type": "text", "text": "\n".join(said)}] + [picture(p) for p in pictures[:8]], wrong


def save_to(job, args):
    paths = [str(p).strip().rstrip("/") for p in args.get("paths") or [] if str(p).strip()]
    for p in paths:
        if not re.fullmatch(r"/Game(/[\w\- ]+){1,}", p):
            raise Failed("%s: give assets or folders inside /Game, as /Game/Props/Barrel. Not all of /Game." % p)
    if not str(args.get("who") or "").strip():
        raise Failed("say who you are: your task in a few words")
    with CHAT.lock:
        CHAT.give_back()   # the rules go in with the next hold
        CHAT.paths, CHAT.who, CHAT.delete = paths, str(args["who"]).strip()[:80], bool(args.get("delete"))
    return [{"type": "text", "text": "This chat saves in: %s%s. Change and save in one go: an unsaved change is lost when another run needs Unreal." % (
        ", ".join(paths) or "nowhere", " (and may delete there)" if CHAT.delete else "")}], False


def editor(job, args):
    gate()
    script = job.script(args)
    env = ["%s=%s" % (k, v) for k, v in {**(args.get("env") or {}), **CHAT.rules()}.items()]
    code, text = job.run([sys.executable, TOOLS / "unreal" / "live.py", "run", script, *env, "--timeout", str(args.get("minutes") or 40)])
    own = [re.sub(r"^\[[^\]]*\]\[[^\]]*\]", "", ln) for ln in own_part(script).splitlines()]
    # live.py's own words: an editor that did not open, a script that failed or went on too long
    words = [ln for ln in text.splitlines() if not re.match(r"Log\w+:|HERO |SHOT |live: (editor open|headless editor|done in)|MATOOLS|(Warning: )?LIVE ", ln)]
    said = [re.sub(r"^LogPython: (?:Display: )?", "", ln)[:300] for ln in own if re.match(r"LogPython|HERO |SHOT ", ln) or "Fatal error" in ln]
    saves = [re.sub(r"^\w+: (?:\w+: )?", "", ln) for ln in own if re.search(r"MASAVE (saved|refused|deletes) ", ln)]
    saves = saves[:40] + ["… and %d more" % (len(saves) - 40)] * (len(saves) > 40)
    return answer(job, code == 0, "\n".join(said + saves + words), args.get("pictures", 4))


def own_part(script):
    """What the editor logged while it ran this script the last time, and not what others ran before it in the queue."""
    try:
        with open(UE_LOG, "rb") as f:
            f.seek(max(0, UE_LOG.stat().st_size - 8_000_000))
            text = f.read().decode("utf-8", "replace").replace("\r\n", "\n")
    except OSError:
        return ""
    start = text.rfind("LIVE run %s " % Path(script).as_posix())
    if start < 0:
        return ""
    start, stop = text.index("\n", start) + 1, text.find("LogPython: LIVE done ", start)
    return text[start:stop if stop > 0 else None]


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
    # In a turn of its own: verify.py waits for the slot without asking an idle editor to close.
    cmd = turn("--ue", "--no-watch") + [sys.executable, TOOLS / "verify.py", "--out", ROOT / "work" / "gated" / "verify" / job.stamp]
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
    code, text = job.run(cmd, queue="ue")
    return seen(job, code == 0, text)


def seen(job, ok, text):
    """The routine's own lines and the errors; the sheet, which has every picture, and where the single ones are."""
    kept = [ln for ln in text.splitlines() if ln.startswith("verify:") or re.search(r"error|fatal|FPS|frames", ln, re.I)]
    sheet = [ln for ln in kept if ln.endswith("sheet.png")]
    said = "\n".join([ln for ln in kept if ln not in sheet] + ["The single pictures, layout.json and game.log are beside " + ln[8:] for ln in sheet])
    return answer(job, ok, said if ok else said + "\n" + text[-3000:], 1)


CHECKS = {
    "gaits": "P362_Walking_WaveOne/gait_check.py", "companions": "P372_Companions_WaveOne/check.py", "save": "P119_SaveLoad_WaveOne/check.py",
    "loot": "P325_PropsLoot_WaveOne/loot_probe.py", "camera": "P364_Camera_WaveOne/camera_probe.py", "new_games": "P375_Port_WaveOne/new_games.py"}


def check(job, args):
    which = args.get("which")
    if which not in CHECKS:
        raise Failed("which is one of " + ", ".join(CHECKS))
    gate()
    more = [str(a) for a in args.get("args") or []]
    if which == "new_games" and not more:
        more = ["3"]
    code, text = job.run(turn("--ue", "--no-watch") + [sys.executable, TOOLS / CHECKS[which], *more], queue="ue")
    return answer(job, code == 0, text, args.get("pictures", 4))


def package(job, args):
    gate()
    if args.get("sure") is not True:
        raise Failed("only when your task says to package")
    code, text = job.run(turn("--ue") + ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", TOOLS / "unreal.ps1", "-Package"], queue="ue")
    return answer(job, code == 0, text)


EPICS = ("list_toolsets", "describe_toolsets", "describe_tools", "call_tool")
CALLS = {"compile": compile_, "editor": editor, "blender": blender, "look": look, "check": check, "package": package, "save_to": save_to, **dict.fromkeys(EPICS, epic)}


def listed():
    return json.loads(EPIC_LIST.read_text(encoding="utf-8")) + TOOLS_LIST


INSTRUCTIONS = """Unreal for the game Make Alive (tools/mcp/README.md). To read or change something in the editor, look in Epic's tools first: \
list_toolsets, describe_toolsets, describe_tools for the arguments, call_tool; PythonTypes.MakeAliveTools is ours. Before the first save: save_to. \
A script (`editor`) is for what takes many calls. To see what a player sees: `look`. Unreal is one for all chats: calls wait their turn, and between two calls the editor may close."""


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
                                         "serverInfo": {"name": "game", "version": "3.0"}, "instructions": INSTRUCTIONS}})
        elif method == "tools/list":
            write({"id": mid, "result": {"tools": listed()}})
        elif method == "tools/call":
            threading.Thread(target=work, args=(mid, params), daemon=True).start()
        elif method == "ping":
            write({"id": mid, "result": {}})
        else:
            write({"id": mid, "error": {"code": -32601, "message": "no such method"}})
    CHAT.give_back()
    for job in list(jobs.values()):   # the chat is gone: so is what it asked for
        if job.process and job.process.poll() is None:
            end(job.process)


if __name__ == "__main__":
    atexit.register(CHAT.give_back)
    if len(sys.argv) > 1:
        sys.stdout.reconfigure(encoding="utf-8")
        words, bad = sys.argv[1:], False
        while words:
            name = words.pop(0)
            args = json.loads(words.pop(0)) if words and words[0].startswith("{") else {}
            said, bad = call(name, args, lambda t: print("·", t, flush=True))
            for part in said:
                print(part["text"] if part["type"] == "text" else "[picture, %d kB]" % (len(part["data"]) * 3 // 4096), flush=True)
            if bad:
                break
        sys.exit(1 if bad else 0)
    serve()
