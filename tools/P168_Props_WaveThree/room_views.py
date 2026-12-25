"""P373: one camera inside each of the 23 kinds of building, at eye height, looking at what is new in the room.

    python tools/P168_Props_WaveThree/room_views.py <layout.json or preview.py's city_N.json> <views.json> [--want church cinema:foyer ...]
    python tools/verify.py --city-seed 4242 --group-seed 7 --views <views.json> --out <run folder>

A --want is <program>[:<room kind>][=<model>][#<n>]: without a kind, the room of that building with the most pieces of
batches 62 on; `=model` aims at that model (the room holding it); `#2` takes the second nearest building of the kind.
The building is the one nearest the town's centre. The survivor stands behind the camera, flashlight on."""
import argparse
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "P367_Interiors_WaveOne"))
sys.path.insert(0, str(ROOT / "tools" / "P168_Props_WaveThree" / "props"))
import batches  # noqa: E402
import shoot  # noqa: E402  (a lot point to the layout, floor heights)

KINDS = ("bank bar barn church cinema clothes construction diner factory fire_station garage gun_shop gym hardware hotel "
         "laundromat library motel parking petrol pharmacy town_hall warehouse").split()
NEW = {n for b in range(62, 72) for n, _ in batches.pieces(b)} | {
    "wall_curtain_right", "fire_engine", "parked_sedan", "parked_suv", "parked_pickup", "parked_van", "indoor_container"}


def is_new(model):
    return model in NEW or model.rsplit("_", 1)[0] in NEW


def inside(p, rects):
    return any(r[0] <= p[0] <= r[2] and r[1] <= p[1] <= r[3] for r in rects)


def sizes(cache={}):
    if not cache:
        for f in (ROOT / "assets/props/props.json", ROOT / "tools/P242_City_WaveFour/buildings/rooms/still.json"):
            cache.update({e["id"]: e["size_m"] for e in json.loads(f.read_text(encoding="utf-8"))})
    return cache


def view_of(layout, building, data, room, name, model=None):
    pieces = [((f["at"][0], -f["at"][2]), f["model"]) for f in data["furniture"] if f.get("room") == room["id"]]
    new = [p for p, m in pieces if (m == model if model else is_new(m))] or [p for p, _ in pieces]
    x0, y0, x1, y1 = max(room["rects"], key=lambda r: (r[2] - r[0]) * (r[3] - r[1]))
    cx, cy = sum(p[0] for p in new) / len(new), sum(p[1] for p in new) / len(new)
    if model:
        cx, cy = new[0]
    # eyes a step off the walls of the biggest rectangle (the survivor stands behind the eye): the new things in view, no tall
    # piece in the way
    inset = 0.9
    spots = []
    for i in range(17):
        t = i / 16
        xs, ys = x0 + inset + t * (x1 - x0 - 2 * inset), y0 + inset + t * (y1 - y0 - 2 * inset)
        spots += [(xs, y0 + inset), (xs, y1 - inset), (x0 + inset, ys), (x1 - inset, ys)]
    tall = [(p, sizes().get(m, (1, 1, 1))) for p, m in pieces]
    tall = [(p, min(s[0], s[2]) / 2) for p, s in tall if s[1] > 1.3 and p != (cx, cy)]

    def blocked(a, b):
        d = math.dist(a, b) or 1.0
        for p, r in tall:
            t = ((p[0] - a[0]) * (b[0] - a[0]) + (p[1] - a[1]) * (b[1] - a[1])) / (d * d)
            if 0.0 < t < 0.85 and math.dist(p, (a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1]))) < r + 0.1:
                return True
        return False

    def score(s):
        clear = min((math.dist(s, p) for p, _ in pieces), default=9.0)
        away = math.dist(s, (cx, cy))
        if model:
            return (min(clear, 1.0) >= 0.9, not blocked(s, (cx, cy)), -abs(away - 4.5), clear)
        seen = sum(1 for p in new if 1.5 < math.dist(s, p) < 14.0 and not blocked(s, p) and
                   abs(math.atan2(math.sin(math.atan2(p[1] - s[1], p[0] - s[0]) - math.atan2(cy - s[1], cx - s[0])),
                                  math.cos(math.atan2(p[1] - s[1], p[0] - s[0]) - math.atan2(cy - s[1], cx - s[0])))) < 0.75)
        return (min(clear, 1.0) >= 0.8, seen, min(away, 9.0), clear)

    eye = max(spots, key=score)
    base = building["origin"][1] + shoot.floor_height(data["spec"], room["floor"])
    away = math.dist(eye, (cx, cy)) or 1.0
    back = (eye[0] - (cx - eye[0]) / away * 0.6, eye[1] - (cy - eye[1]) / away * 0.6)
    height = next((f["at"][1] - 0.42 - shoot.floor_height(data["spec"], room["floor"]) for f in data["furniture"]
                   if model and f.get("room") == room["id"] and f["model"] == model), 0.0)
    look_up = height + sizes().get(model, (1, 1, 1))[1] * 0.5 if model else 0.85
    view = {"name": name, "cam": shoot.world(building, *eye) + [round(base + 1.65, 2)],
            "look": shoot.world(building, cx, cy) + [round(base + min(look_up, 2.6), 2)], "fov": 85,
            "stand": shoot.world(building, *back), "cmd": "MA.Flashlight 1"}
    if room["floor"]:
        view["stand_up"] = round(base, 2)
    return view


def as_game_layout(layout):
    """preview.py's city_<seed>.json in the words of the layout.json that verify.py writes."""
    if "library_mode" not in layout:
        return layout
    return {"spawn": layout["spawn"]["at"], "plazas": layout["surfaces"].get("plazas") or [],
            "buildings": [{"id": b["id"], "mesh": b.get("library"), "origin": b["placed"]["origin"],
                           "rotation": b["placed"]["rot_y"]} for b in layout["buildings"]]}


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("layout")
    p.add_argument("out")
    p.add_argument("--want", nargs="+", default=KINDS)
    a = p.parse_args()
    layout = as_game_layout(shoot.verify.read_json(a.layout))
    program = {e["id"]: e.get("program") for e in shoot.verify.read_json(shoot.LIBRARY / "library.json")["entries"]}
    cx, cz = shoot.verify.town_centre(layout)
    near = sorted((b for b in layout["buildings"] if b.get("mesh") in program),
                  key=lambda b: (math.hypot(b["origin"][0] - cx, b["origin"][2] - cz), b["id"]))
    views = []
    for want in a.want:
        text, _, nth = want.partition("#")
        text, _, model = text.partition("=")
        kind_of, _, kind = text.partition(":")
        skip = int(nth or 1) - 1
        for b in near:
            if program[b["mesh"]] != kind_of:
                continue
            if skip:
                skip -= 1
                continue
            data = shoot.sidecar(b["mesh"])
            count = lambda r: sum(1 for f in data["furniture"] if f.get("room") == r["id"] and is_new(f["model"]))
            rooms = [r for r in data["rooms"]["rooms"] if (r["kind"] == kind if kind else r["kind"] not in ("stair", "bathroom"))]
            if model:
                rooms = [r for r in rooms if any(f.get("room") == r["id"] and f["model"] == model for f in data["furniture"])]
            if not rooms:
                continue
            room = max(rooms, key=lambda r: (count(r), -r["floor"], r["area"]))
            views.append(view_of(layout, b, data, room, want.replace(":", "_").replace("=", "_").replace("#", "_"), model or None))
            print(f"{want}: {b['id']} {b['mesh']} {room['id']} floor {room['floor']} {room['area']:.0f} m2, {count(room)} new pieces")
            break
        else:
            print(f"{want}: none in this city")
    Path(a.out).write_text(json.dumps({"views": views}, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
