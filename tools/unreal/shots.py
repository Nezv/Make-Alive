"""Pictures of the street from the editor's files, drawn off screen (F006). No window opens.

    python tools/unreal/shots.py <views file> <folder> [width height] [-- extra game arguments]

The views file is MALightingShots' (unreal/Plugins/MALighting/Source/MALighting/Public/MALightingShots.h): lines
`shot <name> <noon|sunrise|night> ex ey ez lx ly lz fov`, `cmd <console command>` before a shot. Every picture waits until
nothing is compiling, so there is no "Preparing shaders" text in one. The log line of each picture says its frame time.
Refuses to run while another Unreal process is running (one at a time on this PC).
"""
import os
import re
import subprocess
import sys
from pathlib import Path

import live

ROOT = Path(__file__).resolve().parents[2]
ENGINE = Path(os.environ.get("UNREAL", r"C:\Program Files\Epic Games\UE_5.8"))
EDITOR = ENGINE / "Engine/Binaries/Win64/UnrealEditor-Cmd.exe"


def busy():
    out = subprocess.run(["powershell", "-NoProfile", "-Command",
                          "Get-Process | Where-Object { $_.Name -match '^(UnrealEditor|UnrealBuildTool|MakeAlive)' } | "
                          "ForEach-Object { $_.Name }"], capture_output=True, text=True).stdout.split()
    return out


def main():
    args = sys.argv[1:]
    extra = []
    if "--" in args:
        at = args.index("--")
        args, extra = args[:at], args[at + 1:]
    views, folder = Path(args[0]).resolve(), Path(args[1]).resolve()
    width, height = (int(args[2]), int(args[3])) if len(args) >= 4 else (1920, 1080)
    folder.mkdir(parents=True, exist_ok=True)
    live.stop()  # the editor kept open (live.py) closes: one Unreal at a time
    if busy():
        sys.exit(f"Unreal is running ({', '.join(busy())}): wait for it")
    log = ROOT / "unreal/Saved/shots_f006.log"
    log.unlink(missing_ok=True)
    env = {**os.environ, "MA_SHOTS": str(folder), "MA_VIEWS": str(views)}
    cmd = [str(EDITOR), str(ROOT / "unreal/MakeAlive.uproject"), "/Game/Maps/Street", "-game", "-windowed", "-RenderOffScreen",
           f"-ResX={width}", f"-ResY={height}", "-ForceRes", "-benchmark", "-fps=30", "-unattended", "-nosplash", "-nopause",
           "-NoSound", f"-abslog={log}"] + extra
    code = subprocess.call(cmd, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=3000)
    text = log.read_text(errors="replace") if log.exists() else ""
    for line in text.splitlines():
        if re.search(r"SHOT |MALIGHT|Fatal error|LogMaterial.*Error|Failed to compile|LogPython: Error", line):
            print(re.sub(r"^\[[^\]]*\]\[[^\]]*\]", "", line)[:300])
    if "SHOT DONE" not in text:
        sys.exit(f"pictures failed (exit {code}); log: {log}")


main()
