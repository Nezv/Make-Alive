"""P019: joins work/gated/physics/parts/<Who>_<stage>.png into ragdoll_proof_3x2.png (3 columns: flinch, mid-fall, settled; 2 rows: woman, man).
    python tools/P015_Physics_WaveOne/physics/ragdoll_sheet.py [--out PATH]"""
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[3]
PARTS = ROOT / "work/gated/physics/parts"
OUT = ROOT / "work/gated/physics/ragdoll_proof_3x2.png"
COLUMNS = [("1_flinch", "hit in the shoulder: flinch (0.07 s)"), ("2_fall", "lethal hit: mid-fall (0.55 s)"), ("3_settled", "settled and sleep-frozen")]
ROWS = [("Female", "woman"), ("Male", "man")]
W = 720


def main():
    tiles = []
    for who, _ in ROWS:
        for stage, _ in COLUMNS:
            f = PARTS / ("%s_%s.png" % (who, stage))
            if not f.exists():
                sys.exit("missing " + str(f))
            im = Image.open(f).convert("RGB")
            tiles.append(im.resize((W, round(im.height * W / im.width))))
    h = tiles[0].height
    sheet = Image.new("RGB", (W * 3, h * 2), (16, 16, 18))
    draw = ImageDraw.Draw(sheet)
    try:
        font = ImageFont.truetype("arial.ttf", 22)
    except OSError:
        font = ImageFont.load_default()
    for i, tile in enumerate(tiles):
        x, y = (i % 3) * W, (i // 3) * h
        sheet.paste(tile, (x, y))
        label = "%s: %s" % (ROWS[i // 3][1], COLUMNS[i % 3][1])
        draw.rectangle([x, y, x + W, y + 34], fill=(0, 0, 0))
        draw.text((x + 10, y + 5), label, fill=(235, 235, 235), font=font)
    sheet.save(OUT)
    print("wrote", OUT, sheet.size)


if __name__ == "__main__":
    if "--out" in sys.argv:
        OUT = Path(sys.argv[sys.argv.index("--out") + 1])
    main()
