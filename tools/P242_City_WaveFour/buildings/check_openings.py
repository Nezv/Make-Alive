"""S008 check, plain Python: the openings of the fixtures and 300 seeds, and the geometry of every family.

    python tools/P242_City_WaveFour/buildings/check_openings.py [--seeds 300]
"""
import argparse
import math
import random
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

import openings as O  # noqa: E402
import stub  # noqa: E402

try:
    import spec as specs_module  # noqa: E402
except ImportError:
    specs_module = None

KEYS = {"id", "kind", "edge", "floor", "u", "sill", "w", "h", "style"}
KINDS = {"window", "door", "shopfront", "garage", "balcony_door", "vent"}
SLOTS = {"wall", "wall_alt", "trim", "frame", "glass", "roof", "metal", "ground", "interior_wall", "floor"}
CORNER, SLAB, SPREAD = 0.6, 0.3, 0.40
EPS = 1e-6


class Report:
    def __init__(self):
        self.failures = defaultdict(list)
        self.checked = Counter()

    def expect(self, ok, rule, where):
        self.checked[rule] += 1
        if not ok:
            self.failures[rule].append(where)

    def finish(self):
        for rule, n in self.checked.items():
            bad = self.failures.get(rule, [])
            print(f"{'FAIL' if bad else 'ok  '}  {rule}  ({n} checked{f', {len(bad)} wrong' if bad else ''})")
            for line in bad[:6]:
                print("        ", line)
        return 1 if self.failures else 0


def behind_is_core(s, o, reach):
    """Casts short rays inwards along the hole: does one of them reach the stair core?"""
    core = s.get("core")
    if not core:
        return False
    a, d, n, _ = O.edge_frame(s, o["edge"])
    steps = int(o["w"] / 0.05) + 1
    for i in range(steps + 1):
        u = o["u"] + 0.01 + (o["w"] - 0.02) * i / steps
        for k in range(1, 21):
            t = reach * k / 20
            x, y = a[0] + d[0] * u + n[0] * t, a[1] + d[1] * u + n[1] * t
            if core["x"] < x < core["x"] + core["w"] and core["y"] < y < core["y"] + core["d"]:
                return True
    return False


def check_building(r, s, found):
    name = s["id"]
    r.expect(found == O.plan_openings(s), "same spec, same openings", name)
    r.expect(len({o["id"] for o in found}) == len(found), "ids are unique", name)
    floors = defaultdict(list)
    for o in found:
        where = f"{name} {o['id']} {o['style']} u={o['u']} sill={o['sill']} {o['w']}x{o['h']}"
        r.expect(set(o) == KEYS and o["kind"] in KINDS and o["style"] in O.FAMILIES, "contract format", where)
        r.expect(0 <= o["edge"] < len(s["footprint"]) and 0 <= o["floor"] < s["floors"], "edge and floor exist", where)
        length = O.edge_frame(s, o["edge"])[3]
        height = O.floor_height(s, o["floor"])
        r.expect(o["u"] >= CORNER - EPS and o["u"] + o["w"] <= length - CORNER + EPS, "0.6 m clear of corners", where)
        r.expect(o["sill"] >= -EPS and o["sill"] + o["h"] <= height - SLAB + EPS, "clear of the floor slabs", where)
        u0, u1, z0, z1 = O.opening_bounds(o)
        r.expect(u0 >= -EPS and u1 <= length + EPS and z0 >= -EPS and z1 <= height + EPS,
                 "trim stays on its own wall and floor", where)
        r.expect(not behind_is_core(s, o, s["wall_t"] + 0.9), "nothing opens onto the stair core", where)
        floors[(o["edge"], o["floor"])].append(o)
    for (edge, floor), group in floors.items():
        group.sort(key=lambda o: o["u"])
        for a, b in zip(group, group[1:]):
            r.expect(a["u"] + a["w"] < b["u"] - EPS and O.opening_bounds(a)[1] <= O.opening_bounds(b)[0] + EPS,
                     "no two openings overlap", f"{name} {a['id']} {a['style']} / {b['id']} {b['style']}")
    entrance = [o for o in found if o["floor"] == 0 and o["edge"] in s["street_edges"]
                and o["kind"] in ("door", "shopfront") and o["w"] >= 1.0 and o["h"] >= 2.2]
    r.expect(bool(entrance), "a street door at least 1.0 x 2.2", f"{name} {s['sector']} {s['use']} size {s['size']}")
    r.expect(bool(found) and found[0] in entrance and found[0]["edge"] == s["street_edges"][0],
             "the first entry is the front door", name)


def check_mesh(r, style, o, wall_t, variant):
    o = dict(o, variant=variant)
    mesh = O.opening_parts(o, {"wall_t": wall_t, "seed": 0})
    where = f"{style} {o['w']}x{o['h']} wall {wall_t} v{variant}"
    side, below, above = O.trim_of(style, o["w"], o["sill"])
    (x0, x1), (y0, y1), (z0, z1) = mesh.bounds()
    r.expect(x0 >= -side - 0.002 and x1 <= o["w"] + side + 0.002 and z0 >= -below - 0.002
             and z1 <= o["h"] + above + 0.002, "geometry stays inside its declared trim",
             f"{where}: x {x0:.3f}..{x1:.3f} z {z0:.3f}..{z1:.3f}, trim {side:.2f} {below:.2f} {above:.2f}")
    for verts, faces, mat, group in mesh.solids:
        edges = Counter((f[i], f[(i + 1) % len(f)]) for f in faces for i in range(len(f)))
        closed = all(n == 1 and edges.get((b, a)) == 1 for (a, b), n in edges.items())
        r.expect(closed and O.signed_volume(verts, faces) > 1e-8, "solids closed, normals outwards", where)
        for f in faces:
            nx = ny = nz = 0.0
            for i in range(len(f)):
                ax, ay, az = verts[f[i]]
                bx, by, bz = verts[f[(i + 1) % len(f)]]
                nx += (ay - by) * (az + bz)
                ny += (az - bz) * (ax + bx)
                nz += (ax - bx) * (ay + by)
            r.expect(math.sqrt(nx * nx + ny * ny + nz * nz) > 2e-7, "no zero-area faces", where)
        r.expect(mat in SLOTS and (mat == "glass") == (group == "glass"), "named slots, glass on its own", where)
        xs, ys, zs = ([p[i] for p in verts] for i in range(3))
        if max(ys) > 0.003 and min(ys) < wall_t - 0.003:
            r.expect(min(xs) >= -0.013 and max(xs) <= o["w"] + 0.013 and min(zs) >= -0.002 and max(zs) <= o["h"] + 0.002,
                     "nothing buried in the wall", f"{where}: {mat} x {min(xs):.3f}..{max(xs):.3f} "
                     f"y {min(ys):.3f}..{max(ys):.3f} z {min(zs):.3f}..{max(zs):.3f}")
    glass = any(g == "glass" for _, _, _, g in mesh.solids)
    if style in O.WINDOW_FAMILIES or style == "display":
        r.expect(glass, "windows have glass", where)
    if style in O.DOORS and style != "roll_shutter":
        clear = O.passage_width(mesh, o)
        r.expect(clear >= 0.95, "doors leave a clear way in (0.95 m, up to 2.1 m high)", f"{where}: {clear:.2f}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seeds", type=int, default=300)
    args = parser.parse_args()
    r = Report()

    fixed = stub.fixtures()
    for s in fixed:
        check_building(r, s, O.plan_openings(s))

    if specs_module:
        seeded = [specs_module.make_spec(i) for i in range(1, args.seeds + 1)]
        print(f"{len(fixed)} fixtures and {len(seeded)} seeds from spec.py")
    else:
        seeded = fixed
        print("spec.py is missing: fixtures only")

    present, shapes = Counter(), defaultdict(set)
    asked = given = 0
    total = 0
    for s in seeded:
        found = O.plan_openings(s)
        check_building(r, s, found)
        total += len(found)
        for style in {o["style"] for o in found}:
            present[style] += 1
        for o in found:
            shapes[o["style"]].add((o["w"], o["h"], o["sill"], s["wall_t"]))
        style = s.get("style") or {}
        if style.get("balcony") not in (None, "none") and s["floors"] > 1:
            asked += 1
            given += any(o["kind"] == "balcony_door" for o in found)

    n = len(seeded)
    print(f"\n{total} openings. Share of buildings with each family:")
    for family in O.WINDOW_FAMILIES + ["display", "vent_louvre"] + O.DOOR_FAMILIES:
        print(f"   {family:<18} {present[family] / n:5.0%}")
    if specs_module and n >= 100:
        for family, count in present.items():
            r.expect(count / n <= SPREAD, "no family on more than 40% of buildings", f"{family}: {count / n:.0%}")
        for family in O.WINDOW_FAMILIES + O.DOOR_FAMILIES:
            r.expect(present[family] > 0, "every family appears", family)
    r.expect(len(O.WINDOW_FAMILIES) >= 12 and len(O.DOOR_FAMILIES) >= 8, "12 window and 8 door families", "")
    if asked:
        print(f"\nbalconies asked for on {asked} buildings, balcony doors on {given}")
        r.expect(given >= 0.9 * asked, "balcony doors where the spec asks", f"{given} of {asked}")

    rng = random.Random(8)
    for family in O.FAMILIES:
        seen = sorted(shapes.get(family, set()))
        pick = rng.sample(seen, min(30, len(seen)))
        f = O.FAMILIES[family]
        sill = f.get("sill", 0.0)
        for w in f["w"]:                       # and the family's own extremes
            for h in f["h"]:
                pick.append((w, h, sill, 0.3))
        for w, h, sill, wall_t in pick:
            if family == "arched" and w > 2 * (h - 0.75):
                continue
            o = {"id": "x", "kind": O.kind_of(family), "style": family, "w": w, "h": h, "sill": sill}
            for variant in range(3):
                check_mesh(r, family, o, wall_t, variant)
        for wall_t in (0.25, 0.45):
            mid = {"id": "x", "kind": O.kind_of(family), "style": family, "sill": sill,
                   "w": sum(f["w"]) / 2, "h": sum(f["h"]) / 2}
            check_mesh(r, family, mid, wall_t, 0)

    print()
    code = r.finish()
    print("\nFAILED" if code else "\nPASSED")
    return code


if __name__ == "__main__":
    sys.exit(main())
