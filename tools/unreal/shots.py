"""Pictures of the street from the editor's files (F006), full screen on the monitor so Nez can watch (SPECS 7.20).

    python tools/unreal/shots.py <views file> <folder> [width height] [-- extra game arguments]

The views file is MALightingShots' (unreal/Plugins/MALighting/Source/MALighting/Public/MALightingShots.h): lines
`shot <name> <noon|sunrise|night> ex ey ez lx ly lz fov`, `cmd <console command>` before a shot. Every picture waits until
nothing is compiling, so there is no "Preparing shaders" text in one. The log line of each picture says its frame time.
MA_MAP=/Game/Maps/PropsRoom takes the pictures in another map (S133's furniture room); the default is the street.
Refuses to run while another Unreal process is running (one at a time on this PC).
"""
import os
import re
import subprocess
import sys
import time
from pathlib import Path

import live
import window

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
from exe_paths import unreal_dir  # noqa: E402
ENGINE = unreal_dir()
EDITOR = ENGINE / "Engine/Binaries/Win64/UnrealEditor.exe"


def busy():
    out = subprocess.run(["powershell", "-NoProfile", "-Command",
                          "Get-Process | Where-Object { $_.Name -match '^(UnrealEditor|UnrealBuildTool|MakeAlive)' -and -not $_.HasExited } | "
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
    log = ROOT / "unreal/Saved" / os.environ.get("MA_SHOTS_LOG", "shots_f006.log")  # S133: another name when a dead run still holds the file
    log.unlink(missing_ok=True)
    env = {**os.environ, "MA_SHOTS": str(folder), "MA_VIEWS": str(views)}
    map_arg = os.environ.get("MA_MAP", "/Game/Maps/Street")
    # Git Bash (MSYS2) rewrites /Game/... into C:/Program Files/Git/Game/... unless MSYS_NO_PATHCONV=1
    m = re.match(r"^[A-Za-z]:[/\\].*?(/Game/.*)$", map_arg.replace("\\", "/"))
    if m:
        map_arg = m.group(1)
    cmd = [str(EDITOR), str(ROOT / "unreal/MakeAlive.uproject"), map_arg, "-game", "-fullscreen",
           f"-ResX={width}", f"-ResY={height}", "-ForceRes", "-benchmark", "-fps=30", "-nosplash",
           "-NoSound", f"-abslog={log}"] + extra
    game = subprocess.Popen(cmd, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    seen = window.show(game.pid, running=lambda: game.poll() is None)
    print(seen or "WINDOW none appeared", flush=True)
    deadline = time.monotonic() + 3000
    while game.poll() is None:  # a game whose GPU hung stays open: end it now, not at the deadline
        crashed = log.exists() and "GPU crash detected" in log.read_text(errors="replace")
        if crashed or time.monotonic() > deadline:
            time.sleep(30 if crashed else 0)  # the crash dump is still being written
            game.kill()
            sys.exit(f"pictures {'hit a GPU crash' if crashed else 'hung'}; log: {log}")
        time.sleep(5)
    code = game.returncode
    text =log.read_text(errors="replace") if log.exists() else ""
    for line in text.splitlines():
        if re.search(r"SHOT |MALIGHT|Fatal error|LogMaterial.*Error|Failed to compile|LogPython: Error", line):
            print(re.sub(r"^\[[^\]]*\]\[[^\]]*\]", "", line)[:300])
    # the window can be the screen's size and the picture not (Windows' scaling): say what was really drawn
    for w, h in sorted(set(re.findall(r'Screenshot "[^"]*" taken with size: (\d+) x (\d+)', text))):
        print(f"PICTURES {w} x {h}" + ("" if (int(w), int(h)) == (width, height) else f": NOT the {width} x {height} asked for"))
    if "SHOT DONE" not in text:
        sys.exit(f"pictures failed (exit {code}); log: {log}")


main()
