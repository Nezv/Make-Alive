"""P005: Nx2 contact sheets from library/gated/characters/M1_pilot/frames -> library/gated/characters/M1_pilot/sheets."""
import sys
from pathlib import Path
from PIL import Image, ImageDraw
D = Path(__file__).resolve().parents[4] / "library/gated/characters/M1_pilot"
SHEETS = {
    "{S}_looks_3x2": ["{S}_stock_close", "{S}_bare_full", "{S}_dressed_full", "{S}_worn_full", "{S}_worn_torso", "{S}_worn_legs"],
    "{S}_dressed_3x2": ["{S}_dressed_torso", "{S}_dressed_legs", "{S}_dressed_feet", "{S}_worn_torso", "{S}_worn_legs", "{S}_worn_feet"],
    "{S}_cuts_3x2": ["{S}_CutHead", "{S}_CutArmL", "{S}_CutArmR", "{S}_CutLegL", "{S}_CutLegR", "{S}_worn_full"],
    "{S}_lods_4x2": ["{S}_dressed_lod0", "{S}_dressed_lod1", "{S}_dressed_lod2", "{S}_dressed_lod3"],
}
def sheet(name, frames, cols, cell=(560, 700)):
    rows = 2
    img = Image.new("RGB", (cols * cell[0], rows * cell[1]), (24, 24, 26))
    for i, f in enumerate(frames):
        p = D / "frames" / (f + ".png")
        if not p.exists():
            continue
        im = Image.open(p).convert("RGB"); im.thumbnail(cell)
        x, y = (i % cols) * cell[0], (i // cols) * cell[1]
        img.paste(im, (x + (cell[0] - im.width) // 2, y + (cell[1] - im.height) // 2))
        ImageDraw.Draw(img).text((x + 6, y + 4), f, fill=(255, 255, 0))
    out = D / "sheets"; out.mkdir(exist_ok=True)
    img.save(out / (name + ".png")); print(out / (name + ".png"))
for S in (sys.argv[1:] or "FM"):
    for k, v in SHEETS.items():
        n = len(v); cols = 3 if n == 6 else 2
        if "4x2" in k:
            v = v + [f.replace("lod0", "lod0") for f in []]
            cols = 2; sheet(k.format(S=S).replace("4x2", "2x2"), [f.format(S=S) for f in v], 2, (560, 700)); continue
        sheet(k.format(S=S), [f.format(S=S) for f in v], 3)
