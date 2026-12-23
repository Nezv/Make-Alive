"""P369: pictures of the fields from the game. Rolls the city with tools/verify.py --manual, reads which crop each plot
got from the game's log (CITYCROPS field), and writes the views: each crop from its edge and along a row, the tall ones
from inside, two neighbours, far off, 60 m up, the hiding pairs (the same eye with the crop and with it hidden) and the
frame rate in the middle of a maize field.

    python tools\\P369_Fields_WaveOne\\views.py --seed 710684 [--out work\\gated\\P369\\run_710684] [--only corn,pairs]
"""
import argparse
import json
import math
import re
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ROW = {"corn": 0.65, "wheat": 0.2, "sunflower": 0.6, "sorghum": 0.65, "soy": 0.5, "cabbage": 0.75, "pumpkin": 2.4,
       "stubble": 0.2, "ploughed": 0.9, "orchard": 6.0, "pasture": 1.0}
TALL = ("corn", "sorghum", "sunflower", "wheat")
PLANTED = TALL + ("soy", "cabbage", "pumpkin")
EYE = 1.7
FIELD = re.compile(r"CITYCROPS field id=(\S+) crop=(\S+) at=\((-?[\d.]+), (-?[\d.]+)\) rows=(-?[\d.]+) area=(\d+)")


class Field:
    def __init__(self, fid, crop, rows, polygon):
        self.id, self.crop, self.polygon = fid, crop, polygon
        a = math.radians(rows)
        self.along, self.perp = (math.cos(a), math.sin(a)), (-math.sin(a), math.cos(a))
        us = [self.u(p) for p in polygon]
        vs = [self.v(p) for p in polygon]
        self.um, self.vm = (min(us) + max(us)) / 2, (min(vs) + max(vs)) / 2
        self.area = (max(us) - min(us)) * (max(vs) - min(vs))

    def u(self, p):
        return p[0] * self.along[0] + p[1] * self.along[1]

    def v(self, p):
        return p[0] * self.perp[0] + p[1] * self.perp[1]

    def at(self, u, v):
        return [round(self.along[0] * u + self.perp[0] * v, 2), round(self.along[1] * u + self.perp[1] * v, 2)]

    def ends(self, value, fixed_v=True):
        """Where the line v = value (or u = value) crosses the plot's outline: (lowest, highest) of the other one."""
        keys = (self.v, self.u) if fixed_v else (self.u, self.v)
        found = []
        for i, b in enumerate(self.polygon):
            a = self.polygon[i - 1]
            ka, kb = keys[0](a), keys[0](b)
            if (ka <= value < kb) or (kb <= value < ka):
                t = (value - ka) / (kb - ka)
                found.append(keys[1](a) + (keys[1](b) - keys[1](a)) * t)
        return (min(found), max(found)) if found else (0.0, 0.0)


def middle(polygon):
    xs, zs = zip(*polygon)
    return (min(xs) + max(xs)) / 2, (min(zs) + max(zs)) / 2


def view(name, cam, look, height=EYE, aim=1.0, fov=75, stand=None, cmd=""):
    out = {"name": name, "cam": [*cam, height], "look": [*look, aim], "fov": fov}
    if stand:
        out["stand"] = stand
    if cmd:
        out["cmd"] = cmd
    return out


def yaw(frm, to):
    return math.degrees(math.atan2(to[1] - frm[1], to[0] - frm[0]))


def crop_views(f):
    row = ROW[f.crop]
    # a line between two rows near the middle, and the two ends of it
    v = (math.floor(f.vm / row) + 0.5) * row if f.crop not in ("wheat", "stubble", "pumpkin") else f.vm
    u0, u1 = f.ends(v)
    stand = f.at(u0 - 14.0, v - 6.0)
    out = [view(f"{f.crop}_edge", f.at(u0 - 3.0, v - 5.0), f.at(u0 + 14.0, v + 5.0), aim=0.8, stand=stand),
           view(f"{f.crop}_row", f.at(u0 + 9.0, v), f.at(u0 + 29.0, v), aim=0.9, stand=stand)]
    if f.crop in TALL:
        um = f.um - 4.0
        out.append(view(f"{f.crop}_inside", f.at(um, v), f.at(um + 6.0, v + 8.0), aim=1.0, stand=stand))
    return out


def side_edge(f):
    """Along the plot's lower side (parallel to the rows): a u near the middle and where the first row stands there."""
    u = f.um
    v0, _ = f.ends(u, fixed_v=False)
    row = ROW[f.crop] if f.crop != "wheat" else 1.6
    first = math.ceil((v0 + 1.0) / row) * row
    return u, first, row


def pair(f, name, kind):
    """A body 4 m from a 1.7 m eye, a row or two inside the crop: with the crop, then with the plants hidden."""
    u, first, row = side_edge(f)
    deep = first + (1.5 * row if f.crop != "wheat" else 1.2)
    body = f.at(u, deep)
    eye = f.at(u, deep - 4.0)
    far = f.at(u + 60.0, first - 30.0)
    if kind == "zombie":
        stand, cmd = f.at(u - 20.0, first - 12.0), f"MA.Crops.Crouch 0; MA.Crops.Zombie {body[0]} {body[1]} {yaw(body, eye):.0f}"
    else:
        stand, cmd = body, f"MA.Crops.Zombie {far[0]} {far[1]} 0; MA.Crops.Crouch 1"
    return [view(f"{name}_with", eye, body, aim=0.8, fov=60, stand=stand, cmd="MA.City.Crops 1; " + cmd),
            view(f"{name}_hidden", eye, body, aim=0.8, fov=60, stand=stand, cmd="MA.City.Crops 0; " + cmd)]


def plan(fields, only):
    best = {}
    for f in sorted(fields, key=lambda f: -f.area):
        best.setdefault(f.crop, f)
    out = []
    for crop, f in best.items():
        if crop in PLANTED:
            out += crop_views(f)
        else:
            v = f.vm
            u0, _ = f.ends(v)
            out.append(view(crop, f.at(u0 - 4.0, v - 4.0), f.at(u0 + 16.0, v + 6.0), height=2.6, aim=0.3,
                            stand=f.at(u0 - 16.0, v - 8.0)))
    # two plots side by side, seen from over their common edge
    planted = [f for f in fields if f.crop in PLANTED]
    pairs = sorted(((math.dist(a.at(a.um, a.vm), b.at(b.um, b.vm)), a, b) for i, a in enumerate(planted)
                    for b in planted[i + 1:] if a.crop != b.crop), key=lambda x: x[0])
    if pairs:
        _, a, b = pairs[0]
        pa, pb = a.at(a.um, a.vm), b.at(b.um, b.vm)
        mid = [(pa[0] + pb[0]) / 2, (pa[1] + pb[1]) / 2]
        away = (-(pb[1] - pa[1]), pb[0] - pa[0])
        length = math.hypot(*away) or 1.0
        cam = [mid[0] + away[0] / length * 34.0, mid[1] + away[1] / length * 34.0]
        out.append(view("neighbours", cam, mid, height=9.0, aim=0.5, stand=[cam[0], cam[1]]))
    main = best.get("corn") or best.get("sorghum")
    if main:
        centre = main.at(main.um, main.vm)
        out.append(view("from_60m", [centre[0] - 45.0, centre[1] + 40.0], centre, height=60.0, aim=0.0, fov=70))
        out.append(view("from_far", [centre[0] - 115.0, centre[1] + 95.0], centre, height=7.0, aim=1.0, fov=55))
        out.append(view("straight_down", [centre[0], centre[1] + 0.5], centre, height=22.0, aim=0.0, fov=60))
        out += pair(main, f"{main.crop}_zombie", "zombie")
        out += pair(main, f"{main.crop}_crouched", "survivor")
    if "wheat" in best:
        out += pair(best["wheat"], "wheat_crouched", "survivor")
        out += pair(best["wheat"], "wheat_zombie", "zombie")
    if "sunflower" in best:
        out += pair(best["sunflower"], "sunflower_zombie", "zombie")
    if main:
        mid = main.at(main.um, (math.floor(main.vm / 0.65) + 0.5) * 0.65)
        ahead = main.at(main.um + 20.0, (math.floor(main.vm / 0.65) + 3.5) * 0.65)
        out.append(view("fps_in_corn", mid, ahead, stand=main.at(main.um - 25.0, main.vm - 25.0),
                        cmd="MA.City.Crops 1; MA.Crops.Crouch 0; MA.Crops.Fps 3"))
        # the same spot with the plants hidden: what of the frame time is the crops
        out.append(view("fps_no_crops", mid, ahead, stand=main.at(main.um - 25.0, main.vm - 25.0),
                        cmd="MA.City.Crops 0; MA.Crops.Crouch 0; MA.Crops.Fps 3"))
    if only:
        out = [v for v in out if any(word in v["name"] for word in only.split(","))]
    # a survivor who dies takes the camera to the next one, so nobody may be hurt while the pictures are taken
    if out:
        out[0]["cmd"] = ";".join(filter(None, ["MA.Dev.GodMode 1", "MA.Dev.FreezeZombies 1", out[0].get("cmd", "")]))
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--out")
    ap.add_argument("--only", help="views whose name holds one of these words")
    args = ap.parse_args()
    run = Path(args.out or ROOT / f"work/gated/P369/run_{args.seed}").resolve()
    game = subprocess.Popen([sys.executable, str(ROOT / "tools/verify.py"), "--city-seed", str(args.seed), "--manual",
                             "--out", str(run), "--timeout", "40"], cwd=ROOT)
    log, layout = run / "game.log", run / "layout.json"
    while game.poll() is None:
        time.sleep(3)
        if not layout.exists() or not log.exists():
            continue
        text = log.read_text(encoding="utf-8", errors="replace")
        if "CITYCROPS fields=" not in text:
            continue
        farms = [f["polygon"] for f in json.loads(layout.read_text(encoding="utf-8-sig"))["farms"] if len(f["polygon"]) >= 3]
        # the layout has no ids: the log's "at" is the middle of the plot's box
        fields = [Field(m[1], m[2], float(m[5]), min(farms, key=lambda poly: math.dist(middle(poly), (float(m[3]), float(m[4])))))
                  for m in FIELD.finditer(text)]
        views = plan(fields, args.only)
        (run / "views.tmp").write_text(json.dumps({"views": views}, indent=1), encoding="utf-8")
        (run / "views.tmp").replace(run / "views.json")
        print(f"views: {len(fields)} plots, {len(views)} views; crops " +
              ", ".join(sorted({f.crop for f in fields})), flush=True)
        break
    return game.wait()


if __name__ == "__main__":
    sys.exit(main())
