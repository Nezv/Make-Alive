"""The ways up each building, from the generator's own numbers, in Unreal's centimetres.

    climbs  each fire escape as one line the player follows: drop ladder, platforms, steep stairs, roof ladder, roof
    stairs  each inner stair as waypoints from the ground-floor landing out onto the roof, for the walk test

Run inside prep.py (Blender: exterior.py needs it). Writes <out>/routes.json.
"""
import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "buildings"))
import exterior as X  # noqa: E402

PAVEMENT = X.PAVEMENT_Z


def climb_lines(b):
    for e, fr, D, sw, u0, u1, levels, _ in X.fire_escape_plan(b):
        run = min(u1 - u0 - 0.9, b.fh * 0.62)
        on = D - sw / 2                                 # along the stair strip
        out = min(D + 0.1, b.clear[e] - 0.45)           # outside the platforms, for the straight ladders
        lu = u1 - 0.45
        line = [(lu, out, PAVEMENT), (lu, out, levels[0] - 0.04), (lu, on, levels[0] - 0.04)]
        for k in range(len(levels) - 1):
            z0, z1 = levels[k] - 0.04, levels[k + 1] - 0.04
            ua, ub = (u0 + 0.1, u0 + 0.1 + run) if k % 2 == 0 else (u1 - 0.1, u1 - 0.1 - run)
            line += [(ua, on, z0), (ub, on, z1)]
        top, ur = levels[-1] - 0.04, u0 + 0.45 if len(levels) % 2 == 0 else u1 - 0.75
        over = b.wall_top + 0.2
        line += [(ur, on, top), (ur, out, top), (ur, out, over), (ur, -0.2, over), (ur, -1.2, b.roof_z)]
        yield [fr.p(u, o, z) for u, o, z in line]


def stair_points(spec, st, exit_):
    k = 1 if st["axis"] == "y" else 0
    o = 1 - k
    box, zone = st["box"], st["zone"]
    width = zone[o + 2] - zone[o]
    land, length, lane = st["landing"], st["length"], st["lane"]

    def at(s, w, z):
        a = box[k] + s if st["end"] == "lo" else box[k + 2] - s
        c = zone[o] + w
        return (c, a, z) if k == 1 else (a, c, z)

    points, z0 = [], 0.0
    for level, f in enumerate(st["floors"]):
        z1 = spec["ground_h"] + level * spec["floor_h"]
        half = z0 + f["up"] * f["rise"]
        turn = (land + (f["up"] - 1) * f["going"] + length) / 2     # on the half landing
        points += [at(land / 2, lane / 2, z0), at(turn, lane / 2, half),
                   at(turn, width - lane / 2, half), at(land / 2, width - lane / 2, z1)]
        z0 = z1
    if exit_:
        door, out = exit_["door"], exit_["out"]
        points += [tuple(exit_["inside"]), (door[0] + out[0], door[1] + out[1], door[2])]
    return points, z0


def write(street_dir: Path, out: Path):
    street = json.loads((street_dir / "street.json").read_text())
    built = {v["id"]: v for v in json.loads((street_dir / "street_build.json").read_text())["buildings"]}
    climbs, stairs = [], []
    for placed in street["buildings"]:
        v = built[placed["id"]]
        origin, yaw = placed["godot"]["origin"], math.radians(-placed["godot"]["rot_y"])

        def world(p):
            # lot space (Blender, Z up) -> the building's own Unreal space (x, -y, z) -> turned and placed
            x, y, z = p[0], -p[1], p[2]
            return [round(100 * (origin[0] + x * math.cos(yaw) - y * math.sin(yaw)), 1),
                    round(100 * (origin[2] + x * math.sin(yaw) + y * math.cos(yaw)), 1),
                    round(100 * (origin[1] + z), 1)]

        b = X.Building(v["spec"], v["openings"])
        for line in climb_lines(b):
            points = [world(p) for p in line]
            # out of the wall: from the point over the roof edge back to the one outside it
            dx, dy = points[-3][0] - points[-2][0], points[-3][1] - points[-2][1]
            far = math.hypot(dx, dy)
            climbs.append({"id": placed["id"], "points": points, "out": [round(dx / far, 3), round(dy / far, 3), 0]})
        st = (v.get("rooms") or {}).get("stair")
        if st:
            points, roof = stair_points(v["spec"], st, v.get("roof_exit"))
            stairs.append({"id": placed["id"], "floors": len(st["floors"]), "points": [world(p) for p in points],
                           "roof": round(100 * (origin[1] + roof), 1)})
    (out / "routes.json").write_text(json.dumps({"climbs": climbs, "stairs": stairs}))
    print(f"ROUTES done: {len(climbs)} fire escapes, {len(stairs)} stairs")
