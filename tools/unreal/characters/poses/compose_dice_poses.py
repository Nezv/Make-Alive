"""P011: joins library/gated/S119/p011/frames/seed_<n>.png (dice_poses_proof.py) into library/gated/S119/ingame_dice_3x2.png, 3 columns x 2 rows, six rolls."""
import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[4]
FR = ROOT / "library/gated/S119/p011/frames"
OUT = ROOT / "library/gated/S119/ingame_dice_3x2.png"
meta = json.loads((ROOT / "library/gated/S119/p011/p011.json").read_text())
seeds = [int(s) for s in meta["seeds"]][:6]
W, H = 900, 600
sheet = Image.new("RGB", (W * 3, H * 2), (10, 10, 12))
for i, seed in enumerate(seeds):
    im = Image.open(FR / ("seed_%d.png" % seed)).convert("RGB").resize((W, H), Image.LANCZOS)
    d = ImageDraw.Draw(im)
    m = meta["seeds"][str(seed)]
    d.text((10, 8), "roll %d: poses %s  (%s)" % (seed, "/".join(str(n) for n in m["poses_11_20"]), "".join(m["sexes"])), fill=(255, 255, 255))
    sheet.paste(im, ((i % 3) * W, (i // 3) * H))
sheet.save(OUT)
print(OUT)
