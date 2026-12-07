"""The S107 sheet: three columns by two rows, each picture captioned with the model's name and triangles, nothing
stretched. Plain Python (Pillow), after tools/props/pictures.py:

    python tools/props/sheet.py [renders/props] [library/gated/S107/batch1_sheet.png]

If the nearer looks are there too (pictures.py --close), a second 3 x 2 sheet of them goes beside it, *_details.png."""
import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[2]
ROWS = [[("cabinet_closed", "cabinet_closed", ""), ("shelf_full", "shelf_full", ""), ("armchair", "armchair", "")],
        [("cabinet_open", "cabinet_open", ""), ("shelf_empty", "shelf_empty", ""),
         ("armchair_back", "armchair", ", from behind")]]
CAPTION = 52
GAP = 4
BACK = (22, 22, 24)
DETAILS = [["cabinet_closed_close_1", "shelf_full_close_1", "armchair_close_1"],
           ["cabinet_open_close_1", "shelf_full_close_2", "armchair_close_2"]]
SIDE = 640


def font(size):
    for f in ("arialbd.ttf", "arial.ttf", "DejaVuSans-Bold.ttf"):
        try:
            return ImageFont.truetype(f, size)
        except OSError:
            pass
    return ImageFont.load_default()


def main():
    src = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "renders" / "props"
    out = Path(sys.argv[2]) if len(sys.argv) > 2 else ROOT / "library" / "gated" / "S107" / "batch1_sheet.png"
    info = {e["id"]: e for e in json.loads((ROOT / "assets" / "props" / "props.json").read_text(encoding="utf-8"))}
    w, h = Image.open(src / f"{ROWS[0][0][0]}.png").size
    sheet = Image.new("RGB", (3 * w + 2 * GAP, 2 * (h + CAPTION) + GAP), BACK)
    draw = ImageDraw.Draw(sheet)
    for r, row in enumerate(ROWS):
        for k, (picture, pid, note) in enumerate(row):
            x, y = k * (w + GAP), r * (h + CAPTION + GAP)
            sheet.paste(Image.open(src / f"{picture}.png").convert("RGB"), (x, y))
            text = f"{pid}{note}  ·  {info[pid]['triangles']:,} triangles"
            f = font(25)
            draw.text((x + (w - draw.textlength(text, font=f)) / 2, y + h + 11), text, fill=(232, 232, 232), font=f)
    out.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out, optimize=True)
    print(f"sheet: {out} ({sheet.width}x{sheet.height})")
    if all((src / f"{n}.png").exists() for row in DETAILS for n in row):
        close = Image.new("RGB", (3 * SIDE + 2 * GAP, 2 * SIDE + GAP), BACK)
        for r, row in enumerate(DETAILS):
            for k, n in enumerate(row):
                im = Image.open(src / f"{n}.png").convert("RGB").resize((SIDE, SIDE), Image.LANCZOS)
                close.paste(im, (k * (SIDE + GAP), r * (SIDE + GAP)))
        path = out.with_name(out.stem.replace("_sheet", "") + "_details.png")
        close.save(path, optimize=True)
        print(f"sheet: {path} ({close.width}x{close.height})")


if __name__ == "__main__":
    main()
