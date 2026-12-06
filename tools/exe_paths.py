"""Where Blender is, for the Python tools: the same answer tools/blender.ps1 gives.
$env:BLENDER, else the path remembered in .ws/tools.json, else ask the PowerShell script (which
searches once and remembers)."""
import json
import os
import subprocess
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
