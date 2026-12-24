# The tools of a chat that works on Make Alive

`.mcp.json` in the project's root gives every Claude chat opened here these four (P371). They replace the bridge into an
open Blender and an open Unreal, which nothing had called in a month of work.

| Tool | Does in one call | By hand it was |
|---|---|---|
| `compile` | Compiles the C++, answers with the errors | `python tools\night\turn.py --ue -- powershell -NoProfile -File tools\unreal.ps1 -Compile`, a wait, a search through the output |
| `editor` | Runs Python in the kept-open headless editor | a script file, `python tools\unreal\live.py run <file>`, reading the pictures |
| `blender` | Runs Python in headless Blender | a script file, `python tools\night\turn.py -- <blender> -b --factory-startup --python <file>`, reading the pictures |
| `look` | Plays a new game, shows its pictures | `python tools\verify.py`, a `views.json` by hand, reading the pictures |

Each waits for its turn by itself, stops when the gate is closed, keeps its log (the last 60) in `work\gated\tools\`, and
brings back up to eight pictures the job made and printed the path of. A chat that is stopped ends its job.
The commands still work, for other programs and for what the tools do not do (`-Package`, `city.ps1`, probes).

Check: `python tools\mcp\game_tools.py compile`, `… editor '{"code": "print(1)"}'`. A chat open since before a change has the
old tools until it is started again.
