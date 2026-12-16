"""S104: every garment of S100's patterns sewn on the built woman and made into a game mesh. Plain Python, about 2 min each.

    python tools/P258_Clothes_WaveThree/characters/dice/sew.py [pattern ...]

Needs unreal/Source_models/dice/*.fbx (export_hero.py). Out: models/dice/finished/her/her_<pattern>_game.glb and its maps.
A garment already finished is kept; delete its files to make it again.
"""
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
GARMENTS = ROOT / "tools/P258_Clothes_WaveThree/characters/garments"
MALE = os.environ.get("DICE_WHO") == "male"  # S117: the man
P, SEX = ("his", "male") if MALE else ("her", "female")
SRC = ROOT / ("unreal/Source_models/dice_male" if MALE else "unreal/Source_models/dice")
OUT = ROOT / ("models/dice_male" if MALE else "models/dice")
PATTERNS = ["tee", "shirt", "hoodie", "jacket_work", "jacket_leather", "jeans", "skirt", "jeans2", "tee2", "henley2", "flannel2"]  # the boots: dress.py; jeans2: S118, wave 2
BLENDER = subprocess.run(["powershell", "-NoProfile", "-File", str(ROOT / "tools/blender.ps1")],
                         capture_output=True, text=True, check=True).stdout.strip()
ENV = dict(os.environ, BLENDER=BLENDER, NOSHOW="1", GARMENT_BODY=str(OUT / (P + ".blend")))


def blender(script, *args):
    r = subprocess.run([BLENDER, "-b", "--factory-startup", "--python-exit-code", "1", "--python", str(script), "--",
                        *map(str, args)], capture_output=True, text=True, env=ENV)
    if r.returncode:
        sys.exit("%s failed\n%s\n%s" % (script.name, r.stdout[-3000:], r.stderr[-2000:]))
    return r.stdout


def main():
    (OUT / "garments" / P).mkdir(parents=True, exist_ok=True)
    blender(ROOT / "tools/P258_Clothes_WaveThree/characters/dice/her_body.py", SRC, OUT)
    for pat in sys.argv[1:] or PATTERNS:
        if (OUT / f"finished/{P}/{P}_{pat}_game.glb").exists():
            continue
        start = time.time()
        subprocess.run([sys.executable, str(GARMENTS / "garment.py"), SEX, pat, str(OUT / "garments" / P),
                        "0.016", "300", "700", "2"], check=True, env=ENV, stdout=subprocess.DEVNULL)
        blender(GARMENTS / "finish.py", OUT / "garments", P, SEX, pat, OUT / "finished")
        made = OUT / "finished" / P / f"{P}_{pat}_construction.json"
        if made.exists():  # S118: the stitches, seams and pockets, drawn on the atlas
            subprocess.run([sys.executable, str(GARMENTS / "detail.py"), str(made), str(made.with_name(f"{P}_{pat}_detail.png")), "2048"],
                           check=True, stdout=subprocess.DEVNULL)
        print("SEWN %s in %.0f s" % (pat, time.time() - start), flush=True)


main()
