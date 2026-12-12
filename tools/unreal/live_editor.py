"""Inside the editor that tools/unreal/live.py keeps open: runs the scripts dropped into unreal/Saved/Live/inbox, one at a time.

A script run here finds `LIVE` among its globals:
  LIVE.state   a dict kept for as long as the editor is open (a stage built once, used by every later picture). Plain data and
               Unreal objects only: an instance of a script's class would keep that class's old code after the file is edited
  LIVE.defer() the script goes on over later ticks: call the function it returns when it has finished (with an error text if it failed)
Such a script never calls quit_editor: `if "LIVE" not in globals(): unreal.SystemLibrary.quit_editor()`."""
import json
import os
import sys
import time
import traceback
from pathlib import Path

import unreal

ROOT = Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())).parent
BOX = ROOT / "unreal/Saved/Live"
INBOX, DONE, ALIVE, YIELD, BUSY = BOX / "inbox", BOX / "done", BOX / "alive", BOX / "yield", BOX / "busy"
IDLE_TIMEOUT_SEC = float(os.environ.get("MA_LIVE_IDLE_SEC", "300"))  # auto-close after 5 min idle so UE slot is freed


class Live:
    def __init__(self):
        self.state = {}
        self.job = None  # (name, env before it, start time) while one runs
        self.deferred = False
        self.waited = 0  # ticks since the editor started
        self.polled = self.logged = 0.0
        self.last_active = time.time()
        self.quitting = False
        for d in (INBOX, DONE):
            d.mkdir(parents=True, exist_ok=True)
        self.handle = unreal.register_slate_post_tick_callback(self.tick)

    def calm_view(self):
        """Nobody works in this editor by hand (Nez · 12-12): only the viewport, no grid, gizmos or icons, panels hidden
        (immersive mode, the viewport's F11). Both are tried and logged; neither may stop the editor opening."""
        try:
            unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_set_game_view(True)
            unreal.log("LIVE game view on")
        except Exception as err:
            unreal.log_warning("LIVE game view failed: %s" % err)
        try:
            import ctypes
            user32 = ctypes.windll.user32
            hwnd = user32.GetForegroundWindow()
            pid = ctypes.c_ulong()
            user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            if pid.value == os.getpid():   # F11 goes to whatever has focus: only when that is this editor
                user32.keybd_event(0x7A, 0, 0, 0)
                user32.keybd_event(0x7A, 0, 2, 0)
                unreal.log("LIVE immersive toggled")
            else:
                unreal.log_warning("LIVE immersive skipped: the editor window is not in front")
        except Exception as err:
            unreal.log_warning("LIVE immersive failed: %s" % err)

    def defer(self):
        self.deferred = True
        job = self.job
        return lambda error=None: self.finish(job, error)

    def finish(self, job, error=None):
        if job is None or job is not self.job:
            return
        name, before, start = job
        for key, value in before.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value
        # the next script reads the tools' modules from disk again, as edited
        for mod, m in list(sys.modules.items()):
            if str(getattr(m, "__file__", "") or "").replace("\\", "/").startswith((ROOT / "tools").as_posix()) and mod != __name__:
                del sys.modules[mod]
        (DONE / name).write_text(json.dumps({"error": error, "seconds": round(time.time() - start, 1)}), encoding="utf-8")
        unreal.log("LIVE done %s%s" % (name, " FAILED" if error else ""))
        BUSY.unlink(missing_ok=True)
        self.job = None
        self.last_active = time.time()

    def request_quit(self, reason):
        if self.quitting:
            return
        self.quitting = True
        ALIVE.unlink(missing_ok=True)
        BUSY.unlink(missing_ok=True)
        YIELD.unlink(missing_ok=True)
        unreal.log("LIVE quit (%s)" % reason)
        unreal.SystemLibrary.quit_editor()

    def start(self, path):
        try:
            job = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return
        path.unlink()
        if job.get("quit"):
            self.request_quit("requested")
            return
        self.last_active = time.time()
        script, env = job["script"], job.get("env", {})
        self.job = (path.name, {k: os.environ.get(k) for k in env}, time.time())
        BUSY.write_text(json.dumps({"script": script, "started": time.time(), "pid": os.getpid()}), encoding="utf-8")
        self.deferred = False
        os.environ.update(env)
        unreal.log("LIVE run %s %s" % (script, env))
        mine = self.job
        sys.path.insert(0, str(Path(script).parent))
        try:
            code = compile(Path(script).read_text(encoding="utf-8-sig"), script, "exec")
            exec(code, {"__name__": "__main__", "__file__": script, "LIVE": self})
        except Exception:
            text = traceback.format_exc()
            unreal.log_error(text)
            self.finish(mine, text)
        finally:
            sys.path.pop(0)
        if not self.deferred:
            self.finish(mine)

    def tick(self, _dt):
        self.waited += 1
        now = time.time()
        if self.waited < 120 or now - self.polled < 0.25:  # 120: the editor finishes opening first
            return
        self.polled = now
        if self.quitting:
            return
        if not ALIVE.exists():
            ALIVE.write_text(str(os.getpid()), encoding="utf-8")
            self.last_active = now
            unreal.log("LIVE ready")
            self.calm_view()
        if now - self.logged > 300:  # keep log alive only while a job is actively running
            self.logged = now
            if self.job is not None:
                unreal.log("LIVE busy")
        if self.job is None:
            waiting = sorted(INBOX.glob("*.json"))
            if waiting:
                self.start(waiting[0])
            elif YIELD.exists():
                self.request_quit("yielded to waiting UE run")
            elif IDLE_TIMEOUT_SEC > 0 and now - self.last_active > IDLE_TIMEOUT_SEC:
                self.request_quit("idle %.0fs" % (now - self.last_active))


LIVE_SERVER = Live()
