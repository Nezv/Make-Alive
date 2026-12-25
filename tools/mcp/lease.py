"""In the editor: holds its one place for a chat while that chat calls Epic's tools over HTTP (tools/mcp/door.py starts it).

live_editor.py runs one job at a time and gives way between jobs; Epic's server knows nothing of that. So a chat's calls are made
while this job runs: files beside LEASE say how it stands: .on (the editor is this chat's), .busy (a call is going), .off (give it back).
Between two calls it ends by itself when another job or run waits, or after IDLE seconds."""
import ctypes
import os
import time
from pathlib import Path

import unreal

IDLE = 20.0
base, owner = os.environ["LEASE"], int(os.environ["LEASE_PID"])
on, busy, off = (Path(base + end) for end in (".on", ".busy", ".off"))
box = Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_saved_dir())) / "Live"
done, last, looked = LIVE.defer(), [time.time()], [0.0]  # noqa: F821


def alive(pid):
    kernel = ctypes.windll.kernel32
    handle = kernel.OpenProcess(0x1000, False, pid)
    if not handle:
        return False
    code = ctypes.c_ulong()
    kernel.GetExitCodeProcess(handle, ctypes.byref(code))
    kernel.CloseHandle(handle)
    return code.value == 259


def tick(_dt):
    now = time.time()
    if now - looked[0] < 0.1:
        return
    looked[0] = now
    gone = not alive(owner)
    if busy.exists() and not gone:
        last[0] = now
        return
    waits = (box / "yield").exists() or any((box / "inbox").glob("*.json"))
    if not (gone or off.exists() or waits or now - last[0] > IDLE):
        return
    on.unlink(missing_ok=True)
    if busy.exists() and not gone:   # a call began in this very moment: it was promised the editor
        on.write_text(str(os.getpid()))
        return
    unreal.unregister_slate_post_tick_callback(handle)
    for f in (busy, off):
        f.unlink(missing_ok=True)
    done()


handle = unreal.register_slate_post_tick_callback(tick)
on.write_text(str(os.getpid()))
