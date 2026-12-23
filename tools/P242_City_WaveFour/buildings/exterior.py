"""S009 · The outer shell, roof, facade detail and lot of one building (Blender 5.3: bpy).

    build_exterior(spec, openings, collection) -> dict

Built in lot space (library/references/buildings_contract.md): the lot's front-left corner at the origin, +X along
the street, +Y back, Z up, floor 0 at z = 0. The objects get the spec's placement as their transform.
The same spec and openings always give the same meshes (one random.Random per building, seeded from the spec).

What it makes, from the spec, its style dict (S007's spec.py) and the openings (S008's openings.py, or stub.py):
  walls   one closed shell along the footprint, wall_t thick, a real hole (with reveals) at every opening;
          towers get a glazed band per floor instead (curtain wall) over a brick or stone base
  trim    plinth, string courses, shop fascia, cornice (dentil, heavy with modillions, stepped, simple, slab),
          frieze, coping, quoins, pilasters, brick / stone / siding / corrugated / panel relief, curtain frame
  roof    the deck (holed over the stair core), stair box and lift room, hip roofs with fascia, gutters and
          chimneys, the setback penthouse, water tanks, hatches, vents, AC boxes, ducts, skylights, stacks
  metal   parapet rails, fire escapes (landings, railings, stairs, drop and roof ladders), balconies, drain
          pipes, wall AC units, sign brackets
  glass   curtain-wall panes and lamp globes (own object, `glass` slot)
  civic   (P293, program buildings only: civic.py) canopy, glazed porch, fences, gates, blast walls, awnings,
          tables, grilles, shutter cassettes, rooftop plant; `signs` holds the sign blanks (UV 0..1, slot trim)
  lot     (props) pavement apron with curb, steps or ramps to every street door, lamps, bins, grates, bench
Material slots by name only (clay): wall wall_alt trim frame glass roof metal ground interior_wall.

Levels: the pavement is at PAVEMENT_Z (two steps below floor 0), the road outside the lot at ROAD_Z.
"""
from __future__ import annotations

import importlib
import math
import random
import sys
from pathlib import Path

import bpy
from mathutils.geometry import tessellate_polygon

sys.path.insert(0, str(Path(__file__).resolve().parent))
import extras  # noqa: E402
import tall  # noqa: E402

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

PAVEMENT_Z = -0.30      # top of the pavement apron, lot space; every lot shares it
ROAD_Z = -0.45          # the road beyond the curb
CURB_W = 0.30
SLOTS = ("wall", "wall_alt", "trim", "frame", "glass", "roof", "metal", "ground", "interior_wall", "floor")
INF = 1e9
EPS = 1e-6

CLAY = {"glass": (0.30, 0.32, 0.34, 0.15), "metal": (0.55, 0.55, 0.55, 0.55), "frame": (0.42, 0.42, 0.42, 0.5),
        "ground": (0.70, 0.70, 0.70, 0.9), "roof": (0.66, 0.66, 0.66, 0.9)}


# ----------------------------------------------------------------------------------------------- small math

def _add(a, b):
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def _sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _mul(a, s):
    return (a[0] * s, a[1] * s, a[2] * s)


def _dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _len(a):
    return math.sqrt(_dot(a, a))


def _norm(a):
    n = _len(a)
    return (a[0] / n, a[1] / n, a[2] / n) if n > 1e-12 else (0.0, 0.0, 0.0)


def _newell(pts):
    nx = ny = nz = 0.0
    for i in range(len(pts)):
        x0, y0, z0 = pts[i]
        x1, y1, z1 = pts[(i + 1) % len(pts)]
        nx += (y0 - y1) * (z0 + z1)
        ny += (z0 - z1) * (x0 + x1)
        nz += (x0 - x1) * (y0 + y1)
    return (nx, ny, nz)


def _parea(pts):
    """Signed area of a 2-D polygon (positive counter-clockwise)."""
    return sum(pts[i][0] * pts[(i + 1) % len(pts)][1] - pts[(i + 1) % len(pts)][0] * pts[i][1]
               for i in range(len(pts))) / 2


def _inside(p, poly):
    hit = False
    for i in range(len(poly)):
        a, b = poly[i], poly[(i + 1) % len(poly)]
        if (a[1] > p[1]) != (b[1] > p[1]) and p[0] < a[0] + (p[1] - a[1]) * (b[0] - a[0]) / (b[1] - a[1]):
            hit = not hit
    return hit


def _seg_dist(p, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    t = max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / (dx * dx + dy * dy or 1.0)))
    return math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dy)


def _poly_dist(p, poly):
    return min(_seg_dist(p, poly[i], poly[(i + 1) % len(poly)]) for i in range(len(poly)))


def _rect_ok(rect, poly, margin):
    """rect (x0, y0, x1, y1) inside poly with every point at least margin from its edges."""
    x0, y0, x1, y1 = rect
    pts = [(x0, y0), (x1, y0), (x1, y1), (x0, y1), ((x0 + x1) / 2, (y0 + y1) / 2)]
    if not all(_inside(p, poly) for p in pts):
        return False
    if any(_poly_dist(p, poly) < margin for p in pts[:4]):
        return False
    # no polygon corner inside the rect (concave footprints)
    for q in poly:
        if x0 - margin < q[0] < x1 + margin and y0 - margin < q[1] < y1 + margin:
            return False
    return True


def _subtract(ivs, cuts):
    out = []
    for a, b in ivs:
        segs = [(a, b)]
        for c, d in cuts:
            nxt = []
            for x, y in segs:
                if d <= x or c >= y:
                    nxt.append((x, y))
                    continue
                if c > x:
                    nxt.append((x, c))
                if d < y:
                    nxt.append((d, y))
            segs = nxt
        out += segs
    return [(x, y) for x, y in out if y - x > 1e-3]


def _merge(ivs, gap=0.0):
    out = []
    for a, b in sorted(ivs):
        if out and a <= out[-1][1] + gap:
            out[-1] = (out[-1][0], max(out[-1][1], b))
        else:
            out.append((a, b))
    return out


def _overlap(a0, a1, b0, b1):
    return a0 < b1 and b0 < a1


# ----------------------------------------------------------------------------------------------- frames

class Frame:
    """One footprint edge: u along it (from its start point), o outward (to its right), z up."""

    def __init__(self, a, b):
        self.a, self.b = a, b
        dx, dy = b[0] - a[0], b[1] - a[1]
        self.L = math.hypot(dx, dy)
        self.t = (dx / self.L, dy / self.L)
        self.n = (dy / self.L, -dx / self.L)
        self.t3 = (self.t[0], self.t[1], 0.0)
        self.n3 = (self.n[0], self.n[1], 0.0)

    def p(self, u, o, z):
        return (self.a[0] + u * self.t[0] + o * self.n[0], self.a[1] + u * self.t[1] + o * self.n[1], z)


def _miter(n0, n1):
    s = 1.0 + n0[0] * n1[0] + n0[1] * n1[1]
    s = max(s, 0.15)
    return ((n0[0] + n1[0]) / s, (n0[1] + n1[1]) / s)


class Outline:
    """A closed counter-clockwise polygon with its edge frames and corner mitres."""

    def __init__(self, poly):
        self.poly = [(float(p[0]), float(p[1])) for p in poly]
        if _parea(self.poly) < 0:
            self.poly.reverse()
        n = self.n = len(self.poly)
        self.frames = [Frame(self.poly[i], self.poly[(i + 1) % n]) for i in range(n)]
        self.miters = [_miter(self.frames[i - 1].n, self.frames[i].n) for i in range(n)]
        self.convex = []
        for i in range(n):
            t0, t1 = self.frames[i - 1].t, self.frames[i].t
            self.convex.append(t0[0] * t1[1] - t0[1] * t1[0] > 1e-9)

    def offset(self, o):
        return [(p[0] + m[0] * o, p[1] + m[1] * o) for p, m in zip(self.poly, self.miters)]

    def corner(self, v, o, z):
        p, m = self.poly[v % self.n], self.miters[v % self.n]
        return (p[0] + m[0] * o, p[1] + m[1] * o, z)


# ----------------------------------------------------------------------------------------------- mesh builder

class Geo:
    """A mesh under construction: faces with a material slot and a smooth flag.

    Vertices are welded on a 0.05 mm grid within one part (part() starts a new one), so a primitive's faces
    share their corners but two separate primitives never share a vertex."""

    def __init__(self):
        self.verts, self.faces, self.mats, self.smooth = [], [], [], []
        self.uvs = []        # per face: a (u, v) per corner, or None (only P293's sign blanks carry UVs)
        self.index = {}

    def part(self):
        self.index = {}

    def v(self, p):
        key = (round(p[0] * 2e4), round(p[1] * 2e4), round(p[2] * 2e4))
        i = self.index.get(key)
        if i is None:
            i = len(self.verts)
            self.index[key] = i
            self.verts.append((float(p[0]), float(p[1]), float(p[2])))
        return i

    def face(self, pts, mat, smooth=False, uv=None):
        idx = []
        for p in pts:
            i = self.v(p)
            if not idx or idx[-1] != i:
                idx.append(i)
        while len(idx) > 1 and idx[0] == idx[-1]:
            idx.pop()
        if len(set(idx)) < 3 or len(set(idx)) != len(idx):
            return
        n = _newell([self.verts[i] for i in idx])
        if _len(n) < 1e-9:
            return
        self.faces.append(idx)
        self.mats.append(mat)
        self.smooth.append(smooth)
        self.uvs.append(list(uv) if uv is not None and len(uv) == len(idx) else None)

    def face_out(self, pts, direction, mat, smooth=False, uv=None):
        n = _newell(pts)
        if _dot(n, direction) < 0:
            pts = list(reversed(pts))
            uv = list(reversed(uv)) if uv is not None else None
        self.face(pts, mat, smooth, uv)

    # -- primitives
    def obox(self, c, ax, ay, az, mat, skip=()):
        if min(_len(ax), _len(ay), _len(az)) < 0.0008:
            return
        corner = {}
        for sx in (-1, 1):
            for sy in (-1, 1):
                for sz in (-1, 1):
                    corner[(sx, sy, sz)] = (c[0] + sx * ax[0] + sy * ay[0] + sz * az[0],
                                            c[1] + sx * ax[1] + sy * ay[1] + sz * az[1],
                                            c[2] + sx * ax[2] + sy * ay[2] + sz * az[2])
        self.part()
        for name, axis, vec in (("-x", 0, ax), ("+x", 0, ax), ("-y", 1, ay), ("+y", 1, ay), ("-z", 2, az),
                                ("+z", 2, az)):
            if name in skip:
                continue
            s = -1 if name[0] == "-" else 1
            keys = []
            for a in (-1, 1):
                for b in ((-1, 1) if a == -1 else (1, -1)):
                    k = [0, 0, 0]
                    k[axis] = s
                    others = [j for j in range(3) if j != axis]
                    k[others[0]], k[others[1]] = a, b
                    keys.append(tuple(k))
            self.face_out([corner[k] for k in keys], _mul(vec, s), mat)

    def wbox(self, x0, x1, y0, y1, z0, z1, mat, skip=()):
        self.obox(((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2), ((x1 - x0) / 2, 0, 0), (0, (y1 - y0) / 2, 0),
                  (0, 0, (z1 - z0) / 2), mat, skip)

    def ebox(self, fr, u0, u1, o0, o1, z0, z1, mat, skip=()):
        """A box in an edge's frame; skip names: back front left right bottom top."""
        names = {"back": "-y", "front": "+y", "left": "-x", "right": "+x", "bottom": "-z", "top": "+z"}
        c = fr.p((u0 + u1) / 2, (o0 + o1) / 2, (z0 + z1) / 2)
        self.obox(c, _mul(fr.t3, (u1 - u0) / 2), _mul(fr.n3, (o1 - o0) / 2), (0, 0, (z1 - z0) / 2), mat,
                  [names[s] for s in skip])

    def beam(self, p0, p1, w, h, mat, up=(0, 0, 1), skip=()):
        """A square-ish bar from p0 to p1 (w across, h along `up` as far as it is not parallel)."""
        ax = _mul(_sub(p1, p0), 0.5)
        d = _norm(ax)
        if _len(ax) < 1e-4:
            return
        upv = up if abs(_dot(d, up)) < 0.95 else (1, 0, 0)
        side = _norm(_cross(d, upv))
        top = _norm(_cross(side, d))
        c = _mul(_add(p0, p1), 0.5)
        names = {"start": "-x", "end": "+x"}
        self.obox(c, ax, _mul(side, w / 2), _mul(top, h / 2), mat, [names.get(s, s) for s in skip])

    def pipe(self, p0, p1, r, mat, n=8, caps=(True, True), r1=None):
        r1 = r if r1 is None else r1
        axis = _sub(p1, p0)
        if _len(axis) < 1e-4:
            return
        d = _norm(axis)
        ref = (0, 0, 1) if abs(d[2]) < 0.9 else (1, 0, 0)
        e1 = _norm(_cross(d, ref))
        e2 = _cross(d, e1)
        ring0, ring1, dirs = [], [], []
        for i in range(n):
            a = 2 * math.pi * (i + 0.5) / n
            v = _add(_mul(e1, math.cos(a)), _mul(e2, math.sin(a)))
            dirs.append(v)
            ring0.append(_add(p0, _mul(v, r)))
            ring1.append(_add(p1, _mul(v, r1)))
        self.part()
        for i in range(n):
            j = (i + 1) % n
            mid = _norm(_add(dirs[i], dirs[j]))
            self.face_out([ring0[i], ring0[j], ring1[j], ring1[i]], _add(mid, _mul(d, (r - r1) / max(_len(axis), 1e-6))),
                          mat, smooth=True)
        if caps[0] and r > 1e-4:
            self.face_out(ring0, _mul(d, -1), mat)
        if caps[1] and r1 > 1e-4:
            self.face_out(ring1, d, mat)

    def sphere(self, c, r, mat, seg=10, rings=6):
        self.part()
        pts = []
        for i in range(rings + 1):
            th = math.pi * i / rings
            row = []
            for j in range(seg):
                ph = 2 * math.pi * j / seg
                row.append((c[0] + r * math.sin(th) * math.cos(ph), c[1] + r * math.sin(th) * math.sin(ph),
                            c[2] + r * math.cos(th)))
            pts.append(row)
        for i in range(rings):
            for j in range(seg):
                k = (j + 1) % seg
                quad = [pts[i][j], pts[i][k], pts[i + 1][k], pts[i + 1][j]]
                cen = _mul(_add(_add(quad[0], quad[1]), _add(quad[2], quad[3])), 0.25)
                self.face_out(quad, _sub(cen, c), mat, smooth=True)

    def prism(self, pts2d, z0, z1, mat, skip=()):
        """A vertical prism over a 2-D polygon; skip may hold 'top' and 'bottom'."""
        if _parea(pts2d) < 0:
            pts2d = list(reversed(pts2d))
        self.part()
        n = len(pts2d)
        for i in range(n):
            a, b = pts2d[i], pts2d[(i + 1) % n]
            self.face_out([(a[0], a[1], z0), (b[0], b[1], z0), (b[0], b[1], z1), (a[0], a[1], z1)],
                          (b[1] - a[1], a[0] - b[0], 0), mat)
        if "top" not in skip:
            self.face_out([(p[0], p[1], z1) for p in pts2d], (0, 0, 1), mat)
        if "bottom" not in skip:
            self.face_out([(p[0], p[1], z0) for p in pts2d], (0, 0, -1), mat)

    def fill(self, loops, z, mat, up=True):
        """A flat face (triangles) over a polygon with holes, at height z."""
        loops = [[(p[0], p[1], z) for p in loop] for loop in loops if len(loop) >= 3]
        if not loops:
            return
        flat = [p for loop in loops for p in loop]
        self.part()
        for tri in tessellate_polygon(loops):
            pts = [flat[i] for i in tri]
            self.face_out(pts, (0, 0, 1 if up else -1), mat)

    # -- sweeps
    def sweep(self, ol: Outline, profile, mat, keep=None, cuts=None, closed=False, smooth=False):
        """Sweep a profile [(o, z)] along the outline's edges (o outward from the edge line).

        keep: {edge: [(u0, u1)]} the stretches to make (None: every edge, corner to corner, mitred);
        cuts: {edge: [(u0, u1)]} stretches taken out. Stretches meet in a mitre where they reach a corner from
        both sides; elsewhere they end square with a cap. Open profiles leave out their closing side."""
        P = [(float(o), float(z)) for o, z in profile]
        if _parea(P) < 0:
            P.reverse()
        n = ol.n
        segs = {}
        for i in range(n):
            ivs = [(-INF, INF)] if keep is None else list(keep.get(i, []))
            if cuts:
                ivs = _subtract(ivs, sorted(cuts.get(i, [])))
            segs[i] = ivs
        reach_end = [any(b >= ol.frames[i].L - 1e-6 for a, b in segs[i]) for i in range(n)]
        reach_start = [any(a <= 1e-6 for a, b in segs[i]) for i in range(n)]
        self.part()
        k_count = len(P) if closed else len(P) - 1
        for i in range(n):
            fr = ol.frames[i]
            m0, m1 = ol.miters[i], ol.miters[(i + 1) % n]
            lo = max([0.0] + [o * (m0[0] * fr.t[0] + m0[1] * fr.t[1]) for o, z in P])
            hi = min([fr.L] + [fr.L + o * (m1[0] * fr.t[0] + m1[1] * fr.t[1]) for o, z in P])
            for a, b in segs[i]:
                sc = a <= 1e-6 and reach_end[(i - 1) % n]
                ec = b >= fr.L - 1e-6 and reach_start[(i + 1) % n]
                ua = None if sc else max(a, lo)
                ub = None if ec else min(b, hi)
                if ua is not None and ub is not None and ub - ua < 0.005:
                    continue
                S0 = [ol.corner(i, o, z) for o, z in P] if sc else [fr.p(ua, o, z) for o, z in P]
                S1 = [ol.corner(i + 1, o, z) for o, z in P] if ec else [fr.p(ub, o, z) for o, z in P]
                for k in range(k_count):
                    k2 = (k + 1) % len(P)
                    self.face([S0[k], S1[k], S1[k2], S0[k2]], mat, smooth)
                if not sc:
                    self.face(S0, mat)
                if not ec:
                    self.face(list(reversed(S1)), mat)

    def extrude(self, fr, profile, u0, u1, mat, closed=True, caps=True):
        """A profile [(o, z)] in one edge's frame, extruded from u0 to u1, capped."""
        P = [(float(o), float(z)) for o, z in profile]
        if _parea(P) < 0:
            P.reverse()
        S0 = [fr.p(u0, o, z) for o, z in P]
        S1 = [fr.p(u1, o, z) for o, z in P]
        self.part()
        for k in range(len(P) if closed else len(P) - 1):
            k2 = (k + 1) % len(P)
            self.face([S0[k], S1[k], S1[k2], S0[k2]], mat)
        if caps:
            self.face(S0, mat)
            self.face(list(reversed(S1)), mat)

    def tris(self):
        return sum(len(f) - 2 for f in self.faces)


# ----------------------------------------------------------------------------------------------- the building

def _module(name):
    try:
        return importlib.import_module(name)
    except Exception:
        return None


def plan_openings(spec):
    """S008's planner when it is there, the stub until then."""
    mod = _module("openings")
    if mod is not None and hasattr(mod, "plan_openings"):
        return mod.plan_openings(spec)
    return _module("stub").stub_openings(spec)


def _edge_clear(spec):
    w, d = spec["lot"]["w"], spec["lot"]["d"]
    poly = [tuple(p) for p in spec["footprint"]]
    n = len(poly)
    walls = [(poly[i], poly[(i + 1) % n]) for i in range(n)]
    lot = [((0, 0), (w, 0)), ((w, 0), (w, d)), ((w, d), (0, d)), ((0, d), (0, 0))]
    out = []
    for i, (a, b) in enumerate(walls):
        L = math.dist(a, b)
        nx, ny = (b[1] - a[1]) / L, -(b[0] - a[0]) / L
        best = 99.0
        for t in (0.02, 0.25, 0.5, 0.75, 0.98):
            px, py = a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t
            for j, (c, e) in enumerate(lot + walls):
                if j == 4 + i:
                    continue
                ex, ey = e[0] - c[0], e[1] - c[1]
                den = nx * ey - ny * ex
                if abs(den) < 1e-9:
                    continue
                dist = ((c[0] - px) * ey - (c[1] - py) * ex) / den
                u = ((c[0] - px) * ny - (c[1] - py) * nx) / den
                if dist > 1e-6 and -1e-9 <= u <= 1 + 1e-9:
                    best = min(best, dist)
        out.append(best)
    return out


_DEFAULT_STYLE = {
    "old_town": {"wall": "brick", "wall_alt": "render", "cornice": "dentil", "string_courses": True, "quoins": True,
                 "ground": "shopfront", "fire_escapes": True, "drain_pipes": 2, "ac_units": 0.25,
                 "roof_clutter": ["stair_box", "water_tank", "vents", "hatch", "ac_boxes"]},
    "centre": {"wall": "stone", "wall_alt": "render", "cornice": "heavy", "pilasters": True, "ground": "shopfront",
               "roof_clutter": ["ac_boxes", "vents", "ducts", "hatch", "stair_box"]},
    "modern": {"wall": "panel", "wall_alt": "brick", "cornice": "slab", "ground": "lobby", "balcony": "none",
               "roof_clutter": ["hatch", "vents", "ac_boxes", "stair_box"]},
    "suburb": {"wall": "render", "wall_alt": "brick", "cornice": "eaves", "ground": "house", "drain_pipes": 2,
               "roof_clutter": ["chimneys", "vents"]},
    "industrial": {"wall": "brick", "wall_alt": "corrugated", "cornice": "simple", "pilasters": True,
                   "ground": "loading", "roof_clutter": ["vents", "ducts", "skylights"]},
}


def _style(spec):
    s = dict(spec.get("style") or {})
    if not s.get("wall"):
        mod = _module("spec")
        if mod is not None and hasattr(mod, "_style"):
            try:
                full = dict(spec)
                full.setdefault("shape", "rect")
                full.setdefault("corner", None)
                s = {**mod._style(full), **s}
            except Exception:
                pass
    for k, v in _DEFAULT_STYLE.get(spec.get("sector"), _DEFAULT_STYLE["old_town"]).items():
        s.setdefault(k, v)
    s.setdefault("wall_alt", "render")
    s.setdefault("base", None)
    s.setdefault("balcony", "none")
    s.setdefault("balcony_edges", [])
    s.setdefault("fire_escape_edges", [])
    s.setdefault("end_edges", [])
    s.setdefault("awnings", False)
    s.setdefault("sign", "none")
    s.setdefault("drain_pipes", 1)
    s.setdefault("ac_units", 0.0)
    s.setdefault("roof_clutter", [])
    s.setdefault("bay_w", 3.0)
    civic = _module("civic")
    if civic is not None and spec.get("program") in civic.PROGRAMS:
        s["sign"], s["awnings"] = "none", False       # P293: civic.py draws the sign blanks, awnings and canopies
    return s


class Building:
    def __init__(self, spec, openings):
        self.spec = spec
        self.id = spec["id"]
        self.seed = int(spec.get("seed", 0))
        self.rng = random.Random(f"exterior:{self.seed}:{self.id}")
        self.ol = Outline(spec["footprint"])
        self.poly = self.ol.poly
        self.n = self.ol.n
        self.frames = self.ol.frames
        self.wt = float(spec["wall_t"])
        self.inner = self.ol.offset(-self.wt)
        self.floors = int(spec["floors"])
        self.gh = float(spec["ground_h"])
        self.fh = float(spec["floor_h"])
        self.roof_z = self.fb(self.floors)
        self.roof = dict(spec.get("roof") or {"kind": "parapet", "parapet_h": 0.9})
        self.rk = self.roof.get("kind", "parapet")
        self.sector = spec.get("sector", "old_town")
        self.use = spec.get("use", "mixed")
        self.size = int(spec.get("size", 3))
        self.style = _style(spec)
        civic = _module("civic")
        self.program = spec.get("program") if civic is not None and spec.get("program") in civic.PROGRAMS else None
        self.civic_taken = []                         # lot-space rects the street furniture keeps off
        self.lot_w, self.lot_d = float(spec["lot"]["w"]), float(spec["lot"]["d"])
        self.street = [i for i in spec.get("street_edges", [0]) if 0 <= i < self.n]
        clear = self.style.get("edge_clear")
        self.clear = list(clear) if clear and len(clear) == self.n else _edge_clear(spec)
        self.hips = self._hip_rects() if self.rk == "hip" else None
        if self.rk == "hip" and not self.hips:
            self.rk = "parapet"
            self.roof["parapet_h"] = 0.6
        if self.rk in ("hip", "gable"):
            self.wall_top = self.roof_z + 0.07
        else:
            self.wall_top = self.roof_z + max(0.35, float(self.roof.get("parapet_h") or 0.9))
        self.z_bottom = PAVEMENT_Z - 0.25
        wall = self.style.get("wall", "render")
        base = self.style.get("base")
        self.curtain = wall == "curtain"
        self.base_floors = 0
        if self.curtain:
            self.base_floors = max(1, min(self.floors - 1, int((base or {}).get("floors", 1))))
        elif base:
            self.base_floors = max(0, min(self.floors - 1, int(base.get("floors", 0))))
        self.base_top = self.fb(self.base_floors) if self.base_floors else -INF
        self.alt_edges = set(i for i in self.style.get("end_edges", []) if 0 <= i < self.n)
        self.openings = list(openings)
        self.ops = {i: [] for i in range(self.n)}
        self.warnings = []
        for op in self.openings:
            e = int(op["edge"])
            if not 0 <= e < self.n:
                self.warnings.append(f"opening {op.get('id')} on a missing edge {e}")
                continue
            z0 = self.fb(int(op["floor"])) + float(op["sill"])
            self.ops[e].append({"op": op, "u0": float(op["u"]), "u1": float(op["u"]) + float(op["w"]),
                                "z0": z0, "z1": z0 + float(op["h"]), "floor": int(op["floor"]),
                                "kind": op.get("kind", "window"), "style": op.get("style", "")})
        self.occupied = {i: [] for i in range(self.n)}   # (u0, u1, z0, z1) taken by facade extras
        self.bands = []                                   # (z0, z1) taken by horizontal bands
        self.roof_taken = []                              # rects on the roof deck
        self.holes = self._holes()
        self.plinth_top = {"old_town": 0.45, "centre": 0.5, "industrial": 0.35, "modern": 0.15,
                           "suburb": 0.3}.get(self.sector, 0.3)

    # -- levels and lookups
    def fb(self, k):
        return 0.0 if k <= 0 else self.gh + (k - 1) * self.fh

    def is_shop(self):
        return self.style.get("ground") in ("shopfront", "shutters", "arcade", "loading")

    def wall_kind(self, e, z):
        if z < self.base_top - 1e-6:
            return (self.style.get("base") or {}).get("wall", self.style.get("wall_alt", "brick"))
        if e in self.alt_edges:
            return self.style.get("wall_alt", "brick")
        return self.style.get("wall", "render")

    def wall_mat(self, e, z):
        return "wall_alt" if (z < self.base_top - 1e-6 or e in self.alt_edges) else "wall"

    def ops_in(self, e, z0, z1, margin=0.0):
        return [(o["u0"] - margin, o["u1"] + margin) for o in self.ops[e]
                if o["z0"] - margin < z1 and z0 < o["z1"] + margin]

    def cuts_for(self, z0, z1, margin=0.0, extra=None):
        out = {i: self.ops_in(i, z0, z1, margin) for i in range(self.n)}
        if extra:
            for i, ivs in extra.items():
                out[i] = out.get(i, []) + list(ivs)
        return out

    def hole_cuts(self, z0, z1, margin=0.0):
        """Cuts from the wall holes themselves (curtain bands included)."""
        return {i: [(h[0] - margin, h[1] + margin) for h in self.holes[i] if h[2] - margin < z1 and z0 < h[3] + margin]
                for i in range(self.n)}

    def free(self, e, u0, u1, z0, z1, margin=0.1):
        for o in self.ops[e]:
            if _overlap(u0 - margin, u1 + margin, o["u0"], o["u1"]) and _overlap(z0 - margin, z1 + margin, o["z0"], o["z1"]):
                return False
        for a in self.occupied[e]:
            if _overlap(u0, u1, a[0], a[1]) and _overlap(z0, z1, a[2], a[3]):
                return False
        return True

    def columns(self, e, floors=None):
        """Window columns on an edge: merged u-ranges of the openings on the upper floors."""
        sel = [o for o in self.ops[e] if (o["floor"] >= 1 if floors is None else o["floor"] in floors)]
        if not sel and floors is None:
            sel = self.ops[e]
        return _merge([(o["u0"], o["u1"]) for o in sel], gap=0.05)

    def u_limits(self, e):
        fr = self.frames[e]
        m0, m1 = self.ol.miters[e], self.ol.miters[(e + 1) % self.n]
        s0 = -self.wt * (m0[0] * fr.t[0] + m0[1] * fr.t[1])
        s1 = fr.L - self.wt * (m1[0] * fr.t[0] + m1[1] * fr.t[1])
        return max(0.0, s0) + 0.06, min(fr.L, s1) - 0.06

    # -- holes in the shell
    def _holes(self):
        holes = {i: [] for i in range(self.n)}
        for e in range(self.n):
            lo, hi = self.u_limits(e)
            for o in self.ops[e]:
                u0, u1 = max(o["u0"], lo), min(o["u1"], hi)
                z0, z1 = max(o["z0"], 0.0), min(o["z1"], self.roof_z - 0.05)
                if u1 - u0 < 0.05 or z1 - z0 < 0.05:
                    self.warnings.append(f"opening {o['op'].get('id')} does not fit its wall")
                    continue
                if (u0, u1) != (o["u0"], o["u1"]):
                    self.warnings.append(f"opening {o['op'].get('id')} clipped at a corner")
                holes[e].append([u0, u1, z0, z1])
        self.curtain_bands = {}
        if self.curtain:
            for e in range(self.n):
                fr = self.frames[e]
                lo, hi = self.u_limits(e)
                cm0, cm1 = max(lo, 0.5), min(hi, fr.L - 0.5)
                if cm1 - cm0 < 1.2:
                    continue
                for f in range(self.base_floors, self.floors):
                    on = [o for o in self.ops[e] if o["floor"] == f]
                    if on and all(o["style"] == "curtain" for o in on):
                        continue  # S008's own curtain modules: their holes stay as planned
                    z0, z1 = self.fb(f) + 0.1, self.fb(f + 1) - 0.45
                    u0, u1 = cm0, cm1
                    for o in on:
                        u0, u1 = min(u0, max(o["u0"], lo)), max(u1, min(o["u1"], hi))
                        z0, z1 = min(z0, o["z0"]), max(z1, min(o["z1"], self.roof_z - 0.05))
                    holes[e] = [h for h in holes[e] if not (h[3] > self.fb(f) and h[2] < self.fb(f + 1))]
                    holes[e].append([u0, u1, z0, z1])
                    self.curtain_bands[(e, f)] = (u0, u1, z0, z1)
        return holes

    # -- hip roof pieces
    def _hip_rects(self):
        poly = self.poly
        ortho = all(abs(a[0] - b[0]) < 1e-6 or abs(a[1] - b[1]) < 1e-6
                    for a, b in zip(poly, poly[1:] + poly[:1]))
        if not ortho:
            return None
        xs, ys = sorted(set(p[0] for p in poly)), sorted(set(p[1] for p in poly))
        cells = {(i, j) for i in range(len(xs) - 1) for j in range(len(ys) - 1)
                 if _inside(((xs[i] + xs[i + 1]) / 2, (ys[j] + ys[j + 1]) / 2), poly)}
        cands = []
        for i0 in range(len(xs) - 1):
            for i1 in range(i0 + 1, len(xs)):
                for j0 in range(len(ys) - 1):
                    for j1 in range(j0 + 1, len(ys)):
                        if all((i, j) in cells for i in range(i0, i1) for j in range(j0, j1)):
                            cands.append((i0, i1, j0, j1))
        maximal = [c for c in cands if not any(d != c and d[0] <= c[0] and d[1] >= c[1] and d[2] <= c[2]
                                               and d[3] >= c[3] for d in cands)]
        maximal.sort(key=lambda c: -(xs[c[1]] - xs[c[0]]) * (ys[c[3]] - ys[c[2]]))
        covered, out = set(), []
        for c in maximal:
            mine = {(i, j) for i in range(c[0], c[1]) for j in range(c[2], c[3])}
            if mine - covered:
                out.append((xs[c[0]], ys[c[2]], xs[c[1]], ys[c[3]]))
                covered |= mine
            if covered == cells:
                break
        return out if covered == cells and len(out) <= 3 else None


# ----------------------------------------------------------------------------------------------- shell

def _build_shell(g, ol: Outline, wt, holes, zs, mat_out, mat_in, top_mat="trim"):
    """One closed wall ring: outer and inner faces on a shared grid, reveals round every hole cell."""
    n = ol.n
    inner = ol.offset(-wt)
    g.part()
    for i in range(n):
        fr = ol.frames[i]
        H = holes[i]
        us = sorted(set([0.0, fr.L] + [round(h[0], 5) for h in H] + [round(h[1], 5) for h in H]))
        us = [u for k, u in enumerate(us) if k == 0 or u - us[k - 1] > 1e-4]
        if fr.L - us[-1] > 1e-9:
            us[-1] = fr.L

        def outer_pt(ui, z):
            u = us[ui]
            if ui == 0:
                return (ol.poly[i][0], ol.poly[i][1], z)
            if ui == len(us) - 1:
                q = ol.poly[(i + 1) % n]
                return (q[0], q[1], z)
            return fr.p(u, 0.0, z)

        def inner_pt(ui, z):
            if ui == 0:
                return (inner[i][0], inner[i][1], z)
            if ui == len(us) - 1:
                q = inner[(i + 1) % n]
                return (q[0], q[1], z)
            return fr.p(us[ui], -wt, z)

        nu, nz = len(us) - 1, len(zs) - 1
        solid = [[True] * nz for _ in range(nu)]
        for a in range(nu):
            uc = (us[a] + us[a + 1]) / 2
            for b in range(nz):
                zc = (zs[b] + zs[b + 1]) / 2
                for h in H:
                    if h[0] < uc < h[1] and h[2] < zc < h[3]:
                        solid[a][b] = False
                        break
        nout = (fr.n[0], fr.n[1], 0.0)
        nin = (-fr.n[0], -fr.n[1], 0.0)
        for a in range(nu):
            for b in range(nz):
                z0, z1 = zs[b], zs[b + 1]
                zc = (z0 + z1) / 2
                if solid[a][b]:
                    g.face_out([outer_pt(a, z0), outer_pt(a + 1, z0), outer_pt(a + 1, z1), outer_pt(a, z1)], nout,
                               mat_out(i, zc))
                    g.face_out([inner_pt(a, z0), inner_pt(a + 1, z0), inner_pt(a + 1, z1), inner_pt(a, z1)], nin,
                               mat_in(i, zc))
                    continue
                # reveals where the neighbouring cell is wall
                if a > 0 and solid[a - 1][b]:
                    g.face_out([outer_pt(a, z0), outer_pt(a, z1), inner_pt(a, z1), inner_pt(a, z0)], fr.t3, "wall")
                if a < nu - 1 and solid[a + 1][b]:
                    g.face_out([outer_pt(a + 1, z0), outer_pt(a + 1, z1), inner_pt(a + 1, z1), inner_pt(a + 1, z0)],
                               _mul(fr.t3, -1), "wall")
                if b > 0 and solid[a][b - 1]:
                    g.face_out([outer_pt(a, z0), outer_pt(a + 1, z0), inner_pt(a + 1, z0), inner_pt(a, z0)],
                               (0, 0, 1), "wall")
                if b < nz - 1 and solid[a][b + 1]:
                    g.face_out([outer_pt(a, z1), outer_pt(a + 1, z1), inner_pt(a + 1, z1), inner_pt(a, z1)],
                               (0, 0, -1), "wall")
        for a in range(nu):
            g.face_out([outer_pt(a, zs[0]), outer_pt(a + 1, zs[0]), inner_pt(a + 1, zs[0]), inner_pt(a, zs[0])],
                       (0, 0, -1), "wall")
            g.face_out([outer_pt(a, zs[-1]), outer_pt(a + 1, zs[-1]), inner_pt(a + 1, zs[-1]), inner_pt(a, zs[-1])],
                       (0, 0, 1), top_mat)


def shell(b: Building, G):
    zs = {b.z_bottom, 0.0, b.roof_z, b.wall_top}
    for k in range(1, b.floors):
        zs.add(b.fb(k))
    if b.base_floors:
        zs.add(b.base_top)
    for e in range(b.n):
        for h in b.holes[e]:
            zs.add(round(h[2], 5))
            zs.add(round(h[3], 5))
    zs = sorted(z for z in zs if b.z_bottom - 1e-9 <= z <= b.wall_top + 1e-9)
    zs = [z for k, z in enumerate(zs) if k == 0 or z - zs[k - 1] > 1e-4]
    _build_shell(G["walls"], b.ol, b.wt, b.holes, zs, lambda e, z: b.wall_mat(e, z),
                 lambda e, z: "interior_wall" if z < b.roof_z else "wall")


# ----------------------------------------------------------------------------------------------- facade

def _band(b, G, z0, z1, profile, mat="wall_alt", margin=0.04, cuts_extra=None, keep=None, g="trim"):
    """A horizontal band (profile given with z relative to z0) round the building, cut at the holes."""
    P = [(o, z0 + z) for o, z in profile]
    lo, hi = min(p[1] for p in P), max(p[1] for p in P)
    cuts = b.hole_cuts(lo, hi, margin)
    if cuts_extra:
        for i, ivs in cuts_extra.items():
            cuts[i] = cuts.get(i, []) + list(ivs)
    G[g].sweep(b.ol, P, mat, keep=keep, cuts=cuts)
    b.bands.append((lo, hi))


def _depth_ok(b, d):
    return min(d, max(0.05, min(b.clear) - 0.1))


PROFILES = {
    # P340: deeper stone banding so it catches shadow from the street
    "string": [(0, 0), (0.05, 0), (0.10, 0.03), (0.10, 0.16), (0.075, 0.21), (0, 0.21)],
    "string_light": [(0, 0), (0.07, 0), (0.07, 0.14), (0, 0.14)],
    "shop": [(0, 0), (0.09, 0), (0.09, 0.06), (0.18, 0.1), (0.24, 0.15), (0.24, 0.27), (0, 0.27)],
    "simple": [(0, 0), (0.07, 0), (0.14, 0.08), (0.14, 0.26), (0, 0.26)],
    "slab": [(0, 0), (0.22, 0), (0.22, 0.38), (0, 0.38)],
    "stepped": [(0, 0), (0.06, 0), (0.06, 0.13), (0.12, 0.13), (0.12, 0.26), (0.19, 0.26), (0.19, 0.4), (0, 0.4)],
    "dentil": [(0, 0), (0.07, 0), (0.07, 0.05), (0.14, 0.09), (0.14, 0.13), (0.3, 0.15), (0.34, 0.18),
               (0.34, 0.3), (0.37, 0.33), (0.37, 0.38), (0, 0.38)],
    "heavy": [(0, 0), (0.08, 0), (0.08, 0.06), (0.17, 0.1), (0.17, 0.16), (0.5, 0.2), (0.55, 0.23), (0.55, 0.4),
              (0.6, 0.44), (0.6, 0.52), (0, 0.52)],
}


def plinth(b, G):
    top = b.plinth_top
    d = 0.09 if b.sector in ("old_town", "centre", "industrial") else 0.05
    P = [(0, 0), (d, 0), (d, top - PAVEMENT_Z - d), (0, top - PAVEMENT_Z)]
    _band(b, G, PAVEMENT_Z - 0.04, top, P, mat="ground", margin=0.0)
    # P340: a pale stone water-table course capping the dark plinth (also stops the wall relief rows)
    _band(b, G, top, top + 0.11, [(0, 0), (d + 0.03, 0), (d + 0.03, 0.07), (0, 0.11)], mat="wall_alt", margin=0.0)


def string_courses(b, G):
    st = b.style
    if b.floors < 2:
        return
    shop = b.is_shop() and b.sector in ("old_town", "centre", "industrial", "suburb")
    z1 = b.fb(1)
    if shop:
        # the shop fascia (a sign band) and a small cornice over the shop floor, on every wall
        _band(b, G, z1 - 0.7, z1 - 0.08, [(0, 0), (0.05, 0), (0.05, 0.62), (0, 0.62)], margin=0.0)
        _band(b, G, z1 - 0.08, z1 + 0.2, PROFILES["shop"])
    elif st.get("string_courses") or b.sector in ("old_town", "centre"):
        _band(b, G, z1 - 0.06, z1 + 0.13, PROFILES["string"])
    if st.get("string_courses"):
        prof = PROFILES["string"] if b.sector in ("old_town", "centre") else PROFILES["string_light"]
        for k in range(2, b.base_floors if b.curtain else b.floors):
            z = b.fb(k)
            _band(b, G, z - 0.05, z + 0.13, prof)
    if b.base_floors and not b.curtain:
        _band(b, G, b.base_top - 0.1, b.base_top + 0.2, PROFILES["shop"])


def cornice(b, G):
    kind = b.style.get("cornice", "simple")
    if b.rk in ("hip", "gable") or kind in ("eaves", "none") or b.curtain:
        return
    prof = PROFILES.get(kind, PROFILES["simple"])
    h = max(z for o, z in prof)
    depth = max(o for o, z in prof)
    room = _depth_ok(b, depth)
    if room < depth - 1e-6:
        s = room / depth
        prof = [(o * s, z) for o, z in prof]
        depth = room
    top = b.wall_top - 0.1
    z0 = top - h
    if kind == "heavy":
        # dark frieze under the pale cornice
        _band(b, G, z0 - 0.7, z0, [(0, 0), (0.035, 0), (0.035, 0.7), (0, 0.7)], margin=0.0, mat="trim")
    _band(b, G, z0, top, prof)
    # brackets under the soffit
    if kind in ("heavy", "dentil"):
        g = G["trim"]
        step, w, dd, hh = ((0.75, 0.14, min(0.42, depth - 0.08), 0.28) if kind == "heavy"
                           else (0.24, 0.09, min(0.1, depth), 0.12))
        zt = z0 + (0.16 if kind == "heavy" else 0.05) + (0.0 if kind == "heavy" else 0.0)
        zt = z0 + (0.1 if kind == "heavy" else 0.0)
        cuts = b.hole_cuts(zt - hh, zt, 0.02)
        for e in range(b.n):
            fr = b.frames[e]
            lo, hi = 0.25, fr.L - 0.25
            count = int((hi - lo) / step)
            if count < 1:
                continue
            off = lo + ((hi - lo) - count * step) / 2
            for k in range(count + 1):
                u = off + k * step
                if any(c0 < u < c1 for c0, c1 in cuts[e]):
                    continue
                if kind == "heavy":
                    # an S-ish console: a deep block and a smaller one under it
                    g.ebox(fr, u - w / 2, u + w / 2, 0, dd, zt - hh * 0.55, zt, "wall_alt", skip=("back", "top"))
                    g.ebox(fr, u - w / 2 + 0.01, u + w / 2 - 0.01, 0, dd * 0.45, zt - hh, zt - hh * 0.55, "wall_alt",
                           skip=("back", "top"))
                else:
                    g.ebox(fr, u - w / 2, u + w / 2, 0, dd, zt - hh, zt, "wall_alt", skip=("back", "top"))


def coping(b, G):
    if b.rk in ("hip", "gable"):
        return
    wt = b.wt
    c = 0.07
    P = [(-wt, 0), (-wt - c, 0), (-wt - c, 0.12), (c + 0.03, 0.12), (c + 0.03, 0), (0, 0)]
    if b.curtain:
        P = [(-wt, 0), (-wt - c, 0), (-wt - c, 0.1), (0.3, 0.1), (0.3, -0.06), (0.25, -0.06), (0.25, 0), (0, 0)]
    G["trim"].sweep(b.ol, [(o, b.wall_top + z) for o, z in P], "wall_alt")


def quoins(b, G):
    if not b.style.get("quoins"):
        return
    g = G["trim"]
    z = b.plinth_top + 0.06
    top = b.wall_top - 0.1 - 0.6
    for lo, hi in b.bands:
        if hi > b.roof_z - 1.0:
            top = min(top, lo - 0.02)
    hb, gap, d = 0.3, 0.045, 0.055
    k = 0
    cuts_cache = {}
    while z + hb <= top:
        z0, z1 = z, z + hb
        if not any(_overlap(z0 - 0.02, z1 + 0.02, a, c) for a, c in b.bands):
            for v in range(b.n):
                if not b.ol.convex[v]:
                    continue
                e_in, e_out = (v - 1) % b.n, v
                long_out = (k % 2 == 0)
                wa, wb = (0.6, 0.34) if long_out else (0.34, 0.6)
                L_in = b.frames[e_in].L
                keep = {e_out: [(-INF, wa)], e_in: [(L_in - wb, INF)]} if e_in != e_out else None
                cuts = b.hole_cuts(z0, z1, 0.03)
                g.sweep(b.ol, [(0, z0), (d, z0 + 0.01), (d, z1 - 0.01), (0, z1)], "wall_alt", keep=keep, cuts=cuts)
        z += hb + gap
        k += 1
    b.quoin_w = 0.62


def pilasters(b, G):
    if not b.style.get("pilasters"):
        return
    g = G["trim"]
    z0 = (b.fb(1) + 0.2) if (b.is_shop() and b.floors > 1) else b.plinth_top
    top = b.wall_top - 0.1
    for lo, hi in b.bands:
        if hi > b.roof_z - 1.2 and lo > z0 + 1.0:
            top = min(top, lo)
    if top - z0 < 1.5:
        return
    d, wp = 0.11, 0.5
    b.pilaster_cuts = {i: [] for i in range(b.n)}
    # corner piers, wrapped
    for v in range(b.n):
        if not b.ol.convex[v]:
            continue
        e_in, e_out = (v - 1) % b.n, v
        keep = {e_out: [(-INF, wp + 0.1)], e_in: [(b.frames[e_in].L - wp - 0.1, INF)]}
        prof = [(0, z0), (d + 0.05, z0), (d + 0.05, z0 + 0.3), (d, z0 + 0.34), (d, top - 0.3), (d + 0.06, top - 0.26),
                (d + 0.06, top), (0, top)]
        g.sweep(b.ol, prof, "wall_alt", keep=keep, cuts=b.hole_cuts(z0, top, 0.02))
        b.pilaster_cuts[e_out].append((-INF, wp + 0.15))
        b.pilaster_cuts[e_in].append((b.frames[e_in].L - wp - 0.15, INF))
    # between the window columns
    for e in range(b.n):
        fr = b.frames[e]
        cols = b.columns(e)
        for (a0, a1), (c0, c1) in zip(cols, cols[1:]):
            gap = c0 - a1
            if gap < 0.55:
                continue
            w = min(0.55, gap - 0.25)
            u = (a1 + c0) / 2
            if u < wp + 0.6 or u > fr.L - wp - 0.6:
                continue
            zcuts = sorted((o["z0"] - 0.02, o["z1"] + 0.02) for o in b.ops[e] if _overlap(u - w / 2, u + w / 2, o["u0"], o["u1"]))
            for s0, s1 in _subtract([(z0, top)], zcuts):
                if s1 - s0 < 0.4:
                    continue
                g.ebox(fr, u - w / 2, u + w / 2, 0, d, s0, s1, "wall_alt", skip=("back",))
                if abs(s0 - z0) < 1e-6:
                    g.ebox(fr, u - w / 2 - 0.04, u + w / 2 + 0.04, d, d + 0.045, s0, s0 + 0.3, "wall_alt", skip=("back",))
                if abs(s1 - top) < 1e-6:
                    g.ebox(fr, u - w / 2 - 0.05, u + w / 2 + 0.05, d, d + 0.05, s1 - 0.26, s1, "wall_alt",
                           skip=("back",))
            b.pilaster_cuts[e].append((u - w / 2 - 0.05, u + w / 2 + 0.05))


def relief(b, G):
    """Brick courses, ashlar, lap siding, corrugated ribs or panel joints, as shallow geometry."""
    g = G["trim"]
    extra = {i: [] for i in range(b.n)}
    if getattr(b, "quoin_w", 0):
        for v in range(b.n):
            if b.ol.convex[v]:
                extra[v].append((-INF, b.quoin_w + 0.02))
                extra[(v - 1) % b.n].append((b.frames[(v - 1) % b.n].L - b.quoin_w - 0.02, INF))
    for i, ivs in getattr(b, "pilaster_cuts", {}).items():
        extra[i] += ivs
    ztop = b.wall_top - 0.12
    bands = sorted(b.bands)

    def blocked(z0, z1):
        return any(_overlap(z0 - 0.01, z1 + 0.01, lo, hi) for lo, hi in bands)

    kinds = {}
    for e in range(b.n):
        for z in (0.5 * (b.plinth_top + b.fb(1)), 0.5 * (b.fb(1) + b.roof_z) if b.floors > 1 else 1.0):
            kinds.setdefault(b.wall_kind(e, z), set()).add(e)
    zstart = b.plinth_top + 0.06
    for kind, edges in kinds.items():
        if kind == "brick":
            pitch, joint, d = 0.3, 0.045, 0.022
        elif kind == "stone":
            pitch, joint, d = 0.52, 0.055, 0.034
        elif kind == "siding":
            pitch, joint, d = 0.2, 0.0, 0.032
        elif kind == "render" and b.sector in ("old_town", "centre") and b.rng.random() < 0.99:
            pitch, joint, d = 0.42, 0.07, 0.05   # a pale rusticated ground floor on a rendered wall (always)
        else:
            pitch = None
        if kind == "corrugated":
            _ribs(b, G, edges)
            continue
        if kind == "panel":
            _panel_joints(b, G, edges)
            continue
        if pitch is None:
            continue
        rust_only = kind == "render"
        z = zstart
        row = 0
        while z + pitch <= ztop:
            z0, z1 = z, z + pitch - joint
            z += pitch
            row += 1
            if rust_only and z1 > b.fb(1) - 0.75:
                break
            if blocked(z0, z1):
                continue
            keep = {}
            for e in edges:
                if b.wall_kind(e, (z0 + z1) / 2) == kind:
                    keep[e] = [(-INF, INF)]
            if not keep:
                continue
            cuts = b.hole_cuts(z0, z1, 0.1 if kind != "siding" else 0.03)
            for i, ivs in extra.items():
                cuts[i] = cuts.get(i, []) + ivs
            if kind == "stone" or rust_only:
                # staggered vertical joints
                blk = 1.05 if kind == "stone" else 1.4
                off = 0.0 if row % 2 else blk / 2
                for e in keep:
                    L = b.frames[e].L
                    u = off
                    while u < L:
                        cuts[e] = cuts.get(e, []) + [(u - joint / 2, u + joint / 2)]
                        u += blk
            if kind == "siding":
                P = [(0, z0), (d, z0), (0, z0 + pitch)]   # lap boards: a wedge per board
            else:
                P = [(0, z0), (d, z0 + 0.004), (d, z1 - 0.004), (0, z1)]
            # P340: the blocks are the LIGHT accent against the recessed joints of the wall (courses read from far)
            keep_a = {e: ivs for e, ivs in keep.items() if b.wall_mat(e, (z0 + z1) / 2) == "wall"}
            keep_b = {e: ivs for e, ivs in keep.items() if e not in keep_a}
            if keep_a:
                g.sweep(b.ol, P, "wall_alt", keep=keep_a, cuts=cuts)
            if keep_b:
                g.sweep(b.ol, P, "wall", keep=keep_b, cuts=cuts)


def _ribs(b, G, edges):
    g = G["trim"]
    for e in edges:
        fr = b.frames[e]
        rmat = "wall_alt" if b.wall_mat(e, b.plinth_top + 1.0) == "wall" else "wall"
        u = 0.25
        while u < fr.L - 0.25:
            zc = sorted((o["z0"] - 0.03, o["z1"] + 0.03) for o in b.ops[e] if o["u0"] - 0.05 < u < o["u1"] + 0.05)
            for s0, s1 in _subtract([(b.plinth_top + 0.05, b.wall_top - 0.12)], zc):
                if any(_overlap(s0, s1, lo, hi) for lo, hi in b.bands):
                    for t0, t1 in _subtract([(s0, s1)], [(lo, hi) for lo, hi in b.bands]):
                        g.ebox(fr, u - 0.04, u + 0.04, 0, 0.035, t0, t1, rmat, skip=("back",))
                else:
                    g.ebox(fr, u - 0.04, u + 0.04, 0, 0.035, s0, s1, rmat, skip=("back",))
            u += 0.3


def _panel_joints(b, G, edges):
    """Precast panels: a joint line at every floor and half floor, vertical joints between the columns."""
    g = G["trim"]
    d = 0.012
    for k in range(1, b.floors + 1):
        for zz in (b.fb(k) - 0.03,):
            if zz > b.wall_top - 0.3 or any(_overlap(zz, zz + 0.05, lo, hi) for lo, hi in b.bands):
                continue
            keep = {e: [(-INF, INF)] for e in edges}
            g.sweep(b.ol, [(0, zz), (d, zz), (d, zz + 0.05), (0, zz + 0.05)], "trim", keep=keep,
                    cuts=b.hole_cuts(zz, zz + 0.05, 0.02))
    for e in edges:
        fr = b.frames[e]
        cols = b.columns(e)
        us = [(a1 + c0) / 2 for (a0, a1), (c0, c1) in zip(cols, cols[1:]) if c0 - a1 > 0.2]
        if not cols:
            us = [fr.L * k / max(1, round(fr.L / 3.0)) for k in range(1, max(1, round(fr.L / 3.0)))]
        for u in us:
            zc = sorted((o["z0"] - 0.03, o["z1"] + 0.03) for o in b.ops[e] if o["u0"] - 0.05 < u < o["u1"] + 0.05)
            zc += list(b.bands)
            for s0, s1 in _subtract([(b.plinth_top + 0.05, b.wall_top - 0.12)], sorted(zc)):
                g.ebox(fr, u - 0.025, u + 0.025, 0, d, s0, s1, "trim", skip=("back",))


def curtain(b, G):
    """Steel and glass over the base: floor bands, mullions, corner fins and panes (reference 3)."""
    if not b.curtain:
        return
    gt, gg = G["metal"], G["glass"]
    f0 = b.base_floors
    D = 0.22
    # the base cornice and a band at every floor line above it
    _band(b, G, b.fb(f0) - 0.32, b.fb(f0) + 0.12, [(0, 0), (0.3, 0), (0.3, 0.44), (0, 0.44)], mat="wall_alt", margin=0.0)
    for f in range(f0 + 1, b.floors):
        # P340: pale concrete/stone floor spandrels between the dark glass and steel mullions
        _band(b, G, b.fb(f) - 0.45, b.fb(f) + 0.1, [(0, 0), (D, 0), (D, 0.55), (0, 0.55)], mat="wall_alt",
              margin=0.0, g="metal")
    _band(b, G, b.roof_z - 0.45, b.wall_top, [(0, 0), (D + 0.03, 0), (D + 0.03, b.wall_top - b.roof_z + 0.45),
                                                   (0, b.wall_top - b.roof_z + 0.45)], mat="frame", margin=0.0,
          g="metal")
    bay = float(b.style.get("bay_w") or 1.6)
    for e in range(b.n):
        fr = b.frames[e]
        lo, hi = b.u_limits(e)
        for f in range(f0, b.floors):
            z0, z1 = b.fb(f) + 0.1, b.fb(f + 1) - 0.45
            band = b.curtain_bands.get((e, f))
            if band:
                u0, u1, hz0, hz1 = band
                count = max(1, round((u1 - u0) / bay))
                mod = (u1 - u0) / count
                us = [u0 + k * mod for k in range(count + 1)]
                # end mullions sit on the piers, the others across the glass
                gt.ebox(fr, u0 - 0.1, u0, 0, D, hz0, hz1, "frame", skip=("back", "top", "bottom"))
                gt.ebox(fr, u1, u1 + 0.1, 0, D, hz0, hz1, "frame", skip=("back", "top", "bottom"))
                for u in us[1:-1]:
                    gt.ebox(fr, u - 0.04, u + 0.04, 0, D, hz0, hz1, "frame", skip=("top", "bottom"))
                # a transom at sill height
                ts = hz0 + 0.85
                for a, c in zip(us, us[1:]):
                    ga, gc = a + (0.0 if a == u0 else 0.04), c - (0.0 if c == u1 else 0.04)
                    gt.ebox(fr, ga, gc, 0.02, 0.1, ts, ts + 0.06, "frame")
                    gg.ebox(fr, ga, gc, 0.004, 0.02, hz0, hz1, "glass")
            else:
                ops = sorted((o for o in b.ops[e] if o["floor"] == f), key=lambda o: o["u0"])
                for o0, o1 in zip(ops, ops[1:]):
                    a, c = o0["u1"], o1["u0"]
                    if c - a < 0.02:
                        continue
                    if c - a <= 0.5:
                        gt.ebox(fr, a, c, 0, D, z0, z1, "frame", skip=("back", "top", "bottom"))
                    else:
                        m = (a + c) / 2
                        gt.ebox(fr, m - 0.05, m + 0.05, 0, D, z0, z1, "frame", skip=("back", "top", "bottom"))
        # corner fins over the piers
    for v in range(b.n):
        if not b.ol.convex[v]:
            continue
        e_in, e_out = (v - 1) % b.n, v
        cm_out = b.u_limits(e_out)[0]
        bands = [bd for (e, f), bd in b.curtain_bands.items() if e == e_out]
        cm_out = min([bd[0] for bd in bands], default=0.5)
        bands_in = [bd for (e, f), bd in b.curtain_bands.items() if e == e_in]
        cm_in = b.frames[e_in].L - max([bd[1] for bd in bands_in], default=b.frames[e_in].L - 0.5)
        for f in range(f0, b.floors):
            z0, z1 = b.fb(f) + 0.1, b.fb(f + 1) - 0.45
            keep = {e_out: [(-INF, cm_out - 0.1)], e_in: [(b.frames[e_in].L - cm_in + 0.1, INF)]}
            gt.sweep(b.ol, [(0, z0), (D, z0), (D, z1), (0, z1)], "frame", keep=keep)


# ----------------------------------------------------------------------------------------------- roof

def _core_rect(b):
    c = b.spec.get("core")
    if not c:
        xs, ys = [p[0] for p in b.poly], [p[1] for p in b.poly]
        cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
        return (cx - 1.2, cy - 2.3, cx + 1.2, cy + 2.3)
    return (c["x"], c["y"], c["x"] + c["w"], c["y"] + c["d"])


def _rect_pts(r):
    return [(r[0], r[1]), (r[2], r[1]), (r[2], r[3]), (r[0], r[3])]


def _box_shell(G, rect, z0, z1, wt, door_side, door_w, mat="wall", lid=True, parapet=0.0, coping=True,
               holes_extra=None):
    """A small walled box on the roof (stair box, lift room, penthouse) with a doorway on one side."""
    ol = Outline(_rect_pts(rect))
    holes = {i: [] for i in range(4)}
    if door_side is not None and door_w:
        fr = ol.frames[door_side]
        u0 = (fr.L - door_w) / 2
        holes[door_side].append([u0, u0 + door_w, z0 + 0.05, z0 + 0.05 + 2.15])
    if holes_extra:
        for i, hs in holes_extra.items():
            holes[i] += hs
    top = z1 + parapet
    zs = {z0, z1, top}
    for hs in holes.values():
        for h in hs:
            zs |= {h[2], h[3]}
    zs = sorted(zs)
    zs = [z for k, z in enumerate(zs) if k == 0 or z - zs[k - 1] > 1e-4]
    _build_shell(G["roof"], ol, wt, holes, zs, lambda e, z: mat, lambda e, z: "interior_wall" if z < z1 else mat)
    inner = ol.offset(-wt)
    if lid:
        G["roof"].fill([inner], z1, "roof")
        G["roof"].fill([inner], z1 - 0.2, "interior_wall", up=False)
        # close the slab edge between the lid and the wall
    if coping:
        P = [(-wt, 0), (-wt - 0.04, 0), (-wt - 0.04, 0.06), (0.05, 0.06), (0.05, 0), (0, 0)]
        G["trim"].sweep(ol, [(o, top + z) for o, z in P], "wall_alt")
    return ol


def roof(b: Building, G):
    if b.rk == "hip":
        _hip_roof(b, G)
        return
    if b.rk == "gable":                           # P370
        extras.gable(b, G, sys.modules[__name__])
        return
    core = _core_rect(b)
    bare = not b.spec.get("core")                 # P370: one floor, no stair: nothing comes out on the roof
    pent = None
    if b.rk == "setback":
        pent = _penthouse_rect(b, core)
    # the stair box over the core: walls outside the core where there is room
    box = _stair_box_rect(b, core) if pent is None and not bare else None
    # the deck, with the stair box or penthouse cut out of it. Cut triangle by triangle: a hole handed to the
    # triangulation with the outline is lost when it nearly touches the outline (the deck then covered the
    # stairs, S014)
    # P340: the deck sits 4 mm proud of the top interior slab, whose "floor" face used to show through at the same
    # height (the roofs read as pale grey floor instead of dark slate).
    z_deck = b.roof_z + 0.004
    hole = pent or box
    if hole:
        _fill_minus_rect(G["roof"], b.inner, hole, z_deck, "roof")
    else:
        G["roof"].fill([b.inner], z_deck, "roof")
    if pent:
        _penthouse(b, G, pent, core)
    elif box:
        _stair_box(b, G, box, core)
    coping(b, G)
    if b.rk == "parapet_rail" or b.rk == "setback":
        _roof_rail(b, G)
    _clutter(b, G, pent or box)
    _roof_sign(b, G)


def _door_side(b, rect):
    """The side of a roof box that faces the most open roof."""
    best, side = -1, 0
    cx, cy = (rect[0] + rect[2]) / 2, (rect[1] + rect[3]) / 2
    for s, (px, py) in enumerate(((cx, rect[1] - 1.0), (rect[2] + 1.0, cy), (cx, rect[3] + 1.0), (rect[0] - 1.0, cy))):
        d = _poly_dist((px, py), b.inner) if _inside((px, py), b.inner) else -1
        if d > best:
            best, side = d, s
    return side


def _stair_box_rect(b, core):
    """The stair box over the core: walls outside the core where there is room; where the core meets the outer
    wall, inside it. When no side can move (a core flush with the outer walls), 5 cm inside the core all round:
    without a box the deck would close the stairs off from the roof (S014)."""
    bt = 0.2
    r = list(core)
    sign = (-1, -1, 1, 1)
    for k in range(4):
        for step in (bt, 0.0, -0.08, -bt):
            t = list(r)
            t[k] += sign[k] * step
            if _rect_ok(tuple(t), b.inner, 0.05):
                r = t
                break
    for cand in (r, [core[0] + 0.05, core[1] + 0.05, core[2] - 0.05, core[3] - 0.05]):
        if _rect_ok(tuple(cand), b.inner, 0.04) and cand[2] - cand[0] > 1.5 and cand[3] - cand[1] > 1.5:
            return tuple(cand)
    return None


def _clip(poly, axis, value, keep_low):
    """Sutherland-Hodgman: the part of a convex polygon with p[axis] <= value (keep_low) or >= value."""
    out = []
    n = len(poly)
    for i in range(n):
        p, q = poly[i], poly[(i + 1) % n]
        pin = p[axis] <= value if keep_low else p[axis] >= value
        qin = q[axis] <= value if keep_low else q[axis] >= value
        if pin:
            out.append(p)
        if pin != qin:
            t = (value - p[axis]) / (q[axis] - p[axis])
            out.append((p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t))
    return out


def _fill_minus_rect(g, poly, rect, z, mat):
    """A flat face over a polygon with an axis-aligned rectangle (x0, y0, x1, y1) taken out."""
    x0, y0, x1, y1 = rect
    flat = [(p[0], p[1], z) for p in poly]
    g.part()
    for tri in tessellate_polygon([flat]):
        t = [(flat[i][0], flat[i][1]) for i in tri]
        if _parea(t) < 0:
            t.reverse()
        mid = _clip(_clip(t, 0, x0, False), 0, x1, True)
        pieces = [_clip(t, 0, x0, True), _clip(t, 0, x1, False),
                  _clip(mid, 1, y0, True), _clip(mid, 1, y1, False)]
        for piece in pieces:
            if len(piece) < 3 or abs(_parea(piece)) < 1e-6:
                continue
            for k in range(1, len(piece) - 1):
                tri3 = [(piece[0][0], piece[0][1], z), (piece[k][0], piece[k][1], z), (piece[k + 1][0], piece[k + 1][1], z)]
                if abs(_parea([(p[0], p[1]) for p in tri3])) > 1e-7:
                    g.face_out(tri3, (0, 0, 1), mat)


def _landing_side(b, box):
    """The side of the stair box at the stair's floor landing, where the last flight arrives (S014: the way
    onto the roof); None when the roof is not open there."""
    try:
        import interior
        st = interior.stair_layout(b.spec)
    except Exception:
        return None
    side = {("y", "lo"): 0, ("y", "hi"): 2, ("x", "lo"): 3, ("x", "hi"): 1}.get((st.get("axis"), st.get("end")))
    if side is None:
        return None
    cx, cy = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
    px, py = ((cx, box[1] - 1.0), (box[2] + 1.0, cy), (cx, box[3] + 1.0), (box[0] - 1.0, cy))[side]
    if _inside((px, py), b.inner) and _poly_dist((px, py), b.inner) >= 0.5:
        return side
    return None


def _stair_box(b, G, box, core):
    h = 2.75
    side = _landing_side(b, box)
    if side is None:
        side = _door_side(b, box)
    _box_shell(G, box, b.roof_z - 0.05, b.roof_z + h, 0.2, side, 1.0)
    b.roof_taken.append((box[0] - 1.4, box[1] - 1.4, box[2] + 1.4, box[3] + 1.4))
    # a small canopy over the door
    fr = Outline(_rect_pts(box)).frames[side]
    u0 = (fr.L - 1.4) / 2
    G["trim"].ebox(fr, u0, u0 + 1.4, 0, 0.6, b.roof_z + 2.3, b.roof_z + 2.4, "wall_alt", skip=("back",))
    if "lift_room" in b.style.get("roof_clutter", []) or b.size >= 4:
        w = min(2.4, box[2] - box[0] - 0.4)
        d = min(2.4, box[3] - box[1] - 0.4)
        x0 = box[0] + 0.2 if b.rng.random() < 0.5 else box[2] - 0.2 - w
        y0 = box[3] - 0.2 - d
        G["roof"].wbox(x0, x0 + w, y0, y0 + d, b.roof_z + h, b.roof_z + h + 1.5, "wall", skip=("-z",))
        G["trim"].wbox(x0 - 0.05, x0 + w + 0.05, y0 - 0.05, y0 + d + 0.05, b.roof_z + h + 1.5,
                       b.roof_z + h + 1.58, "wall_alt")
        # louvre on the lift room
        G["metal"].wbox(x0 + w * 0.3, x0 + w * 0.7, y0 - 0.03, y0, b.roof_z + h + 0.5, b.roof_z + h + 1.1, "metal",
                        skip=("+y",))


def _penthouse_rect(b, core):
    ph = b.roof.get("penthouse")
    if ph and ph.get("footprint"):
        xs = [p[0] for p in ph["footprint"]]
        ys = [p[1] for p in ph["footprint"]]
        r = (min(xs), min(ys), max(xs), max(ys))
        if _rect_ok(r, b.inner, 0.5):
            return r
    xs, ys = [p[0] for p in b.poly], [p[1] for p in b.poly]
    r = [core[0] - 0.3, core[1] - 0.3, core[2] + 0.3, core[3] + 0.3]
    for _ in range(60):
        grown = False
        for k in range(4):
            t = list(r)
            t[k] += -0.25 if k < 2 else 0.25
            if _rect_ok(tuple(t), b.poly, 3.2):
                r, grown = t, True
        if not grown:
            break
    return tuple(r) if _rect_ok(tuple(r), b.inner, 0.3) else None


def _penthouse(b, G, rect, core):
    h = float((b.roof.get("penthouse") or {}).get("h") or max(3.2, b.fh))
    z0, z1 = b.roof_z - 0.05, b.roof_z + h
    ol = Outline(_rect_pts(rect))
    holes = {}
    side = _door_side(b, rect)
    for i, fr in enumerate(ol.frames):
        if fr.L < 2.0:
            continue
        holes[i] = [[0.6, fr.L - 0.6, b.roof_z + (0.0 if i == side else 0.25), z1 - 0.5]]
    _box_shell(G, rect, z0, z1, 0.25, None, 0, mat="wall_alt", parapet=0.6, holes_extra=holes)
    # its glazing: mullions and panes in every band, a door gap on the open side
    for i, hs in holes.items():
        fr = ol.frames[i]
        for u0, u1, hz0, hz1 in hs:
            count = max(1, round((u1 - u0) / 1.5))
            mod = (u1 - u0) / count
            us = [u0 + k * mod for k in range(count + 1)]
            for k, (a, c) in enumerate(zip(us, us[1:])):
                if i == side and k == count // 2:
                    continue  # the way out onto the roof
                G["glass"].ebox(fr, a + 0.04, c - 0.04, 0.0, 0.02, hz0, hz1, "glass")
            for u in us[1:-1]:
                G["metal"].ebox(fr, u - 0.04, u + 0.04, -0.02, 0.1, hz0, hz1, "frame", skip=("top", "bottom"))
    # a deep roof slab over it, and the lift room
    G["trim"].sweep(ol, [(0, z1 - 0.1), (0.55, z1 - 0.1), (0.55, z1 + 0.15), (0, z1 + 0.15)], "wall_alt")
    b.roof_taken.append((rect[0] - 1.0, rect[1] - 1.0, rect[2] + 1.0, rect[3] + 1.0))
    # clutter on top of the penthouse
    cx, cy = (core[0] + core[2]) / 2, (core[1] + core[3]) / 2
    w, d = min(3.0, core[2] - core[0]), min(3.0, core[3] - core[1])
    G["roof"].wbox(cx - w / 2, cx + w / 2, cy - d / 2, cy + d / 2, z1, z1 + 1.6, "wall_alt", skip=("-z",))
    G["trim"].wbox(cx - w / 2 - 0.05, cx + w / 2 + 0.05, cy - d / 2 - 0.05, cy + d / 2 + 0.05, z1 + 1.6, z1 + 1.68,
                   "wall_alt")
    for k in range(2):
        x = rect[0] + 0.8 + k * 1.6
        y = rect[3] - 1.4
        if x + 1.2 < cx - w / 2 or x > cx + w / 2:
            _ac_box(G, x, y, z1, b.rng)


def _roof_rail(b, G):
    g = G["metal"]
    mid = -b.wt / 2
    z0 = b.wall_top + 0.08
    g.sweep(b.ol, [(mid - 0.025, z0 + 1.0), (mid + 0.025, z0 + 1.0), (mid + 0.025, z0 + 1.05), (mid - 0.025, z0 + 1.05)],
            "metal", closed=True)
    g.sweep(b.ol, [(mid - 0.015, z0 + 0.5), (mid + 0.015, z0 + 0.5), (mid + 0.015, z0 + 0.53), (mid - 0.015, z0 + 0.53)],
            "metal", closed=True)
    for v in range(b.n):
        c = b.ol.corner(v, mid, z0)
        g.wbox(c[0] - 0.025, c[0] + 0.025, c[1] - 0.025, c[1] + 0.025, z0, z0 + 1.0, "metal", skip=("-z", "+z"))
    for e in range(b.n):
        fr = b.frames[e]
        count = max(1, int(fr.L / 1.6))
        for k in range(1, count):
            u = fr.L * k / count
            c = fr.p(u, mid, z0)
            g.wbox(c[0] - 0.02, c[0] + 0.02, c[1] - 0.02, c[1] + 0.02, z0, z0 + 1.0, "metal", skip=("-z", "+z"))


def _place_on_roof(b, w, d, margin=0.7, tries=40, z_ok=True):
    """A free axis-aligned spot (x0, y0, x1, y1) on the deck, or None."""
    xs, ys = [p[0] for p in b.inner], [p[1] for p in b.inner]
    for _ in range(tries):
        if b.rng.random() < 0.5:
            w, d = d, w
        x0 = b.rng.uniform(min(xs), max(xs) - w)
        y0 = b.rng.uniform(min(ys), max(ys) - d)
        r = (x0, y0, x0 + w, y0 + d)
        if not _rect_ok(r, b.inner, margin):
            continue
        if any(_overlap(r[0] - 0.3, r[2] + 0.3, t[0], t[2]) and _overlap(r[1] - 0.3, r[3] + 0.3, t[1], t[3])
               for t in b.roof_taken):
            continue
        b.roof_taken.append(r)
        return r
    return None


def _ac_box(G, x, y, z, rng, w=1.2, d=0.9, h=0.85):
    g = G["metal"]
    g.wbox(x, x + w, y, y + d, z, z + 0.12, "metal", skip=("-z",))               # skid
    g.wbox(x + 0.04, x + w - 0.04, y + 0.04, y + d - 0.04, z + 0.12, z + h, "metal", skip=("-z",))
    cx, cy = x + w * 0.62, y + d / 2
    g.pipe((cx, cy, z + h), (cx, cy, z + h + 0.12), d * 0.36, "metal", n=12)  # fan shroud
    g.pipe((cx, cy, z + h + 0.12), (cx, cy, z + h + 0.14), d * 0.12, "metal", n=8)
    # grille slats on the long side
    for k in range(4):
        zz = z + 0.25 + k * 0.13
        g.wbox(x + 0.1, x + w * 0.45, y + 0.02, y + 0.04, zz, zz + 0.05, "metal", skip=("+y",))


def _water_tank(b, G, r):
    g = G["metal"]
    x0, y0, x1, y1 = r
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    rad = min(x1 - x0, y1 - y0) / 2 - 0.15
    z = b.roof_z
    leg_h = b.rng.uniform(1.4, 2.3)
    tank_h = b.rng.uniform(2.0, 2.8)
    # the stand: legs, cross braces, a deck of beams
    legs = 6 if rad > 1.3 else 4
    for k in range(legs):
        a = 2 * math.pi * (k + 0.5) / legs
        lx, ly = cx + math.cos(a) * rad * 0.85, cy + math.sin(a) * rad * 0.85
        g.wbox(lx - 0.09, lx + 0.09, ly - 0.09, ly + 0.09, z, z + leg_h, "metal", skip=("-z",))
        a2 = 2 * math.pi * (k + 1.5) / legs
        mx, my = cx + math.cos(a2) * rad * 0.85, cy + math.sin(a2) * rad * 0.85
        g.beam((lx, ly, z + 0.25), (mx, my, z + leg_h - 0.15), 0.06, 0.06, "metal")
        g.beam((lx, ly, z + leg_h - 0.12), (mx, my, z + leg_h - 0.12), 0.1, 0.12, "metal")
    for k in range(-2, 3):
        yy = cy + k * rad * 0.38
        g.wbox(cx - rad * 0.95, cx + rad * 0.95, yy - 0.07, yy + 0.07, z + leg_h - 0.06, z + leg_h + 0.06, "metal")
    zt = z + leg_h + 0.06
    g.pipe((cx, cy, zt), (cx, cy, zt + tank_h), rad, "roof", n=20, caps=(True, False))
    for k in range(4):   # hoops
        hz = zt + 0.25 + k * (tank_h - 0.5) / 3
        g.pipe((cx, cy, hz), (cx, cy, hz + 0.06), rad + 0.025, "metal", n=20)
    # conical roof with a finial and a hatch
    g.pipe((cx, cy, zt + tank_h), (cx, cy, zt + tank_h + rad * 0.55), rad + 0.06, "roof", n=20, r1=0.0)
    g.pipe((cx, cy, zt + tank_h + rad * 0.5), (cx, cy, zt + tank_h + rad * 0.55 + 0.25), 0.05, "metal", n=6)
    g.sphere((cx, cy, zt + tank_h + rad * 0.55 + 0.3), 0.08, "metal", seg=8, rings=4)
    hx = cx + rad * 0.45
    g.wbox(hx - 0.25, hx + 0.25, cy - 0.25, cy + 0.25, zt + tank_h + rad * 0.12, zt + tank_h + rad * 0.32, "metal")
    # a ladder up the side
    lx = cx - rad - 0.12
    for s in (-0.22, 0.22):
        g.wbox(lx - 0.025, lx + 0.025, cy + s - 0.025, cy + s + 0.025, z, zt + tank_h + 0.3, "metal", skip=("-z",))
    rz = z + 0.3
    while rz < zt + tank_h:
        g.wbox(lx - 0.015, lx + 0.015, cy - 0.2, cy + 0.2, rz, rz + 0.03, "metal")
        rz += 0.3
    # a pipe down into the roof
    g.pipe((cx + rad * 0.3, cy - rad * 0.3, z), (cx + rad * 0.3, cy - rad * 0.3, zt), 0.07, "metal", n=8,
           caps=(False, False))


def _clutter(b, G, keep_out):
    tags = list(b.style.get("roof_clutter", []))
    g, rng = G["metal"], b.rng
    z = b.roof_z
    if "water_tank" in tags:
        for k in range(1 if b.size < 4 else 2):
            size = rng.uniform(2.6, 3.6)
            r = _place_on_roof(b, size, size, margin=0.9)
            if r:
                _water_tank(b, G, r)
    if "hatch" in tags:
        r = _place_on_roof(b, 1.1, 1.1)
        if r:
            x0, y0, x1, y1 = r
            G["roof"].wbox(x0, x1, y0, y1, z, z + 0.35, "trim", skip=("-z",))
            if rng.random() < 0.5:
                g.wbox(x0 - 0.03, x1 + 0.03, y0 - 0.03, y1 + 0.03, z + 0.35, z + 0.42, "metal")
            else:  # propped open
                g.obox(((x0 + x1) / 2, y1 + 0.02, z + 0.35 + (x1 - x0) / 2 * 0.0 + 0.5),
                       ((x1 - x0) / 2 + 0.03, 0, 0), (0, 0.035, 0), (0, 0, 0.5), "metal")
    if "ac_boxes" in tags:
        for k in range(rng.randint(1, 3 if b.size >= 3 else 2)):
            r = _place_on_roof(b, 1.3, 1.0)
            if r:
                _ac_box(G, r[0] + 0.05, r[1] + 0.05, z, rng)
    if "vents" in tags or not tags:
        for k in range(rng.randint(3, 7)):
            r = _place_on_roof(b, 0.6, 0.6, margin=0.5, tries=15)
            if not r:
                continue
            cx, cy = (r[0] + r[2]) / 2, (r[1] + r[3]) / 2
            kind = rng.random()
            if kind < 0.4:     # mushroom vent
                g.pipe((cx, cy, z), (cx, cy, z + 0.55), 0.13, "metal", n=10, caps=(False, True))
                g.pipe((cx, cy, z + 0.55), (cx, cy, z + 0.68), 0.26, "metal", n=10)
            elif kind < 0.75:  # pipe vent with a cap
                hh = rng.uniform(0.6, 1.2)
                g.pipe((cx, cy, z), (cx, cy, z + hh), 0.06, "metal", n=8, caps=(False, True))
                g.pipe((cx, cy, z + hh), (cx, cy, z + hh + 0.06), 0.1, "metal", n=8)
            else:              # box vent with louvres
                g.wbox(cx - 0.28, cx + 0.28, cy - 0.28, cy + 0.28, z, z + 0.45, "metal", skip=("-z",))
                g.wbox(cx - 0.34, cx + 0.34, cy - 0.34, cy + 0.34, z + 0.45, z + 0.52, "metal")
    if "ducts" in tags:
        for k in range(rng.randint(1, 2)):
            length = rng.uniform(2.5, 5.0)
            r = _place_on_roof(b, length, 0.7, margin=0.8)
            if not r:
                continue
            x0, y0, x1, y1 = r
            hz = z + 0.55
            if x1 - x0 > y1 - y0:
                cy = (y0 + y1) / 2
                g.wbox(x0 + 0.3, x1, cy - 0.25, cy + 0.25, hz, hz + 0.5, "metal")
                g.wbox(x0, x0 + 0.5, cy - 0.25, cy + 0.25, z, hz + 0.5, "metal", skip=("-z",))
                for xx in (x0 + 1.2, x1 - 0.4):
                    g.wbox(xx - 0.05, xx + 0.05, cy - 0.3, cy + 0.3, z, hz, "metal", skip=("-z",))
                g.wbox(x1 - 0.02, x1 + 0.1, cy - 0.3, cy + 0.3, hz - 0.05, hz + 0.55, "metal")
            else:
                cx = (x0 + x1) / 2
                g.wbox(cx - 0.25, cx + 0.25, y0 + 0.3, y1, hz, hz + 0.5, "metal")
                g.wbox(cx - 0.25, cx + 0.25, y0, y0 + 0.5, z, hz + 0.5, "metal", skip=("-z",))
                for yy in (y0 + 1.2, y1 - 0.4):
                    g.wbox(cx - 0.3, cx + 0.3, yy - 0.05, yy + 0.05, z, hz, "metal", skip=("-z",))
                g.wbox(cx - 0.3, cx + 0.3, y1 - 0.02, y1 + 0.1, hz - 0.05, hz + 0.55, "metal")
    if "skylights" in tags:
        for k in range(rng.randint(2, 4)):
            r = _place_on_roof(b, 2.4, 1.4, margin=1.0)
            if r:
                x0, y0, x1, y1 = r
                G["roof"].wbox(x0, x1, y0, y1, z, z + 0.3, "trim", skip=("-z", "+z"))
                G["glass"].fill([[(x0, y0), (x1, y0), (x1, y1), (x0, y1)]], z + 0.3, "glass")
                for xx in [x0 + (x1 - x0) * t for t in (0.25, 0.5, 0.75)]:
                    g.wbox(xx - 0.03, xx + 0.03, y0, y1, z + 0.3, z + 0.36, "metal", skip=("-z",))
    if "stack" in tags:
        r = _place_on_roof(b, 1.2, 1.2, margin=1.0)
        if r:
            cx, cy = (r[0] + r[2]) / 2, (r[1] + r[3]) / 2
            hh = rng.uniform(5.0, 9.0)
            g.pipe((cx, cy, z), (cx, cy, z + hh), 0.42, "trim", n=14, caps=(False, False))
            g.pipe((cx, cy, z + hh), (cx, cy, z + hh + 0.3), 0.5, "trim", n=14, caps=(False, True))
            for k in range(1, int(hh / 1.5)):
                g.pipe((cx, cy, z + k * 1.5), (cx, cy, z + k * 1.5 + 0.1), 0.45, "metal", n=14)
    if "chimneys" in tags:
        for k in range(rng.randint(1, 3)):
            r = _place_on_roof(b, 1.0, 0.6, margin=0.0, tries=30)
            if r:
                x0, y0, x1, y1 = r
                G["roof"].wbox(x0, x1, y0, y1, z, z + 1.2, "wall_alt", skip=("-z",))
                G["trim"].wbox(x0 - 0.06, x1 + 0.06, y0 - 0.06, y1 + 0.06, z + 1.2, z + 1.3, "trim")
                for t in (0.3, 0.7):
                    px = x0 + (x1 - x0) * t
                    G["trim"].pipe((px, (y0 + y1) / 2, z + 1.3), (px, (y0 + y1) / 2, z + 1.6), 0.09, "trim", n=8)


def _roof_sign(b, G):
    if b.style.get("sign") != "roof" or not b.street:
        return
    e = b.street[0]
    fr = b.frames[e]
    if fr.L < 6:
        return
    w = min(7.0, fr.L * 0.5)
    u0 = (fr.L - w) / 2
    o = -b.wt - 1.2
    z = b.roof_z
    g = G["metal"]
    for u in (u0 + 0.3, u0 + w / 2, u0 + w - 0.3):
        g.ebox(fr, u - 0.06, u + 0.06, o - 0.06, o + 0.06, z, z + 3.2, "metal", skip=("bottom",))
        g.beam(fr.p(u, o - 0.9, z), fr.p(u, o, z + 2.2), 0.06, 0.06, "metal")
    G["trim"].ebox(fr, u0, u0 + w, o + 0.06, o + 0.18, z + 1.6, z + 3.1, "trim")
    g.ebox(fr, u0, u0 + w, o - 0.04, o + 0.04, z + 1.55, z + 1.62, "metal")


def _hip_roof(b, G):
    pitch = math.radians(float(b.roof.get("pitch") or 32.0))
    eave = float(b.roof.get("eave") or 0.4)
    eave = min(eave, max(0.1, min(b.clear) - 0.25))
    tp = math.tan(pitch)
    z_s = b.roof_z + 0.02
    z_e = b.roof_z + 0.2
    g, gm = G["roof"], G["metal"]
    rects = [(r[0] - eave, r[1] - eave, r[2] + eave, r[3] + eave) for r in b.hips]
    ridge_top = z_e
    for (x0, y0, x1, y1) in rects:
        W, D = x1 - x0, y1 - y0
        g.part()
        if W >= D:
            h = D / 2 * tp
            yc = (y0 + y1) / 2
            ra, rb = (x0 + D / 2, yc, z_e + h), (x1 - D / 2, yc, z_e + h)
            faces = [([(x0, y0, z_e), (x1, y0, z_e), rb, ra], (0, -1, 1)),
                     ([(x1, y1, z_e), (x0, y1, z_e), ra, rb], (0, 1, 1)),
                     ([(x0, y1, z_e), (x0, y0, z_e), ra], (-1, 0, 1)),
                     ([(x1, y0, z_e), (x1, y1, z_e), rb], (1, 0, 1))]
        else:
            h = W / 2 * tp
            xc = (x0 + x1) / 2
            ra, rb = (xc, y0 + W / 2, z_e + h), (xc, y1 - W / 2, z_e + h)
            faces = [([(x1, y0, z_e), (x1, y1, z_e), rb, ra], (1, 0, 1)),
                     ([(x0, y1, z_e), (x0, y0, z_e), ra, rb], (-1, 0, 1)),
                     ([(x0, y0, z_e), (x1, y0, z_e), ra], (0, -1, 1)),
                     ([(x1, y1, z_e), (x0, y1, z_e), rb], (0, 1, 1))]
        ridge_top = max(ridge_top, z_e + h)
        for pts, d in faces:
            g.face_out(pts, d, "roof")
        corners = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
        for k in range(4):
            a, c = corners[k], corners[(k + 1) % 4]
            g.face_out([(a[0], a[1], z_s), (c[0], c[1], z_s), (c[0], c[1], z_e), (a[0], a[1], z_e)],
                       (c[1] - a[1], a[0] - c[0], 0), "wall_alt")
        g.face_out([(x0, y0, z_s), (x1, y0, z_s), (x1, y1, z_s), (x0, y1, z_s)], (0, 0, -1), "trim")
        # pale stone ridge and hip caps against the slate
        if _len(_sub(rb, ra)) > 0.05:
            gm.beam(ra, rb, 0.16, 0.12, "wall_alt")
        for cx_, cy_ in ((x0, y0), (x0, y1), (x1, y0), (x1, y1)):
            top = ra if math.dist((cx_, cy_), ra[:2]) <= math.dist((cx_, cy_), rb[:2]) else rb
            gm.beam((cx_, cy_, z_e), top, 0.12, 0.09, "wall_alt")
        # tile courses: shallow steps parallel to the eaves
        _tile_courses(g, (x0, y0, x1, y1), z_e, tp, ra, rb)
        # gutters where the eave is on the outside
        for k in range(4):
            a, c = corners[k], corners[(k + 1) % 4]
            mid = ((a[0] + c[0]) / 2, (a[1] + c[1]) / 2)
            inside_other = any(r != (x0, y0, x1, y1) and r[0] + 1e-3 < mid[0] < r[2] - 1e-3
                               and r[1] + 1e-3 < mid[1] < r[3] - 1e-3 for r in rects)
            if inside_other:
                continue
            dx, dy = c[0] - a[0], c[1] - a[1]
            L = math.hypot(dx, dy)
            nx, ny = dy / L, -dx / L
            p0 = (a[0] + nx * 0.07, a[1] + ny * 0.07, z_s + 0.04)
            p1 = (c[0] + nx * 0.07, c[1] + ny * 0.07, z_s + 0.04)
            gm.beam(p0, p1, 0.13, 0.11, "metal")
    # downpipes at the convex corners of the footprint, back to the wall
    count = int(b.style.get("drain_pipes", 2) or 0)
    corners = [v for v in range(b.n) if b.ol.convex[v]]
    for v in corners[:max(0, count)]:
        fr = b.frames[v]
        x, y, _ = fr.p(0.25, 0.1, 0)
        gx, gy, _ = fr.p(0.25, eave + 0.07, 0)
        gm.pipe((gx, gy, z_s + 0.02), (x, y, z_s - 0.45), 0.045, "metal", n=8)
        gm.pipe((x, y, z_s - 0.45), (x, y, PAVEMENT_Z + 0.25), 0.045, "metal", n=8, caps=(False, False))
        sx, sy, _ = fr.p(0.25, 0.32, 0)
        gm.pipe((x, y, PAVEMENT_Z + 0.25), (sx, sy, PAVEMENT_Z + 0.05), 0.045, "metal", n=8)
        b.occupied[v].append((0.05, 0.45, PAVEMENT_Z, b.roof_z))
    # chimneys through the roof
    if "chimneys" in b.style.get("roof_clutter", []):
        r0 = max(b.hips, key=lambda r: (r[2] - r[0]) * (r[3] - r[1]))
        for k in range(b.rng.randint(1, 2)):
            x = b.rng.uniform(r0[0] + 1.0, r0[2] - 1.6)
            y = b.rng.uniform(r0[1] + 1.0, r0[3] - 1.4)
            G["roof"].wbox(x, x + 0.6, y, y + 0.9, b.roof_z + 0.1, ridge_top + 0.7, "wall_alt", skip=("-z",))
            G["trim"].wbox(x - 0.06, x + 0.66, y - 0.06, y + 0.96, ridge_top + 0.7, ridge_top + 0.8, "trim")
            for t in (0.3, 0.7):
                G["trim"].pipe((x + 0.3, y + 0.9 * t, ridge_top + 0.8), (x + 0.3, y + 0.9 * t, ridge_top + 1.1), 0.08,
                               "trim", n=8)


def _tile_courses(g, rect, z_e, tp, ra, rb):
    """Rows of tiles: thin steps over each hip face, parallel to its eave."""
    x0, y0, x1, y1 = rect
    W, D = x1 - x0, y1 - y0
    half = min(W, D) / 2
    pitch = 0.34
    k = 1
    while k * pitch < half - 0.15:
        s = k * pitch          # distance in from the eaves
        z = z_e + s * tp
        # the course outline at this distance in (a rectangle shrunk by s)
        q = (x0 + s, y0 + s, x1 - s, y1 - s)
        if q[2] - q[0] < 0.05 or q[3] - q[1] < 0.05:
            break
        corners = [(q[0], q[1]), (q[2], q[1]), (q[2], q[3]), (q[0], q[3])]
        for i in range(4):
            a, c = corners[i], corners[(i + 1) % 4]
            dx, dy = c[0] - a[0], c[1] - a[1]
            L = math.hypot(dx, dy)
            if L < 0.05:
                continue
            nx, ny = dy / L, -dx / L
            # a riser 2 cm tall on the course line: seen from the eave side as the lip of a tile row
            g.part()
            g.face_out([(a[0], a[1], z - 0.002), (c[0], c[1], z - 0.002), (c[0], c[1], z + 0.02),
                        (a[0], a[1], z + 0.02)], (nx, ny, 0), "roof")
        k += 1


# ----------------------------------------------------------------------------------------------- facade extras

def _railing(g, p0, p1, z0, h=1.0, spacing=0.13, post=0.045, bar=0.018, panel=False):
    """A straight railing from p0 to p1 (2-D) standing on z0: posts, top and mid rails, bars."""
    L = math.dist(p0, p1)
    if L < 0.05:
        return
    a, c = (p0[0], p0[1], z0), (p1[0], p1[1], z0)
    for zz, s in ((h, 0.05), (0.1, 0.035)):
        g.beam(_add(a, (0, 0, zz)), _add(c, (0, 0, zz)), s, s, "metal")
    if panel:
        g.beam(_add(a, (0, 0, 0.55)), _add(c, (0, 0, 0.55)), 0.03, 0.85, "metal")
    count = max(1, int(L / 1.3))
    for k in range(count + 1):
        t = k / count
        p = (a[0] + (c[0] - a[0]) * t, a[1] + (c[1] - a[1]) * t, z0)
        g.wbox(p[0] - post / 2, p[0] + post / 2, p[1] - post / 2, p[1] + post / 2, z0, z0 + h - 0.025, "metal",
               skip=("-z",))
    if not panel:
        nb = int(L / spacing)
        for k in range(1, nb):
            t = k / nb
            p = (a[0] + (c[0] - a[0]) * t, a[1] + (c[1] - a[1]) * t)
            g.wbox(p[0] - bar / 2, p[0] + bar / 2, p[1] - bar / 2, p[1] + bar / 2, z0 + 0.12, z0 + h - 0.025,
                   "metal")


def fire_escape_plan(b):
    """Where each fire escape stands: its wall, the wall's frame, depth, span, platform levels and stair run.
    Drawn by fire_escapes; the Unreal side climbs the same numbers (tools/unreal/prep.py)."""
    edges = [e for e in b.style.get("fire_escape_edges", []) if 0 <= e < b.n]
    if not b.style.get("fire_escapes") or not edges or b.floors < 3:
        return
    for e in edges:
        fr = b.frames[e]
        D = min(1.3, b.clear[e] - 0.25)
        if D < 0.9:
            continue
        cols = b.columns(e, floors=range(1, b.floors))
        if not cols:
            continue
        # two neighbouring columns near the middle (or one)
        mid = len(cols) // 2
        pick = cols[max(0, mid - 1):mid + 1] if len(cols) >= 2 else cols
        u0 = max(0.6, pick[0][0] - 0.5)
        u1 = min(fr.L - 0.6, pick[-1][1] + 0.5)
        if u1 - u0 < 3.0:
            grow = (3.0 - (u1 - u0)) / 2
            u0, u1 = max(0.6, u0 - grow), min(fr.L - 0.6, u1 + grow)
        if u1 - u0 < 2.6:
            continue
        # never over a ground-floor door, shopfront or garage: the drop ladder and the platforms would sit on it
        if any(o["kind"] in ("door", "shopfront", "garage", "balcony_door") and _overlap(u0 - 0.4, u1 + 0.4, o["u0"], o["u1"])
               for o in b.ops[e] if o["floor"] == 0):
            continue
        sw = 0.6                       # stair strip at the front
        levels = [b.fb(k) for k in range(1, b.floors)]
        run = min(u1 - u0 - 0.9, b.fh * 0.62)
        yield e, fr, D, sw, u0, u1, levels, run


def fire_escapes(b, G):
    for e, fr, D, sw, u0, u1, levels, run in fire_escape_plan(b):
        g = G["metal"]
        b.occupied[e].append((u0 - 0.2, u1 + 0.2, b.fb(1) - 2.8, b.roof_z))
        for k, z in enumerate(levels):
            zp = z - 0.04
            arriving = None
            if k > 0:
                arriving = (u0 + 0.1, u0 + 0.1 + run) if (k - 1) % 2 == 0 else (u1 - 0.1 - run, u1 - 0.1)
            # the platform: a grating slab with a gap where the stair from below comes up
            g.ebox(fr, u0, u1, 0.0, D - sw, zp - 0.05, zp, "metal", skip=("back",))
            for s0, s1 in _subtract([(u0, u1)], [arriving] if arriving else []):
                g.ebox(fr, s0, s1, D - sw, D, zp - 0.05, zp, "metal")
            # edge channels and slats under it
            g.ebox(fr, u0, u1, D - 0.04, D, zp - 0.16, zp - 0.05, "metal")
            for uu in [u0 + (u1 - u0) * t for t in (0.0, 0.33, 0.66, 1.0)]:
                uu = min(max(uu, u0 + 0.03), u1 - 0.03)
                g.ebox(fr, uu - 0.03, uu + 0.03, 0.0, D - 0.04, zp - 0.16, zp - 0.05, "metal", skip=("back",))
                # brace to the wall
                g.beam(fr.p(uu, 0.0, zp - 0.95), fr.p(uu, D * 0.8, zp - 0.17), 0.05, 0.05, "metal")
            # railings: front and both ends
            pf0, pf1 = fr.p(u0, D - 0.03, 0)[:2], fr.p(u1, D - 0.03, 0)[:2]
            if arriving:
                for s0, s1 in _subtract([(u0, u1)], [arriving]):
                    _railing(g, fr.p(s0, D - 0.03, 0)[:2], fr.p(s1, D - 0.03, 0)[:2], zp)
            else:
                _railing(g, pf0, pf1, zp)
            _railing(g, fr.p(u0 + 0.03, 0.05, 0)[:2], fr.p(u0 + 0.03, D - 0.03, 0)[:2], zp)
            _railing(g, fr.p(u1 - 0.03, 0.05, 0)[:2], fr.p(u1 - 0.03, D - 0.03, 0)[:2], zp)
            # the stair up to the next landing, alternating
            if k + 1 < len(levels):
                rise = levels[k + 1] - z
                if k % 2 == 0:
                    ua, ub = u0 + 0.1, u0 + 0.1 + run
                else:
                    ua, ub = u1 - 0.1, u1 - 0.1 - run
                _escape_stair(g, fr, ua, ub, D - sw + 0.05, D - 0.08, zp, zp + rise)
        # drop ladder from the first landing, a roof ladder from the last
        zl = levels[0] - 0.04
        lu = u1 - 0.45 if (len(levels) % 2 == 0) else u0 + 0.45
        lu = u1 - 0.45
        _ladder(g, fr, lu, D - 0.3, zl - 0.05 - 2.4, zl + 0.95)
        zt = levels[-1] - 0.04
        _ladder(g, fr, u0 + 0.45 if len(levels) % 2 == 0 else u1 - 0.75, D - 0.3, zt, b.wall_top + 0.9)


def _escape_stair(g, fr, ua, ub, o0, o1, z0, z1):
    """A steep open stair (stringers and treads) running along the facade from ua to ub."""
    for o in (o0 + 0.02, o1 - 0.02):
        g.beam(fr.p(ua, o, z0), fr.p(ub, o, z1), 0.04, 0.16, "metal")
    rise = z1 - z0
    n = max(4, int(round(rise / 0.24)))
    for k in range(1, n):
        t = k / n
        u = ua + (ub - ua) * t
        z = z0 + rise * t
        s = 0.1 if ub > ua else -0.1
        g.ebox(fr, min(u, u + s), max(u, u + s), o0 + 0.04, o1 - 0.04, z - 0.03, z, "metal")
    # a handrail on the outer side
    g.beam(fr.p(ua, o1, z0 + 0.9), fr.p(ub, o1, z1 + 0.9), 0.035, 0.035, "metal")


def _ladder(g, fr, u, o, z0, z1, w=0.45):
    for s in (-w / 2, w / 2):
        g.ebox(fr, u + s - 0.025, u + s + 0.025, o - 0.025, o + 0.025, z0, z1, "metal")
    z = z0 + 0.25
    while z < z1 - 0.1:
        g.ebox(fr, u - w / 2, u + w / 2, o - 0.012, o + 0.012, z, z + 0.025, "metal")
        z += 0.3


def balconies(b, G):
    kind = b.style.get("balcony", "none")
    edges = [e for e in b.style.get("balcony_edges", []) if 0 <= e < b.n]
    if kind == "none" or not edges or b.floors < 2:
        return
    rhythm = b.style.get("balcony_rhythm", "all")
    g, gt = G["metal"], G["trim"]
    for e in edges:
        fr = b.frames[e]
        cols = b.columns(e, floors=range(1, b.floors))
        if not cols:
            continue
        if kind == "recessed":
            _loggia_frame(b, G, e, cols)
            continue
        idx = list(range(len(cols)))
        if rhythm == "alternate":
            idx = idx[::2]
        elif rhythm == "centre":
            m = len(cols) // 2
            idx = sorted(set([m - 1, m] if len(cols) % 2 == 0 else [m])) if cols else []
        for ci in idx:
            c0, c1 = cols[ci]
            for f in range(1, b.floors):
                z = b.fb(f)
                if kind == "juliet":
                    ops = [o for o in b.ops[e] if o["floor"] == f and _overlap(o["u0"], o["u1"], c0, c1)]
                    if not ops:
                        continue
                    o = ops[0]
                    a, c = o["u0"] - 0.12, o["u1"] + 0.12
                    zb = max(z + 0.05, o["z0"] - 0.05)
                    if not b.free(e, a, c, zb, zb + 1.0, margin=0.0) and b.occupied[e]:
                        continue
                    gt.ebox(fr, a, c, 0, 0.3, zb - 0.1, zb, "wall_alt", skip=("back",))
                    _railing(g, fr.p(a + 0.03, 0.26, 0)[:2], fr.p(c - 0.03, 0.26, 0)[:2], zb, h=0.95)
                    b.occupied[e].append((a, c, zb - 0.1, zb + 1.0))
                    continue
                D = min(1.3, b.clear[e] - 0.2)
                if D < 0.8:
                    break
                a, c = c0 - 0.45, c1 + 0.45
                a, c = max(a, 0.35), min(c, fr.L - 0.35)
                if any(_overlap(a, c, q[0], q[1]) and _overlap(z - 0.3, z + 1.1, q[2], q[3]) for q in b.occupied[e]):
                    continue
                gt.ebox(fr, a, c, 0, D, z - 0.2, z - 0.02, "wall_alt", skip=("back",))
                solid = b.sector in ("modern", "centre") and (b.seed % 2 == 0)
                pts = [fr.p(a + 0.03, 0.05, 0)[:2], fr.p(a + 0.03, D - 0.04, 0)[:2], fr.p(c - 0.03, D - 0.04, 0)[:2],
                       fr.p(c - 0.03, 0.05, 0)[:2]]
                for p0, p1 in zip(pts, pts[1:]):
                    _railing(g, p0, p1, z - 0.02, h=1.0, panel=solid)
                b.occupied[e].append((a, c, z - 0.3, z + 1.1))


def _loggia_frame(b, G, e, cols):
    """Recessed balconies (reference 2): slab edges and fins stand out in a grid, railings at the front."""
    fr = b.frames[e]
    gt, g = G["trim"], G["metal"]
    D = min(1.5, b.clear[e] - 0.2)
    if D < 0.9:
        return
    a = max(0.3, cols[0][0] - 0.6)
    c = min(fr.L - 0.3, cols[-1][1] + 0.6)
    bounds = [a] + [(p[1] + q[0]) / 2 for p, q in zip(cols, cols[1:])] + [c]
    fin = 0.2
    z_lo = b.fb(1) - 0.2
    z_hi = b.roof_z + 0.25
    # fins (the outer ones run down to the ground as columns)
    for k, u in enumerate(bounds):
        bot = PAVEMENT_Z if k in (0, len(bounds) - 1) else z_lo
        gt.ebox(fr, u - fin / 2, u + fin / 2, 0, D, bot, z_hi, "wall_alt", skip=("back",))
    # slabs at every floor and the top
    for f in range(1, b.floors + 1):
        z = b.fb(f)
        for u0, u1 in zip(bounds, bounds[1:]):
            gt.ebox(fr, u0 + fin / 2, u1 - fin / 2, 0, D, z - 0.2, z + (0.0 if f < b.floors else 0.25), "wall_alt",
                    skip=("back",))
            if f < b.floors:
                _railing(g, fr.p(u0 + fin / 2, D - 0.06, 0)[:2], fr.p(u1 - fin / 2, D - 0.06, 0)[:2], z, h=1.0,
                         spacing=0.11)
    b.occupied[e].append((a - 0.2, c + 0.2, z_lo - 0.5, z_hi))


def drain_pipes(b, G):
    if b.rk in ("hip", "gable"):
        return
    count = int(b.style.get("drain_pipes", 1) or 0)
    if count <= 0:
        return
    g = G["metal"]
    cands = []
    for v in range(b.n):
        if not b.ol.convex[v]:
            continue
        for e, u in ((v, 0.32 if not getattr(b, "quoin_w", 0) else b.quoin_w + 0.18),
                     ((v - 1) % b.n, None)):
            fr = b.frames[e]
            if u is None:
                u = fr.L - (0.32 if not getattr(b, "quoin_w", 0) else b.quoin_w + 0.18)
            prio = (0 if e in b.street else 1, b.rng.random())
            cands.append((prio, e, u))
    # pipes between windows on long street walls too
    for e in b.street:
        cols = b.columns(e)
        for (a0, a1), (c0, c1) in zip(cols, cols[1:]):
            if c0 - a1 > 0.6:
                cands.append(((2, b.rng.random()), e, (a1 + c0) / 2))
    cands.sort()
    made = 0
    top = b.wall_top - 0.15
    for lo, hi in b.bands:
        if hi > b.roof_z - 1.5:
            top = min(top, lo - 0.05)
    for _, e, u in cands:
        if made >= count:
            break
        if b.clear[e] < 0.4:
            continue
        if not b.free(e, u - 0.12, u + 0.12, PAVEMENT_Z, top, margin=0.05):
            continue
        fr = b.frames[e]
        o = 0.13
        double = b.rng.random() < 0.35 and b.free(e, u + 0.05, u + 0.3, PAVEMENT_Z, top, margin=0.05)
        for du in ((0.0, 0.17) if double else (0.0,)):
            uu = u + du
            p_top = fr.p(uu, o, top - 0.35)
            g.pipe(fr.p(uu, o, PAVEMENT_Z + 0.32), p_top, 0.055, "metal", n=8, caps=(False, False))
            # hopper head and the scupper into the wall
            g.ebox(fr, uu - 0.13, uu + 0.13, 0, o + 0.13, top - 0.35, top, "metal", skip=("back",))
            # shoe
            g.pipe(fr.p(uu, o, PAVEMENT_Z + 0.32), fr.p(uu, o + 0.22, PAVEMENT_Z + 0.06), 0.055, "metal", n=8)
            # brackets
            z = PAVEMENT_Z + 1.2
            while z < top - 0.6:
                g.ebox(fr, uu - 0.07, uu + 0.07, 0, o, z, z + 0.05, "metal", skip=("back",))
                z += 1.8
        b.occupied[e].append((u - 0.2, u + 0.4 if double else u + 0.2, PAVEMENT_Z, b.wall_top))
        made += 1


def wall_ac(b, G):
    share = float(b.style.get("ac_units", 0) or 0)
    if share <= 0:
        return
    g = G["metal"]
    for e in range(b.n):
        fr = b.frames[e]
        if b.clear[e] < 0.7:
            continue
        for o in b.ops[e]:
            if o["floor"] < 1 or o["kind"] != "window" or b.rng.random() > share:
                continue
            sill_h = o["z0"] - b.fb(o["floor"])
            if sill_h < 0.75:
                continue
            w, h, d = 0.72, 0.5, 0.36
            uc = (o["u0"] + o["u1"]) / 2 + b.rng.uniform(-0.15, 0.15)
            z1 = o["z0"] - 0.14
            z0 = z1 - h
            if not b.free(e, uc - w / 2, uc + w / 2, z0 - 0.1, z1, margin=0.0):
                continue
            if any(_overlap(uc - w / 2, uc + w / 2, q[0], q[1]) and _overlap(z0 - 0.1, z1, q[2], q[3]) for q in b.occupied[e]):
                continue
            g.ebox(fr, uc - w / 2, uc + w / 2, 0.02, d, z0, z1, "metal", skip=())
            # fan grille and slats
            fc = fr.p(uc - 0.08, d, (z0 + z1) / 2)
            fo = fr.p(uc - 0.08, d + 0.02, (z0 + z1) / 2)
            g.pipe(fc, fo, 0.17, "metal", n=14)
            g.pipe(fo, fr.p(uc - 0.08, d + 0.035, (z0 + z1) / 2), 0.05, "metal", n=8)
            for k in range(3):
                zz = z0 + 0.1 + k * 0.12
                g.ebox(fr, uc + 0.17, uc + w / 2 - 0.05, d, d + 0.015, zz, zz + 0.05, "metal")
            # brackets
            for s in (-w / 2 + 0.08, w / 2 - 0.08):
                g.ebox(fr, uc + s - 0.02, uc + s + 0.02, 0, d * 0.9, z0 - 0.04, z0, "metal", skip=("back",))
                g.beam(fr.p(uc + s, 0.0, z0 - 0.35), fr.p(uc + s, d * 0.85, z0 - 0.03), 0.03, 0.03, "metal")
            b.occupied[e].append((uc - w / 2, uc + w / 2, z0 - 0.4, z1))


def awnings_and_signs(b, G):
    if b.program:
        return
    st = b.style
    gt, g = G["trim"], G["metal"]
    sign = st.get("sign", "none")
    shopish = [(e, o) for e in b.street for o in b.ops[e]
               if o["floor"] == 0 and o["kind"] in ("shopfront", "door", "garage") and o["u1"] - o["u0"] >= 0.9]
    hung = False
    for e, o in shopish:
        fr = b.frames[e]
        top_limit = b.fb(1) - 0.75 if b.floors > 1 else b.wall_top - 0.5
        if st.get("awnings") and o["kind"] in ("shopfront", "door") and b.clear[e] >= 1.3:
            D = min(1.1, b.clear[e] - 0.25)
            a, c = o["u0"] - 0.12, o["u1"] + 0.12
            zt = min(o["z1"] + 0.45, top_limit - 0.02)
            if zt - o["z1"] > 0.15:
                arc = []
                for k in range(7):
                    t = k / 6
                    ang = t * math.pi / 2
                    arc.append((D * math.sin(ang), zt - 0.6 * (1 - math.cos(ang))))
                outer = arc + [(D, zt - 0.6 - 0.22), (D - 0.03, zt - 0.6 - 0.22)]
                inner = [(oo * (D - 0.03) / D, zz - 0.03) for oo, zz in reversed(arc)]
                prof = outer + inner
                gt.extrude(fr, prof, a, c, "trim")
                g.ebox(fr, a, c, 0, 0.06, zt - 0.05, zt + 0.03, "metal", skip=("back",))
                b.occupied[e].append((a, c, zt - 0.9, zt + 0.05))
        if sign == "fascia" and b.floors > 1:
            a, c = o["u0"] + 0.1, o["u1"] - 0.1
            if c - a > 0.8:
                zs = b.fb(1) - 0.66
                gt.ebox(fr, a, c, 0.05, 0.13, zs, zs + 0.5, "trim", skip=("back",))
        if sign == "hanging" and not hung and b.floors > 1:
            # a blade sign beside the entrance, on brackets (reference 1)
            for u in (o["u1"] + 0.35, o["u0"] - 0.35):
                zb = b.fb(1) + 0.4
                if u < 0.8 or u > fr.L - 0.8 or not b.free(e, u - 0.1, u + 0.1, zb, zb + 2.2, margin=0.05):
                    continue
                if b.clear[e] < 1.3:
                    continue
                for zz in (zb + 0.2, zb + 1.9):
                    g.ebox(fr, u - 0.03, u + 0.03, 0, 1.05, zz, zz + 0.05, "metal", skip=("back",))
                    g.beam(fr.p(u, 0.0, zz - 0.4), fr.p(u, 0.7, zz), 0.03, 0.03, "metal")
                if b.rng.random() < 0.6:
                    gt.ebox(fr, u - 0.05, u + 0.05, 0.3, 1.0, zb, zb + 2.1, "trim")
                else:
                    gt.ebox(fr, u - 0.04, u + 0.04, 0.25, 1.0, zb + 0.9, zb + 1.85, "trim")
                b.occupied[e].append((u - 0.15, u + 0.15, zb, zb + 2.2))
                hung = True
                break


# ----------------------------------------------------------------------------------------------- the lot

def _lot_sides(b):
    sides = list((b.spec.get("lot") or {}).get("street_sides") or [])
    if not sides:
        for e in b.street:
            n = b.frames[e].n
            if n[1] < -0.7:
                sides.append("front")
            elif n[0] < -0.7:
                sides.append("left")
            elif n[0] > 0.7:
                sides.append("right")
            elif n[1] > 0.7:
                sides.append("back")
        sides = sides or ["front"]
    return list(dict.fromkeys(sides))


def lawn(b: Building, G):
    """P370: a house in its garden: no slab, the game's own grass comes up to the wall; a path to every door."""
    g = G["lot"]
    base = ROAD_Z - 0.25
    for fr in b.frames:                                               # the footing under the plinth
        G["trim"].ebox(fr, -0.04, fr.L + 0.04, -0.1, 0.04, base, PAVEMENT_Z + 0.02, "ground", skip=("back", "bottom"))
    _steps(b, G)
    porches = extras.porches(b.spec)
    for e in b.street:
        fr = b.frames[e]
        for o in b.ops[e]:
            if o["floor"] or o["kind"] not in ("door", "shopfront", "garage") or o["z0"] > 0.05:
                continue
            a, c = o["u0"] - 0.15, o["u1"] + 0.15
            start = max([d for pe, u0, u1, d in porches if pe == e and u0 <= o["u0"] and o["u1"] <= u1] + [0.0])
            far = min(b.clear[e], 30.0)
            g.ebox(fr, a, c, start, min(start + 1.1, far), base, PAVEMENT_Z, "ground", skip=("back", "bottom"))
            if far > start + 1.1:
                g.ebox(fr, a, c, start + 1.1, far, base, ROAD_Z + 0.07, "ground", skip=("back", "bottom"))


def lot(b: Building, G):
    if b.spec["lot"].get("lawn"):
        return lawn(b, G)
    gl, gp = G["lot"], G["street"]
    w, d = b.lot_w, b.lot_d
    sides = _lot_sides(b)
    x0, y0, x1, y1 = 0.0, 0.0, w, d
    px0 = CURB_W if "left" in sides else 0.0
    px1 = w - CURB_W if "right" in sides else w
    py0 = CURB_W if "front" in sides else 0.0
    py1 = d - CURB_W if "back" in sides else d
    pave = [(px0, py0), (px1, py0), (px1, py1), (px0, py1)]
    gl.fill([pave, list(reversed(b.poly))], PAVEMENT_Z, "ground")
    # the slab's edge where there is no curb
    for side, a, c in (("front", (px0, py0), (px1, py0)), ("right", (px1, py0), (px1, py1)),
                       ("back", (px1, py1), (px0, py1)), ("left", (px0, py1), (px0, py0))):
        if side in sides:
            continue
        gl.face_out([(a[0], a[1], ROAD_Z), (c[0], c[1], ROAD_Z), (c[0], c[1], PAVEMENT_Z), (a[0], a[1], PAVEMENT_Z)],
                    (c[1] - a[1], a[0] - c[0], 0), "ground")
    # curbs
    for side in sides:
        if side == "front":
            r = (x0, x1, y0, y0 + CURB_W)
        elif side == "back":
            r = (x0, x1, y1 - CURB_W, y1)
        elif side == "left":
            r = (x0, x0 + CURB_W, y0 + (CURB_W if "front" in sides else 0), y1 - (CURB_W if "back" in sides else 0))
        else:
            r = (x1 - CURB_W, x1, y0 + (CURB_W if "front" in sides else 0), y1 - (CURB_W if "back" in sides else 0))
        gl.wbox(r[0], r[1], r[2], r[3], ROAD_Z, PAVEMENT_Z + 0.005, "trim", skip=("-z",))
    # pavement joints: shallow strips across the apron every 1.2 m along the street sides
    _paving(b, gl, sides)
    _steps(b, G)
    _street_furniture(b, G, sides)


def _paving(b, gl, sides):
    apron = float((b.spec.get("lot") or {}).get("apron") or 2.0)
    for side in sides:
        if side == "front":
            ymin = CURB_W
            xs = (CURB_W if "left" in sides else 0.0, b.lot_w - (CURB_W if "right" in sides else 0.0))
            fy = min(p[1] for p in b.poly)
            depth = min(apron, fy - ymin - 0.05)
            if depth < 0.6:
                continue
            x = xs[0] + 1.2
            while x < xs[1] - 0.2:
                if not any(_inside((x, ymin + depth * t), b.poly) for t in (0.1, 0.5, 1.0)):
                    gl.wbox(x - 0.012, x + 0.012, ymin + 0.02, ymin + depth, PAVEMENT_Z - 0.01, PAVEMENT_Z + 0.004,
                            "ground", skip=("-z",))
                x += 1.2
            gl.wbox(xs[0] + 0.02, xs[1] - 0.02, ymin + depth - 0.012, ymin + depth + 0.012, PAVEMENT_Z - 0.01,
                    PAVEMENT_Z + 0.004, "ground", skip=("-z",))


def _steps(b, G):
    g = G["lot"]
    porches = extras.porches(b.spec)
    for e in range(b.n):
        fr = b.frames[e]
        for o in b.ops[e]:
            if o["floor"] != 0 or o["z0"] > 0.05:
                continue
            if o["kind"] not in ("door", "shopfront", "garage", "balcony_door") and o["z0"] > 0.02:
                continue
            a, c = o["u0"] - 0.2, o["u1"] + 0.2
            if any(pe == e and u0 <= o["u0"] and o["u1"] <= u1 for pe, u0, u1, _d in porches):
                continue                                              # its steps are the porch's
            if b.clear[e] < 0.75:
                b.warnings.append(f"no room for the steps of {o['op'].get('id')}")
                continue
            if o["kind"] == "garage" or (o["kind"] == "shopfront" and o["style"] in ("roll_shutter", "garage")
                                         and b.sector == "industrial"):
                run = min(1.4, b.clear[e] - 0.2)
                g.extrude(fr, [(0, PAVEMENT_Z), (run, PAVEMENT_Z), (0, 0.0)], a, c, "ground", closed=True)
                continue
            # two risers of 0.15; the top tread is a landing
            g.ebox(fr, a, c, 0.0, 0.62, PAVEMENT_Z, -0.15, "wall_alt", skip=("back", "bottom"))
            g.ebox(fr, a, c, 0.0, 0.32, -0.15, 0.0, "wall_alt", skip=("back", "bottom"))
            b.occupied[e].append((a, c, PAVEMENT_Z, 0.0))
            if b.style.get("ground") == "stoop" and b.clear[e] > 1.4:
                # cheek walls and handrails
                for u in (a - 0.12, c):
                    g.ebox(fr, u, u + 0.12, 0.0, 0.62, PAVEMENT_Z, 0.15, "wall_alt", skip=("back", "bottom"))
                    gp = G["metal"]
                    gp.beam(fr.p(u + 0.06, 0.6, 0.15 + 0.85), fr.p(u + 0.06, 0.05, 0.3 + 0.85), 0.04, 0.04, "metal")
                    gp.ebox(fr, u + 0.04, u + 0.08, 0.56, 0.6, 0.15, 1.0, "metal")


def _street_furniture(b, G, sides):
    gp = G["street"]
    rng = b.rng
    w, d = b.lot_w, b.lot_d
    door_x = []
    for e in b.street:
        fr = b.frames[e]
        for o in b.ops[e]:
            if o["floor"] == 0 and o["kind"] in ("door", "shopfront", "garage"):
                p0, p1 = fr.p(o["u0"], 0, 0), fr.p(o["u1"], 0, 0)
                door_x.append((min(p0[0], p1[0]) - 1.0, max(p0[0], p1[0]) + 1.0,
                               min(p0[1], p1[1]) - 1.0, max(p0[1], p1[1]) + 1.0))
    taken = list(door_x) + list(b.civic_taken)

    def free_xy(x, y, r=0.5):
        if not (r < x < w - r and r < y < d - r):
            return False
        if _inside((x, y), b.poly) or _poly_dist((x, y), b.poly) < r + 0.1:
            return False
        for t in taken:
            if t[0] - r < x < t[1] + r and t[2] - r < y < t[3] + r:
                return False
        return True

    modern = b.sector in ("modern", "centre")
    for side in sides:
        if side == "front":
            L, at = w, (lambda s: (s, CURB_W + 0.45))
        elif side == "left":
            L, at = d, (lambda s: (CURB_W + 0.45, s))
        elif side == "right":
            L, at = d, (lambda s: (w - CURB_W - 0.45, s))
        else:
            L, at = w, (lambda s: (s, d - CURB_W - 0.45))
        count = max(1, int(L / 13.0))
        for k in range(count):
            s = L * (k + 0.5) / count + rng.uniform(-1.0, 1.0)
            x, y = at(s)
            for shift in (0, 1.2, -1.2, 2.4, -2.4):
                xx, yy = at(s + shift)
                if free_xy(xx, yy, 0.4):
                    _lamp(gp, G, xx, yy, modern, side)
                    taken.append((xx - 0.4, xx + 0.4, yy - 0.4, yy + 0.4))
                    break
        # a drain grate in the gutter strip of the pavement
        for k in range(max(1, int(L / 10.0))):
            s = rng.uniform(1.5, L - 1.5)
            gx, gy = at(s)
            gy2 = gy - 0.2 if side == "front" else gy
            if free_xy(gx, gy2, 0.6):
                _grate(gp, gx, gy2, side in ("left", "right"))
                taken.append((gx - 0.6, gx + 0.6, gy2 - 0.4, gy2 + 0.4))
    # bins and a bench along a blank stretch of a wall
    spots = []
    for e in range(b.n):
        fr = b.frames[e]
        if b.clear[e] < 1.0:
            continue
        u = 0.8
        while u < fr.L - 0.8:
            if b.free(e, u - 0.5, u + 0.5, PAVEMENT_Z, 1.5, margin=0.05):
                x, y, _ = fr.p(u, 0.5, 0)
                if free_xy(x, y, 0.45):
                    spots.append((0 if e in b.street else 1, rng.random(), e, u))
            u += 0.7
    spots.sort()
    nb = 0
    if spots:
        _, _, e, u = spots[0]
        fr = b.frames[e]
        for k in range(rng.randint(1, 3)):
            x, y, _ = fr.p(u + k * 0.62, 0.42, 0)
            if not free_xy(x, y, 0.3):
                continue
            tipped = k == 2 and rng.random() < 0.5
            _bin(gp, x, y, rng, tipped)
            taken.append((x - 0.35, x + 0.35, y - 0.35, y + 0.35))
            nb += 1
        b.occupied[e].append((u - 0.4, u + 1.6, PAVEMENT_Z, 1.0))
    if b.sector in ("old_town", "centre", "suburb") and len(spots) > 3:
        for _, _, e, u in spots[3:]:
            fr = b.frames[e]
            x, y, _ = fr.p(u, 0.55, 0)
            x2, y2, _ = fr.p(u + 1.6, 0.55, 0)
            if b.free(e, u - 0.2, u + 1.8, PAVEMENT_Z, 1.2, margin=0.05) and free_xy(x, y, 0.4) and free_xy(x2, y2, 0.4):
                _bench(gp, fr, u, u + 1.6)
                taken.append((min(x, x2) - 0.5, max(x, x2) + 0.5, min(y, y2) - 0.5, max(y, y2) + 0.5))
                break
    # a hydrant near the front curb
    for s in (2.0, w - 2.0, w / 2 + 3.0):
        x, y = s, CURB_W + 0.4
        if "front" in sides and free_xy(x, y, 0.35):
            g = gp
            z = PAVEMENT_Z
            g.pipe((x, y, z), (x, y, z + 0.08), 0.16, "metal", n=10)
            g.pipe((x, y, z + 0.08), (x, y, z + 0.6), 0.11, "metal", n=10)
            g.pipe((x, y, z + 0.6), (x, y, z + 0.72), 0.13, "metal", n=10, r1=0.05)
            g.pipe((x - 0.2, y, z + 0.42), (x + 0.2, y, z + 0.42), 0.05, "metal", n=8)
            g.pipe((x, y, z + 0.42), (x, y - 0.18, z + 0.42), 0.06, "metal", n=8)
            break


def _lamp(g, G, x, y, modern, side):
    z = PAVEMENT_Z
    if not modern:
        g.pipe((x, y, z), (x, y, z + 0.45), 0.17, "metal", n=8)
        g.pipe((x, y, z + 0.45), (x, y, z + 0.6), 0.13, "metal", n=8, r1=0.07)
        g.pipe((x, y, z + 0.6), (x, y, z + 3.3), 0.06, "metal", n=8, caps=(False, False))
        g.pipe((x, y, z + 3.3), (x, y, z + 3.42), 0.1, "metal", n=8)
        g.sphere((x, y, z + 3.68), 0.27, "glass", seg=12, rings=8)
        g.pipe((x, y, z + 3.92), (x, y, z + 4.0), 0.06, "metal", n=8)
    else:
        g.pipe((x, y, z), (x, y, z + 0.3), 0.14, "metal", n=8)
        g.pipe((x, y, z + 0.3), (x, y, z + 6.0), 0.08, "metal", n=8, r1=0.055)
        # a short arm toward the road (kept inside the lot) and a flat lantern head
        dx, dy = {"front": (0, 1), "left": (1, 0), "right": (-1, 0), "back": (0, -1)}.get(side, (0, 1))
        tip = (x - dx * 0.3, y - dy * 0.3, z + 6.12)
        g.beam((x, y, z + 6.0), tip, 0.06, 0.06, "metal")
        hx, hy = (0.18, 0.3) if dx == 0 else (0.3, 0.18)
        g.wbox(tip[0] - hx, tip[0] + hx, tip[1] - hy, tip[1] + hy, tip[2] - 0.08, tip[2] + 0.04, "metal")
        g.wbox(tip[0] - hx + 0.03, tip[0] + hx - 0.03, tip[1] - hy + 0.03, tip[1] + hy - 0.03, tip[2] - 0.1,
               tip[2] - 0.08, "glass")


def _grate(g, x, y, rot):
    z = PAVEMENT_Z
    hw, hd = (0.25, 0.45) if rot else (0.45, 0.25)
    g.wbox(x - hw, x + hw, y - hd, y + hd, z - 0.01, z + 0.012, "metal", skip=("-z",))
    n = 7
    for k in range(n):
        t = (k + 0.5) / n
        if rot:
            yy = y - hd + 2 * hd * t
            g.wbox(x - hw + 0.04, x + hw - 0.04, yy - 0.018, yy + 0.018, z + 0.012, z + 0.022, "metal", skip=("-z",))
        else:
            xx = x - hw + 2 * hw * t
            g.wbox(xx - 0.018, xx + 0.018, y - hd + 0.04, y + hd - 0.04, z + 0.012, z + 0.022, "metal", skip=("-z",))


def _bin(g, x, y, rng, tipped=False):
    z = PAVEMENT_Z
    r, h = 0.27, 0.72
    if tipped:
        a = rng.uniform(0, 2 * math.pi)
        dx, dy = math.cos(a), math.sin(a)
        p0 = (x - dx * h / 2, y - dy * h / 2, z + r)
        p1 = (x + dx * h / 2, y + dy * h / 2, z + r)
        g.pipe(p0, p1, r, "metal", n=12, r1=r * 1.05)
        # the lid lying beside it
        lx, ly = x - dy * 0.55, y + dx * 0.55
        g.pipe((lx, ly, z), (lx, ly, z + 0.05), r * 1.1, "metal", n=12)
        return
    g.pipe((x, y, z), (x, y, z + h), r * 0.92, "metal", n=12, r1=r)
    for zz in (0.2, 0.5):
        g.pipe((x, y, z + h * zz), (x, y, z + h * zz + 0.03), r * 0.95 + 0.012, "metal", n=12)
    if rng.random() < 0.75:
        g.pipe((x, y, z + h), (x, y, z + h + 0.05), r * 1.07, "metal", n=12)
        g.pipe((x, y, z + h + 0.05), (x, y, z + h + 0.1), r * 0.5, "metal", n=10, r1=r * 0.25)
        g.wbox(x - 0.08, x + 0.08, y - 0.015, y + 0.015, z + h + 0.1, z + h + 0.15, "metal")


def _bench(g, fr, u0, u1):
    z = PAVEMENT_Z
    for u in (u0 + 0.15, u1 - 0.15):
        g.ebox(fr, u - 0.03, u + 0.03, 0.35, 0.8, z, z + 0.42, "metal", skip=("bottom",))
        g.ebox(fr, u - 0.03, u + 0.03, 0.32, 0.38, z + 0.42, z + 0.85, "metal")
    for k in range(3):
        o = 0.4 + k * 0.14
        g.ebox(fr, u0, u1, o, o + 0.11, z + 0.42, z + 0.46, "trim")
    for k in range(2):
        zz = z + 0.55 + k * 0.15
        g.ebox(fr, u0, u1, 0.33, 0.37, zz, zz + 0.1, "trim")


# ----------------------------------------------------------------------------------------------- objects

def material(slot):
    m = bpy.data.materials.get(slot)
    if m is None:
        m = bpy.data.materials.new(slot)
        r, gg, bb, rough = CLAY.get(slot, (0.78, 0.78, 0.78, 0.85))
        m.diffuse_color = (r, gg, bb, 1.0)
        m.roughness = rough
        try:
            m.use_nodes = True
            bsdf = m.node_tree.nodes.get("Principled BSDF")
            if bsdf:
                bsdf.inputs["Base Color"].default_value = (r, gg, bb, 1.0)
                bsdf.inputs["Roughness"].default_value = rough
                if slot in ("metal", "frame", "glass"):
                    bsdf.inputs["Metallic"].default_value = 0.0
        except Exception:
            pass
    return m


def _sub_collection(parent, kind, bid):
    for c in parent.children:
        base = c.name.rsplit(".", 1)[0] if c.name[-4:-3] == "." and c.name[-3:].isdigit() else c.name
        if base in (kind, f"{bid}_{kind}", f"{bid}.{kind}", f"{bid}:{kind}", f"{bid} {kind}"):
            return c
    c = bpy.data.collections.new(f"{bid}_{kind}")
    parent.children.link(c)
    return c


def _parent_of(coll):
    for c in [bpy.context.scene.collection] + list(bpy.data.collections):
        if coll.name in c.children:
            return c
    return None


def _collections(collection, bid):
    name = collection.name.lower()
    if "exterior" in name:
        parent = _parent_of(collection) or collection
        return collection, (_sub_collection(parent, "props", bid) if parent is not collection else collection)
    return _sub_collection(collection, "exterior", bid), _sub_collection(collection, "props", bid)


def _object(geo, name, coll, spec, place):
    if not geo.faces:
        return None
    me = bpy.data.meshes.new(name)
    me.from_pydata(geo.verts, [], geo.faces)
    slots = [s for s in SLOTS if s in set(geo.mats)]
    for s in slots:
        me.materials.append(material(s))
    idx = {s: i for i, s in enumerate(slots)}
    me.polygons.foreach_set("material_index", [idx[m] for m in geo.mats])
    me.polygons.foreach_set("use_smooth", geo.smooth)
    if any(u is not None for u in geo.uvs):          # P293 sign blanks: UV (0,0)-(1,1) over the blank
        layer = me.uv_layers.new(name="UVMap")
        for poly, uv in zip(me.polygons, geo.uvs):
            for k, li in enumerate(poly.loop_indices):
                layer.data[li].uv = uv[k] if uv is not None else (0.0, 0.0)
    me.update()
    ob = bpy.data.objects.new(name, me)
    coll.objects.link(ob)
    if place:
        p = spec.get("placement") or {}
        ob.location = (float(p.get("x", 0.0)), float(p.get("y", 0.0)), 0.0)
        ob.rotation_euler = (0.0, 0.0, math.radians(float(p.get("rot", 0.0))))
    return ob


def _build_tower(spec, openings, G):
    """P370: a tall building: its first floors as an ordinary building, the shaft (tall.py), then the roof."""
    first = tall.first(spec)
    b = Building(tall.base_spec(spec), [o for o in openings if o["floor"] < first])
    b.wall_top = b.roof_z                                 # the shaft stands on it: no parapet of its own
    shell(b, G)
    plinth(b, G)
    string_courses(b, G)
    curtain(b, G)
    if spec["tower"].get("base_cornice", True):
        cornice(b, G)
    quoins(b, G)
    pilasters(b, G)
    if b.program:
        _module("civic").build(b, G)
    extras.build(b, G, sys.modules[__name__])
    lot(b, G)
    awnings_and_signs(b, G)
    relief(b, G)
    top = Building(tall.top_spec(spec), [])
    if spec["tower"].get("deck") == "site":               # a building site has no roof yet: a bare deck, the stair box
        box = _stair_box_rect(top, _core_rect(top))
        _fill_minus_rect(G["roof"], [tuple(p) for p in top.poly], box, top.roof_z + 0.004, "ground")
        _stair_box(top, G, box, _core_rect(top))
        spot = _place_on_roof(top, 2.4, 2.4, margin=0.6, tries=80)
        if spot:
            top.roof_taken.append(spot)
            tall.crane(G, (spot[0] + spot[2]) / 2, (spot[1] + spot[3]) / 2, top.roof_z, 24.0, top.rng)
        for x0, y0, x1, y1 in tall.columns(spec, spec["floors"] - 1):       # the next floor's columns, begun
            for dx in (0.06, 0.44):
                for dy in (0.06, 0.44):
                    G["metal"].wbox(x0 + dx - 0.015, x0 + dx + 0.015, y0 + dy - 0.015, y0 + dy + 0.015, top.roof_z,
                                    top.roof_z + top.rng.uniform(0.7, 1.3), "metal", skip=("-z",))
    else:
        cornice(top, G)
        roof(top, G)
    tall.build(spec, openings, G, sys.modules[__name__], b, top)
    b.warnings += top.warnings
    b.wall_top, b.roof_z = top.wall_top, top.roof_z
    return b


def build_exterior(spec, openings, collection, place=True):
    """Make the exterior of one building. openings: plan_openings(spec) (S008) or the stub's list.

    collection: the building's collection (its `exterior` and `props` children are found or made), or its
    `exterior` collection itself. place: give the objects the spec's placement as their transform.
    Returns {"objects", "tris", "holes", "warnings", "pavement_z", "road_z"}."""
    G = {k: Geo() for k in ("walls", "trim", "roof", "metal", "glass", "lot", "street", "civic", "signs", "shaft", "far")}
    b = _build_tower(spec, openings, G) if tall.is_tall(spec) else Building(spec, openings)
    if not tall.is_tall(spec):
        shell(b, G)
        plinth(b, G)
        string_courses(b, G)
        curtain(b, G)
        cornice(b, G)
        roof(b, G)
        quoins(b, G)
        pilasters(b, G)
        # extras claim their wall space before the relief is laid between them
        fire_escapes(b, G)
        balconies(b, G)
        if b.program:
            _module("civic").build(b, G)      # P293: the program's canopy, fences, sign blanks (before the lot's furniture)
        extras.build(b, G, sys.modules[__name__])
        lot(b, G)
        awnings_and_signs(b, G)
        drain_pipes(b, G)
        wall_ac(b, G)
        relief(b, G)
    if b.id.startswith("lib_"):                  # P370: the library's far version, the engine's last level of detail
        _module("far").build(spec, openings, b, sys.modules[__name__], G)
    ext, props = _collections(collection, b.id)
    objs = {}
    for key, coll in (("walls", ext), ("trim", ext), ("roof", ext), ("metal", ext), ("glass", ext),
                      ("civic", ext), ("signs", ext), ("shaft", ext), ("far", ext), ("lot", props), ("street", props)):
        ob = _object(G[key], f"{b.id}_{key}", coll, spec, place)
        if ob is not None:
            objs[key] = ob
    holes = [{"edge": e, "u0": h[0], "u1": h[1], "z0": h[2], "z1": h[3]} for e in range(b.n) for h in b.holes[e]]
    return {"objects": objs, "tris": {k: G[k].tris() for k in G}, "holes": holes, "warnings": b.warnings,
            "pavement_z": PAVEMENT_Z, "road_z": ROAD_Z, "wall_top": b.wall_top, "roof_z": b.roof_z,
            "civic": getattr(b, "civic_plan", None)}
