"""Only the lighting and building-material step of `tools/unreal.ps1 -Night`, for trying a change to a material or a shader (F006).

    python tools/unreal/world.py

Runs tools/night/S089/place.py in the editor (drawn off screen, no window): the buildings' materials, the window rooms, the lamps,
the rig in the Street map. It prints what the log says about it and every shader error. One Unreal process at a time: it
refuses while another is running.
"""
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ENGINE = Path(os.environ.get("UNREAL", r"C:\Program Files\Epic Games\UE_5.8"))
EDITOR = ENGINE / "Engine/Binaries/Win64/UnrealEditor-Cmd.exe"


def main():
    running = subprocess.run(["powershell", "-NoProfile", "-Command",
                              "Get-Process | Where-Object { $_.Name -match '^(UnrealEditor|UnrealBuildTool|MakeAlive)' } | "
                              "ForEach-Object { $_.Name }"], capture_output=True, text=True).stdout.split()
    if running:
        sys.exit(f"Unreal is running ({', '.join(running)}): wait for it")
    python = ROOT / "unreal/Content/Python"
    python.mkdir(parents=True, exist_ok=True)
    shutil.copy(ROOT / "tools/night/S089/init_unreal.py", python / "init_unreal.py")
    log = ROOT / "unreal/Saved/world_f006.log"
    log.unlink(missing_ok=True)
    env = {**os.environ, "MA_JOB": str(ROOT / "tools/night/S089/place.py"), "MA_STREET": str(ROOT / "models/street")}
    try:
        subprocess.call([str(EDITOR), str(ROOT / "unreal/MakeAlive.uproject"), "-RenderOffScreen", "-unattended", "-nosplash",
                         "-nopause", "-NoSound", f"-abslog={log}"], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    finally:
        shutil.rmtree(python, ignore_errors=True)
    text = log.read_text(errors="replace") if log.exists() else ""
    seen = set()
    for line in text.splitlines():
        if re.search(r"MAPLACE|MAJOB|LogPython: Error|Fatal error|error X\d+|Failed to compile|LogMaterial: Error|\(Row \d+|Traceback", line):
            line = re.sub(r"^\[[^\]]*\]\[[^\]]*\]", "", line)[:400]
            if line not in seen:
                seen.add(line)
                print(line)
    if "MAPLACE done" not in text:
        sys.exit(f"place failed; log: {log}")


main()
