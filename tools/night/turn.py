"""Run a command when a slot is free: python tools/night/turn.py [--ue] [--stall MIN | --no-watch] -- <exe> <args>
--wait-only waits without asking a live editor to close. A --ue run inside another --ue run goes straight on.
Three slots for Blender; --ue is the single Unreal slot, given in the order the runs asked for it (.ws/turns/queue).

Nobody sits at the PC, so nothing may wait for a click (Nez · 2026-12-07):
  --ue  moves the autosaves a killed editor leaves aside before starting (else the editor opens "Restore Packages?"
        and waits), and kills the run if the log has not grown for MIN minutes (default 25: a dialog, a crash reporter
        or a hang). Exit code 124 then. --no-watch turns the watch off (an editor held open on purpose)."""
import msvcrt
import os
import pathlib
import re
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
REAP_QUIET = 60   # s of log silence after the exit sequence before a hung editor is reaped
is_live_editor = any("live.py" in a.lower() for a in cmd) and "_editor" in cmd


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


EXIT_MARK = re.compile(r"Log(Timing|Loading|Memory|Object|Networking)Profiler: Shutdown")


def reap_exited_editors(run):
    """An editor that finished and logged its shutdown but never quits holds the one slot for 5-25 min (12-12: twice in
    an hour). Kills only the UnrealEditor processes of THIS run's tree, and only when all of these hold: the log shows the
    engine's exit sequence, nothing has been written to it for REAP_QUIET s, and the process is idle. A long job keeps
    logging (or never reaches the exit sequence), so it is never touched."""
    try:
        import psutil
        tree = psutil.Process(run.pid).children(recursive=True)
    except Exception:
        return
    for ed in tree:
        try:
            if ed.name().lower() not in ("unrealeditor.exe", "unrealeditor-cmd.exe"):
                continue
            args = ed.cmdline()
            abslog = next((a.split("=", 1)[1] for a in args if a.lower().startswith("-abslog=")), None)
            log = pathlib.Path(abslog.strip('"')) if abslog else root / "unreal" / "Saved" / "Logs" / "MakeAlive.log"
            # a log older than this editor is the previous run's (it ends in an exit sequence too): not ours to judge
            if not log.exists() or log.stat().st_mtime < ed.create_time() + 5 or time.time() - log.stat().st_mtime < REAP_QUIET:
                continue
            with open(log, "rb") as fh:
                fh.seek(max(0, log.stat().st_size - 65536))
                tail = fh.read().decode("utf-8", "ignore")
            if EXIT_MARK.search(tail):
                print(f"turn.py: reaping editor {ed.pid}: shutdown logged, silent {REAP_QUIET}s", flush=True)
                subprocess.call(["taskkill", "/F", "/T", "/PID", str(ed.pid)])
        except Exception:
            continue


def run_watched(stall_kill=True):
    if stall_kill:
        set_autosaves_aside()
    # -CrashForUAT: a crash does not open the crash reporter's window (and its "Restart" button) and wait for a click
    p = subprocess.Popen(cmd + (["-CrashForUAT"] if "unrealeditor" in cmd[0].lower() and stall_kill else []))
    started = time.time()
    while True:
        try:
            return p.wait(timeout=20)
        except subprocess.TimeoutExpired:
            pass
        if name == "ue":
            reap_exited_editors(p)
        last = max(newest_log(), started)
        if stall_kill and time.time() - last > stall * 60:
            print(f"turn.py: no log activity for {stall:g} min, killing the run (a dialog or a hang)", flush=True)
            subprocess.call(["taskkill", "/F", "/T", "/PID", str(p.pid)])   # /T: the crash reporter too
            return 124

def take_ticket():
    """A place in the Unreal queue: a file this process keeps locked. Windows frees the lock if the process dies."""
    folder = slots / "queue"
    folder.mkdir(exist_ok=True)
    path = folder / f"{time.time_ns():020d}_{os.getpid()}"
    f = open(path, "w")
    msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
    return path, f


def is_next(mine):
    """No older ticket is still held. The tickets of dead runs are cleared on the way."""
    for path in sorted(mine.parent.iterdir()):
        if path.name >= mine.name:
            return True
        try:
            with open(path, "r+") as f:
                msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
                msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)
            path.unlink()
        except FileNotFoundError:
            continue
        except OSError:
            return False       # still locked: that run is waiting ahead of us
    return True


def live_editor_holds():
    """The folder whose live editor (tools/unreal/live.py) has the slot now, or None."""
    try:
        text = (slots / "ue0.info").read_text(encoding="utf-8")
    except OSError:
        return None
    found = re.search(r"(\S:.*?|\S*)[\\/]tools[\\/]unreal[\\/]live\.py _editor", text)
    if not found:
        return None
    home = re.split(r"python\S*\s+", found[1])[-1]
    return pathlib.Path(home) if home else root


def slot_is_ours():
    """A run started inside another turn.py's Unreal run (verify.py and the probes ask for the slot themselves) already
    has the slot: waiting for it would wait for itself, for ever."""
    holder = os.environ.get("MA_UE_SLOT")
    if name != "ue" or is_live_editor or not holder:
        return False
    try:
        return f"pid={holder} " in (slots / "ue0.info").read_text(encoding="utf-8")
    except OSError:
        return False


if slot_is_ours():
    sys.exit(run_watched(True) if watch else run_watched(False))
ticket, ticket_file = take_ticket() if name == "ue" else (None, None)
last_ask = 0.0
while True:
    if ticket and not is_next(ticket):
        time.sleep(1)
        continue
    for i in range(count):
        f = open(slots / f"{name}{i}", "a+")
        try:
            f.seek(0)
            msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)  # freed by Windows if we die
        except OSError:
            f.close()
            continue
        if ticket:
            ticket_file.close()
            ticket.unlink(missing_ok=True)
        info = slots / f"{name}{i}.info"
        try:
            info.write_text(f"pid={os.getpid()} started={time.strftime('%Y-%m-%d %H:%M:%S')} cmd={' '.join(cmd)}\n", encoding="utf-8")
        except OSError:
            pass
        if name == "ue":
            os.environ["MA_UE_SLOT"] = str(os.getpid())
        try:
            code = run_watched(True) if watch else (run_watched(False) if name == "ue" else subprocess.call(cmd))
        finally:
            info.unlink(missing_ok=True)
        sys.exit(code)
    if name == "ue" and "--wait-only" not in flags and not is_live_editor and time.time() - last_ask >= 30:
        # an editor kept open (tools/unreal/live.py) gives way to the run that is next; re-check periodically
        last_ask = time.time()
        home = live_editor_holds()
        if home:
            subprocess.call([sys.executable, str(home / "tools/unreal/live.py"), "stop"])
    time.sleep(1)
