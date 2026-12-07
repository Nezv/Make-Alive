"""S104: every garment of S100's patterns sewn on the built woman and made into a game mesh. Plain Python, about 2 min each.

    python tools/unreal/characters/dice/sew.py [pattern ...]

Needs unreal/Source_models/dice/*.fbx (export_hero.py). Out: models/dice/finished/her/her_<pattern>_game.glb and its maps.
A garment already finished is kept; delete its files to make it again.
"""
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
GARMENTS = ROOT / "tools/unreal/characters/garments"
OUT = ROOT / "models/dice"
PATTERNS = ["tee", "shirt", "hoodie", "jacket_work", "jacket_leather", "jeans", "skirt"]  # the boots: dress.py
BLENDER = subprocess.run(["powershell", "-NoProfile", "-File", str(ROOT / "tools/blender.ps1")],
                         capture_output=True, text=True, check=True).stdout.strip()
ENV = dict(os.environ, BLENDER=BLENDER, NOSHOW="1", GARMENT_BODY=str(OUT / "her.blend"))


def blender(script, *args):
    r = subprocess.run([BLENDER, "-b", "--factory-startup", "--python-exit-code", "1", "--python", str(script), "--",
                        *map(str, args)], capture_output=True, text=True, env=ENV)
    if r.returncode:
        sys.exit("%s failed\n%s\n%s" % (script.name, r.stdout[-3000:], r.stderr[-2000:]))
    return r.stdout


def main():
    (OUT / "garments/her").mkdir(parents=True, exist_ok=True)
    blender(ROOT / "tools/unreal/characters/dice/her_body.py", ROOT / "unreal/Source_models/dice", OUT)
    for pat in sys.argv[1:] or PATTERNS:
        if (OUT / f"finished/her/her_{pat}_game.glb").exists():
            continue
        start = time.time()
        subprocess.run([sys.executable, str(GARMENTS / "garment.py"), "female", pat, str(OUT / "garments/her"),
                        "0.016", "300", "700", "2"], check=True, env=ENV, stdout=subprocess.DEVNULL)
        blender(GARMENTS / "finish.py", OUT / "garments", "her", "female", pat, OUT / "finished")
        print("SEWN %s in %.0f s" % (pat, time.time() - start), flush=True)


main()
