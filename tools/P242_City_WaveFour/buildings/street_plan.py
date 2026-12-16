"""S012: a top-down plan of the shop street from models/street/street.json (or a seed). Plain Python with Pillow.

    python tools/P242_City_WaveFour/buildings/street_plan.py [--seed 2611 | --json models/street/street.json] [--out DIR]

Writes street_plan_seed<N>.png to work/gated/buildings/S012/: the road and pavements, the side street, every lot
(thin line), its footprint (filled by size), the stair core, street doors (red, with the way out), the spawn
and the far end. North is the far end of the street (-Z in the street's axes).
"""
import argparse
import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent.parent
sys.path.insert(0, str(HERE))
sys.dont_write_bytecode = True

import spec as S  # noqa: E402

PX = 9.0  # pixels per metre
SIZE_FILL = {1: (226, 214, 180), 2: (214, 190, 150), 3: (196, 160, 120), 4: (170, 130, 100), 5: (120, 132, 160)}


def font(size):
    for name in ("arial.ttf", "segoeui.ttf", "DejaVuSans.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default()


def draw(js: dict, out: Path) -> Path:
    xs = [p[0] for b in js["buildings"] for p in b["lot"]]
    x0, x1 = min(xs) - 6, max(xs) + 6
    z_hi, z_lo = js["end_z"] + 8, js["far_z"] - 8
    margin_top, legend_w = 60, 330
    W = int((x1 - x0) * PX) + legend_w
    H = int((z_hi - z_lo) * PX) + margin_top + 20
    img = Image.new("RGB", (W, H), (246, 245, 240))
    d = ImageDraw.Draw(img)

    def P(x, z):  # street x, z -> pixel; the far end (low z) at the top
        return ((x - x0) * PX, margin_top + (z_hi - z) * PX)

    def poly(pts, **kw):
        d.polygon([P(x, z) for x, z in pts], **kw)

    fx, rh = js["front_x"], js["road_half"]
    e0, e1 = js["end_z"], js["far_z"]
    s_hi, s_lo = js["side_street"]
    # the side street, then the main road and pavements on top
    poly([(x0, s_hi), (x1, s_hi), (x1, s_lo), (x0, s_lo)], fill=(96, 98, 104))
    poly([(-fx, e0), (fx, e0), (fx, e1), (-fx, e1)], fill=(200, 198, 192))
    poly([(-rh, e0), (rh, e0), (rh, e1), (-rh, e1)], fill=(70, 72, 78))
    z = e0 - 8
    while z > e1 + 6:
        poly([(-0.07, z), (0.07, z), (0.07, z - 3), (-0.07, z - 3)], fill=(230, 224, 190))
        z -= 7
    for ez in (e0 + 0.3, e1 - 0.3):  # the end walls
        poly([(x0, ez + 0.3), (x1, ez + 0.3), (x1, ez - 0.3), (x0, ez - 0.3)], fill=(140, 132, 120))
    f_small, f_mid, f_big = font(12), font(14), font(20)
    for b in js["buildings"]:
        poly(b["lot"], outline=(150, 150, 150))
        poly(b["footprint"], fill=SIZE_FILL[b["size"]], outline=(60, 50, 40))
        poly(b["core"], fill=(120, 110, 100), outline=(60, 50, 40))
        for dr in b["doors"]:
            x, _, zz = dr["at"]
            n = dr["normal"]
            t = (-n[1], n[0])
            a = (x - t[0] * dr["w"] / 2, zz - t[1] * dr["w"] / 2)
            c = (x + t[0] * dr["w"] / 2, zz + t[1] * dr["w"] / 2)
            d.line([P(*a), P(*c)], fill=(210, 40, 30), width=4)
            d.line([P(x, zz), P(x + n[0] * 1.6, zz + n[1] * 1.6)], fill=(210, 40, 30), width=2)
        cx = sum(p[0] for p in b["footprint"]) / len(b["footprint"])
        cz = sum(p[1] for p in b["footprint"]) / len(b["footprint"])
        label = [b["id"], f"{b['sector'].replace('_', ' ')} {b['use']}", f"size {b['size']}, {b['floors']} fl, {b['height']:.0f} m"]
        if b["corner"]:
            label.append("corner lot")
        px, pz = P(cx, cz)
        for i, line in enumerate(label):
            w = d.textlength(line, font=f_small)
            d.text((px - w / 2, pz - 26 + i * 14), line, fill=(20, 20, 20), font=f_small)
    sx, sz = P(0, 3.2)
    d.ellipse([sx - 7, sz - 7, sx + 7, sz + 7], fill=(30, 160, 60))
    d.text((sx + 10, sz - 8), "spawn", fill=(255, 255, 255), font=f_mid)
    d.text((P(0, e1)[0] - 30, P(0, e1)[1] + 6), "far end", fill=(20, 20, 20), font=f_mid)
    d.text((P(x1, s_hi)[0] - 110, P(0, (s_hi + s_lo) / 2)[1] - 8), "side street", fill=(255, 255, 255), font=f_mid)
    d.text((12, 14), f"The shop street, seed {js['seed']}: {len(js['buildings'])} buildings on {js['length']:.0f} m "
                     f"(S012, top down, far end at the top)", fill=(20, 20, 20), font=f_big)
    # legend
    lx = W - legend_w + 16
    ly = margin_top + 10
    d.text((lx, ly), "Footprint by size", fill=(20, 20, 20), font=f_mid)
    for i, (n, col) in enumerate(SIZE_FILL.items()):
        d.rectangle([lx, ly + 24 + i * 22, lx + 30, ly + 40 + i * 22], fill=col, outline=(60, 50, 40))
        d.text((lx + 40, ly + 24 + i * 22), f"size {n}", fill=(20, 20, 20), font=f_mid)
    ly += 24 + 5 * 22 + 14
    for col, what in (((120, 110, 100), "stair core"), ((210, 40, 30), "street door, and the way out"),
                      ((150, 150, 150), "lot line"),
                      ((200, 198, 192), "pavement (x = +-7 m)"), ((70, 72, 78), "road (x = +-4 m)")):
        d.rectangle([lx, ly, lx + 30, ly + 14], fill=col)
        d.text((lx + 40, ly - 1), what, fill=(20, 20, 20), font=f_mid)
        ly += 22
    ly += 10
    for b in js["buildings"]:
        line = f"{b['row']:<5} {b['id']}  {b['sector'][:3]} {b['use'][:3]} s{b['size']} {b['roof']}"
        d.text((lx, ly), line, fill=(40, 40, 40), font=f_small)
        ly += 15
    d.text((lx, ly + 10), "10 m", fill=(40, 40, 40), font=f_small)
    d.line([(lx, ly + 30), (lx + 10 * PX, ly + 30)], fill=(20, 20, 20), width=3)
    out.mkdir(parents=True, exist_ok=True)
    path = out / f"street_plan_seed{js['seed']}.png"
    img.save(path)
    return path


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int)
    ap.add_argument("--json", default=str(ROOT / "models" / "street" / "street.json"))
    ap.add_argument("--out", default=str(ROOT / "work" / "gated" / "buildings" / "S012"))
    a = ap.parse_args(argv)
    if a.seed is not None:
        js = S.street_json(S.make_street(a.seed))
    else:
        js = json.loads(Path(a.json).read_text(encoding="utf-8"))
    print("wrote", draw(js, Path(a.out)))


if __name__ == "__main__":
    main(sys.argv[1:])
