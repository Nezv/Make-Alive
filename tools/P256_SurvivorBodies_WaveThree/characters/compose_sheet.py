"""Puts the pictures pool_sheet.py made into contact sheets (plain Python, Pillow).
    python tools/P256_SurvivorBodies_WaveThree/characters/compose_sheet.py <work dir> <out png prefix> [--cols 8]
Reads <work dir>/people.json and the *_face.png / *_body.png; writes <prefix>_faces.png and <prefix>_bodies.png.
Each cell is labelled with the id, sex, age, height and BMI (so a face that looks odd can be traced to its numbers)."""
import argparse
import json
from pathlib import Path

from PIL import Image, ImageDraw


def sheet(work, kind, cols, cell, out):
    people = json.load(open(work / "people.json"))
    rows = [(p, work / (p["id"] + "_" + kind + ".png")) for p in people]
    rows = [(p, f) for p, f in rows if f.exists()]
    if not rows:
        return None
    w, h = cell
    lab = 34
    n = len(rows)
    r = (n + cols - 1) // cols
    img = Image.new("RGB", (cols * w, r * (h + lab)), (24, 24, 24))
    d = ImageDraw.Draw(img)
    for i, (p, f) in enumerate(rows):
        x, y = (i % cols) * w, (i // cols) * (h + lab)
        img.paste(Image.open(f).convert("RGB").resize((w, h), Image.LANCZOS), (x, y))
        d.text((x + 6, y + h + 4), "%s %s %d" % (p["id"], p["sex"][0].upper(), p["age"]), fill=(235, 235, 235))
        d.text((x + 6, y + h + 18), "%d cm  BMI %.0f" % (round(p["height"]), p["bmi"]), fill=(160, 160, 160))
    img.save(out)
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("work")
    ap.add_argument("prefix")
    ap.add_argument("--cols", type=int, default=8)
    a = ap.parse_args()
    work = Path(a.work)
    print(sheet(work, "face", a.cols, (240, 240), Path(a.prefix + "_faces.png")))
    print(sheet(work, "body", min(a.cols, 8), (150, 300), Path(a.prefix + "_bodies.png")))
