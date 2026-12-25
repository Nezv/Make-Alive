"""The editor kept open (CLAUDE.md): open it once, then every script runs in it in seconds instead of starting Unreal again.

    python tools/unreal/live.py run <script.py> [NAME=value ...] [--timeout MIN] [--show]   opens the editor first if none is open
    python tools/unreal/live.py start [--show] | stop | status

Headless by default: `-RenderOffScreen -unattended`, no window and no dialogs, but the GPU still draws, so scene captures
and Simulate work (pictures go through SceneCapture, never the screen). `--show` opens it in a window instead, only when
someone asks to watch; an editor already open stays as it was opened.

It holds the one Unreal slot (tools/night/turn.py) while open: `stop` before anything else needs Unreal (tools/unreal.ps1 and
tools/unreal/shots.py do that themselves). Scripts and what they may use: tools/unreal/live_editor.py.

Epic's MCP server runs in it, on 127.0.0.1 alone; its port is in unreal/Saved/Live/mcp.port. The chats reach it through
tools/mcp/door.py, never directly: that keeps the queue and the rules for saving (tools/mcp/README.md)."""
import ctypes
import json
import os
import re
import socket
import subprocess
import sys
import time
from pathlib import Path

import window

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
from exe_paths import unreal_dir  # noqa: E402
ENGINE = unreal_dir()
BOX = ROOT / "unreal/Saved/Live"
INBOX, DONE, ALIVE, PID_FILE, YIELD, BUSY = BOX / "inbox", BOX / "done", BOX / "alive", BOX / "editor.pid", BOX / "yield", BOX / "busy"
PORT_FILE = BOX / "mcp.port"
TOOLS = ROOT / "tools/mcp"
LOG = ROOT / "unreal/Saved/Logs/MakeAlive.log"
# one tree: the main folder's slot, whichever folder this file is run from
MAIN = Path(str(ROOT).split(os.sep + ".worktrees" + os.sep)[0])
UE_INFO = MAIN / ".ws/turns/ue0.info"


def _pid_alive(pid):
    if not pid or pid <= 0:
        return False
    kernel = ctypes.windll.kernel32
    handle = kernel.OpenProcess(0x1000, False, int(pid))  # PROCESS_QUERY_LIMITED_INFORMATION
    if not handle:
        return False
    code = ctypes.c_ulong()
    kernel.GetExitCodeProcess(handle, ctypes.byref(code))
    kernel.CloseHandle(handle)
    return code.value == 259  # STILL_ACTIVE


def _read_pid(path):
    try:
        pid = int(path.read_text(encoding="utf-8").strip())
    except (OSError, ValueError):
        return None
    return pid if _pid_alive(pid) else None


def editor_pid():
    """The ready live editor's process id, or None."""
    return _read_pid(ALIVE)


def live_editor_pids():
    """All live UnrealEditor.exe PIDs for this project (ready, booting, or hung on exit)."""
    pids = set()
    for p in (_read_pid(ALIVE), _read_pid(PID_FILE)):
        if p:
            pids.add(p)
    try:
        import psutil
        needle_script = "live_editor.py"
        needle_proj = str(ROOT / "unreal/MakeAlive.uproject").lower()
        for proc in psutil.process_iter(["pid", "name", "cmdline"]):
            try:
                if (proc.info["name"] or "").lower() != "unrealeditor.exe":
                    continue
                cmd = " ".join(proc.info["cmdline"] or []).lower()
                if needle_script in cmd and needle_proj in cmd:
                    pids.add(proc.info["pid"])
            except Exception:
                continue
    except Exception:
        pass
    return sorted(pids)


def queued_holders():
    """Pending `turn.py --ue -- ... live.py _editor` processes that do NOT yet own an UnrealEditor child."""
    found = []
    try:
        import psutil
        me = os.getpid()
        for proc in psutil.process_iter(["pid", "name", "cmdline"]):
            try:
                if proc.info["pid"] == me or "python" not in (proc.info["name"] or "").lower():
                    continue
                cmd = " ".join(proc.info["cmdline"] or []).lower()
                if "turn.py" in cmd and "--ue" in cmd and "live.py" in cmd and "_editor" in cmd:
                    has_ed = any((c.name() or "").lower() == "unrealeditor.exe" for c in proc.children(recursive=True))
                    if not has_ed:
                        found.append(proc.info["pid"])
            except Exception:
                continue
    except Exception:
        pass
    return found


def _kill_tree(pid):
    subprocess.call(["taskkill", "/F", "/T", "/PID", str(pid)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def epic_server():
    """The command line for Epic's MCP server and what its registry hides (tools/mcp/policy.json); writes down the port."""
    for port in range(8917, 8937):
        with socket.socket() as s:
            try:
                s.bind(("127.0.0.1", port))
                break
            except OSError:
                continue
    PORT_FILE.write_text(str(port), encoding="utf-8")
    off = json.loads((TOOLS / "policy.json").read_text(encoding="utf-8"))["off"]
    return (" -ModelContextProtocolStartServer -ModelContextProtocolPort=%d -ini:Engine:[HTTPServer.Listeners]:DefaultBindAddress=127.0.0.1" % port
            + "".join(" -ini:Game:[/Script/ToolsetRegistry.ToolsetRegistrySettings]:+BlockedNames=%s" % name for name in off))


def run_editor(owner_pid=None, show=False):
    """The long half, under turn.py: the editor itself, headless unless `show`."""
    if owner_pid and not _pid_alive(owner_pid):
        print(f"live: caller {owner_pid} is gone before slot was granted; skipping editor launch", flush=True)
        return 0
    if YIELD.exists():
        print("live: yield requested before editor launch; skipping", flush=True)
        return 0
    script = (ROOT / "tools/unreal/live_editor.py").as_posix()
    cmd = ('"%s" "%s" -ExecCmds="py \'%s\'" -NoMetaHumanAccountPortalLoginFallback -nosplash -NoSound -CrashForUAT'
           # a covered window would tick a few times a second and every picture would wait
           ' -ini:EditorSettings:[/Script/UnrealEd.EditorPerformanceSettings]:bThrottleCPUWhenNotForeground=False'
           % (ENGINE / "Engine/Binaries/Win64/UnrealEditor.exe", ROOT / "unreal/MakeAlive.uproject", script))
    if not show:
        cmd += " -RenderOffScreen -unattended"
    try:
        BOX.mkdir(parents=True, exist_ok=True)
        editor = subprocess.Popen(cmd + epic_server())
        PID_FILE.write_text(str(editor.pid), encoding="utf-8")
        if show:
            print(window.show(editor.pid, running=lambda: editor.poll() is None) or "WINDOW none appeared", flush=True)
        else:
            print("live: headless editor (-RenderOffScreen -unattended), pid %d" % editor.pid, flush=True)
        return editor.wait()
    finally:
        ALIVE.unlink(missing_ok=True)
        PID_FILE.unlink(missing_ok=True)
        BUSY.unlink(missing_ok=True)
        PORT_FILE.unlink(missing_ok=True)


def start(timeout_min=90, show=False):   # the wait for the slot is part of it
    if editor_pid():
        return
    BOX.mkdir(parents=True, exist_ok=True)
    YIELD.unlink(missing_ok=True)
    # If an editor is already booting (not ready yet), wait for it instead of spawning a duplicate holder.
    existing = live_editor_pids()
    holder = None
    if not existing:
        for d in (INBOX, DONE):
            d.mkdir(parents=True, exist_ok=True)
            for f in d.glob("*"):
                f.unlink(missing_ok=True)
        ALIVE.unlink(missing_ok=True)
        cmd = [sys.executable, str(MAIN / "tools/night/turn.py"), "--ue", "--",
               sys.executable, str(Path(__file__).resolve()), "_editor", "--owner", str(os.getpid())] + (["--show"] if show else [])
        # its own hidden console, outside this process's job, so the editor stays open after the caller ends
        flags = 0x08000000 | 0x00000200  # CREATE_NO_WINDOW, CREATE_NEW_PROCESS_GROUP
        with open(BOX / "editor.out", "w") as out:
            try:
                holder = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=out, stderr=out, creationflags=flags | 0x01000000)
            except OSError:
                holder = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=out, stderr=out, creationflags=flags)
    end = time.time() + timeout_min * 60
    try:
        while not editor_pid():
            if holder is not None and holder.poll() is not None:
                sys.exit("live: the editor closed while opening (exit %s); log: %s" % (holder.returncode, LOG))
            if existing and not live_editor_pids():
                sys.exit("live: the booting editor closed before becoming ready; log: %s" % LOG)
            if time.time() > end:
                if holder is not None:
                    _kill_tree(holder.pid)
                sys.exit("live: no editor after %g min (is something else holding the Unreal slot?)" % timeout_min)
            time.sleep(1)
    except BaseException:
        if holder is not None and not editor_pid():
            _kill_tree(holder.pid)
        raise
    if holder is not None:   # ours to set up: the toolset of tools/mcp, before the first script
        send({"script": (TOOLS / "attach.py").as_posix(), "env": {}}, "attach")
    print("live: editor open" + ("" if show or existing else " (headless)"), flush=True)


def send(job, name):
    INBOX.mkdir(parents=True, exist_ok=True)
    path = INBOX / ("%d_%s.json" % (time.time() * 1000, name))
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(job), encoding="utf-8")
    tmp.rename(path)
    return path.name


def _log_shows_shutdown_hung(quiet_sec=15):
    if not LOG.exists() or time.time() - LOG.stat().st_mtime < quiet_sec:
        return False
    try:
        with open(LOG, "rb") as fh:
            fh.seek(max(0, LOG.stat().st_size - 65536))
            tail = fh.read().decode("utf-8", "ignore")
        return bool(re.search(r"Log(Timing|Loading|Memory|Object|Networking)Profiler: Shutdown", tail))
    except OSError:
        return False


def stop(force=False):
    BOX.mkdir(parents=True, exist_ok=True)
    YIELD.write_text(str(os.getpid()), encoding="utf-8")
    # Queued _editor holders stay: turn.py gives the slot in order, so they cannot jump ahead of the run that asked.
    if force:
        for hpid in queued_holders():
            _kill_tree(hpid)
    pids = live_editor_pids()
    if not pids:
        ALIVE.unlink(missing_ok=True)
        PID_FILE.unlink(missing_ok=True)
        BUSY.unlink(missing_ok=True)
        YIELD.unlink(missing_ok=True)
        return
    if not force and BUSY.exists() and editor_pid() and not _log_shows_shutdown_hung(15):
        # A script is actively running inside the live editor: YIELD is set so it will close right after finishing.
        print("live: editor busy with a script; yield requested (will close when job finishes)", flush=True)
        return
    if editor_pid():
        send({"quit": True}, "quit")
    end = time.time() + 45
    while True:
        still = [p for p in live_editor_pids() if _pid_alive(p)]
        if not still:
            break
        if time.time() > end or _log_shows_shutdown_hung(15):
            for p in still:
                print(f"live: force-killing hung live editor {p}", flush=True)
                _kill_tree(p)
            break
        time.sleep(1)
    ALIVE.unlink(missing_ok=True)
    PID_FILE.unlink(missing_ok=True)
    BUSY.unlink(missing_ok=True)
    YIELD.unlink(missing_ok=True)
    time.sleep(2)  # let Windows release file locks and the turn.py slot
    print("live: editor closed", flush=True)


def run(script, env, timeout_min, show=False):
    script = Path(script).resolve()
    if not script.exists():
        sys.exit("live: no script %s" % script)
    start(show=show)
    seen = LOG.stat().st_size if LOG.exists() else 0
    name = send({"script": script.as_posix(), "env": env}, script.stem)
    end = time.time() + timeout_min * 60
    while not (DONE / name).exists():
        if not editor_pid():
            sys.exit("live: the editor closed during the script; log: %s" % LOG)
        if time.time() > end:
            sys.exit("live: still running after %g min (it goes on in the editor)" % timeout_min)
        time.sleep(0.5)
    time.sleep(0.5)  # the editor writes its log a little after
    with open(LOG, "rb") as f:
        f.seek(seen)
        new = f.read().decode("utf-8", "replace")
    for line in new.splitlines():
        if re.search(r"LogPython|HERO |SHOT |Fatal error", line):
            print(re.sub(r"^\[[^\]]*\]\[[^\]]*\]", "", line)[:300])
    result = json.loads((DONE / name).read_text(encoding="utf-8"))
    (DONE / name).unlink()
    print("live: %s in %s s" % ("FAILED" if result["error"] else "done", result["seconds"]))
    if result["error"]:
        sys.exit(result["error"])


def status():
    ready = editor_pid()
    all_live = live_editor_pids()
    queued = queued_holders()
    inbox_n = len(list(INBOX.glob("*.json"))) if INBOX.exists() else 0
    busy_info = ""
    if BUSY.exists():
        try:
            b = json.loads(BUSY.read_text(encoding="utf-8"))
            busy_info = f", running {Path(b.get('script', '?')).name} for {int(time.time() - b.get('started', time.time()))}s"
        except Exception:
            busy_info = ", busy"
    if ready:
        print(f"live: editor open (pid {ready}, inbox {inbox_n}{busy_info})")
    elif all_live:
        print(f"live: editor process present but NOT ready/alive (pids {all_live}, inbox {inbox_n})")
    else:
        print("live: no editor open")
    if queued:
        print(f"live: queued _editor holders: {queued}")
    if UE_INFO.exists():
        print("ue0 slot: " + UE_INFO.read_text(encoding="utf-8", errors="replace").strip())


def main():
    args = sys.argv[1:]
    what = args.pop(0) if args else "status"
    force = "--force" in args
    if force:
        args.remove("--force")
    timeout = 40.0
    if "--timeout" in args:
        at = args.index("--timeout")
        timeout = float(args[at + 1])
        del args[at:at + 2]
    show = "--show" in args
    if show:
        args.remove("--show")
    owner_pid = None
    if "--owner" in args:
        at = args.index("--owner")
        owner_pid = int(args[at + 1])
        del args[at:at + 2]
    if what == "_editor":
        sys.exit(run_editor(owner_pid, show))
    elif what == "start":
        start(show=show)
    elif what == "stop":
        stop(force=force)
    elif what == "status":
        status()
    elif what == "run" and args:
        run(args[0], dict(a.split("=", 1) for a in args[1:]), timeout, show)
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
