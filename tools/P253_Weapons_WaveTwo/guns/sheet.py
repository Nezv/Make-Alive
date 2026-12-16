"""The S026 sheet: Nez's quality reference first, then the nine guns, each from the side and three-quarter front,
labelled. Plain Python (Pillow), after tools/P253_Weapons_WaveTwo/guns/render.py:

    python tools/P253_Weapons_WaveTwo/guns/sheet.py [renders/guns] [work/gated/S026/guns_sheet.png]"""
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[3]
NAMES = ["p19", "p90", "type95", "ak47", "asval", "usas12", "spas12", "t5000", "dragunov"]
TITLES = ["P19", "P90", "Type 95", "AK-47", "AS Val", "USAS-12", "SPAS-12", "T-5000", "Dragunov"]
REF = ROOT / "library" / "references" / "ref_quality_weapon_model_1.png"
W, H = 800, 450
LABEL = 44


def font(size):
    for f in ("arialbd.ttf", "arial.ttf", "DejaVuSans-Bold.ttf"):
        try:
            return ImageFont.truetype(f, size)
        except OSError:
            pass
    return ImageFont.load_default()


def cell(images, title):
    """One gun: its pictures side by side under its name."""
    c = Image.new("RGB", (W * len(images), H + LABEL), (24, 24, 26))
    for i, im in enumerate(images):
        c.paste(im.convert("RGB").resize((W, H), Image.LANCZOS), (i * W, LABEL))
    ImageDraw.Draw(c).text((14, 6), title, fill=(230, 230, 230), font=font(30))
    return c


def main():
    src = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "renders" / "guns"
    out = Path(sys.argv[2]) if len(sys.argv) > 2 else ROOT / "work" / "gated" / "S026" / "guns_sheet.png"
    cells = [cell([Image.open(REF)], "Nez's reference")]
    for n, t in zip(NAMES, TITLES):
        cells.append(cell([Image.open(src / f"{n}_side.png"), Image.open(src / f"{n}_34.png")], t))
    cols = 2
    cw = 2 * W
    ch = H + LABEL
    rows = (len(cells) + 1 + cols - 1) // cols
    sheet = Image.new("RGB", (cols * cw, rows * ch), (24, 24, 26))
    # the reference sits alone in the first row, centred
    sheet.paste(cells[0], ((cols * cw - cells[0].width) // 2, 0))
    for i, c in enumerate(cells[1:]):
        r, k = divmod(i, cols)
        sheet.paste(c, (k * cw, (r + 1) * ch))
    out.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out, optimize=True)
    print(f"sheet: {out} ({sheet.width}x{sheet.height})")


if __name__ == "__main__":
    main()
