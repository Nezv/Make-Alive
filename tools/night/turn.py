"""Run a command when a slot is free: python tools/night/turn.py [--ue] [--stall MIN | --no-watch] -- <exe> <args>
Three slots for Blender; --ue is the single Unreal slot.

Nobody sits at the PC, so nothing may wait for a click (Nez · 2026-12-07):
  --ue  moves the autosaves a killed editor leaves aside before starting (else the editor opens "Restore Packages?"
        and waits), and kills the run if the log has not grown for MIN minutes (default 25: a dialog, a crash reporter
        or a hang). Exit code 124 then. --no-watch turns the watch off (an editor held open on purpose)."""
import msvcrt
import os
import pathlib
import subprocess
import sys
import time

root = pathlib.Path(__file__).resolve().parents[2]
slots = root / ".ws" / "turns"
slots.mkdir(parents=True, exist_ok=True)
at = sys.argv.index("--")
flags = sys.argv[1:at]
cmd = sys.argv[at + 1:]
name, count = ("ue", 1) if "--ue" in flags else ("slot", 3)
stall = 25.0
if "--stall" in flags:
    stall = float(flags[flags.index("--stall") + 1])
watch = "--ue" in flags and "--no-watch" not in flags


def set_autosaves_aside():
    saved = root / "unreal" / "Saved"
    auto = saved / "Autosaves"
    if auto.exists():
        try:
            auto.rename(saved / ("Autosaves.stale_" + time.strftime("%m%d_%H%M%S")))
        except OSError:
            pass
    old = sorted(saved.glob("Autosaves.stale_*"))
    for d in old[:-5]:   # keep the last five
        subprocess.call(["cmd", "/c", "rmdir", "/s", "/q", str(d)])


def newest_log():
    logs = root / "unreal" / "Saved" / "Logs"
    times = [f.stat().st_mtime for f in logs.glob("*.log")] if logs.exists() else []
    return max(times, default=0.0)


def run_watched():
    set_autosaves_aside()
    # -CrashForUAT: a crash does not open the crash reporter's window (and its "Restart" button) and wait for a click
    p = subprocess.Popen(cmd + (["-CrashForUAT"] if "unrealeditor" in cmd[0].lower() else []))
    started = time.time()
    while True:
        try:
            return p.wait(timeout=20)
        except subprocess.TimeoutExpired:
            pass
        last = max(newest_log(), started)
        if time.time() - last > stall * 60:
            print(f"turn.py: no log activity for {stall:g} min, killing the run (a dialog or a hang)", flush=True)
            subprocess.call(["taskkill", "/F", "/T", "/PID", str(p.pid)])   # /T: the crash reporter too
            return 124


asked = False
while True:
    for i in range(count):
        f = open(slots / f"{name}{i}", "a+")
        try:
            f.seek(0)
            msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)  # freed by Windows if we die
        except OSError:
            f.close()
            continue
        sys.exit(run_watched() if watch else subprocess.call(cmd))
    if name == "ue" and not asked:   # an editor kept open (tools/unreal/live.py) gives way to a run that waits
        asked = True
        for home in [root, *root.glob(".worktrees/*")]:   # the editor may have been opened from the tree
            if (home / "tools/unreal/live.py").exists():
                subprocess.call([sys.executable, str(home / "tools/unreal/live.py"), "stop"])
    time.sleep(3)
