"""Run inside Blender:  blender --python tools/mcp/blender_bridge.py   (a window; leave it open).
Starts the local command server (bridge_core.py) on 127.0.0.1:47601 and keeps it polled from Blender's main thread."""
import sys
from pathlib import Path

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bridge_core  # noqa: E402

PORT = 47601
_srv = bridge_core.Server(PORT, {"bpy": bpy, "__name__": "mcp_blender"})


def _tick():
    _srv.poll()
    return 0.05   # seconds


bpy.app.timers.register(_tick, persistent=True)
print("MCP bridge: Blender listening on %s:%d" % (bridge_core.HOST, PORT))
