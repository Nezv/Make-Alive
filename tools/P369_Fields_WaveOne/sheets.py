"""P369: the two sheets of reports/D02_city.md (Farms) from the pictures views.py took: the fields, and the hiding pairs.

    python tools\\P369_Fields_WaveOne\\sheets.py <fields run>[,<more runs>] <hiding run>

A view is taken from the first of the field runs that has it, so a later run of one crop can go in front.
"""
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[2]
WIDTH = 1400
FIELDS = [("corn_edge", "corn"), ("wheat_edge", "wheat"), ("sunflower_edge", "sunflower"),
          ("sorghum_edge", "sorghum"), ("soy_row", "soy"), ("cabbage_row", "cabbage"),
          ("pumpkin_row", "pumpkin"), ("stubble", "harvested"), ("ploughed", "ploughed"),
          ("orchard", "orchard"), ("neighbours", "two neighbours"), ("from_far", "from 150 m")]
HIDING = [("corn_zombie", "zombie standing 4 m away, in corn"), ("wheat_crouched", "crouched survivor, in wheat"),
          ("sunflower_zombie", "zombie standing 4 m away, in sunflowers")]


def picture(runs, name):
    """The first run's picture of that view (files are <number>_<name>.png), or None."""
    for run in runs:
        for path in run.glob("*.png"):
            head, _, rest = path.stem.partition("_")
            if head.isdigit() and rest == name:
                return Image.open(path).convert("RGB")
    return None


def grid(cells, columns, out):
    """cells: (picture, words); one with no picture is named and left out."""
    cells = [(p, words) for p, words in cells if p is not None]
    if not cells:
        raise SystemExit(f"no pictures for {out.name}")
    w = WIDTH // columns
    h = round(w * cells[0][0].height / cells[0][0].width)
    sheet = Image.new("RGB", (w * columns, h * ((len(cells) + columns - 1) // columns)), "black")
    draw = ImageDraw.Draw(sheet)
    font = ImageFont.load_default(size=17)
    for i, (image, words) in enumerate(cells):
        x, y = (i % columns) * w, (i // columns) * h
        sheet.paste(image.resize((w - 2, h - 2), Image.LANCZOS), (x, y))
        draw.rectangle([x, y, x + 12 + draw.textlength(words, font=font), y + 24], fill="black")
        draw.text((x + 6, y + 3), words, fill="white", font=font)
    sheet.save(out, quality=86)
    print(f"{out.relative_to(ROOT)} {sheet.width}x{sheet.height}, {len(cells)} pictures")


def main():
    fields, hiding = [[Path(run).resolve() for run in arg.split(",")] for arg in sys.argv[1:3]]
    pictures = ROOT / "reports/pictures"
    missing = [n for n, _ in FIELDS if picture(fields, n) is None]
    missing += [f"{n}_{kind}" for n, _ in HIDING for kind in ("with", "hidden") if picture(hiding, f"{n}_{kind}") is None]
    if missing:
        print("missing:", ", ".join(missing))
    grid([(picture(fields, n), words) for n, words in FIELDS], 3, pictures / "farms_fields.jpg")
    grid([(picture(hiding, f"{n}_{kind}"), f"{words}: {label}") for n, words in HIDING
          for kind, label in (("with", "crop drawn"), ("hidden", "crop hidden"))], 2, pictures / "farms_hiding.jpg")


if __name__ == "__main__":
    main()
