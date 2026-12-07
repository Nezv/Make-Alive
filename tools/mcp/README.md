# Make Alive MCP: Claude working in an open Blender and an open Unreal

Everything here is local and made in this repo: Python standard library only, nothing downloaded.
`bridge_core.py` runs inside the editor and listens on **127.0.0.1 only** (never the network), and answers only requests
that carry the secret in `%LOCALAPPDATA%\MakeAlive\mcp_token` (`python tools\mcp\ma_mcp.py --init` makes it once).
`ma_mcp.py` is the MCP server Claude starts (`.mcp.json` in the project root); it connects to the open editors.

| Open | Command |
|---|---|
| Blender | `blender --python tools\mcp\blender_bridge.py` (port 47601; a window, leave it open) |
| Unreal | through `python tools\night\turn.py --ue --` : `UnrealEditor.exe <project> -ExecCmds="py '<repo>/tools/mcp/unreal_bridge.py'"` (port 47602). Holds the one Unreal slot while open |
| Check | `python tools\mcp\ma_mcp.py --test` |

Tools in Claude: `blender_exec(code)`, `unreal_exec(code)`, `bridges_status()`. Code runs in the editor's own Python, on
its main thread, with a namespace that keeps its variables between calls. Close the editor window to close the port.
A new Claude session is needed to see the tools after `.mcp.json` is added or changed (approve the server when asked).
