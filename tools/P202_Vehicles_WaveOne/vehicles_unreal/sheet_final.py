"""P319c: one 3x2 sheet per car from shots_final.py's pictures (plain Python, no Unreal):
columns intact / crashed / burned, top row day, bottom row night, view 1 (or --view 2).

    python tools/P202_Vehicles_WaveOne/vehicles_unreal/sheet_final.py [--cars sedan,taxi] [--view 1] [--tag final]
-> work/gated/P319/finish/<tag>_<car>_sheet[_v2].png"""
import argparse
from pathlib import Path

from PIL import Image, ImageDraw

OUT = Path(__file__).resolve().parents[3] / "work" / "gated" / "P319" / "finish"
ap = argparse.ArgumentParser()
ap.add_argument("--cars", default="sedan,taxi,police,van,ambulance,suv4x4,pickup")
ap.add_argument("--view", type=int, default=1)
ap.add_argument("--tag", default="final")
a = ap.parse_args()
for car in a.cars.split(","):
    cells = [OUT / f"{a.tag}_{car}_{s}_{w}_{a.view}.png" for w in ("day", "night") for s in ("intact", "crashed", "burned")]
    if not all(c.exists() for c in cells):
        print(f"{car}: missing {[c.name for c in cells if not c.exists()]}")
        continue
    ims = [Image.open(c).convert("RGB").resize((640, 380)) for c in cells]
    sheet = Image.new("RGB", (1920, 760))
    for i, im in enumerate(ims):
        sheet.paste(im, ((i % 3) * 640, (i // 3) * 380))
        ImageDraw.Draw(sheet).text(((i % 3) * 640 + 6, (i // 3) * 380 + 6), cells[i].stem, fill=(255, 255, 0))
    name = OUT / f"{a.tag}_{car}_sheet{'' if a.view == 1 else '_v2'}.png"
    sheet.save(name)
    print(name)
