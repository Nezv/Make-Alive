"""Checks the convex boxes and ramps of collision.plan_boxes (P022). Plain Python, no Blender.

    python tools/P242_City_WaveFour/buildings/check_collision_boxes.py --seeds 10     seeds 1..10 (--first N to start elsewhere)
    python tools/P242_City_WaveFour/buildings/check_collision_boxes.py --write DIR    also write each <id>_boxes_and_ramps.json to DIR
    python tools/P242_City_WaveFour/buildings/check_collision_boxes.py --walk 0       skip the walk over the hulls (faster)

Every building is planned (spec.py, openings.py, interior.py), cut into hulls, and the hulls are judged on their own:
  hulls      closed (every edge shared by two faces, opposite ways), convex, outward-wound, planar faces, no
             repeated vertices, a real volume, `UCX_<id>_<group>_<nn>` names that are unique, no one-plane triangles
  doorways   no hull inside any doorway's clear volume (inner doorways at the S106 size 1.04 x 2.13 m, every outer
             door and shopfront and garage at its own size, the roof door of the stair box)
  corridors  across every corridor and hall the wall hulls take no more than their walls' thickness from the planned
             width (the planner's own widths, 1.57 m = CW from S106 where it can, are counted, not judged)
  stairs     2.2 m of free air straight above every ramp and landing, over its whole walking face
  walk       a body 0.4 m wide, flooded over a 0.1 m grid of the hulls alone, reaches every room (fixtures aside,
             the rooms are those of interior.py); every `walk` hull's top face is horizontal enough to stand on
"""
import argparse
import math
import sys
import time
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import collision as C  # noqa: E402
import interior as I  # noqa: E402

try:
    from openings import plan_openings
except ImportError:
    plan_openings = None
from spec import make_spec  # noqa: E402

TOL = 2e-3          # planarity and convexity slack, metres
HEADROOM = 2.2      # over every stair surface
DOOR_CLEAR_W = 1.04  # interior doorway, S106 (0.93 + 12%)
DOOR_CLEAR_H = 2.13
CORRIDOR = I.CW     # 1.57 m
STEP_UP = 0.3       # a ramp lower than this above a doorway's floor is walked over, not bumped into
LIFT = 0.03         # the walking faces of a landing and the flight beside it meet within a centimetre
MAX_WALK_SLOPE = 40.0   # degrees; the character's walkable angle is 44.76


class Result:
    def __init__(self):
        self.fails = []
        self.stats = Counter()

    def fail(self, who, rule, what):
        self.fails.append((rule, who, what))


# ---------------------------------------------------------------- hulls

def check_hull(h, who, res):
    verts = [tuple(v) for v in h["verts"]]
    faces = h["faces"]
    name = h["name"]
    if len(faces) < 4 or len(verts) < 4:
        res.fail(who, "hull", f"{name}: {len(faces)} faces, {len(verts)} vertices")
        return
    if len({tuple(round(c, 4) for c in v) for v in verts}) != len(verts):
        res.fail(who, "hull", f"{name}: a repeated vertex")
    # closed: every directed edge once, its reverse once
    edges = Counter()
    for f in faces:
        if len(set(f)) != len(f) or any(i < 0 or i >= len(verts) for i in f):
            res.fail(who, "manifold", f"{name}: a face repeats a vertex or points past the vertices")
            return
        for i in range(len(f)):
            edges[(f[i], f[(i + 1) % len(f)])] += 1
    for (a, b), count in edges.items():
        if count != 1 or edges.get((b, a), 0) != 1:
            res.fail(who, "manifold", f"{name}: edge {a}-{b} is not shared by two faces the opposite way")
            return
    vol = C._volume(verts, faces)
    if vol < C.MIN_VOLUME:
        res.fail(who, "outward", f"{name}: volume {vol:.5f} m3 (negative means wound inwards)")
        return
    cx = [sum(v[k] for v in verts) / len(verts) for k in range(3)]
    for f in faces:
        n = C._newell(verts, f)
        if n == (0.0, 0.0, 0.0):
            res.fail(who, "hull", f"{name}: a face without area")
            return
        d = n[0] * verts[f[0]][0] + n[1] * verts[f[0]][1] + n[2] * verts[f[0]][2]
        # planar: every vertex of the face on its plane
        if any(abs(n[0] * verts[i][0] + n[1] * verts[i][1] + n[2] * verts[i][2] - d) > TOL for i in f):
            res.fail(who, "planar", f"{name}: a face is not flat")
            return
        # outward and convex: nothing of the hull in front of the face, the centre behind it
        if any(n[0] * v[0] + n[1] * v[1] + n[2] * v[2] - d > TOL for v in verts):
            res.fail(who, "convex", f"{name}: a vertex lies in front of a face")
            return
        if n[0] * cx[0] + n[1] * cx[1] + n[2] * cx[2] - d > -1e-6:
            res.fail(who, "outward", f"{name}: a face looks inwards")
            return
    if C._width(verts, faces) < C.MIN_WIDTH - 1e-9:
        res.fail(who, "sliver", f"{name}: thinner than {C.MIN_WIDTH * 1000:.0f} mm")
    if h.get("walk") and h.get("top"):
        top = h["top"]
        n = C._newell(top, list(range(len(top))))
        if abs(n[2]) > 1e-6:
            slope = math.degrees(math.acos(min(1.0, abs(n[2]))))
            if slope > MAX_WALK_SLOPE:
                res.fail(who, "slope", f"{name}: walking face at {slope:.0f} degrees")


def check_names(manifest, who, res):
    bid = manifest["building"]
    seen = set()
    for h in manifest["hulls"]:
        if not h["name"].startswith(f"UCX_{bid}_{h['group']}_") or h["name"] in seen:
            res.fail(who, "names", f"{h['name']} is badly named or repeated")
        seen.add(h["name"])
    if not manifest.get("legacy_col", {}).get("fallback"):
        res.fail(who, "manifest", "no legacy _col fallback flag")


# ---------------------------------------------------------------- queries on hulls

class Index:
    """Hulls with their planes and boxes, for point and ray questions."""

    def __init__(self, hulls):
        self.items = []
        for h in hulls:
            verts = [tuple(v) for v in h["verts"]]
            pl = C.planes(verts, h["faces"])
            lo = tuple(min(v[k] for v in verts) for k in range(3))
            hi = tuple(max(v[k] for v in verts) for k in range(3))
            self.items.append((h, pl, lo, hi))

    def near(self, p, q):
        """The hulls whose boxes meet the box p..q."""
        return [it for it in self.items if all(it[2][k] < max(p[k], q[k]) and it[3][k] > min(p[k], q[k]) for k in range(3))]

    def inside(self, p, margin=1e-3, skip=None, items=None):
        """The hull the point is strictly inside (by margin), or None."""
        for h, pl, lo, hi in (self.items if items is None else items):
            if skip is not None and skip(h):
                continue
            if any(p[k] < lo[k] + margin or p[k] > hi[k] - margin for k in range(3)):
                continue
            if all(a * p[0] + b * p[1] + c * p[2] - d < -margin for a, b, c, d in pl):
                return h
        return None

    def up(self, p, limit):
        """Height of the first hull straight above p (limit if none within it)."""
        best = limit
        for h, pl, lo, hi in self.items:
            if p[0] < lo[0] + 1e-6 or p[0] > hi[0] - 1e-6 or p[1] < lo[1] + 1e-6 or p[1] > hi[1] - 1e-6 or hi[2] <= p[2]:
                continue
            t0, t1 = 0.0, 1e9
            ok = True
            for a, b, c, d in pl:
                rhs = d - (a * p[0] + b * p[1] + c * p[2])
                if abs(c) < 1e-9:
                    if rhs < -1e-9:
                        ok = False
                        break
                elif c > 0:
                    t1 = min(t1, rhs / c)
                else:
                    t0 = max(t0, rhs / c)
                if t0 >= t1:
                    ok = False
                    break
            if ok and t1 > t0 + 1e-9:
                best = min(best, t0)
        return best


def check_doors(manifest, idx, who, res):
    for d in manifest["doors"]:
        res.stats["doorways"] += 1
        label = f"{d['where']} {d['id']} (floor {d['level']})"
        if d["where"] == "inner":
            if d["w"] < DOOR_CLEAR_W - 1e-3 or d["h"] < DOOR_CLEAR_H - 1e-3:
                res.fail(who, "doorway size", f"{label}: {d['w']:.3f} x {d['h']:.3f}")
        elif d["where"] == "outer":
            if d["w"] < 0.9 or d["h"] < 2.0:
                res.fail(who, "doorway size", f"{label}: {d['w']:.3f} x {d['h']:.3f}")
        else:
            if d["w"] < 1.0 - 1e-3 or d["h"] < 2.1:
                res.fail(who, "doorway size", f"{label}: {d['w']:.3f} x {d['h']:.3f}")
        res.stats["narrowest doorway (cm)"] = min(res.stats.get("narrowest doorway (cm)", 999), round(d["w"] * 100))
        half = d["w"] / 2 - 0.01
        nu, nv, nz = 9, 5, 7
        z0 = d["p"][2] + 0.05
        z1 = d["p"][2] + d["h"] - 0.01
        blocked = None
        r = half + d["depth"] + 0.1
        near = idx.near((d["p"][0] - r, d["p"][1] - r, z0 - 0.1), (d["p"][0] + r, d["p"][1] + r, z1 + 0.1))
        for i in range(nu):
            u = -half + 2 * half * i / (nu - 1)
            for j in range(nv):
                v = -d["depth"] + 2 * d["depth"] * j / (nv - 1)
                for k in range(nz):
                    z = z0 + (z1 - z0) * k / (nz - 1)
                    p = (d["p"][0] + d["d"][0] * u + d["n"][0] * v, d["p"][1] + d["d"][1] * u + d["n"][1] * v, z)
                    # the open sky above a roof door and the door steps' own ramps below it are not in the way
                    hit = idx.inside(p, items=near, skip=(lambda h: h["group"] in ("stairs", "steps") and p[2] < d["p"][2] + STEP_UP))
                    if hit is not None:
                        blocked = hit
                        break
                if blocked:
                    break
            if blocked:
                break
        if blocked:
            res.fail(who, "doorway blocked", f"{label} by {blocked['name']}")


def check_stairs(manifest, idx, who, res):
    """HEADROOM of air above every walking face of a flight or landing."""
    for h in manifest["hulls"]:
        if h["kind"] not in ("ramp", "landing"):
            continue
        res.stats["stair surfaces"] += 1
        a, b, c, d = h["top"][:4]
        worst = 99.0
        n = 6
        for i in range(n):
            for j in range(n):
                s, t = 0.1 + 0.8 * i / (n - 1), 0.1 + 0.8 * j / (n - 1)
                p = [a[k] * (1 - s) * (1 - t) + b[k] * s * (1 - t) + c[k] * s * t + d[k] * (1 - s) * t for k in range(3)]
                clear = idx.up((p[0], p[1], p[2] + LIFT), HEADROOM + 1.0) + LIFT
                worst = min(worst, clear)
        res.stats["least stair headroom (cm)"] = min(res.stats.get("least stair headroom (cm)", 9999), round(worst * 100))
        if worst < HEADROOM - 1e-6:
            res.fail(who, "stair headroom", f"{h['name']} (floor {h['level']}): {worst:.2f} m of air above it")


# ---------------------------------------------------------------- corridors

def clip_line(poly, origin, direction):
    """Parameter interval of the line origin + t * direction inside a convex polygon (ccw), or None."""
    t0, t1 = -1e9, 1e9
    for i in range(len(poly)):
        a, b = poly[i], poly[(i + 1) % len(poly)]
        nx, ny = b[1] - a[1], a[0] - b[0]    # outward for ccw
        den = nx * direction[0] + ny * direction[1]
        num = nx * (a[0] - origin[0]) + ny * (a[1] - origin[1])
        if abs(den) < 1e-12:
            if num < 0:
                return None
            continue
        t = num / den
        if den > 0:
            t1 = min(t1, t)
        else:
            t0 = max(t0, t)
        if t0 >= t1:
            return None
    return t0, t1


def plan_of(h):
    verts = h["verts"]
    z = min(v[2] for v in verts)
    return [(v[0], v[1]) for v in verts if abs(v[2] - z) < 1e-6]


def blockers(manifest, level, spec):
    """The wall-like hulls a standing body meets on one floor: [(plan polygon, hull)] (not ramps, steps or slabs)."""
    z0 = I.floor_base(spec, level)
    out = []
    for h in manifest["hulls"]:
        if h["group"] in ("stairs", "steps", "slabs", "roof"):
            continue
        zs = [v[2] for v in h["verts"]]
        if max(zs) < z0 + 0.3 or min(zs) > z0 + 1.8:
            continue
        loop = C._hull2d([(v[0], v[1]) for v in h["verts"]])
        out.append((loop, h))
    return out


def check_corridors(spec, graph, manifest, who, res):
    """The hulls take only their walls' thickness from a passage: the planned width (wall centre to wall centre)
    less TC. (How wide the planner makes its passages is interior.py's business, counted in the stats.)"""
    shell = I.Shell(spec["footprint"], spec["wall_t"])
    for level in range(spec["floors"]):
        walls = blockers(manifest, level, spec)
        for room in (r for r in graph["rooms"] if r["floor"] == level and r["kind"] in ("corridor", "hall")):
            for r in room["rects"]:
                w, d = r[2] - r[0], r[3] - r[1]
                if min(w, d) > 2.4 or max(w, d) < 1.2:
                    continue   # an open hall, not a passage
                across = (1.0, 0.0) if w < d else (0.0, 1.0)
                along = (0.0, 1.0) if w < d else (1.0, 0.0)
                length = max(w, d)
                mid = ((r[0] + r[2]) / 2, (r[1] + r[3]) / 2)
                n = max(2, int((length - 1.0) / 0.2))
                least = 99.0
                for k in range(n + 1):
                    s = -length / 2 + 0.5 + (length - 1.0) * k / n
                    o = (mid[0] + along[0] * s, mid[1] + along[1] * s)
                    if not I.inside(o, shell.poly):
                        continue   # a room's rectangle runs on past a chamfer; there is no floor there
                    lo, hi = -99.0, 99.0
                    for loop, h in walls:
                        iv = clip_line(loop, o, across)
                        if iv is None:
                            continue
                        if iv[1] <= 0:
                            lo = max(lo, iv[1])
                        elif iv[0] >= 0:
                            hi = min(hi, iv[0])
                        else:
                            lo, hi = 0.0, 0.0
                    least = min(least, hi - lo)
                if least < 98:
                    planned = min(w, d)
                    res.stats["corridors measured"] += 1
                    res.stats["narrowest corridor (cm)"] = min(res.stats.get("narrowest corridor (cm)", 9999), round(least * 100))
                    if planned < CORRIDOR - 0.01:
                        res.stats["passages planned under 1.57 m"] += 1
                    if least < planned - I.TC - 0.011:
                        res.fail(f"{who} floor {level}", "corridor width",
                                 f"{room['id']} ({room['kind']}): {least:.2f} m between the hulls, {planned:.2f} m planned")


# ---------------------------------------------------------------- walk

def walk_floor(spec, graph, manifest, level, res, where, step=0.1):
    shell = I.Shell(spec["footprint"], spec["wall_t"])
    x0, y0, x1, y1 = I.reg_bbox(shell.region)
    nx, ny = int((x1 - x0) / step) + 1, int((y1 - y0) / step) + 1
    solid = [[False] * nx for _ in range(ny)]
    for loop, h in blockers(manifest, level, spec):
        ys = [p[1] for p in loop]
        for j in range(max(0, int((min(ys) - y0) / step) - 1), min(ny, int((max(ys) - y0) / step) + 2)):
            iv = clip_line(loop, (0.0, y0 + (j + 0.5) * step), (1.0, 0.0))
            if iv is None:
                continue
            for i in range(max(0, int((iv[0] - x0) / step) - 1), min(nx, int((iv[1] - x0) / step) + 2)):
                if iv[0] < x0 + (i + 0.5) * step < iv[1]:
                    solid[j][i] = True
    open_ = [[I.inside((x0 + (i + 0.5) * step, y0 + (j + 0.5) * step), shell.poly) and not solid[j][i]
              for i in range(nx)] for j in range(ny)]

    def stands(i, j):
        return 2 <= i < nx - 2 and 2 <= j < ny - 2 and all(
            open_[j + b][i + a] for a, b in ((0, 0), (2, 0), (-2, 0), (0, 2), (0, -2), (1, 1), (-1, 1), (1, -1), (-1, -1)))

    here = [r for r in graph["rooms"] if r["floor"] == level]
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
            res.fail(where, "walk", f"cannot walk into {room['id']} ({room['kind']}, {room['area']:.1f} m2) over the hulls")
    res.stats["floors walked"] += 1


# ---------------------------------------------------------------- run

def run(seed, res, walk, out_dir):
    spec = make_spec(seed)
    who = f"seed {seed} ({spec['id']})"
    ops = plan_openings(spec)
    graph = I.plan_rooms(spec, ops)
    manifest = C.plan_boxes(spec, ops, graph)
    res.stats["buildings"] += 1
    res.stats["hulls"] += len(manifest["hulls"])
    for h in manifest["hulls"]:
        check_hull(h, who, res)
        res.stats["group " + h["group"]] += 1
    res.stats["dropped slivers"] += manifest["stats"]["dropped_slivers"]
    check_names(manifest, who, res)
    idx = Index(manifest["hulls"])
    check_doors(manifest, idx, who, res)
    check_stairs(manifest, idx, who, res)
    check_corridors(spec, graph, manifest, who, res)
    if walk:
        for level in range(spec["floors"]):
            walk_floor(spec, graph, manifest, level, res, f"{who} floor {level}")
    if out_dir:
        C.write_manifest(manifest, out_dir)
    return manifest


def main(argv):
    ap = argparse.ArgumentParser(description="Check the P022 collision boxes and ramps")
    ap.add_argument("--seeds", type=int, default=10)
    ap.add_argument("--first", type=int, default=1)
    ap.add_argument("--walk", type=int, default=1, help="walk every Nth seed over the hulls (0: none)")
    ap.add_argument("--write", default=None, help="folder for the manifests")
    ap.add_argument("--verbose", action="store_true")
    a = ap.parse_args(argv)
    if plan_openings is None:
        print("FAIL: openings.py is missing")
        return 1
    t0 = time.time()
    res = Result()
    for seed in range(a.first, a.first + a.seeds):
        try:
            run(seed, res, bool(a.walk) and (seed - a.first) % a.walk == 0, a.write)
        except Exception as e:  # a crash is a failure of that building, not of the run
            import traceback
            res.fail(f"seed {seed}", "crash", f"{type(e).__name__}: {e} | {traceback.format_exc().splitlines()[-3].strip()}")
    s = res.stats
    print(f"check_collision_boxes: {s['buildings']} buildings, {s['hulls']} hulls in {time.time() - t0:.0f} s "
          f"({s['dropped slivers']} slivers dropped)")
    print("  hulls by group: " + ", ".join(f"{k[6:]} {v}" for k, v in sorted(s.items()) if k.startswith("group ")))
    print(f"  {s['doorways']} doorways kept open (narrowest {s['narrowest doorway (cm)']} cm), "
          f"{s['corridors measured']} corridors measured (narrowest between hulls {s['narrowest corridor (cm)']} cm; "
          f"{s['passages planned under 1.57 m']} planned under 1.57 m by interior.py), "
          f"{s['stair surfaces']} stair surfaces (least headroom {s['least stair headroom (cm)']} cm), "
          f"{s['floors walked']} floors walked")
    if not res.fails:
        print("OK: every hull is a closed, convex, outward-wound solid; doorways, corridors and stairs are clear")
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
