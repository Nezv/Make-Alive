"""Checks the room planning of interior.py. Plain Python, no Blender.

    python tools/P242_City_WaveFour/buildings/check_interior.py              the three fixtures and 300 seeds
    python tools/P242_City_WaveFour/buildings/check_interior.py --seeds 20   fewer (--first N to start elsewhere)
    python tools/P242_City_WaveFour/buildings/check_interior.py --walk 1     walk every building on a grid, not every tenth

It judges the returned graph against the openings, not the planner's own rules: reachability from the street door,
nothing standing in front of an opening, doorway and ceiling heights, room sizes, floors covered without overlap,
the stair's measures, and (on a sample) a walk over a 0.1 m grid with a body 0.4 m wide.
Openings come from openings.py when it is there and spec.py makes the seeds; the fixtures are also run with stub.py.
"""
import argparse
import math
import sys
import time
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import interior as I  # noqa: E402
import stub  # noqa: E402

try:
    from openings import plan_openings
except ImportError:
    plan_openings = None
try:
    from spec import make_spec
except ImportError:
    make_spec = None

SMALL_OK = ("bathroom", "storage")


class Result:
    def __init__(self):
        self.fails = []
        self.stats = Counter()

    def fail(self, who, rule, what):
        self.fails.append((rule, who, what))


def solid_test(walls, doors):
    gaps = []
    for d in doors:
        h, w = d["t"] / 2 + 0.003, d["hole_w"] / 2
        gaps.append((d["c"] - h, d["u"] - w, d["c"] + h, d["u"] + w) if d["axis"] == "x" else
                    (d["u"] - w, d["c"] - h, d["u"] + w, d["c"] + h))

    def solid(x, y):
        return any(r[0] < x < r[2] and r[1] < y < r[3] for r in walls) \
            and not any(r[0] < x < r[2] and r[1] < y < r[3] for r in gaps)

    return solid


def in_room(shell, room, p):
    return shell.has([tuple(r) for r in room["rects"]], p)


def check_building(spec, openings, graph, res, who, strict_stair, walk):
    shell = I.Shell(spec["footprint"], spec["wall_t"])
    rooms = {r["id"]: r for r in graph["rooms"]}
    floors = spec["floors"]
    st = graph["stair"]
    res.stats["buildings"] += 1
    res.stats["rooms"] += len(rooms) - 1
    res.stats["doors"] += len(graph["doors"])
    res.stats["openings"] += len(openings)

    for w in graph["warnings"]:
        res.fail(who, "planner warning", w)

    # ids, links, doors
    if len(rooms) != len(graph["rooms"]):
        res.fail(who, "ids", "two rooms share an id")
    for a, b, kind in graph["links"]:
        if a not in rooms or b not in rooms or kind not in ("doorway", "stair"):
            res.fail(who, "links", f"bad link {a} {b} {kind}")
    doorway = {frozenset((a, b)) for a, b, k in graph["links"] if k == "doorway"}
    have = {frozenset((d["a"], d["b"])) for d in graph["doors"]}
    if doorway != have:
        res.fail(who, "links", f"{len(doorway ^ have)} doorway links without a door or doors without a link")

    # reachable from the street door
    street = [o for o in openings if o["floor"] == 0 and o["kind"] in ("door", "shopfront")
              and o["edge"] in spec["street_edges"]]
    entry = rooms.get(graph["entry"])
    if entry is None or not street:
        res.fail(who, "entry", "no street door or no entry room")
        return
    if not any(in_room(shell, entry, I.inner_point(spec, o)) for o in street):
        res.fail(who, "entry", f"the entry room {entry['id']} has no street door")
    near = {r: [] for r in rooms}
    for a, b, _ in graph["links"]:
        near[a].append(b)
        near[b].append(a)
    seen = {entry["id"]} | {r["id"] for r in graph["rooms"] if r["kind"] == "motel_room"}      # each has its own way in
    todo = list(seen)
    while todo:
        for n in near[todo.pop()]:
            if n not in seen:
                seen.add(n)
                todo.append(n)
    if len(seen) != len(rooms):
        lost = sorted(set(rooms) - seen)
        res.fail(who, "unreachable", f"{len(lost)} rooms, e.g. {lost[:3]}")
    if st is not None and f"r{floors}_stair" not in seen:
        res.fail(who, "unreachable", "the stair does not reach the roof")
    stairs = {frozenset((f"r{k}_stair", f"r{k + 1}_stair")) for k in range(floors)}
    if st is not None and stairs != {frozenset((a, b)) for a, b, k in graph["links"] if k == "stair"}:
        res.fail(who, "links", "stair links are not one per storey")

    # heights
    for level in range(floors):
        clear = I.storey(spec, level) - min(I.SLAB, max(0.1, I.storey(spec, level) - 2.6))
        if clear < 2.6 - 1e-6:
            res.fail(who, "clear height", f"floor {level}: {clear:.2f} m")

    # the stair
    box_run = st["length"] if st is not None else 0.0          # P370: a house of one floor has no stair
    for level, f in enumerate(st["floors"] if st is not None else ()):
        if f["rise"] > 0.1901 or f["going"] < 0.2499:
            res.fail(who, "stair", f"floor {level}: rise {f['rise']:.3f} going {f['going']:.3f}")
        if box_run - st["landing"] - (f["up"] - 1) * f["going"] < 0.899:
            res.fail(who, "stair", f"floor {level}: half landing under 0.9 m")
        if abs(f["rise"] * f["risers"] - I.storey(spec, level)) > 1e-3:
            res.fail(who, "stair", f"floor {level}: the steps miss the floor above")
    flights = None
    if st is not None:
        if st["landing"] < 0.899 or st["lane"] < 0.899:
            res.fail(who, "stair", f"landing {st['landing']:.2f} lane {st['lane']:.2f}")
        width = st["zone"][2 if st["axis"] == "y" else 3] - st["zone"][0 if st["axis"] == "y" else 1]
        flights = I.stair_local(st, st["landing"] + 0.12, st["length"], 0.0, width)

    for level in range(floors):
        here = [r for r in graph["rooms"] if r["floor"] == level]
        walls = [tuple(w) for w in graph["walls"][level]]
        doors = [d for d in graph["doors"] if d["floor"] == level]
        solid = solid_test(walls, doors)
        where = f"{who} floor {level}"

        # the rooms cover the floor, once
        total = sum(shell.reg_area([tuple(r) for r in room["rects"]]) for room in here)
        if abs(total - shell.area) > 0.05:
            res.fail(where, "coverage", f"rooms {total:.2f} m2, floor {shell.area:.2f} m2")
        rects = [(tuple(r), room["id"]) for room in here for r in room["rects"]]
        for i, (a, ida) in enumerate(rects):
            for b, idb in rects[i + 1:]:
                hit = I.r_inter(a, b)
                if hit and shell.reg_area([hit]) > 0.01:
                    res.fail(where, "overlap", f"{ida} and {idb}")

        for room in here:
            res.stats["kind " + room["kind"]] += 1
            if len(room["polygon"]) < 3:
                res.fail(where, "polygon", room["id"])
            if room["area"] < 4.0 and room["kind"] not in SMALL_OK:
                res.fail(where, "small room", f"{room['kind']} {room['area']:.1f} m2")
            if room["area"] < 2.0:
                res.fail(where, "sliver", f"{room['kind']} {room['area']:.2f} m2")

        # nothing stands in front of an opening
        for o in (o for o in openings if o["floor"] == level):
            a, d, n = I.opening_frame(spec, o)
            quad = [(a[0] + d[0] * u + n[0] * v, a[1] + d[1] * u + n[1] * v) for u, v in
                    ((o["u"], spec["wall_t"] - 0.005), (o["u"] + o["w"], spec["wall_t"] - 0.005),
                     (o["u"] + o["w"], spec["wall_t"] + 0.55), (o["u"], spec["wall_t"] + 0.55))]
            for w in walls:
                if any(I.convex_overlap(piece, quad, 0.002) for piece in shell.pieces(w)):
                    res.fail(where, "wall on an opening", f"{o['kind']} {o['id']} and wall {w}")
                    break
            found = set()
            for t in (0.01, 0.25, 0.5, 0.75, 0.99):
                p = I.inner_point(spec, o, t, 0.03)
                found |= {room["id"] for room in here if in_room(shell, room, p)}
            if len(found) != 1:
                if o["kind"] != "vent":
                    res.fail(where, "opening split", f"{o['id']} opens into {sorted(found) or 'nothing'}")
            elif rooms[next(iter(found))]["kind"] == "stair" and o["kind"] not in ("door", "shopfront", "vent"):
                res.stats["windows into the stairwell"] += 1
                if strict_stair:
                    res.fail(where, "window on the core", o["id"])

        # doorways
        for d in doors:
            res.stats["narrowest door (cm)"] = min(res.stats.get("narrowest door (cm)", 999), round(d["w"] * 100))
            if d["w"] < 0.9 - 1e-6 or d["h"] < 2.1 - 1e-6:
                res.fail(where, "doorway size", f"{d['w']:.2f} x {d['h']:.2f}")

            def at(u, v):
                return (d["c"] + v, d["u"] + u) if d["axis"] == "x" else (d["u"] + u, d["c"] + v)

            reach = d["t"] / 2 + 0.22
            half = d["w"] / 2 - 0.03
            sides = {}
            for sign in (-1, 1):
                p = at(0.0, sign * reach)
                sides[sign] = {room["id"] for room in here if in_room(shell, room, p)}
            if not ((d["a"] in sides[-1] and d["b"] in sides[1]) or (d["b"] in sides[-1] and d["a"] in sides[1])):
                res.fail(where, "doorway place", f"{d['a']}-{d['b']} is not between its rooms")
            blocked = False
            for i in range(9):
                for j in range(9):
                    p = at(-half + 2 * half * i / 8, -reach + 2 * reach * j / 8)
                    if solid(*p) or not I.inside(p, shell.poly):
                        blocked = True
            if blocked:
                res.fail(where, "doorway blocked", f"{d['a']}-{d['b']}")
            if "_stair" in d["a"] + d["b"]:
                pts = [at(u, v) for u in (-half, half) for v in (-reach, reach)]
                box = (min(p[0] for p in pts), min(p[1] for p in pts), max(p[0] for p in pts), max(p[1] for p in pts))
                hit = I.r_inter(box, flights)
                if hit and min(hit[2] - hit[0], hit[3] - hit[1]) > 0.12:
                    res.fail(where, "door onto a flight", f"{d['a']}-{d['b']}")

        if walk:
            walk_floor(spec, shell, graph, level, here, solid, openings, res, where)


def walk_floor(spec, shell, graph, level, here, solid, openings, res, where, step=0.1):
    """Flood the floor with a body of radius 0.2 m; every room must be walked into."""
    x0, y0, x1, y1 = I.reg_bbox(shell.region)
    nx, ny = int((x1 - x0) / step) + 1, int((y1 - y0) / step) + 1
    open_ = [[False] * nx for _ in range(ny)]
    for j in range(ny):
        y = y0 + (j + 0.5) * step
        for i in range(nx):
            x = x0 + (i + 0.5) * step
            open_[j][i] = I.inside((x, y), shell.poly) and not solid(x, y)

    def stands(i, j):
        return 2 <= i < nx - 2 and 2 <= j < ny - 2 and all(
            open_[j + b][i + a] for a, b in ((0, 0), (2, 0), (-2, 0), (0, 2), (0, -2), (1, 1), (-1, 1), (1, -1), (-1, -1)))

    cell = {}
    for room in here:
        for r in room["rects"]:
            for j in range(max(0, int((r[1] - y0) / step)), min(ny, int((r[3] - y0) / step) + 1)):
                for i in range(max(0, int((r[0] - x0) / step)), min(nx, int((r[2] - x0) / step) + 1)):
                    x, y = x0 + (i + 0.5) * step, y0 + (j + 0.5) * step
                    if r[0] <= x <= r[2] and r[1] <= y <= r[3]:
                        cell[(i, j)] = room["id"]
    start_id = graph["entry"] if level == 0 else f"r{level}_stair"
    start = next((c for c, rid in cell.items() if rid == start_id and stands(*c)), None)
    if start is None:
        res.fail(where, "walk", f"nowhere to stand in {start_id}")
        return
    seen, todo = {start}, [start]
    while todo:
        i, j = todo.pop()
        for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            n = (i + a, j + b)
            if n not in seen and stands(*n):
                seen.add(n)
                todo.append(n)
    reached = Counter(cell.get(c) for c in seen)
    for room in here:
        if reached[room["id"]] < 6:
            res.fail(where, "walk", f"cannot walk into {room['id']} ({room['kind']}, {room['area']:.1f} m2)")
    res.stats["floors walked"] += 1


def run(spec, openings, res, who, strict_stair, walk):
    try:
        graph = I.plan_rooms(spec, openings)
        check_building(spec, openings, graph, res, who, strict_stair, walk)
        return graph
    except Exception as e:  # a crash is a failure of that building, not of the run
        import traceback
        res.fail(who, "crash", f"{type(e).__name__}: {e} | {traceback.format_exc().splitlines()[-3].strip()}")


def main(argv):
    ap = argparse.ArgumentParser(description="Check the S010 room planning")
    ap.add_argument("--seeds", type=int, default=300)
    ap.add_argument("--first", type=int, default=1)
    ap.add_argument("--walk", type=int, default=10, help="walk every Nth seed on a grid (0: only the fixtures)")
    ap.add_argument("--verbose", action="store_true")
    a = ap.parse_args(argv)
    t0 = time.time()
    res = Result()

    for spec in stub.fixtures():
        run(spec, stub.stub_openings(spec), res, f"{spec['id']} (stub)", False, True)
        if plan_openings:
            ops = plan_openings(spec)
            graph = run(spec, ops, res, spec["id"], True, True)
            if graph is not None and I.plan_rooms(spec, ops) != graph:
                res.fail(spec["id"], "not repeatable", "the same spec gave two plans")
    fixture_stairwell = res.stats["windows into the stairwell"]

    for seed in range(a.first, a.first + a.seeds):
        if make_spec:
            spec = make_spec(seed)
        else:
            spec = dict(stub.fixtures()[seed % 3], seed=seed)
        ops = plan_openings(spec) if plan_openings else stub.stub_openings(spec)
        run(spec, ops, res, f"seed {seed}", plan_openings is not None, bool(a.walk) and seed % a.walk == 0)

    source = f"specs: {'spec.py' if make_spec else 'fixtures'}, openings: {'openings.py' if plan_openings else 'stub.py'}"
    print(f"check_interior: {res.stats['buildings']} plans in {time.time() - t0:.0f} s ({source}; fixtures also with stub.py)")
    print(f"  {res.stats['rooms']} rooms, {res.stats['doors']} doorways, {res.stats['openings']} openings, "
          f"{res.stats['floors walked']} floors walked, narrowest clear doorway {res.stats['narrowest door (cm)']} cm")
    print("  rooms by kind: " + ", ".join(f"{k[5:]} {v}" for k, v in sorted(res.stats.items()) if k.startswith("kind ")))
    print(f"  windows into the stairwell: {res.stats['windows into the stairwell']} "
          f"({fixture_stairwell} from the stub fixtures, which put windows behind the core)")
    if not res.fails:
        print("OK: all rules hold")
        return 0
    by_rule = Counter(f[0] for f in res.fails)
    print(f"FAIL: {len(res.fails)} problems: " + ", ".join(f"{k} {v}" for k, v in by_rule.most_common()))
    shown = Counter()
    for rule, who, what in res.fails:
        shown[rule] += 1
        if a.verbose or shown[rule] <= 5:
            print(f"  [{rule}] {who}: {what}")
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
