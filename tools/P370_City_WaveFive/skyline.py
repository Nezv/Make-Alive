"""P370: how a city stands up: its plan coloured by floors, two silhouettes, and numbers on repetition. Reads a layout the
game wrote (CITYLAYOUT dump city_<seed>.json, or the layout.json of tools/verify.py).

    python tools/P370_City_WaveFive/skyline.py --out sheet.png city_4242.json [more.json ...] [--library library.json]
    python tools/P370_City_WaveFive/skyline.py --numbers city_*.json          only the numbers
"""
import argparse
import json
import math
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RAMP = [(0, (222, 214, 190)), (2, (203, 178, 135)), (4, (183, 134, 92)), (7, (156, 86, 72)), (12, (112, 58, 88)),
        (20, (66, 48, 112)), (36, (20, 26, 70))]


def ramp(v):
    for (a, ca), (b, cb) in zip(RAMP, RAMP[1:]):
        if v <= b:
            t = (v - a) / (b - a)
            return tuple(round(x + (y - x) * t) for x, y in zip(ca, cb))
    return RAMP[-1][1]


def read(path, floors_of):
    doc = json.loads(Path(path).read_text(encoding="utf-8"))
    out = []
    for b in doc["buildings"]:
        mesh = b.get("library") or b.get("mesh") or b.get("archetype")
        fp = b["footprint"]
        cx = sum(p[0] for p in fp) / len(fp)
        cz = sum(p[1] for p in fp) / len(fp)
        out.append({"mesh": mesh, "fp": fp, "at": (cx, cz), "h": b["height"], "role": b.get("role", ""),
                    "floors": b.get("floors") or floors_of.get(mesh, 0), "facade": b.get("facade", -1),
                    "district": b.get("world_district", "")})
    return doc.get("seed"), out


def numbers(seed, bs):
    grid = defaultdict(list)
    for i, b in enumerate(bs):
        grid[int(b["at"][0] // 80), int(b["at"][1] // 80)].append(i)
    next_same = near_same = same_look = lone = 0
    for i, b in enumerate(bs):
        cx, cz = int(b["at"][0] // 80), int(b["at"][1] // 80)
        near = sorted((math.dist(b["at"], bs[j]["at"]), j) for gx in (-1, 0, 1) for gz in (-1, 0, 1)
                      for j in grid[cx + gx, cz + gz] if j != i)
        if not near:
            lone += 1
            continue
        next_same += any(bs[j]["mesh"] == b["mesh"] for _, j in near[:3])
        near_same += any(bs[j]["mesh"] == b["mesh"] for d, j in near if d < 70)
        same_look += any(bs[j]["mesh"] == b["mesh"] and bs[j]["facade"] == b["facade"] for d, j in near if d < 70)
    n = len(bs)
    fl = Counter(b["floors"] for b in bs)
    print(f"seed {seed}: {n} buildings of {len({b['mesh'] for b in bs})} models; the same model among the 3 nearest "
          f"{100 * next_same / n:.0f} %, within 70 m {100 * near_same / n:.0f} % (and the same colours {100 * same_look / n:.0f} %)")
    print("   floors " + " ".join(f"{k}:{fl[k]}" for k in sorted(fl)))
    print("   roles " + " ".join(f"{k}:{v}" for k, v in Counter(b["role"] for b in bs).most_common()))
    print("   models " + " ".join(f"{k}:{v}" for k, v in Counter(b["mesh"] for b in bs).most_common(12)))


def draw(seed, bs, width):
    from PIL import Image, ImageDraw, ImageFont
    font = ImageFont.truetype("arial.ttf", 22)
    xs = [p[0] for b in bs for p in b["fp"]]
    zs = [p[1] for b in bs for p in b["fp"]]
    # the middle of the mass, not the farms
    xs.sort(), zs.sort()
    k = len(xs) // 200
    x0, x1, z0, z1 = xs[k] - 60, xs[-k - 1] + 60, zs[k] - 60, zs[-k - 1] + 60
    s = width / max(x1 - x0, z1 - z0)
    ph = int((z1 - z0) * s)
    up = width / (x1 - x0)
    band = int(130 * up * 1.6) + 40
    im = Image.new("RGB", (width, ph + band * 2 + 30), (246, 245, 240))
    d = ImageDraw.Draw(im)
    for b in bs:
        d.polygon([((x - x0) * s, (z - z0) * s) for x, z in b["fp"]], fill=ramp(b["floors"]), outline=(90, 84, 78))
    d.text((8, 6), f"seed {seed}: {len(bs)} buildings, tallest {max(b['floors'] for b in bs)} floors", fill=(20, 20, 20), font=font)
    for row, (u, v, name) in enumerate(((0, 1, "from the south"), (1, 0, "from the east"))):
        lo, hi = (x0, x1) if u == 0 else (z0, z1)
        far, near = (z0, z1) if v == 1 else (x0, x1)
        ground = ph + band * (row + 1) + 10
        k2 = width / (hi - lo)
        for b in sorted(bs, key=lambda b: b["at"][v]):
            a = min(p[u] for p in b["fp"])
            c = max(p[u] for p in b["fp"])
            t = max(0.0, min(1.0, (b["at"][v] - far) / (near - far)))
            g = tuple(round(205 - 150 * t + e) for e in (0, 2, 8))
            d.rectangle([(a - lo) * k2, ground - b["h"] * k2 * 1.6, (c - lo) * k2, ground], fill=g)
        d.text((8, ground - band + 8), f"{name}, heights x1.6", fill=(90, 90, 90), font=font)
    return im


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("layouts", nargs="+")
    ap.add_argument("--out")
    ap.add_argument("--numbers", action="store_true")
    ap.add_argument("--library", default=str(ROOT / "models/library/library.json"))
    ap.add_argument("--width", type=int, default=1100)
    a = ap.parse_args()
    lib = json.loads(Path(a.library).read_text(encoding="utf-8"))
    floors_of = {e["id"]: e.get("spec", e).get("floors", e.get("floors", 0)) for e in lib["entries"]}
    ims = []
    for p in a.layouts:
        seed, bs = read(p, floors_of)
        numbers(seed, bs)
        if a.out and not a.numbers:
            ims.append(draw(seed, bs, a.width))
    if ims:
        from PIL import Image
        sheet = Image.new("RGB", (sum(i.width for i in ims) + 20 * (len(ims) - 1), max(i.height for i in ims)), (255, 255, 255))
        x = 0
        for i in ims:
            sheet.paste(i, (x, 0))
            x += i.width + 20
        sheet.save(a.out)
        print("wrote", a.out)


if __name__ == "__main__":
    main()
