"""Run inside the Unreal editor (a window; leave it open):
   UnrealEditor.exe <project> -ExecCmds="py '<this file>'"  (through tools\night\turn.py --ue, one Unreal at a time)
Starts the local command server (bridge_core.py) on 127.0.0.1:47602 and polls it every editor tick."""
import sys
from pathlib import Path

import unreal

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bridge_core  # noqa: E402

PORT = 47602
_srv = bridge_core.Server(PORT, {"unreal": unreal, "__name__": "mcp_unreal"})
_busy = [False]


def _tick(_dt):
    if _busy[0]:
        return
    _busy[0] = True
    try:
        _srv.poll()
    finally:
        _busy[0] = False


_handle = unreal.register_slate_post_tick_callback(_tick)
unreal.log("MCP bridge: Unreal listening on %s:%d" % (bridge_core.HOST, PORT))
