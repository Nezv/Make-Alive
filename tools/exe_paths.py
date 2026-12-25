"""Where Blender and Unreal are: the one place every tool asks.

Blender: the same answer tools/blender.ps1 gives. $env:BLENDER, else the path remembered in .ws/tools.json, else ask the
PowerShell script (which searches once and remembers).

Unreal: unreal_dir() for Python, `python tools/exe_paths.py unreal` for PowerShell. $env:UNREAL, else the version named by
"EngineAssociation" in unreal/MakeAlive.uproject, where Epic's launcher says it is installed. To move the game to another
version, change that one line."""
import json
import os
import subprocess
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parent


def _find(variable, key, script):
    given = os.environ.get(variable)
    if given and Path(given).is_file():
        return given
    try:
        known = json.loads((TOOLS.parent / ".ws" / "tools.json").read_text(encoding="utf-8-sig")).get(key)
    except (OSError, ValueError):
        known = None
    if known and Path(known).is_file():
        return known
    r = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(TOOLS / script)],
                       capture_output=True, text=True)
    if r.returncode != 0 or not r.stdout.strip():
        raise SystemExit(f"{key} not found: set {variable} to the exe path. {r.stderr.strip()}")
    return r.stdout.strip().splitlines()[-1]


def blender():
    return _find("BLENDER", "blender", "blender.ps1")


def unreal_dir():
    """The engine's folder (the one that holds Engine)."""
    marker = Path("Engine/Build/Build.version")
    given = os.environ.get("UNREAL")
    if given:
        if (Path(given) / marker).is_file():
            return Path(given)
        raise SystemExit(f"Unreal not found at {given} ($env:UNREAL)")
    project = TOOLS.parent / "unreal" / "MakeAlive.uproject"
    version = json.loads(project.read_text(encoding="utf-8-sig"))["EngineAssociation"]
    places = [Path.home() / "Epic Games" / f"UE_{version}",
              Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "Epic Games" / f"UE_{version}"]
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Epic Games\Unreal Engine\Builds") as builds:
            places.insert(0, Path(winreg.QueryValueEx(builds, version)[0]))
    except OSError:
        pass
    for place in places:
        if (place / marker).is_file():
            return place
    raise SystemExit(f"Unreal {version} not found: install it, or set $env:UNREAL to the engine's folder")


if __name__ == "__main__":
    if sys.argv[1:] != ["unreal"]:
        raise SystemExit("python tools/exe_paths.py unreal")
    print(unreal_dir())
