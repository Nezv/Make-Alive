"""The reference beside the render: python -I vs_ref.py <pose id> <reference folder>.

Writes library/gated/S119/melee/<id>_vs_ref.png: target.* (the chosen reference picture) | her three-quarter | her front | his
three-quarter, 520 px high, well under 2000 px wide so it can be read as a picture.
"""
import sys
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[5]
PICS = ROOT / "library/gated/S119/melee"
H = 520

pid, folder = sys.argv[1], Path(sys.argv[2])
target = sorted(folder.glob("target.*"))
if not target:
    sys.exit(f"no target.* picture in {folder}")
tg = Image.open(target[0]).convert("RGB")
tg.thumbnail((700, H))
tiles = [tg]
for suf in ("_her", "_her_front", "_his"):
    im = Image.open(PICS / f"{pid}{suf}.png").convert("RGB").crop((100, 10, 600, 690))
    tiles.append(im.resize((round(im.width * H / im.height), H)))
out = Image.new("RGB", (sum(t.width for t in tiles), H), (20, 20, 20))
x = 0
for t in tiles:
    out.paste(t, (x, 0))
    x += t.width
out.save(PICS / f"{pid}_vs_ref.png")
print("VSREF", PICS / f"{pid}_vs_ref.png", out.size)
