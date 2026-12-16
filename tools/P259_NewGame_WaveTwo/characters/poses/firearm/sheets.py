"""S119 firearm: the 5x2 sheets from the pictures (plain Python, Pillow). Her and his, three-quarter; and the fronts (what the game's camera sees).

    python tools/P259_NewGame_WaveTwo/characters/poses/firearm/sheets.py
"""
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[4]
PICS = ROOT / "work/gated/S119/firearm"
SHEET = HERE.parent / "sheet.py"
JSON = HERE / "poses_firearm.json"
import json

ids = [p["id"] for p in json.loads(JSON.read_text())["poses"]]
for who in ("her", "his"):
    for kind, suffix, out in (("three", "", f"firearm_{who}_5x2.png"), ("front", "_front", f"firearm_{who}_front_5x2.png")):
        tmp = Path(tempfile.mkdtemp())
        for i in ids:
            shutil.copy(PICS / f"{i}_{who}{suffix}.png", tmp / f"{i}.png")
        title = f"S119 firearm, {'her' if who == 'her' else 'him'}, {'three-quarter' if kind == 'three' else 'front'}"
        subprocess.check_call([sys.executable, str(SHEET), str(tmp), str(JSON), str(ROOT / "work/gated/S119" / out), title])
        shutil.rmtree(tmp)
