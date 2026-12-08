"""The editor kept open, in a window (CLAUDE.md): open it once, then every script runs in it in seconds instead of starting Unreal again.

    python tools/unreal/live.py run <script.py> [NAME=value ...] [--timeout MIN]   opens the editor first if none is open
    python tools/unreal/live.py start | stop | status

It holds the one Unreal slot (tools/night/turn.py) while open: `stop` before anything else needs Unreal (tools/unreal.ps1 and
tools/unreal/shots.py do that themselves). Scripts and what they may use: tools/unreal/live_editor.py."""
import ctypes
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

import window

ROOT = Path(__file__).resolve().parents[2]
ENGINE = Path(os.environ.get("UNREAL", r"C:\Program Files\Epic Games\UE_5.8"))
BOX = ROOT / "unreal/Saved/Live"
INBOX, DONE, ALIVE = BOX / "inbox", BOX / "done", BOX / "alive"
LOG = ROOT / "unreal/Saved/Logs/MakeAlive.log"
# one tree: the main folder's slot, whichever folder this file is run from
MAIN = Path(str(ROOT).split(os.sep + ".worktrees" + os.sep)[0])


def editor_pid():
    """The open editor's process id, or None."""
    try:
        pid = int(ALIVE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    kernel = ctypes.windll.kernel32
    handle = kernel.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
    if not handle:
        return None
    code = ctypes.c_ulong()
    kernel.GetExitCodeProcess(handle, ctypes.byref(code))
    kernel.CloseHandle(handle)
    return pid if code.value == 259 else None  # STILL_ACTIVE


def run_editor():
    """The long half, under turn.py: the editor window itself."""
    script = (ROOT / "tools/unreal/live_editor.py").as_posix()
    cmd = ('"%s" "%s" -ExecCmds="py \'%s\'" -NoMetaHumanAccountPortalLoginFallback -nosplash -NoSound -CrashForUAT'
           # a covered window would tick a few times a second and every picture would wait
           ' -ini:EditorSettings:[/Script/UnrealEd.EditorPerformanceSettings]:bThrottleCPUWhenNotForeground=False'
           % (ENGINE / "Engine/Binaries/Win64/UnrealEditor.exe", ROOT / "unreal/MakeAlive.uproject", script))
    try:
        editor = subprocess.Popen(cmd)
        print(window.show(editor.pid, running=lambda: editor.poll() is None) or "WINDOW none appeared", flush=True)
        return editor.wait()
    finally:
        ALIVE.unlink(missing_ok=True)


def start(timeout_min=15):
    if editor_pid():
        return
    for d in (INBOX, DONE):
        d.mkdir(parents=True, exist_ok=True)
        for f in d.glob("*"):
            f.unlink()
    ALIVE.unlink(missing_ok=True)
    cmd = [sys.executable, str(MAIN / "tools/night/turn.py"), "--ue", "--", sys.executable, str(Path(__file__).resolve()), "_editor"]
    # its own hidden console, outside this process's job, so the editor stays open after the caller ends
    flags = 0x08000000 | 0x00000200  # CREATE_NO_WINDOW, CREATE_NEW_PROCESS_GROUP
    with open(BOX / "editor.out", "w") as out:
        try:
            holder = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=out, stderr=out, creationflags=flags | 0x01000000)
        except OSError:
            holder = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=out, stderr=out, creationflags=flags)
    end = time.time() + timeout_min * 60
    while not editor_pid():
        if holder.poll() is not None:
            sys.exit("live: the editor closed while opening (exit %s); log: %s" % (holder.returncode, LOG))
        if time.time() > end:
            sys.exit("live: no editor after %g min (is something else holding the Unreal slot?)" % timeout_min)
        time.sleep(1)
    print("live: editor open", flush=True)


def send(job, name):
    path = INBOX / ("%d_%s.json" % (time.time() * 1000, name))
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(job), encoding="utf-8")
    tmp.rename(path)
    return path.name


def stop():
    if not editor_pid():
        return
    send({"quit": True}, "quit")
    end = time.time() + 180
    while editor_pid():
        if time.time() > end:
            sys.exit("live: the editor did not close (busy with a script?)")
        time.sleep(1)
    time.sleep(3)  # the process lets go of its files and of the slot
    print("live: editor closed")


def run(script, env, timeout_min):
    script = Path(script).resolve()
    if not script.exists():
        sys.exit("live: no script %s" % script)
    start()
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


def main():
    args = sys.argv[1:]
    what = args.pop(0) if args else "status"
    timeout = 40.0
    if "--timeout" in args:
        at = args.index("--timeout")
        timeout = float(args[at + 1])
        del args[at:at + 2]
    if what == "_editor":
        sys.exit(run_editor())
    elif what == "start":
        start()
    elif what == "stop":
        stop()
    elif what == "status":
        print("live: editor open (pid %s)" % editor_pid() if editor_pid() else "live: no editor open")
    elif what == "run" and args:
        run(args[0], dict(a.split("=", 1) for a in args[1:]), timeout)
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
