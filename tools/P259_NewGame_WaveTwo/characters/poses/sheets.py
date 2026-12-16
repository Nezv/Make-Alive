"""S119: the 5x2 sheets of one pose set, her and his, three-quarter and front (plain Python, Pillow).

    python tools/P259_NewGame_WaveTwo/characters/poses/sheets.py <set>      # firearm | melee | bare
"""
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

name = sys.argv[1]
START = {"firearm": 0, "melee": 10, "bare": 20}[name]  # Nez: all thirty numbered 1 to 30
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
PICS = ROOT / "work/gated/S119" / name
JSON = HERE / name / f"poses_{name}.json"
ids = [p["id"] for p in json.loads(JSON.read_text())["poses"]]
for who in ("her", "his"):
    for kind, suffix, out in (("three-quarter", "", f"{name}_{who}_5x2.png"), ("front", "_front", f"{name}_{who}_front_5x2.png")):
        tmp = Path(tempfile.mkdtemp())
        for i in ids:
            shutil.copy(PICS / f"{i}_{who}{suffix}.png", tmp / f"{i}.png")
        subprocess.check_call([sys.executable, str(HERE / "sheet.py"), str(tmp), str(JSON), str(ROOT / "work/gated/S119" / out),
                               f"S119 {name} ({START + 1}-{START + 10}), {who}, {kind}", str(START)])
        shutil.rmtree(tmp)
