"""P202b's sheets from the Unreal shots of tools/P202_Vehicles_WaveOne/vehicles_unreal/shots_vans.py (work/gated/vehicles/_p202b_*.png):

    python tools/P202_Vehicles_WaveOne/vehicles/sheets_vans.py

  P202b_street_3x2.png       top row day, bottom row night, the same three views of the twelve
  P202b_proportions_4x2.png  top: van, ambulance, 4x4, pickup (Unreal, the references' angle); bottom: ref 7 (van,
                             ambulance), ref 5 (the 4x4), the sedan beside the pickup (Unreal); each with its ratio table
  P202b_fleet.png            sedan, pickup, 4x4, van, ambulance, fronts on one line (Unreal)
The references are only read (library/references is never written)."""
import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[3]
G = ROOT / "work" / "gated" / "vehicles"
REF = ROOT / "library" / "references"
CW, CH = 640, 380


def font(size):
    for name in ("arialbd.ttf", "arial.ttf", "DejaVuSans.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default()


def fit(im, w=CW, h=CH):
    """Cropped to the cell's shape about its middle, then scaled."""
    im = im.convert("RGB")
    r = w / h
    if im.width / im.height > r:
        nw = int(im.height * r)
        x0 = (im.width - nw) // 2
        im = im.crop((x0, 0, x0 + nw, im.height))
    else:
        nh = int(im.width / r)
        y0 = (im.height - nh) // 2
        im = im.crop((0, y0, im.width, y0 + nh))
    return im.resize((w, h), Image.LANCZOS)


def label(im, text, lines=()):
    d = ImageDraw.Draw(im)
    f, fs = font(20), font(14)
    d.rectangle([0, 0, im.width, 30], fill=(0, 0, 0))
    d.text((10, 5), text, font=f, fill=(255, 255, 255))
    if lines:
        h = 18 * len(lines) + 8
        d.rectangle([0, im.height - h, 300, im.height], fill=(0, 0, 0))
        for i, ln in enumerate(lines):
            d.text((8, im.height - h + 4 + 18 * i), ln, font=fs, fill=(235, 235, 235))
    return im


def sheet(cells, cols, path):
    rows = (len(cells) + cols - 1) // cols
    out = Image.new("RGB", (CW * cols, CH * rows), (20, 20, 20))
    for i, c in enumerate(cells):
        out.paste(c, ((i % cols) * CW, (i // cols) * CH))
    out.save(path)
    print("wrote", path)


def main():
    cells = []
    for when in ("day", "night"):
        for n in (1, 2, 3):
            cells.append(label(fit(Image.open(G / f"_p202b_{when}_{n}.png")), f"{when} {n}"))
    sheet(cells, 3, G / "P202b_street_3x2.png")

    info = json.loads((ROOT / "assets" / "vehicles" / "vans.json").read_text(encoding="utf-8"))
    rat = info.get("ratios_by_model", {})

    def table(m, keys):
        r = rat.get(m, {})
        out = []
        for k, short in keys:
            ref, mod = r.get("reference", {}).get(k), r.get("model", {}).get(k)
            if ref and mod:
                out.append(f"{short}: ref {ref:.2f}  ours {mod:.2f}  ({(mod / ref - 1) * 100:+.1f}%)")
        return out
    keys = [("length_over_height", "L/H"), ("wheelbase_over_length", "wheelbase/L"),
            ("wheel_dia_over_length", "wheel/L"), ("glass_height_over_height", "glass/H")]
    top = [label(fit(Image.open(G / f"_p202b_studio_{m}.png")), name, table(m, keys))
           for m, name in (("van", "van (Unreal)"), ("ambulance", "ambulance (Unreal)"), ("suv4x4", "4x4 (Unreal)"),
                           ("pickup", "pickup (Unreal)"))]
    r7 = Image.open(REF / "ref_vehicles_7.jpg").convert("RGB")
    r5 = Image.open(REF / "ref_vehicles_5.jpg").convert("RGB")
    w, h = r7.size
    van_ref = r7.crop((0, int(h * 0.48), w, h))
    amb_ref = r7.crop((0, 0, w, int(h * 0.52)))
    fleet = Image.open(G / "_p202b_fleet.png").convert("RGB")
    fw, fh = fleet.size
    sedan_pick = fleet.crop((int(fw * 0.08), int(fh * 0.30), int(fw * 0.62), int(fh * 0.80)))
    bottom = [label(fit(van_ref), "ref 7: van"), label(fit(amb_ref), "ref 7: ambulance"), label(fit(r5), "ref 5: 4x4"),
              label(fit(sedan_pick), "the sedan's style: sedan + pickup (Unreal)")]
    sheet(top + bottom, 4, G / "P202b_proportions_4x2.png")

    f = fleet.copy()
    label(f, "sedan  |  pickup  |  4x4  |  van  |  ambulance   (Unreal, day)")
    f.save(G / "P202b_fleet.png")
    print("wrote", G / "P202b_fleet.png")


if __name__ == "__main__":
    sys.exit(main())
