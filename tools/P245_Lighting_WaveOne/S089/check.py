"""What numbers can prove about the lighting.

    python tools/P245_Lighting_WaveOne/S089/check.py            the window, footprint and lamp data
    python tools/P245_Lighting_WaveOne/S089/check.py shots      also the pictures in models/night/S089/shots
"""
import json
import sys
from pathlib import Path

from PIL import Image

import street_data

ROOT = Path(__file__).resolve().parents[3]
SHOTS = ROOT / "models/night/S089/shots"
failed = []


def want(ok, what):
    print(("ok   " if ok else "FAIL ") + what)
    if not ok:
        failed.append(what)


def data():
    got = street_data.read(ROOT / "models/street")
    street = json.loads((ROOT / "models/street/street.json").read_text())
    shape = {b["id"]: b for b in got["buildings"]}
    windows = got["windows"]
    want(len(windows) > 300, f"{len(windows)} windows found")
    want(len({w["building"] for w in windows}) == len(shape), "every building has windows")
    # Out of the building: from just ahead of the pane, walking on leaves the footprint no later than
    # walking back does.
    def leaves(w, sign):
        c, n, foot = w["centre"], w["out"], shape[w["building"]]["footprint"]
        for step in range(1, 400):
            d = sign * step * 25
            if not street_data.inside(c[0] + n[0] * d, c[1] + n[1] * d, foot):
                return step
        return 400

    outward = sum(leaves(w, 1) <= leaves(w, -1) for w in windows)
    want(outward >= 0.97 * len(windows), f"{outward} of {len(windows)} panes face out of their building")
    want(all(len(w["tris"]) >= 3 and len(w["tris"]) % 3 == 0 for w in windows), "every pane has whole triangles")
    low = [w for w in windows if w["centre"][2] < shape[w["building"]]["bottom"]]
    want(not low, f"no window under the ground ({len(low)})")
    half = street["road_half"] * 100
    want(len(got["lamps"]) >= 6, f"{len(got['lamps'])} lamp posts")
    want(all(half < abs(at[0]) < half + 100 for at, _ in got["lamps"]), "posts stand on the pavement edge")
    far, near = sorted(street["side_street"])
    want(all(not far < at[1] / 100 < near for at, _ in got["lamps"]), "no post in the side street's mouth")


def light(name, box=None):
    """Mean displayed brightness 0..1, and the share of pixels that are black or burnt."""
    im = Image.open(SHOTS / f"{name}.png").convert("L")
    if box:
        w, h = im.size
        im = im.crop((int(box[0] * w), int(box[1] * h), int(box[2] * w), int(box[3] * h)))
    hist = im.histogram()
    total = sum(hist)
    return (sum(i * n for i, n in enumerate(hist)) / total / 255, sum(hist[:6]) / total, sum(hist[251:]) / total)


def pictures():
    for name in ("street_noon", "street_sunrise", "street_night", "inside_noon", "inside_night", "lamp_night"):
        if not (SHOTS / f"{name}.png").exists():
            want(False, f"{name}.png is missing")
            return
        mean, black, burnt = light(name)
        print(f"     {name}: mean {mean:.2f}, black {black:.0%}, burnt {burnt:.0%}")
    noon, night, sunrise = light("street_noon")[0], light("street_night")[0], light("street_sunrise")[0]
    want(0.3 < noon < 0.7, "noon is well exposed")
    want(0.04 < night < 0.28, "night is dark but not black")
    want(night < sunrise < noon * 1.1, "sunrise sits between night and noon")
    want(light("street_noon")[2] < 0.1, "noon is not burnt out")
    want(light("street_night")[1] < 0.35, "night keeps its shadows readable")
    for name in ("inside_noon", "inside_night"):
        mean, black, _ = light(name)
        want(mean > 0.05 and black < 0.4, f"{name} is readable")
    want(light("inside_noon")[0] < light("street_noon")[0] * 1.15, "indoors is no brighter than the street")


if __name__ == "__main__":
    data()
    if "shots" in sys.argv:
        pictures()
    print(f"{len(failed)} failed")
    sys.exit(1 if failed else 0)
