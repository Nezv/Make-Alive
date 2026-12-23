#!/usr/bin/env python3
"""P367: pictures of the same four rooms in the game, at a chosen looted level (tools\\verify.py does the run).

    python tools\\P367_Interiors_WaveOne\\shoot.py run <out> --level 0..4 [--off] [--combat] [--city-seed 7]
    python tools\\P367_Interiors_WaveOne\\shoot.py sheet <out.png> <run> <run> ...   one row per run, one column per room
    python tools\\P367_Interiors_WaveOne\\shoot.py pair <out.png> <before> <after> <view>

--level forces every building to that level (-MALootedForce), --off draws the old facade surfaces and no litter
(-MAInteriorsOff), --combat adds verify's frame timings. The rooms come from the rolled layout and the library's
sidecars, so the same city seed always gives the same camera.
"""
import argparse
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import verify  # noqa: E402

LIBRARY = ROOT / "models" / "library"
# (name, room kinds in order of preference, what the building must also have, sidecar use)
PLACES = (("home", ("living", "bedroom"), (), ("residential", "mixed")),
          ("market", ("sales_floor", "shop"), ("checkout",), ()),
          ("office", ("office_open", "office"), (), ("commercial",)),
          ("kitchen", ("kitchen",), (), ("residential", "mixed")))
LEVELS = ("0 %", "25 %", "50 %", "75 %", "100 %")


def sidecar(name, cache={}):
    if name not in cache:
        cache[name] = verify.read_json(LIBRARY / f"{name}.json")
    return cache[name]


def world(building, lx, ly):
    """Lot point (metres, y into the lot) to the layout's [x, z]."""
    a = math.radians(-building["rotation"])
    ox, _, oz = building["origin"]
    y = -ly
    return [ox + lx * math.cos(a) - y * math.sin(a), oz + lx * math.sin(a) + y * math.cos(a)]


def floor_height(spec, level):
    return 0.0 if level == 0 else spec["ground_h"] + (level - 1) * spec["floor_h"]


def view_of(layout, building, room, name):
    data = sidecar(building["mesh"])
    x0, y0, x1, y1 = max(room["rects"], key=lambda r: (r[2] - r[0]) * (r[3] - r[1]))
    things = [(f["at"][0], -f["at"][2]) for f in data["furniture"] if f.get("room") == room["id"]]
    ix, iy = min(0.9, (x1 - x0) / 4), min(0.9, (y1 - y0) / 4)
    corners = [((x0, y0), (1, 1)), ((x1, y0), (-1, 1)), ((x1, y1), (-1, -1)), ((x0, y1), (1, -1))]

    def clear(corner):
        (cx, cy), (sx, sy) = corner
        return min((math.dist((cx + sx * ix, cy + sy * iy), t) for t in things), default=9.0)

    (cx, cy), (sx, sy) = max(corners, key=clear)
    far = (x1 if sx > 0 else x0) - sx * ix, (y1 if sy > 0 else y0) - sy * iy
    base = building["origin"][1] + floor_height(data["spec"], room["floor"])
    cam = world(building, cx + sx * ix, cy + sy * iy)
    look = world(building, far[0], far[1])
    # The survivor stands behind the camera, so their flashlight points into the room and they are not in the picture.
    stand = world(building, cx + sx * ix * 0.4, cy + sy * iy * 0.4)
    return {"name": name, "cam": cam + [base + 1.7], "look": look + [base + 0.45], "fov": 80, "stand": stand,
            "cmd": "MA.Flashlight 1"}


def rooms(layout):
    cx, cz = verify.town_centre(layout)
    near = sorted((b for b in layout["buildings"] if str(b.get("mesh", "")).startswith("lib_")),
                  key=lambda b: (math.hypot(b["origin"][0] - cx, b["origin"][2] - cz), b["id"]))
    views = []
    for name, kinds, needs, uses in PLACES:
        best = None
        for index, building in enumerate(near):
            data = sidecar(building["mesh"])
            found = data["rooms"]["rooms"]
            if uses and data["spec"].get("use") not in uses:
                continue
            kinds_here = {r["kind"] for r in found}
            if not set(needs) <= kinds_here or (name == "office" and "checkout" in kinds_here):
                continue
            for room in found:
                if room["kind"] not in kinds:
                    continue
                # Ground floor first (the survivor can stand there), then the preferred kind, a real supermarket for
                # the market, then the nearest.
                corner_shop = name == "market" and data["spec"].get("program") != "supermarket"
                key = (room["floor"] > 0, kinds.index(room["kind"]), corner_shop, index, room["id"])
                if best is None or key < best[0]:
                    best = (key, building, room)
        if best:
            _, building, room = best
            print(f"shoot: {name} = {building['id']} ({building['mesh']}) {room['id']} {room['kind']} "
                  f"floor {room['floor']}", flush=True)
            views.append(view_of(layout, building, room, name))
        else:
            print(f"shoot: no room for {name}", flush=True)
    return views


def run(options):
    extra = []
    if options.level is not None:
        extra.append(f"-MALootedForce={options.level}")
    if options.off:
        extra.append("-MAInteriorsOff")
    command = verify.game_command
    verify.game_command = lambda args: command(args) + extra
    verify.pick_views = rooms
    args = argparse.Namespace(packaged=False, package_exe=None, combat=options.combat, manual=False, world=False,
                              buildings=False, show=False, group_seed=options.group_seed, city_seed=options.city_seed,
                              views=None, out=options.out, timeout=options.timeout, cars=False)
    return verify.play(args)


def picture(run_dir, index):
    """The index-th room picture of a run (verify numbers them from 3)."""
    found = sorted(Path(run_dir).glob(f"{index + 3}_*.png"))
    return found[0] if found else None


def label(draw, at, text):
    from PIL import ImageFont
    font = ImageFont.truetype("arialbd.ttf", 22)
    draw.rectangle(draw.textbbox(at, text, font=font), fill=(0, 0, 0))
    draw.text(at, text, font=font, fill=(255, 255, 255))


def sheet(out, runs, names):
    from PIL import Image, ImageDraw
    w, h = 640, 360
    page = Image.new("RGB", (w * 3, h * len(runs)), "black")
    draw = ImageDraw.Draw(page)
    for row, run_dir in enumerate(runs):
        for column in range(3):
            shot = picture(run_dir, column)
            if shot:
                with Image.open(shot) as image:
                    page.paste(image.convert("RGB").resize((w, h)), (column * w, row * h))
            label(draw, (column * w + 8, row * h + 8), f"{PLACES[column][0]}  {names[row]}")
    page.save(out)
    print(out)


def pair(out, before, after, view):
    from PIL import Image, ImageDraw
    w, h = 960, 540
    page = Image.new("RGB", (w * 2, h), "black")
    draw = ImageDraw.Draw(page)
    for column, (run_dir, text) in enumerate(((before, "before"), (after, "after"))):
        with Image.open(picture(run_dir, view)) as image:
            page.paste(image.convert("RGB").resize((w, h)), (column * w, 0))
        label(draw, (column * w + 8, 8), text)
    page.save(out)
    print(out)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    one = commands.add_parser("run")
    one.add_argument("out")
    one.add_argument("--level", type=int, choices=range(5))
    one.add_argument("--off", action="store_true")
    one.add_argument("--combat", action="store_true")
    one.add_argument("--city-seed", type=int, default=7)
    one.add_argument("--group-seed", type=int, default=11)
    one.add_argument("--timeout", type=float, default=30)
    many = commands.add_parser("sheet")
    many.add_argument("out")
    many.add_argument("runs", nargs="+")
    many.add_argument("--names", nargs="+")
    two = commands.add_parser("pair")
    two.add_argument("out")
    two.add_argument("before")
    two.add_argument("after")
    two.add_argument("view", type=int)
    options = parser.parse_args()
    if options.command == "run":
        return run(options)
    if options.command == "sheet":
        sheet(options.out, options.runs, options.names or LEVELS)
    else:
        pair(options.out, options.before, options.after, options.view)
    return 0


if __name__ == "__main__":
    sys.exit(main())
