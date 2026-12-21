"""P340: side-by-side before/after game-look sheet from work/gated/P340/{before,after}."""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
OUT = HERE.parents[1] / "work" / "gated" / "P340"


def font(size):
    for name in ("segoeui.ttf", "arial.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            pass
    return ImageFont.load_default()


def band(title, left, right, out):
    tiles = []
    for bid in left:
        a = Image.open(OUT / "before" / f"{bid}_street.png").convert("RGB")
        b = Image.open(OUT / "after" / f"{bid}_street.png").convert("RGB")
        tiles.append((bid, a, b))
    cols = 2
    rows = (len(tiles) + cols - 1) // cols
    tw, th = tiles[0][1].size
    head, gap = 54, 8
    cellw = tw * 2 + gap
    cellh = th + 34
    sheet = Image.new("RGB", (cols * cellw + gap, rows * cellh + head), (14, 16, 18))
    d = ImageDraw.Draw(sheet)
    d.text((16, 12), title, fill=(240, 240, 240), font=font(26))
    for i, (bid, a, b) in enumerate(tiles):
        x0 = (i % cols) * (cellw + gap) + gap // 2
        y0 = head + (i // cols) * cellh
        d.text((x0 + 6, y0 + 4), f"{bid}   BEFORE  |  AFTER (game palette)", fill=(225, 225, 225), font=font(19))
        sheet.paste(a, (x0, y0 + 34))
        sheet.paste(b, (x0 + tw + gap, y0 + 34))
    sheet.save(out)
    print("wrote", out)


if __name__ == "__main__":
    ids = ["lib_010", "lib_037", "lib_001", "lib_030", "lib_032", "lib_054"]
    OUT.mkdir(parents=True, exist_ok=True)
    band("P340 building look: street view, before / after", ids, None, OUT / "compare_before_after.png")
