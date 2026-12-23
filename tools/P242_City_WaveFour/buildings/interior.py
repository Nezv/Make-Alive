"""Floors, ceilings, stairs, rooms and open doorways inside a building (S010).

plan_rooms(spec, openings) -> the room graph. Plain Python, no bpy.
build_interior(spec, openings, collection) -> the same graph, with the meshes made in `collection` (needs bpy).

The contract is library/references/buildings_contract.md. Everything is in lot space, metres, Z up.

How a floor is planned: the stair core is taken out first (grown to the outer wall where it stands against it,
so no thin slot is left and no wall of it lands on a window), then the rest is cut into rooms by use. A wall may
only stand where it keeps clear of every opening in the outer wall; a cut that cannot is not made. Doors are put
where they make a tree from the street door, so every room can be walked to.

Returned beside the contract's "rooms" and "links" (a reader may ignore them):
  doors   every inner doorway {floor, a, b, axis, c, u, w, h (clear), hole_w, hole_h, t}
  walls   per floor, the footprint rectangles of partitions and core walls [x0, y0, x1, y1]
  entry   the room behind the street door
  stair   the stair's measures (see stair_layout)
  windows opening id -> room id it opens into
  warnings  anything the plan had to give up on
Room entries carry "rects" (the rectangles they are made of, cut by the chamfers) and "area".
"""
import heapq
import math
import random

import tall
import topology

TP = 0.12            # partition thickness
TC = 0.16            # stair core wall thickness
SLAB = 0.20          # floor structure: the floor level is its top, the ceiling below is SLAB under it
LINING = 0.05        # door frame inside the hole
HOLE_W, HOLE_H = 1.14, 2.18          # -> 1.04 x 2.13 clear (S106: +12%)
WIDE_W = 1.70                        # open-plan openings (shop to back room, living to kitchen)
SIDE = 0.03          # wall left between a door hole and a cross wall
EPS = 1e-4
CW = 1.57            # corridor and hall width (S106: 1.4 +12%)
FLUSH = 1.0          # a core closer than this to the outer wall is built against it (openings.py agrees)
KEEP = 0.6           # nothing stands this close in front of a window
KEEP_DOOR = 1.0      # or of a door in the outer wall
JAMB = 0.02          # a wall keeps this far from an opening's side
RISE, GOING = 0.18, 0.28
WELL = 0.10          # gap between the two flights
DOORS = ("door", "shopfront", "garage", "balcony_door")
CIRCULATION = ("stair", "corridor", "hall")


def r4(v):
    return round(v + 0.0, 4)


def floor_base(spec, floor):
    return 0.0 if floor == 0 else spec["ground_h"] + (floor - 1) * spec["floor_h"]


def storey(spec, floor):
    return spec["ground_h"] if floor == 0 else spec["floor_h"]


# ---------------------------------------------------------------- polygons and rectangle regions
# A region is a list of rectangles (x0, y0, x1, y1) that do not overlap, understood as cut by the chamfers.

def edges_of(poly):
    return [(tuple(poly[i]), tuple(poly[(i + 1) % len(poly)])) for i in range(len(poly))]


def inset(poly, t):
    """A counter-clockwise polygon moved inwards by t (mitred corners)."""
    lines = []
    for a, b in edges_of(poly):
        dx, dy = b[0] - a[0], b[1] - a[1]
        n = math.hypot(dx, dy)
        dx, dy = dx / n, dy / n
        lines.append(((a[0] - dy * t, a[1] + dx * t), (dx, dy)))
    out = []
    for i in range(len(lines)):
        (p, d), (q, e) = lines[i - 1], lines[i]
        den = d[0] * e[1] - d[1] * e[0]
        if abs(den) < 1e-9:
            out.append((r4(q[0]), r4(q[1])))
            continue
        s = ((q[0] - p[0]) * e[1] - (q[1] - p[1]) * e[0]) / den
        out.append((r4(p[0] + d[0] * s), r4(p[1] + d[1] * s)))
    return out


def inside(p, poly):
    hit = False
    for a, b in edges_of(poly):
        if (a[1] > p[1]) != (b[1] > p[1]) and p[0] < a[0] + (p[1] - a[1]) * (b[0] - a[0]) / (b[1] - a[1]):
            hit = not hit
    return hit


def poly_area(poly):
    return sum(a[0] * b[1] - b[0] * a[1] for a, b in edges_of(poly)) / 2


def clip_half(poly, a, b):
    """The part of a convex polygon on the left of the line a -> b."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    side = [dx * (p[1] - a[1]) - dy * (p[0] - a[0]) for p in poly]
    out = []
    for i, p in enumerate(poly):
        q, sp, sq = poly[(i + 1) % len(poly)], side[i], side[(i + 1) % len(poly)]
        if sp >= -1e-7:
            out.append(p)
        if (sp > 1e-7 and sq < -1e-7) or (sp < -1e-7 and sq > 1e-7):
            t = sp / (sp - sq)
            out.append((r4(p[0] + (q[0] - p[0]) * t), r4(p[1] + (q[1] - p[1]) * t)))
    clean = []
    for p in out:
        if not clean or math.dist(p, clean[-1]) > 2e-4:
            clean.append(p)
    if len(clean) > 1 and math.dist(clean[0], clean[-1]) <= 2e-4:
        clean.pop()
    return clean


def box_points(r):
    return [(r[0], r[1]), (r[2], r[1]), (r[2], r[3]), (r[0], r[3])]


def convex_overlap(p, q, slack=1e-4):
    """Do two convex polygons share more than a touching edge? (separating axes)"""
    for poly in (p, q):
        for i in range(len(poly)):
            a, b = poly[i], poly[(i + 1) % len(poly)]
            nx, ny = b[1] - a[1], a[0] - b[0]
            n = math.hypot(nx, ny)
            if n < 1e-9:
                continue
            nx, ny = nx / n, ny / n
            pa = [v[0] * nx + v[1] * ny for v in p]
            qa = [v[0] * nx + v[1] * ny for v in q]
            if max(pa) <= min(qa) + slack or max(qa) <= min(pa) + slack:
                return False
    return True


def r_inter(a, b):
    x0, y0, x1, y1 = max(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]), min(a[3], b[3])
    return (x0, y0, x1, y1) if x1 - x0 > EPS and y1 - y0 > EPS else None


def r_sub(a, b):
    i = r_inter(a, b)
    if not i:
        return [a]
    out = []
    if i[1] - a[1] > EPS:
        out.append((a[0], a[1], a[2], i[1]))
    if a[3] - i[3] > EPS:
        out.append((a[0], i[3], a[2], a[3]))
    if i[0] - a[0] > EPS:
        out.append((a[0], i[1], i[0], i[3]))
    if a[2] - i[2] > EPS:
        out.append((i[2], i[1], a[2], i[3]))
    return out


def reg_merge(region):
    rects = list(region)
    done = False
    while not done:
        done = True
        for axis in (0, 1):
            other = 1 - axis
            groups = {}
            for r in rects:
                groups.setdefault((r[other], r[other + 2]), []).append(r)
            merged = []
            for g in groups.values():
                g.sort(key=lambda r: r[axis])
                cur = g[0]
                for r in g[1:]:
                    if abs(r[axis] - cur[axis + 2]) <= EPS:
                        c = list(cur)
                        c[axis + 2] = r[axis + 2]
                        cur = tuple(c)
                        done = False
                    else:
                        merged.append(cur)
                        cur = r
                merged.append(cur)
            rects = merged
    return rects


def reg_inter(region, rect):
    return [i for i in (r_inter(r, rect) for r in region) if i]


def reg_sub(region, rects):
    out = list(region)
    for b in rects:
        out = [p for a in out for p in r_sub(a, b)]
    return reg_merge(out) if out else []


def reg_bbox(region):
    return (min(r[0] for r in region), min(r[1] for r in region),
            max(r[2] for r in region), max(r[3] for r in region))


class Shell:
    """The inner face of the outer wall: what rectangles are clipped to."""

    def __init__(self, footprint, wall_t):
        self.outer = [tuple(p) for p in footprint]
        self.wall_t = wall_t
        self.poly = inset(self.outer, wall_t)
        self.diag = []
        for a, b in edges_of(self.poly):
            if abs(a[0] - b[0]) > 2e-3 and abs(a[1] - b[1]) > 2e-3:
                self.diag.append((a, b, (min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1]))))
        self.xs = sorted({p[0] for p in self.poly})
        self.ys = sorted({p[1] for p in self.poly})
        self._pieces = {}
        cells = []
        for j in range(len(self.ys) - 1):
            for i in range(len(self.xs) - 1):
                c = (self.xs[i], self.ys[j], self.xs[i + 1], self.ys[j + 1])
                if self.pieces(c):
                    cells.append(c)
        self.region = reg_merge(cells)
        self.area = self.reg_area(self.region)

    def pieces(self, rect):
        """The convex polygons of rect that lie inside."""
        got = self._pieces.get(rect)
        if got is None:
            got = []
            xs = sorted({rect[0], rect[2], *[v for d in self.diag for v in (d[2][0], d[2][2]) if rect[0] < v < rect[2]],
                         *[v for v in self.xs if rect[0] < v < rect[2]]})
            ys = sorted({rect[1], rect[3], *[v for d in self.diag for v in (d[2][1], d[2][3]) if rect[1] < v < rect[3]],
                         *[v for v in self.ys if rect[1] < v < rect[3]]})
            for j in range(len(ys) - 1):
                for i in range(len(xs) - 1):
                    poly = box_points((xs[i], ys[j], xs[i + 1], ys[j + 1]))
                    cx, cy = (xs[i] + xs[i + 1]) / 2, (ys[j] + ys[j + 1]) / 2
                    cut = False
                    for a, b, bb in self.diag:
                        if bb[0] - EPS < cx < bb[2] + EPS and bb[1] - EPS < cy < bb[3] + EPS:
                            poly = clip_half(poly, a, b)
                            cut = True
                    if len(poly) < 3 or poly_area(poly) < 2e-5:
                        continue
                    if cut or inside((cx, cy), self.poly):
                        got.append(poly)
            self._pieces[rect] = got
        return got

    def reg_area(self, region):
        return sum(poly_area(p) for r in region for p in self.pieces(r))

    def has(self, region, p):
        """Is the point in the region (and inside the walls)?"""
        return any(r[0] - EPS <= p[0] <= r[2] + EPS and r[1] - EPS <= p[1] <= r[3] + EPS for r in region) \
            and inside(p, self.poly)

    def tidy(self, region):
        return [r for r in region if self.pieces(r)]

    def components(self, region):
        region = self.tidy(region)
        left = list(range(len(region)))
        out = []
        while left:
            group = [left.pop(0)]
            k = 0
            while k < len(group):
                a = region[group[k]]
                for i in list(left):
                    if self.shared([a], [region[i]]):
                        group.append(i)
                        left.remove(i)
                k += 1
            out.append([region[i] for i in group])
        return out

    def _clip_segment(self, axis, c, lo, hi):
        """Cut a wall line (axis 'x': x = c, from y=lo to hi) to the inside of the chamfers."""
        for a, b, bb in self.diag:
            k, o = (0, 1) if axis == "x" else (1, 0)
            if not (bb[k] - EPS < c < bb[k + 2] + EPS) or hi <= bb[o] or lo >= bb[o + 2]:
                continue
            t = (c - a[k]) / (b[k] - a[k])
            cross = a[o] + (b[o] - a[o]) * t
            probe = (c, cross + 0.01) if axis == "x" else (cross + 0.01, c)
            dx, dy = b[0] - a[0], b[1] - a[1]
            if dx * (probe[1] - a[1]) - dy * (probe[0] - a[0]) >= 0:
                lo = max(lo, cross)
            else:
                hi = min(hi, cross)
        return lo, hi

    def shared(self, a_reg, b_reg):
        """Wall lines between two regions: (axis, c, lo, hi, side) - side +1 when b is on the larger side."""
        found = {}
        for a in a_reg:
            for b in b_reg:
                for axis, k, o in (("x", 0, 1), ("y", 1, 0)):
                    for ca, cb, side in ((a[k + 2], b[k], 1), (a[k], b[k + 2], -1)):
                        if abs(ca - cb) <= EPS:
                            lo, hi = max(a[o], b[o]), min(a[o + 2], b[o + 2])
                            if hi - lo > EPS:
                                found.setdefault((axis, r4(ca), side), []).append((lo, hi))
        out = []
        for (axis, c, side), spans in found.items():
            spans.sort()
            cur = list(spans[0])
            merged = []
            for lo, hi in spans[1:]:
                if lo <= cur[1] + EPS:
                    cur[1] = max(cur[1], hi)
                else:
                    merged.append(cur)
                    cur = [lo, hi]
            merged.append(cur)
            for lo, hi in merged:
                lo, hi = self._clip_segment(axis, c, lo, hi)
                if hi - lo > 2e-3:
                    out.append((axis, c, r4(lo), r4(hi), side))
        return out

    def outline(self, region):
        """The region's boundary loops (outer loop first, counter-clockwise; then holes)."""
        polys = [p for r in region for p in self.pieces(r)]
        xs = sorted({p[0] for poly in polys for p in poly})
        ys = sorted({p[1] for poly in polys for p in poly})
        edges = set()
        for poly in polys:
            for i, a in enumerate(poly):
                b = poly[(i + 1) % len(poly)]
                mids = []
                if abs(a[1] - b[1]) < EPS:
                    mids = [(x, a[1]) for x in xs if min(a[0], b[0]) + EPS < x < max(a[0], b[0]) - EPS]
                    mids.sort(key=lambda p: p[0], reverse=b[0] < a[0])
                elif abs(a[0] - b[0]) < EPS:
                    mids = [(a[0], y) for y in ys if min(a[1], b[1]) + EPS < y < max(a[1], b[1]) - EPS]
                    mids.sort(key=lambda p: p[1], reverse=b[1] < a[1])
                chain = [a, *mids, b]
                for p, q in zip(chain, chain[1:]):
                    if (q, p) in edges:
                        edges.remove((q, p))
                    else:
                        edges.add((p, q))
        nexts = {}
        for p, q in sorted(edges):
            nexts.setdefault(p, []).append(q)
        loops = []
        while nexts:
            start = min(nexts)
            loop, p = [start], start
            while p in nexts:
                q = nexts[p].pop()
                if not nexts[p]:
                    del nexts[p]
                if q == start:
                    break
                loop.append(q)
                p = q
            slim = []
            for i, p in enumerate(loop):
                a, b = loop[i - 1], loop[(i + 1) % len(loop)]
                if abs((p[0] - a[0]) * (b[1] - a[1]) - (p[1] - a[1]) * (b[0] - a[0])) > 1e-5:
                    slim.append(p)
            if len(slim) >= 3:
                loops.append(slim)
        loops.sort(key=poly_area, reverse=True)
        return loops


# ---------------------------------------------------------------- openings and walls

def opening_frame(spec, o):
    """Start corner, unit along, unit inwards of the edge an opening is in."""
    a, b = edges_of(spec["footprint"])[o["edge"]]
    n = math.dist(a, b)
    d = ((b[0] - a[0]) / n, (b[1] - a[1]) / n)
    return a, d, (-d[1], d[0])


def keep_box(spec, o, jamb=JAMB):
    """The floor area in front of an opening that no wall may enter."""
    a, d, n = opening_frame(spec, o)
    u0, u1 = o["u"] - jamb, o["u"] + o["w"] + jamb
    near = spec["wall_t"] - 0.02
    far = spec["wall_t"] + (KEEP_DOOR if o["floor"] == 0 and o["kind"] in DOORS else KEEP)
    return [(a[0] + d[0] * u + n[0] * v, a[1] + d[1] * u + n[1] * v)
            for u, v in ((u0, near), (u1, near), (u1, far), (u0, far))]


def inner_point(spec, o, along=0.5, deep=0.05):
    a, d, n = opening_frame(spec, o)
    u, v = o["u"] + o["w"] * along, spec["wall_t"] + deep
    return (a[0] + d[0] * u + n[0] * v, a[1] + d[1] * u + n[1] * v)


def wall_rect(seg, t):
    """The footprint of a wall of thickness t on a wall line, run past its ends to close the corners."""
    axis, c, lo, hi = seg[:4]
    h = t / 2
    return (r4(c - h), r4(lo - h), r4(c + h), r4(hi + h)) if axis == "x" else (r4(lo - h), r4(c - h), r4(hi + h), r4(c + h))


def line_rect(seg, t):
    """As wall_rect without the run past the ends: what the openings are tested against."""
    axis, c, lo, hi = seg[:4]
    h = t / 2
    return (c - h, lo, c + h, hi) if axis == "x" else (lo, c - h, hi, c + h)


class Floor:
    """What one floor's planning knows: the openings it has to keep clear and the lines worth aligning to."""

    def __init__(self, spec, shell, openings):
        self.spec, self.shell = spec, shell
        self.openings = openings
        # narrow mullions (curtain walls) take a thin partition on the mullion's centre
        gaps, marks = [], {"x": set(), "y": set()}
        for e, (a, b) in enumerate(edges_of(spec["footprint"])):
            row = sorted((o for o in openings if o["edge"] == e), key=lambda o: o["u"])
            n = math.dist(a, b)
            d = ((b[0] - a[0]) / n, (b[1] - a[1]) / n)
            for left, right in zip(row, row[1:]):
                gap = right["u"] - left["u"] - left["w"]
                gaps.append(gap)
                if gap < 1.0 and (abs(d[0]) < 1e-6 or abs(d[1]) < 1e-6):
                    u = left["u"] + left["w"] + gap / 2
                    k = 0 if abs(d[1]) < 1e-6 else 1
                    marks["x" if k == 0 else "y"].add(r4(a[k] + d[k] * u))
        thin = bool(gaps) and min(gaps) < TP + 2 * JAMB
        self.t = 0.08 if thin else TP
        jamb = 0.008 if thin else JAMB
        self.marks = marks
        self.boxes = []
        for o in openings:
            q = keep_box(spec, o, jamb)
            self.boxes.append((q, (min(p[0] for p in q), min(p[1] for p in q),
                                   max(p[0] for p in q), max(p[1] for p in q))))
        self.hard = {"x": set(shell.xs), "y": set(shell.ys)}

    def blocks(self, seg, t=None):
        """Would a wall on this line stand across, or right in front of, an opening?"""
        rect = line_rect(seg, t or self.t)
        for piece in self.shell.pieces(tuple(r4(v) for v in rect)):
            for quad, bb in self.boxes:
                if r_inter(rect, bb) and convex_overlap(piece, quad):
                    return True
        return False

    def sliver(self, axis, c, bbox):
        """Would a wall at c leave a useless strip against a corner or another wall?"""
        k = 0 if axis == "x" else 1
        return any(2e-3 < abs(c - h) < 0.95 and bbox[k] - 0.3 < h < bbox[k + 2] + 0.3 for h in self.hard[axis])

    def snap(self, axis, v):
        """A line a hair from an existing one is that one (or a sliver would be left between them)."""
        near = [h for h in self.hard[axis] if abs(v - h) < 0.012]
        return min(near, key=lambda h: abs(v - h)) if near else r4(v)

    def find_cut(self, region, axis, want, lo, hi, t=None, reach=3.0):
        """The nearest good place to want, in [lo, hi], to cut the region with a wall."""
        if hi < lo:
            return None
        bbox = reg_bbox(region)
        k = 0 if axis == "x" else 1
        tries = [h for h in sorted(self.hard[axis], key=lambda h: abs(h - want)) if abs(h - want) <= 0.7]
        tries += [m for m in sorted(self.marks[axis], key=lambda m: abs(m - want)) if abs(m - want) <= 1.2]
        for step in range(int(reach / 0.05) + 1):
            for sign in ((1,) if step == 0 else (1, -1)):
                tries.append(want + sign * step * 0.05)
        for c in tries:
            c = self.snap(axis, c)
            if not (lo - EPS <= c <= hi + EPS) or not (bbox[k] + 0.2 < c < bbox[k + 2] - 0.2):
                continue
            if self.sliver(axis, c, bbox):
                continue
            a, b = self.halves(region, axis, c)
            if not a or not b:
                continue
            segs = self.shell.shared(a, b)
            if any(self.blocks(s, t) for s in segs):
                continue
            return c
        return None

    def halves(self, region, axis, c):
        big = 1e4
        low = (-big, -big, c, big) if axis == "x" else (-big, -big, big, c)
        high = (c, -big, big, big) if axis == "x" else (-big, c, big, big)
        return self.shell.tidy(reg_inter(region, low)), self.shell.tidy(reg_inter(region, high))

    def settle(self, region, rect, t=None, push=2.5):
        """Move each side of a room-to-be outwards until its wall is clear and leaves no sliver."""
        rect = [self.snap("x" if n in (0, 2) else "y", v) for n, v in enumerate(rect)]
        for side in (0, 1, 2, 3, 0, 1, 2, 3):
            axis = "x" if side in (0, 2) else "y"
            sign = -1 if side < 2 else 1
            base = rect[side]
            tries = [base] + [base + sign * 0.05 * i for i in range(1, int(push / 0.05) + 1)]
            tries += [h for h in self.hard[axis] | self.marks[axis] if 0 < (h - base) * sign <= push]
            tries.sort(key=lambda v: (v - base) * sign)
            for v in tries:
                cand = list(rect)
                cand[side] = self.snap(axis, v)
                got = self.shell.tidy(reg_inter(region, tuple(cand)))
                if not got:
                    continue
                rest = reg_sub(region, [tuple(cand)])
                segs = [s for s in self.shell.shared(got, rest) if s[0] == axis and abs(s[1] - cand[side]) <= EPS]
                if segs:
                    if any(self.blocks(s, t) for s in segs):
                        continue
                    bb = reg_bbox(got)
                    if any(2e-3 < (h - cand[side]) * sign < 0.95 and bb[0 if axis == "x" else 1] - 0.3 < h
                           < bb[2 if axis == "x" else 3] + 0.3 for h in self.hard[axis]):
                        continue
                rect[side] = cand[side]
                break
        return tuple(rect)


# ---------------------------------------------------------------- the stair

def stair_layout(spec, shell=None):
    """Where the stair stands in the core and how each storey's flights go.

    axis: the direction the flights run. end: 'lo' or 'hi', the end of the core with the floor landing.
    box: the clear space inside the core walls. zone: the part of it the two flights take. lobby: the rest of a
    wide core, or None. length, landing, lane: run of the box, floor landing depth, flight width.
    floors[k]: {risers, rise, going, up (risers of the first flight), headroom}
    """
    c = spec.get("core")
    if not c:                                 # P370: a one-floor building without a stair
        return None
    shell = shell or Shell(spec["footprint"], spec["wall_t"])
    core = (r4(c["x"]), r4(c["y"]), r4(c["x"] + c["w"]), r4(c["y"] + c["d"]))
    axis = "y" if c["d"] >= c["w"] else "x"
    k, o = (1, 0) if axis == "y" else (0, 1)
    box = (r4(core[0] + 0.1), r4(core[1] + 0.1), r4(core[2] - 0.1), r4(core[3] - 0.1))

    def free(side):
        return side_gap(shell, core, side)

    lo_side, hi_side = (1, 3) if axis == "y" else (0, 2)
    end = "hi" if free(hi_side) > free(lo_side) + 0.3 and free(lo_side) < 3.0 else "lo"
    length = r4(box[k + 2] - box[k])
    width = r4(box[o + 2] - box[o])

    floors, landing = [], 9.0
    for floor in range(spec["floors"]):
        h = storey(spec, floor)
        n = max(2, round(h / RISE))
        if h / n > 0.19:
            n += 1
        up = (n + 1) // 2
        going = min(GOING, (length - 2 * 0.95) / max(1, up - 1))
        if going < 0.25:
            n = math.ceil(h / 0.19 - 1e-9)
            up = (n + 1) // 2
            going = min(GOING, (length - 2 * 0.9) / max(1, up - 1))
        floors.append({"risers": n, "rise": h / n, "going": r4(going), "up": up, "headroom": r4(h - 0.25)})
        landing = min(landing, (length - (up - 1) * going) / 2)
    landing = r4(max(0.9, min(1.4, landing)))

    lane = min(1.4, (width - WELL) / 2)
    lobby, zone = None, box
    if width - (2 * lane + WELL) >= 1.1:
        used = 2 * lane + WELL
        low_side, high_side = (0, 2) if axis == "y" else (1, 3)
        z, rest = list(box), list(box)
        if free(low_side) >= free(high_side):
            z[o] = r4(box[o + 2] - used)
            rest[o + 2] = z[o]
        else:
            z[o + 2] = r4(box[o] + used)
            rest[o] = z[o + 2]
        zone, lobby = tuple(z), tuple(rest)
    else:
        lane = (width - WELL) / 2
    return {"axis": axis, "end": end, "core": core, "box": box, "zone": zone, "lobby": lobby, "length": length,
            "landing": landing, "lane": r4(lane), "floors": floors}


def side_gap(shell, rect, side):
    """Free depth between one side of a rectangle (0 west, 1 south, 2 east, 3 north) and the inner face."""
    k = side % 2
    o = 1 - k
    sign = -1 if side < 2 else 1
    best = 99.0
    for f in (0.1, 0.5, 0.9):
        at = rect[o] + (rect[o + 2] - rect[o]) * f
        start = rect[side]
        gap = 99.0
        for a, b in edges_of(shell.poly):
            if (a[o] > at) == (b[o] > at):
                continue
            hit = a[k] + (b[k] - a[k]) * (at - a[o]) / (b[o] - a[o])
            dist = (hit - start) * sign
            if dist > -0.02:
                gap = min(gap, max(0.0, dist))
        best = min(best, gap)
    return best


def stair_local(st, s0, s1, w0, w1):
    """A rectangle given as along-the-stair s (0 at the floor landing end) and across w (from zone's low side)."""
    z, box = st["zone"], st["box"]
    k, o = (1, 0) if st["axis"] == "y" else (0, 1)
    a, b = (box[k] + s0, box[k] + s1) if st["end"] == "lo" else (box[k + 2] - s1, box[k + 2] - s0)
    c, d = z[o] + w0, z[o] + w1
    return (r4(c), r4(a), r4(d), r4(b)) if k == 1 else (r4(a), r4(c), r4(b), r4(d))


def core_room(floor, st):
    """The core on one floor, grown to the outer wall where it stands against it and off any opening."""
    shell = floor.shell
    rect = list(st["core"])
    for side in range(4):
        gap = side_gap(shell, st["core"], side)
        if gap < FLUSH:
            rect[side] = r4(rect[side] + (gap + 0.002) * (-1 if side < 2 else 1))
    bb = reg_bbox(shell.region)
    rect = [max(rect[0], bb[0]), max(rect[1], bb[1]), min(rect[2], bb[2]), min(rect[3], bb[3])]
    floor.hard["x"].update((rect[0], rect[2]))
    floor.hard["y"].update((rect[1], rect[3]))
    return floor.settle(shell.region, rect, t=TC, push=3.0)


def stair_zone_for_doors(st):
    """Where a door may be in the core's walls: beside the floor landing or the lobby, never beside a flight."""
    k = 1 if st["axis"] == "y" else 0
    box = st["box"]
    reach = max(st["landing"], 1.30)
    if st["end"] == "lo":
        return k, (-99.0, box[k] + reach)
    return k, (box[k + 2] - reach, 99.0)


# ---------------------------------------------------------------- rooms

class Room:
    def __init__(self, kind, region, unit=None):
        self.kind, self.region, self.unit = kind, list(region), unit
        self.id = ""

    def copy(self):
        return Room(self.kind, self.region, self.unit)


def split_rooms(floor, region, max_area, min_side, rng, need_light=False, depth=0):
    """Cut a region into room-sized parts with walls that stand between the openings.

    need_light: only cut where both parts keep a window (or one is small enough for a bathroom or a store).
    """
    shell = floor.shell
    out = []
    for comp in shell.components(region):
        area = shell.reg_area(comp)
        bb = reg_bbox(comp)
        w, h = bb[2] - bb[0], bb[3] - bb[1]
        long_thin = max(w, h) / max(min(w, h), 0.1) > 2.4 and max(w, h) >= 2 * min_side and area > 12
        if (area <= max_area and not long_thin) or depth > 6:
            out.append(comp)
            continue
        found = None
        order = ("x", "y") if w >= h else ("y", "x")
        parts = max(2, math.ceil(area / max_area))
        for share in ((parts // 2) / parts, 0.5, 0.38, 0.62, 0.28, 0.72):
            for axis in order:
                k = 0 if axis == "x" else 1
                size = bb[k + 2] - bb[k]
                if size < 2 * min_side:
                    continue
                want = bb[k] + size * share * rng.uniform(0.95, 1.05)
                c = floor.find_cut(comp, axis, want, bb[k] + min_side, bb[k + 2] - min_side)
                if c is None:
                    continue
                a, b = floor.halves(comp, axis, c)
                if need_light and not all(lit(floor, p) or shell.reg_area(p) <= 8.5 for p in (a, b)):
                    continue
                found = (a, b)
                break
            if found:
                break
        if found:
            for part in found:
                out += split_rooms(floor, part, max_area, min_side, rng, need_light, depth + 1)
        else:
            out.append(comp)
    return out


def usable_segments(shell, a, b, need):
    return [s for s in shell.shared(a, b) if s[3] - s[2] >= need]


def touch_length(shell, a, b):
    return max((s[3] - s[2] for s in shell.shared(a, b)), default=0.0)


class Frame:
    """Local (u along, v into the room) coordinates off one wall line."""

    def __init__(self, seg):
        self.axis, self.c, self.lo, self.hi, self.sign = seg

    def rect(self, u0, u1, v0, v1):
        a, b = sorted((self.c + self.sign * v0, self.c + self.sign * v1))
        if self.axis == "y":       # a wall running along x: u is x
            return (r4(u0), r4(a), r4(u1), r4(b))
        return (r4(a), r4(u0), r4(b), r4(u1))

    def extent(self, bbox):
        """(umin, umax, depth) of a bounding box seen from the wall."""
        if self.axis == "y":
            u0, u1, a, b = bbox[0], bbox[2], bbox[1], bbox[3]
        else:
            u0, u1, a, b = bbox[1], bbox[3], bbox[0], bbox[2]
        return u0, u1, max((a - self.c) * self.sign, (b - self.c) * self.sign)


def take(floor, region, rect, kind, unit=None, t=None):
    """Carve a settled rectangle out of a region as a room; (room or None, what is left)."""
    rect = floor.settle(region, rect, t)
    got = floor.shell.tidy(reg_inter(region, rect))
    if not got:
        return None, region
    comps = floor.shell.components(got)
    best = max(comps, key=floor.shell.reg_area)
    rest = reg_sub(region, best)
    return Room(kind, reg_merge(best), unit), rest


def entry_segment(floor, region, doorstep):
    """The longest wall line a region shares with the circulation (or stair) it is entered from."""
    best = None
    for s in floor.shell.shared(doorstep, region):
        if best is None or s[3] - s[2] > best[3] - best[2]:
            best = s
    return best


def make_flat(floor, region, door_wall, unit, rng, hall=None):
    """A home: a hall from the way in, a bathroom, a kitchen, a living room and bedrooms."""
    shell = floor.shell
    area = shell.reg_area(region)
    rooms = []

    def studio():
        living = Room("living", region, unit)
        walls = [door_wall, *shell.shared(reg_sub(shell.region, region), region)]
        bath = carve_bath(floor, living, walls) if area >= 19 else None
        return [living, bath] if bath else [living]

    if area < 24:
        return studio()
    if hall is None:
        fr = Frame(door_wall)
        umin, umax, depth = fr.extent(reg_bbox(region))
        mid = min(max((door_wall[2] + door_wall[3]) / 2 + rng.uniform(-0.6, 0.6), door_wall[2] + 0.7), door_wall[3] - 0.7)
        width = rng.uniform(1.51, 1.79)
        if area < 42:
            length = min(2.2, depth)
        else:
            length = min(max(depth - rng.uniform(3.3, 4.2), 2.2), 7.5, depth)
        stem, rest = take(floor, region, fr.rect(mid - width / 2, mid + width / 2, -0.01, length), "hall", unit)
        if stem is None:
            return studio()
        hall_reg = stem.region
        # a crossbar at the head of the hall, so the rooms on the far wall each get their own door
        if depth - length > 2.6 and umax - umin > 6.5 and area > 55:
            a = min(max(umin + rng.uniform(3.0, 3.8), mid - 5.0), mid - 0.7)
            b = max(min(umax - rng.uniform(3.0, 3.8), mid + 5.0), mid + 0.7)
            if b - a > 2.4:
                bar, rest2 = take(floor, rest, fr.rect(a, b, length - 1.3, length), "hall", unit)
                if bar and shell.shared(hall_reg, bar.region):
                    hall_reg, rest = reg_merge(hall_reg + bar.region), rest2
        hall_room = Room("hall", hall_reg, unit)
    else:
        hall_room = hall
        hall_room.unit = unit
        rest = region
    rooms.append(hall_room)

    parts = []
    for comp in shell.components(rest):
        parts += split_rooms(floor, comp, rng.uniform(17.0, 24.0), 2.2, rng, need_light=True)
    named = [Room("bedroom", p, unit) for p in parts]
    name_flat(floor, hall_room, named, rng)
    add_kitchen(floor, named, rng)
    return rooms + named


def add_kitchen(floor, rooms, rng):
    """A home with a big living room and no kitchen: cut the kitchen out of it."""
    shell = floor.shell
    if any(r.kind == "kitchen" for r in rooms):
        return
    living = next((r for r in rooms if r.kind == "living"), None)
    if living is None or shell.reg_area(living.region) < 20:
        return
    parts = split_rooms(floor, living.region, shell.reg_area(living.region) * 0.7, 2.4, rng, need_light=True)
    if len(parts) < 2:
        return
    parts.sort(key=shell.reg_area, reverse=True)
    living.region = parts[0]
    rooms.append(Room("kitchen", parts[1], living.unit))
    rooms.extend(Room("bedroom" if lit(floor, p) else "storage", p, living.unit) for p in parts[2:])


def carve_bath(floor, host, walls):
    """Cut a bathroom out of a room, in from one of the given wall lines; None when none fits."""
    shell = floor.shell
    bb = reg_bbox(host.region)
    for s in walls:
        axis, c, lo, hi, sign = s
        # the room is on whichever side of the line holds more of it
        k = 0 if axis == "x" else 1
        sign = 1 if (bb[k] + bb[k + 2]) / 2 > c else -1
        fr = Frame((axis, c, lo, hi, sign))
        depth = fr.extent(bb)[2]
        for u0 in (lo, hi - 2.0):
            got, rest = take(floor, host.region, fr.rect(u0, u0 + 2.0, -0.01, min(2.3, depth)), "bathroom", host.unit)
            if (got and rest and 3.0 <= shell.reg_area(got.region) <= 9.5 and shell.reg_area(rest) >= 9.0
                    and len(shell.components(rest)) == 1 and not thin_parts(rest)
                    and usable_segments(shell, rest, got.region, 1.25)):
                host.region = rest
                return got
    return None


def lit(floor, region):
    return any(o["kind"] != "vent" and floor.shell.has(region, inner_point(floor.spec, o)) for o in floor.openings)


def name_flat(floor, hall, rooms, rng):
    """Give a flat's rooms their uses, carving a bathroom out of one if none is small enough."""
    shell = floor.shell
    if not rooms:
        return
    size = {id(r): shell.reg_area(r.region) for r in rooms}
    off_hall = {id(r): touch_length(shell, hall.region, r.region) >= HOLE_W + TP + 2 * SIDE for r in rooms}
    small = [r for r in rooms if 2.5 <= size[id(r)] <= 9.0]
    bath = min(small, key=lambda r: (not off_hall[id(r)], lit(floor, r.region), size[id(r)])) if small else None
    if bath is None:
        hosts = sorted((r for r in rooms if size[id(r)] >= 11), key=lambda r: (not off_hall[id(r)], size[id(r)]))
        for host in hosts:
            bath = carve_bath(floor, host, shell.shared(hall.region, host.region))
            if bath is None:          # not beside the hall: off one of the other walls
                around = [s for o in rooms if o is not host for s in shell.shared(o.region, host.region)]
                bath = carve_bath(floor, host, around)
            if bath is not None:
                rooms.append(bath)
                size[id(host)] = shell.reg_area(host.region)
                size[id(bath)] = shell.reg_area(bath.region)
                off_hall[id(bath)] = touch_length(shell, hall.region, bath.region) >= 1.25
                off_hall[id(host)] = touch_length(shell, hall.region, host.region) >= 1.2
                break
    if bath is not None:
        bath.kind = "bathroom"
    left = [r for r in rooms if r is not bath]
    if not left:
        return
    living = max(left, key=lambda r: (lit(floor, r.region), size[id(r)] * (1.2 if off_hall[id(r)] else 1.0)))
    living.kind = "living"
    left.remove(living)
    if left:
        kitchen = min(left, key=lambda r: (touch_length(shell, living.region, r.region) < 1.2 and not off_hall[id(r)],
                                           not lit(floor, r.region), abs(size[id(r)] - 10.0)))
        if size[id(kitchen)] >= 4.0:
            kitchen.kind = "kitchen"
            left.remove(kitchen)
    for r in left:
        r.kind = "bedroom" if size[id(r)] >= 6.5 and lit(floor, r.region) else "storage"


def corridor_for(floor, free, st, stair_room, rng):
    """A corridor past the core's door, stopping short of the end walls so the end homes get the whole depth."""
    shell = floor.shell
    core = reg_bbox(stair_room.region)
    k = 1 if st["axis"] == "y" else 0          # the corridor runs across the stair's axis
    along = 1 - k
    face = core[k] if st["end"] == "lo" else core[k + 2]
    sign = -1 if st["end"] == "lo" else 1
    bb = reg_bbox(free)
    width = rng.uniform(1.4, 1.65)

    def strip(a, b, c0, c1):
        return (a, c0, b, c1) if k == 1 else (c0, a, c1, b)

    best = None
    for i in range(0, 70):
        near = face + sign * i * 0.05
        far = near + sign * width
        c0, c1 = sorted((near, far))
        if c0 < bb[k] + 0.9 or c1 > bb[k + 2] - 0.9:
            continue
        # no home band thinner than a room
        before, after = c0 - bb[k], bb[k + 2] - c1
        if 0.05 < before < 2.6 or 0.05 < after < 2.6:
            continue
        a_want = min(bb[along] + rng.uniform(3.2, 4.6), core[along])
        b_want = max(bb[along + 2] - rng.uniform(3.2, 4.6), core[along + 2])
        axis = "x" if along == 0 else "y"
        a = floor.find_cut(reg_inter(free, strip(bb[along], bb[along + 2], c0, c1)) or free, axis, a_want,
                           bb[along] + 2.4, core[along + 2] - 1.3, reach=2.0)
        b = floor.find_cut(reg_inter(free, strip(bb[along], bb[along + 2], c0, c1)) or free, axis, b_want,
                           core[along] + 1.3, bb[along + 2] - 2.4, reach=2.0)
        a = core[along] if a is None else a
        b = core[along + 2] if b is None else b
        got = shell.tidy(reg_inter(free, strip(a, b, c0, c1)))
        if not got:
            continue
        rest = reg_sub(free, got)
        if any(floor.blocks(s) for s in shell.shared(got, rest)):
            continue
        # a short neck back to the core when the corridor had to stand off it
        if i:
            n0, n1 = sorted((near, face))
            neck = reg_inter(free, strip(core[along], core[along + 2], n0, n1))
            got = reg_merge(got + reg_sub(neck, got))
        got = max(shell.components(got), key=shell.reg_area)
        if not usable_segments(shell, stair_room.region, got, 1.2):
            continue
        best = got
        break
    return best


def hall_path(floor, free, start, goal):
    """A hall of one or two straight legs from one point to another, staying in the free floor."""
    shell = floor.shell
    best = None
    for corner in ((start[0], goal[1]), (goal[0], start[1])):
        got = []
        for a, b in ((start, corner), (corner, goal)):
            x0, x1 = sorted((a[0], b[0]))
            y0, y1 = sorted((a[1], b[1]))
            rect = floor.settle(free, (x0 - CW / 2, y0 - CW / 2, x1 + CW / 2, y1 + CW / 2))
            got += reg_sub(reg_inter(free, rect), got)
        if not got:
            continue
        comps = shell.components(reg_merge(got))
        main = max(comps, key=lambda c: (shell.has(c, start) + shell.has(c, goal), shell.reg_area(c)))
        score = (2 - shell.has(main, start) - shell.has(main, goal), shell.reg_area(main))
        if best is None or score < best[0]:
            best = (score, reg_merge(main))
    return best[1] if best else []


def doorstep(floor, st, stair_room, free):
    """A point in the free floor just outside where the core's door can be."""
    shell = floor.shell
    k, (lo, hi) = stair_zone_for_doors(st)
    segs = []
    for s in shell.shared(stair_room.region, free):
        axis, c, a, b, side = s
        seg_k = 0 if axis == "x" else 1
        if seg_k == k:                    # an end wall
            if lo <= c <= hi:
                segs.append((2, b - a, s))
        else:
            a2, b2 = max(a, lo), min(b, hi)
            if b2 - a2 >= 1.2:
                segs.append((1, b2 - a2, (axis, c, a2, b2, side)))
        if st["lobby"]:
            segs.append((0, b - a, s))
    segs = [x for x in segs if x[1] >= 1.2]
    if not segs:
        return None, None
    s = max(segs, key=lambda x: (x[0], x[1]))[2]
    axis, c, a, b, side = s
    mid = (a + b) / 2
    p = (c + side * CW / 2, mid) if axis == "x" else (mid, c + side * CW / 2)
    return p, s


def split_units(floor, block, ways, first_axis, largest):
    """Cut a block of floor into flats, each with its own way in from the corridor or the stair."""
    shell = floor.shell
    area = shell.reg_area(block)
    if area <= largest:
        return shell.components(block)
    bb = reg_bbox(block)
    axes = (first_axis, "y" if first_axis == "x" else "x")
    count = math.ceil(area / largest)
    for axis in axes:
        k = 0 if axis == "x" else 1
        for share in ((count // 2) / count, 0.5, 0.4, 0.6, 0.32, 0.68):
            want = bb[k] + (bb[k + 2] - bb[k]) * share
            c = floor.find_cut(block, axis, want, bb[k] + 3.4, bb[k + 2] - 3.4)
            if c is None:
                continue
            halves = floor.halves(block, axis, c)
            parts = [p for half in halves for p in shell.components(half)]
            if all(shell.reg_area(p) >= 28 and lit(floor, p) and usable_segments(shell, ways, p, 1.25) for p in parts):
                return [u for p in parts for u in split_units(floor, p, ways, first_axis, largest)]
    return shell.components(block)


def home_floor(floor, free, st, stair_room, rng, entry):
    """A floor of homes: one house plan, or flats off a corridor."""
    shell = floor.shell
    area = shell.reg_area(free)
    step, wall = doorstep(floor, st, stair_room, free)
    rooms = []
    if area < 140 or step is None:
        if entry is not None and step is not None:      # a house: the hall runs from the front door to the stair
            start = inner_point(floor.spec, entry, 0.5, 0.5)
            hall = hall_path(floor, free, start, step)
            if hall:
                rest = reg_sub(free, hall)
                return make_flat(floor, rest, wall, 1, rng, hall=Room("hall", hall)) if rest else [Room("hall", hall)]
        if wall is None:
            return [Room("living", c, 1) for c in shell.components(free)]
        return make_flat(floor, free, wall, 1, rng)

    corr = corridor_for(floor, free, st, stair_room, rng)
    if corr is None:
        corr = hall_path(floor, free, step, (step[0] + 0.01, step[1] + 0.01))
    if entry is not None:
        start = inner_point(floor.spec, entry, 0.5, 0.5)
        if not shell.has(corr, start):
            target = min(((min(max(start[0], r[0] + 0.2), r[2] - 0.2), min(max(start[1], r[1] + 0.2), r[3] - 0.2))
                          for r in corr), key=lambda p: math.dist(p, start))
            way = hall_path(floor, reg_sub(free, corr), start, target)
            if way:
                corr = reg_merge(corr + reg_sub(way, corr))
    rooms.append(Room("corridor", corr))
    rest = reg_sub(free, corr)

    bb = reg_bbox(corr)
    k = 1 if st["axis"] == "y" else 0
    mid = r4((bb[k] + bb[k + 2]) / 2)
    mid_axis, cross = ("y", "x") if st["axis"] == "y" else ("x", "y")
    blocks = []
    low, high = floor.halves(rest, mid_axis, mid)
    crossing = shell.shared(low, high) if low and high else []
    if any(floor.blocks(s) for s in crossing):
        blocks = shell.components(rest)
    else:
        blocks = shell.components(low) + shell.components(high)

    units = []
    ways = reg_merge(corr + stair_room.region)
    largest = rng.uniform(95.0, 125.0)
    for block in blocks:
        units += split_units(floor, block, ways, cross, largest)

    # a part with no way onto the corridor joins the neighbour it shares most wall with
    changed = True
    while changed:
        changed = False
        for i, u in enumerate(units):
            if usable_segments(shell, ways, u, 1.25) and shell.reg_area(u) >= 24:
                continue
            others = [(touch_length(shell, u, v), j) for j, v in enumerate(units) if j != i]
            others = [x for x in others if x[0] > 0.5]
            if not others:
                continue
            j = max(others)[1]
            units[j] = reg_merge(units[j] + u)
            units.pop(i)
            changed = True
            break

    for n, u in enumerate(units, 1):
        way = entry_segment(floor, u, corr)
        if way is None or way[3] - way[2] < 1.25:
            way = entry_segment(floor, u, stair_room.region)
        if way is None or way[3] - way[2] < 1.25:
            rooms.append(Room("storage" if shell.reg_area(u) < 12 else "living", u, n))
        else:
            rooms += make_flat(floor, u, way, n, rng)
    return rooms


SIZES_BY_CORE = {"bathroom": (1.9, 2.3), "storage": (3.2, 2.8), "meeting": (4.4, 3.4), "office": (3.4, 3.0)}


def rooms_by_core(floor, free, stair_room, kinds, rng, keep):
    """Rooms against the core's sides, clear of its door; they need no outer wall. (rooms, floor left)"""
    shell = floor.shell
    core = reg_bbox(stair_room.region)
    rooms, rest = [], free
    spots = [(side, end) for end in (1, 0, 2) for side in (2, 0, 3, 1)]
    for kind in kinds:
        for n, (side, end) in enumerate(spots):
            wide, deep = SIZES_BY_CORE[kind]
            if side in (0, 2):                       # wide runs along the core's side
                x0, x1 = (core[2], core[2] + min(wide, deep)) if side == 2 else (core[0] - min(wide, deep), core[0])
                run = max(wide, deep)
                y0 = (core[1], core[3] - run, (core[1] + core[3] - run) / 2)[end]
                y1 = y0 + run
            else:
                y0, y1 = (core[3], core[3] + min(wide, deep)) if side == 3 else (core[1] - min(wide, deep), core[1])
                run = max(wide, deep)
                x0 = (core[0], core[2] - run, (core[0] + core[2] - run) / 2)[end]
                x1 = x0 + run
            rect = (x0, y0, x1, y1)
            if any(r_inter(rect, k) for k in keep) or shell.reg_area(reg_inter(rest, rect)) < wide * deep * 0.8:
                continue
            got, left = take(floor, rest, rect, kind)
            if not got or not left or len(shell.components(left)) != 1:
                continue
            size = shell.reg_area(got.region)
            if not (wide * deep * 0.8 <= size <= wide * deep * 2.1) or shell.reg_area(left) < 12:
                continue
            if any(r_inter(reg_bbox(got.region), k) for k in keep):
                continue
            if usable_segments(shell, left, got.region, 1.25) == []:
                continue
            rooms.append(got)
            rest = left
            spots.pop(n)
            break
    return rooms, rest


def office_floor(floor, free, st, stair_room, rng):
    """Open office round the core with toilets beside it and a few rooms on the facade."""
    shell = floor.shell
    rooms = []
    total = shell.reg_area(free)
    core = reg_bbox(stair_room.region)
    _, wall = doorstep(floor, st, stair_room, free)
    keep = []
    if wall is not None:
        fr = Frame(wall)
        keep = [fr.rect(wall[2], wall[3], 0.0, 1.8)]
    rest = free

    def away_from_door(rect):
        return not any(r_inter(rect, k) for k in keep)

    # toilets against the core
    wanted = 0 if total < 35 else (1 if total < 110 else 2)
    made, rest = rooms_by_core(floor, rest, stair_room, ["bathroom"] * wanted, rng, keep)
    rooms += made

    # meeting rooms and offices in the corners of the facade
    count = 0 if total < 60 else min(5, 1 + int(total // 110))
    bb = reg_bbox(free)
    corners = [(bb[0], bb[3], 1, -1), (bb[2], bb[3], -1, -1), (bb[0], bb[1], 1, 1), (bb[2], bb[1], -1, 1),
               ((bb[0] + bb[2]) / 2, bb[3], 1, -1)]
    rng.shuffle(corners)
    corners.sort(key=lambda c: c[3])             # the back of the floor first
    placed = 0
    for x, y, sx, sy in corners:
        if placed >= count:
            break
        w, d = rng.uniform(3.2, 4.8), rng.uniform(3.0, 4.2)
        x0, x1 = sorted((x, x + sx * w))
        y0, y1 = sorted((y, y + sy * d))
        rect = (x0, y0, x1, y1)
        if not away_from_door(rect) or shell.reg_area(reg_inter(rest, rect)) < 7:
            continue
        got, left = take(floor, rest, rect, "meeting" if placed == 0 else "office")
        if not got or not left or len(shell.components(left)) != 1:
            continue
        size = shell.reg_area(got.region)
        if not (7 <= size <= 40) or shell.reg_area(left) < max(20, total * 0.45) or not away_from_door(reg_bbox(got.region)):
            continue
        rooms.append(got)
        rest = left
        placed += 1

    # where the facade takes no walls (or the floor is very deep), rooms also stand round the core
    if placed < count:
        kinds = (["meeting"] if placed == 0 else []) + ["office"] * (count - placed - (1 if placed == 0 else 0))
        made, rest = rooms_by_core(floor, rest, stair_room, kinds, rng, keep)
        rooms += made

    for comp in shell.components(rest):
        rooms.append(Room("office_open", comp))
    return rooms


def shop_floor(floor, free, st, stair_room, rng, entry, side_door):
    """A shop on the street, a back room, storage and a toilet behind; a lobby to the stair for the homes."""
    shell = floor.shell
    rooms = []
    rest = free
    step, _ = doorstep(floor, st, stair_room, free)
    if side_door is not None and step is not None:
        way = hall_path(floor, free, inner_point(floor.spec, side_door, 0.5, 0.5), step)
        if way and shell.reg_area(way) < 0.4 * shell.reg_area(free):
            left = reg_sub(free, way)
            # only a lobby whose walls can stand where they are
            if left and not any(floor.blocks(s) for s in shell.shared(way, left)):
                rooms.append(Room("hall", way))
                rest = left
    bb = reg_bbox(rest)
    depth = bb[3] - bb[1]
    cut = None
    if depth > 5.0:
        want = bb[1] + depth * rng.uniform(0.58, 0.72)
        cut = floor.find_cut(rest, "y", want, bb[1] + 3.2, bb[3] - 1.8)
    if cut is None:
        # no wall can cross the floor: stock rooms stand free against the core instead
        extra, rest = rooms_by_core(floor, rest, stair_room, ["storage", "storage", "bathroom"], rng, [])
        rooms += extra
        rooms += [Room("shop", c) for c in shell.components(rest)]
    else:
        front, back = floor.halves(rest, "y", cut)
        rooms += [Room("shop", c) for c in shell.components(front)]
        for comp in shell.components(back):
            largest = rng.uniform(18.0, 34.0)
            if tall.is_tall(floor.spec):         # P370: not twenty storerooms under a tower
                largest = max(largest, shell.reg_area(back) / 6)
            parts = split_rooms(floor, comp, largest, 2.0, rng)
            rooms += [Room("storage", p) for p in parts]
    behind = [r for r in rooms if r.kind == "storage"]
    if behind:
        max(behind, key=lambda r: shell.reg_area(r.region)).kind = "back_room"
        small = [r for r in behind if r.kind == "storage" and 2.5 <= shell.reg_area(r.region) <= 8]
        if small:
            small[0].kind = "bathroom"
    return rooms


# ---------------------------------------------------------------- repairs and doors

def merge_into(rooms, keep, gone, shell):
    keep.region = reg_merge(keep.region + gone.region)
    rooms.remove(gone)


def repair(floor, rooms):
    """No wall across an opening, no pocket too small to use, every room in one piece."""
    shell = floor.shell
    for r in list(rooms):
        comps = shell.components(r.region)
        if not comps:
            rooms.remove(r)
            continue
        if len(comps) > 1:
            comps.sort(key=shell.reg_area, reverse=True)
            r.region = comps[0]
            for c in comps[1:]:
                rooms.append(Room(r.kind, c, r.unit))
    changed = True
    while changed:
        changed = False
        for i, a in enumerate(rooms):
            for b in rooms[i + 1:]:
                t = TC if "stair" in (a.kind, b.kind) else floor.t
                if any(floor.blocks(s, t) for s in shell.shared(a.region, b.region)):
                    big, little = (a, b) if shell.reg_area(a.region) >= shell.reg_area(b.region) else (b, a)
                    if "stair" in (a.kind, b.kind):
                        big, little = (a, b) if a.kind == "stair" else (b, a)
                    merge_into(rooms, big, little, shell)
                    changed = True
                    break
            if changed:
                break
        if changed:
            continue
        for r in rooms:
            if r.kind == "stair":
                continue
            size = shell.reg_area(r.region)
            bb = reg_bbox(r.region)
            narrow = min(bb[2] - bb[0], bb[3] - bb[1]) < 1.05
            floor_size = 2.6 if r.kind in ("bathroom", "storage") else 4.05
            if size >= floor_size and not narrow:
                continue
            others = [(o.kind != "stair", o.unit == r.unit, touch_length(shell, r.region, o.region), n, o)
                      for n, o in enumerate(rooms) if o is not r]
            others = [x for x in others if x[2] > 0.05 and x[0]]
            if others:
                host = max(others, key=lambda x: (x[1], x[2], -x[3]))[4]
                merge_into(rooms, host, r, shell)
                if host.kind in ("storage", "bathroom") and shell.reg_area(host.region) > 12:
                    host.kind = "bedroom" if host.unit is not None else "storage"
                changed = True
                break
    return rooms


def use_dark_rooms(floor, rooms):
    """A big room of a home with no window becomes part of the lit room (or the hall) beside it."""
    shell = floor.shell
    changed = True
    while changed:
        changed = False
        for r in rooms:
            if r.unit is None or r.kind in ("hall", "bathroom") or lit(floor, r.region):
                continue
            if r.kind == "storage" and shell.reg_area(r.region) <= 7.0:
                continue
            others = [(o.kind != "bathroom" and lit(floor, o.region), o.kind in ("living", "kitchen"),
                       touch_length(shell, r.region, o.region), n, o)
                      for n, o in enumerate(rooms) if o is not r and o.unit == r.unit and o.kind != "stair"]
            others = [x for x in others if x[2] > 0.9 and (x[0] or x[4].kind == "hall")]
            if not others:
                continue
            host = max(others, key=lambda x: (x[0], x[1], x[2], -x[3]))[4]
            if r.kind == "living" and host.kind != "hall":
                host.kind = "living"
            merge_into(rooms, host, r, shell)
            changed = True
            break


def thin_parts(region, least=0.9):
    """The bits of a region no square of side `least` fits into: arms and slots nobody could use."""
    xs = sorted({v for r in region for v in (r[0], r[2])})
    ys = sorted({v for r in region for v in (r[1], r[3])})
    nx, ny = len(xs) - 1, len(ys) - 1
    have = [[False] * nx for _ in range(ny)]
    for j in range(ny):
        for i in range(nx):
            have[j][i] = covered(region, (xs[i] + xs[i + 1]) / 2, (ys[j] + ys[j + 1]) / 2)
    wide = [[False] * nx for _ in range(ny)]

    def blocks(v):
        out = set()
        for i in range(len(v) - 1):
            for j in range(i + 1, len(v)):
                if v[j] - v[i] >= least - 1e-3:
                    out.add((i, j))
                    break
        for j in range(1, len(v)):
            for i in range(j - 1, -1, -1):
                if v[j] - v[i] >= least - 1e-3:
                    out.add((i, j))
                    break
        return out

    columns = blocks(xs)
    for j0, j1 in blocks(ys):
        full = [all(have[j][i] for j in range(j0, j1)) for i in range(nx)]
        for i0, i1 in columns:
            if all(full[i0:i1]):
                for j in range(j0, j1):
                    for i in range(i0, i1):
                        wide[j][i] = True
    thin = [(xs[i], ys[j], xs[i + 1], ys[j + 1]) for j in range(ny) for i in range(nx) if have[j][i] and not wide[j][i]]
    return reg_merge(thin) if thin else []


def shave(floor, rooms):
    """Hand every thin arm of a room to the neighbour it makes a better shape in."""
    shell = floor.shell
    for _ in range(3):
        moved = False
        for r in list(rooms):
            if r.kind == "stair" or r not in rooms:
                continue
            thin = thin_parts(r.region)
            if not thin:
                continue
            for part in shell.components(thin):
                if shell.reg_area(part) < 0.004:
                    continue
                options = []
                for n, o in enumerate(rooms):
                    if o is r:
                        continue
                    touch = touch_length(shell, part, o.region)
                    if touch < 0.05:
                        continue
                    grown = reg_merge(o.region + part)
                    still = sum(shell.reg_area([h]) for a in thin_parts(grown) for h in reg_inter(part, a))
                    options.append((o.kind == "stair", round(still, 2), o.unit != r.unit, -touch, n, o))
                if not options:
                    continue
                best = min(options, key=lambda x: x[:5])
                host = best[5]
                if best[1] >= shell.reg_area(part) - 0.005 and best[3] > -0.9:
                    continue                      # it would be an arm there too
                host.region = reg_merge(host.region + part)
                r.region = reg_sub(r.region, part)
                moved = True
                if not r.region:
                    rooms.remove(r)
                    break
        for r in list(rooms):
            comps = shell.components(r.region)
            if len(comps) > 1:
                comps.sort(key=shell.reg_area, reverse=True)
                r.region = comps[0]
                rooms.extend(Room(r.kind, c, r.unit) for c in comps[1:])
        if not moved:
            break


PASS_COST = {"stair": 1, "corridor": 1, "hall": 1, "office_open": 2, "shop": 2.5, "living": 4, "back_room": 2,
             "kitchen": 8, "storage": 30, "bedroom": 30, "bathroom": 50, "office": 20, "meeting": 18}


def step_cost(a, b):
    """The price of walking into room b from room a: low for the way a person would go."""
    cost = PASS_COST.get(a.kind, 10)
    if a.unit is not None and b.unit != a.unit and a.kind not in CIRCULATION:
        cost += 100
    if a.kind in ("corridor", "stair") and b.unit is not None and b.kind != "hall":
        cost += 9
    if a.kind == "stair" and b.kind == "bathroom":
        cost += 6
    if b.kind == "bathroom" and a.kind != "hall":
        cost += 2
    if b.kind == "bedroom" and a.kind != "hall":
        cost += 3
    if b.kind == "stair" and a.kind == "shop":
        cost += 1
    return cost


def clear_spans(walls, axis, c, t, lo, hi):
    """The parts of lo..hi along a wall line where no other wall stands in or beside it."""
    k, o = (0, 1) if axis == "x" else (1, 0)
    spans = [(lo, hi)]
    for w in walls:
        if w[k + 2] <= c - t / 2 - 0.3 or w[k] >= c + t / 2 + 0.3:
            continue
        if abs((w[k] + w[k + 2]) / 2 - c) < 1e-3:       # the same line
            continue
        a, b = w[o] - SIDE, w[o + 2] + SIDE
        spans = [(x, y) for p, q in spans for x, y in ((p, min(q, a)), (max(p, b), q)) if y - x > 1e-3]
    return spans


def deep_spans(regions, axis, c, depth, lo, hi):
    """The parts of lo..hi along a wall line with floor of these regions `depth` deep on both sides (S106: a wider door
    on a sliver of room beside a notch of the footprint would open half onto the outside)."""
    k, o = (0, 1) if axis == "x" else (1, 0)
    spans = [(lo, hi)]
    for q in (c - depth, c + depth):
        cover = sorted((r[o], r[o + 2]) for r in regions if r[k] - EPS < q < r[k + 2] + EPS)
        merged = []
        for x, y in cover:
            if merged and x <= merged[-1][1] + EPS:
                merged[-1][1] = max(merged[-1][1], y)
            else:
                merged.append([x, y])
        spans = [(max(p, x), min(r, y)) for p, r in spans for x, y in merged if min(r, y) - max(p, x) > 1e-3]
    return spans


def door_choices(floor, st, a, b, width, walls=()):
    """Wall lines between two rooms that can take a door hole `width` wide: (axis, c, lo, hi) of hole centres."""
    shell = floor.shell
    t = TC if "stair" in (a.kind, b.kind) else floor.t
    out = []
    for axis, c, lo, hi, side in shell.shared(a.region, b.region):
        lo2, hi2 = lo + t / 2 + SIDE, hi - t / 2 - SIDE
        if "stair" in (a.kind, b.kind) and st is not None:
            k, (zlo, zhi) = stair_zone_for_doors(st)
            seg_k = 0 if axis == "x" else 1
            lobby_wall = False
            if st["lobby"]:
                lb = st["lobby"]
                o = 1 - k
                low_side = lb[o] < st["zone"][o] - 0.01
                if seg_k != k and (c <= lb[o] + 0.3 if low_side else c >= lb[o + 2] - 0.3):
                    lobby_wall = True
            if seg_k == k:
                stair_side = a if a.kind == "stair" else b
                if not (zlo <= c <= zhi):
                    # the far end wall: only the lobby of a wide core reaches it
                    if not st["lobby"]:
                        continue
                    o = 1 - k
                    lo2, hi2 = max(lo2, st["lobby"][o]), min(hi2, st["lobby"][o + 2])
            elif not lobby_wall:
                lo2, hi2 = max(lo2, zlo), min(hi2, zhi)
        for p, q in (s for span in clear_spans(walls, axis, c, t, lo2, hi2)
                     for s in deep_spans(a.region + b.region, axis, c, t / 2 + 0.25, *span)):
            if q - p >= width - 1e-6:
                out.append((axis, c, r4(p + width / 2), r4(q - width / 2), t))
    return out


def wall_rects(floor, rooms):
    """The footprint of every partition and core wall between these rooms."""
    walls = []
    for i, a in enumerate(rooms):
        for b in rooms[i + 1:]:
            t = TC if "stair" in (a.kind, b.kind) else floor.t
            walls += [wall_rect(s, t) for s in floor.shell.shared(a.region, b.region)]
    return walls


def lobby_wall(st):
    """The wall between the flights and the lobby of a wide core, open at the floor landing."""
    if st is None:
        return []
    zone, lobby = st["zone"], st["lobby"]
    if not lobby:
        return []
    k = 1 if st["axis"] == "y" else 0
    o = 1 - k
    line = zone[o] if zone[o] > lobby[o] else zone[o + 2]
    a, b = (st["box"][k] + st["landing"], st["box"][k + 2]) if st["end"] == "lo" else \
        (st["box"][k], st["box"][k + 2] - st["landing"])
    c0 = line - TP if zone[o] > lobby[o] else line
    return [(r4(c0), r4(a), r4(c0 + TP), r4(b)) if k == 1 else (r4(a), r4(c0), r4(b), r4(c0 + TP))]


def connect(floor, st, rooms, starts):
    """Doors that make every room reachable from the starts; (links, doors, rooms nothing reaches)."""
    shell = floor.shell
    cache = {}
    walls = wall_rects(floor, rooms) + lobby_wall(st)

    def choices(i, j):
        key = (min(i, j), max(i, j))
        if key not in cache:
            cache[key] = door_choices(floor, st, rooms[key[0]], rooms[key[1]], HOLE_W, walls)
        return cache[key]

    near = [[] for _ in rooms]
    for i in range(len(rooms)):
        bi = reg_bbox(rooms[i].region)
        for j in range(i + 1, len(rooms)):
            bj = reg_bbox(rooms[j].region)
            if bi[2] + 0.01 < bj[0] or bj[2] + 0.01 < bi[0] or bi[3] + 0.01 < bj[1] or bj[3] + 0.01 < bi[1]:
                continue
            if choices(i, j):
                near[i].append(j)
                near[j].append(i)
    reached = set(starts)
    heap = [(step_cost(rooms[i], rooms[j]), i, j) for i in starts for j in near[i]]
    heapq.heapify(heap)
    pairs = []
    while heap:
        _, i, j = heapq.heappop(heap)
        if j in reached:
            continue
        reached.add(j)
        pairs.append((i, j))
        for n in near[j]:
            if n not in reached:
                heapq.heappush(heap, (step_cost(rooms[j], rooms[n]), j, n))
    # a second way where a home or a shop would have one
    for i, j in [(i, j) for i in range(len(rooms)) for j in near[i] if i < j]:
        kinds = {rooms[i].kind, rooms[j].kind}
        if rooms[i].unit == rooms[j].unit and kinds == {"living", "kitchen"} and (i, j) not in pairs and (j, i) not in pairs:
            pairs.append((i, j))
    doors = []
    for i, j in pairs:
        a, b = rooms[i], rooms[j]
        width, opts = HOLE_W, choices(i, j)
        if {a.kind, b.kind} in ({"living", "kitchen"}, {"shop", "back_room"}, {"living", "hall"}):
            if {a.kind, b.kind} != {"living", "hall"}:
                wide = door_choices(floor, st, a, b, WIDE_W, walls)
                if wide:
                    width, opts = WIDE_W, wide
        axis, c, lo, hi, t = max(opts, key=lambda o: o[3] - o[2])
        if "stair" in (a.kind, b.kind):
            u = (lo + hi) / 2
            if st is not None:
                k = 1 if st["axis"] == "y" else 0
                if (0 if axis == "x" else 1) != k:       # a side wall: keep the door at the landing's end
                    u = lo if st["end"] == "lo" else hi
                    u = max(lo, min(hi, u + (0.1 if st["end"] == "lo" else -0.1)))
        elif {a.kind, b.kind} & {"shop", "office_open"}:
            u = (lo + hi) / 2
        else:
            u = min(lo + 0.12, (lo + hi) / 2)
        doors.append({"pair": (i, j), "axis": axis, "c": c, "u": r4(u), "hole_w": width, "hole_h": HOLE_H,
                      "w": r4(width - 2 * LINING), "h": r4(HOLE_H - LINING), "t": t})
    lost = [i for i in range(len(rooms)) if i not in reached]
    return pairs, doors, lost


def room_at(shell, rooms, p):
    for i, r in enumerate(rooms):
        if shell.has(r.region, p):
            return i
    return None


def plan_floor(spec, shell, st, openings, level, rng, warnings):
    """One floor: rooms, links by index, doors and the walls' footprints."""
    floor = Floor(spec, shell, openings)
    stair_room, free = None, list(shell.region)
    if st is not None:
        core = core_room(floor, st)
        stair_room = Room("stair", reg_merge(shell.tidy(reg_inter(shell.region, core))))
        free = shell.tidy(reg_sub(shell.region, stair_room.region))

    entries = []
    if level == 0:
        entries = [o for o in openings if o["kind"] in ("door", "shopfront") and o["edge"] in spec["street_edges"]]
        if not entries:
            entries = [o for o in openings if o["kind"] in ("door", "shopfront", "garage")]
            warnings.append("no street door on a street edge")
    use = spec["use"]
    entry = None
    if entries:
        plain = [o for o in entries if o["kind"] == "door"]
        entry = (plain or entries)[0]

    if tall.deck(spec, level):                 # P370: an open floor of a building site or a parking garage
        rooms = [Room(comp_kind, comp) for comp_kind, comp in
                 zip([spec["tower"].get("deck_room", "site_floor")] * 9, shell.components(free))]
    elif (spec.get("plan") or {}).get(str(level)):   # P370: a floor written out room by room
        rooms = topology.authored(floor, free, spec["plan"][str(level)])
    elif level == 0 and tall.is_tall(spec) and spec["style"].get("ground") == "lobby" and spec.get("program") is None:
        from topology.hotel import ground      # P370: a tower's lobby
        rooms = ground(floor, free, stair_room, rng, "lobby")
    elif level == 0 and use in ("commercial", "mixed") and topology.planner(spec.get("program")) is None:
        side = None
        if use == "mixed":
            plain = [o for o in entries if o["kind"] == "door"]
            if plain and len(entries) > len(plain[:1]):
                side = plain[-1]
                others = [o for o in entries if o is not side]
                entry = others[0] if others else side
        rooms = shop_floor(floor, free, st, stair_room, rng, entry, side)
    elif (level == 0 or spec.get("program") not in topology.SHOPS) and topology.planner(spec.get("program")) is not None:
        plan = topology.planner(spec["program"])
        rooms = plan(floor, free, st, stair_room, rng, entry if level == 0 else None, level, spec)
    elif use == "commercial":
        rooms = office_floor(floor, free, st, stair_room, rng)
    else:
        rooms = home_floor(floor, free, st, stair_room, rng, entry if level == 0 else None)
        if use == "residential" and spec["size"] == 1 and spec["floors"] > 1 and level > 0:
            for r in rooms:                       # a house sleeps upstairs
                if r.kind in ("living", "kitchen"):
                    r.kind = "bedroom"
    if stair_room is not None:
        rooms = [stair_room] + rooms

    # anything the use plan did not take belongs to its neighbour
    left = free
    for r in rooms[1 if stair_room is not None else 0:]:
        left = reg_sub(left, r.region)
    for comp in shell.components(left):
        if shell.reg_area(comp) > 0.005:
            rooms.append(Room("storage", comp))

    repair(floor, rooms)
    use_dark_rooms(floor, rooms)
    shave(floor, rooms)

    for attempt in range(40):
        repair(floor, rooms)
        shave(floor, rooms)
        repair(floor, rooms)
        stair_i = next((i for i, r in enumerate(rooms) if r.kind == "stair"), 0)
        if level == 0 and entry is not None:
            at = room_at(shell, rooms, inner_point(spec, entry))
            starts = [stair_i if at is None else at]
            if (spec.get("plan") or {}).get("0"):          # a motel's rooms each have their own way in from outside
                more = [room_at(shell, rooms, inner_point(spec, o)) for o in entries]
                starts += [i for i in dict.fromkeys(more) if i is not None and i not in starts and rooms[i].kind == "motel_room"]
        else:
            starts = [stair_i]
        pairs, doors, lost = connect(floor, st, rooms, starts)
        if not lost:
            break
        # fold a room nothing can reach into the neighbour it shares most wall with, and try again
        best = None
        for i in lost:
            for j, other in enumerate(rooms):
                if j == i:
                    continue
                length = touch_length(shell, rooms[i].region, other.region)
                if length > 0.05 and rooms[i].kind != "stair":
                    score = (j not in lost, other.kind != "stair", other.unit == rooms[i].unit, length)
                    if best is None or score > best[0]:
                        best = (score, i, j)
        if best is None:
            warnings.append(f"floor {level}: {len(lost)} rooms cannot be reached")
            break
        _, i, j = best
        merge_into(rooms, rooms[j], rooms[i], shell)

    # a room with no window cannot be a bedroom or an office, nor can a small one behind another bedroom
    for r in rooms:
        if r.kind in ("bedroom", "office") and not lit(floor, r.region):
            r.kind = "storage"
    for i, j in pairs:
        if rooms[i].kind == "bedroom" and rooms[j].kind == "bedroom" and shell.reg_area(rooms[j].region) < 9.0:
            rooms[j].kind = "storage"

    walls = wall_rects(floor, rooms) + lobby_wall(st)
    return {"rooms": rooms, "pairs": pairs, "doors": doors, "walls": walls, "entry": entry}


# ---------------------------------------------------------------- the whole building

def core_spans(spec):
    """Stretches of the outer wall the stair core stands against: {edge: [(u0, u1)]}.

    Windows there open into the stairwell and are crossed by landings, so S008 had better leave them out or
    treat them as stair windows.
    """
    shell = Shell(spec["footprint"], spec["wall_t"])
    st = stair_layout(spec, shell)
    core = st["core"]
    out = {}
    for e, (a, b) in enumerate(edges_of(spec["footprint"])):
        n = math.dist(a, b)
        d = ((b[0] - a[0]) / n, (b[1] - a[1]) / n)
        if abs(d[0]) > 1e-6 and abs(d[1]) > 1e-6:
            continue
        inward = (-d[1], d[0])
        face = [(p[0] + inward[0] * spec["wall_t"], p[1] + inward[1] * spec["wall_t"]) for p in (a, b)]
        k = 0 if abs(d[1]) > 1e-6 else 1          # the coordinate that is fixed along this edge
        o = 1 - k
        sign = inward[k]
        gap = (core[k] - face[0][k]) if sign > 0 else (face[0][k] - core[k + 2])
        if not -0.05 <= gap < FLUSH:
            continue
        lo, hi = max(core[o], min(a[o], b[o])), min(core[o + 2], max(a[o], b[o]))
        if hi - lo > 0.05:
            u = sorted(((lo - a[o]) / d[o], (hi - a[o]) / d[o]))
            out.setdefault(e, []).append((r4(u[0]), r4(u[1])))
    return out


def plan_rooms(spec, openings):
    shell = Shell(spec["footprint"], spec["wall_t"])
    st = stair_layout(spec, shell)
    warnings = []
    by_floor = {}
    for o in openings:
        by_floor.setdefault(o["floor"], []).append(o)
    graph = {"rooms": [], "links": [], "doors": [], "walls": [], "windows": {}, "entry": None, "stair": st,
             "warnings": warnings}
    cache = {}
    stairs = []
    shells = {}
    for level in range(spec["floors"]):
        if tall.shut(spec, level):             # P370: behind the locked door there is nothing
            rid = f"r{level}_stair"
            graph["rooms"].append(room_record(shell, rid, level, Room("stair", [tuple(st["core"])])))
            stairs.append(rid)
            graph["walls"].append([list(w) for w in tall.shut_plan(spec, st, TC) + lobby_wall(st)])
            continue
        whole, whole_shell = spec, shell
        spec, shell = tall.at(spec, level), shell_at(spec, level, shells)
        here = sorted(by_floor.get(level, []), key=lambda o: (o["edge"], o["u"]))
        # Programmed floors can serve different functions behind identical windows.
        floor_key = level if spec.get("program") in topology.PER_LEVEL else level == 0
        key = (floor_key if not spec.get("plan") else level, tall.deck(spec, level), id(shell), tuple((o["kind"], o["edge"], round(o["u"], 2), round(o["w"], 2)) for o in here))
        if key not in cache:
            # Standard upper floors reuse plans so their walls stack.
            rng = random.Random(f"interior:{spec['seed']}:{'ground' if level == 0 else 'upper'}")
            mine = []
            cache[key] = plan_floor(spec, shell, st, here, level, rng, mine)
            warnings += mine
        plan = cache[key]
        ids = []
        count = 0
        for r in plan["rooms"]:
            if r.kind == "stair":
                ids.append(f"r{level}_stair")
            else:
                ids.append(f"r{level}_{count}")
                count += 1
        for r, rid in zip(plan["rooms"], ids):
            record = room_record(shell, rid, level, r)
            if spec.get("program") == "military":
                from topology.military import room_flags
                record.update(room_flags(r.kind))
            graph["rooms"].append(record)
            if r.kind == "stair":
                stairs.append(rid)
        for i, j in plan["pairs"]:
            graph["links"].append([ids[i], ids[j], "doorway"])
        for d in plan["doors"]:
            door = {k: v for k, v in d.items() if k != "pair"}
            door.update(floor=level, a=ids[d["pair"][0]], b=ids[d["pair"][1]])
            graph["doors"].append(door)
        graph["walls"].append([list(w) for w in plan["walls"]])
        for o in here:
            at = room_at(shell, plan["rooms"], inner_point(spec, o))
            if at is not None:
                graph["windows"][o["id"]] = ids[at]
        if level == 0:
            entry = plan["entry"]
            if entry is not None:
                at = room_at(shell, plan["rooms"], inner_point(spec, entry))
                graph["entry"] = ids[at] if at is not None else None
            if graph["entry"] is None:
                graph["entry"] = stairs[0] if stairs else ids[0]
                warnings.append("no street door: the entry is the stair")
        spec, shell = whole, whole_shell
    if st is None:
        return graph
    # the stair carries on to the roof
    top = next(r for r in graph["rooms"] if r["id"] == stairs[-1])
    roof = dict(top, id=f"r{spec['floors']}_stair", floor=spec["floors"])
    graph["rooms"].append(roof)
    stairs.append(roof["id"])
    graph["links"] += [[a, b, "stair"] for a, b in zip(stairs, stairs[1:])]
    return graph


def shell_at(spec, level, cache=None):
    """The Shell of one floor: a tall building steps in on its way up (tall.py). The same object per outline."""
    poly = tall.footprint_at(spec, level)
    key = tuple(tuple(p) for p in poly)
    cache = {} if cache is None else cache
    if key not in cache:
        cache[key] = Shell(poly, spec["wall_t"])
    return cache[key]


def room_record(shell, rid, level, room):
    loops = shell.outline(room.region)
    rec = {"id": rid, "floor": level, "kind": room.kind, "unit": room.unit,
           "polygon": [[p[0], p[1]] for p in loops[0]] if loops else [],
           "rects": [list(r) for r in room.region], "area": round(shell.reg_area(room.region), 3)}
    if len(loops) > 1:
        rec["holes"] = [[[p[0], p[1]] for p in loop] for loop in loops[1:]]
    return rec


def stair_exit(spec):
    """For the roof builder: where the stair comes out. {core rect, z, landing rect (stand here)}."""
    st = stair_layout(spec)
    k = 1 if st["axis"] == "y" else 0
    box = st["box"]
    land = list(box)
    if st["end"] == "lo":
        land[k + 2] = box[k] + st["landing"]
    else:
        land[k] = box[k + 2] - st["landing"]
    return {"core": list(st["core"]), "z": floor_base(spec, spec["floors"]), "landing": [r4(v) for v in land],
            "end": st["end"], "axis": st["axis"]}


# ---------------------------------------------------------------- meshes (bpy from here on)

CLAY = (0.62, 0.60, 0.57, 1.0)


class Mesh:
    def __init__(self):
        self.verts, self.faces, self.mats, self.slots = [], [], [], []
        self.index = {}

    def vert(self, p):
        key = (round(p[0], 4), round(p[1], 4), round(p[2], 4))
        i = self.index.get(key)
        if i is None:
            i = self.index[key] = len(self.verts)
            self.verts.append(key)
        return i

    def face(self, points, slot):
        ids = []
        for p in points:
            i = self.vert(p)
            if i not in ids:
                ids.append(i)
        if len(ids) < 3:
            return
        if slot not in self.slots:
            self.slots.append(slot)
        self.faces.append(ids)
        self.mats.append(self.slots.index(slot))

    def prism(self, shell, rects, levels, occupied, slots):
        """Solid made of a conforming grid of cells in layers, with no faces inside it.

        rects: every rectangle whose edges the grid must have. occupied(layer, x, y) says what is solid.
        slots: (top, bottom, sides) material names.
        """
        xs = sorted({v for r in rects for v in (r[0], r[2])})
        ys = sorted({v for r in rects for v in (r[1], r[3])})
        if shell is not None and rects:
            bb = reg_bbox(rects)
            for _, _, d in shell.diag:
                xs = sorted(set(xs) | {v for v in (d[0], d[2]) if bb[0] < v < bb[2]})
                ys = sorted(set(ys) | {v for v in (d[1], d[3]) if bb[1] < v < bb[3]})
            xs = sorted(set(xs) | {v for v in shell.xs if bb[0] < v < bb[2]})
            ys = sorted(set(ys) | {v for v in shell.ys if bb[1] < v < bb[3]})
        cells = []
        for j in range(len(ys) - 1):
            for i in range(len(xs) - 1):
                c = (xs[i], ys[j], xs[i + 1], ys[j + 1])
                cx, cy = (c[0] + c[2]) / 2, (c[1] + c[3]) / 2
                occ = [occupied(k, cx, cy) for k in range(len(levels) - 1)]
                if not any(occ):
                    continue
                polys = shell.pieces(c) if shell is not None else [box_points(c)]
                cells += [(p, occ) for p in polys]
        owner = {}
        for n, (poly, _) in enumerate(cells):
            for i, a in enumerate(poly):
                owner[(a, poly[(i + 1) % len(poly)])] = n
        for poly, occ in cells:
            for k, solid in enumerate(occ):
                if not solid:
                    continue
                z0, z1 = levels[k], levels[k + 1]
                if k == 0 or not occ[k - 1]:
                    self.face([(x, y, z0) for x, y in reversed(poly)], slots[1])
                if k == len(occ) - 1 or not occ[k + 1]:
                    self.face([(x, y, z1) for x, y in poly], slots[0])
                for i, a in enumerate(poly):
                    b = poly[(i + 1) % len(poly)]
                    n = owner.get((b, a))
                    if n is None or not cells[n][1][k]:
                        self.face([(a[0], a[1], z0), (b[0], b[1], z0), (b[0], b[1], z1), (a[0], a[1], z1)], slots[2])

    def box(self, r, z0, z1, slot):
        """A plain box on its own vertices."""
        self.solid([(x, y, z0) for x, y in box_points(r)], [(x, y, z1) for x, y in box_points(r)], slot)

    def solid(self, low, high, slot):
        """A closed prism from a bottom loop (counter-clockwise from above) to the matching top loop."""
        base = len(self.verts)
        n = len(low)
        self.verts += [tuple(round(v, 4) for v in p) for p in low]
        self.verts += [tuple(round(v, 4) for v in p) for p in high]
        if slot not in self.slots:
            self.slots.append(slot)
        m = self.slots.index(slot)
        self.faces.append([base + i for i in reversed(range(n))])
        self.faces.append([base + n + i for i in range(n)])
        self.mats += [m, m]
        for i in range(n):
            j = (i + 1) % n
            self.faces.append([base + i, base + j, base + n + j, base + n + i])
            self.mats.append(m)

    def make(self, name, collection):
        import bpy
        if not self.faces:
            return None
        me = bpy.data.meshes.new(name)
        me.from_pydata(self.verts, [], self.faces)
        for slot in self.slots:
            mat = bpy.data.materials.get(slot)
            if mat is None:
                mat = bpy.data.materials.new(slot)
                mat.diffuse_color = CLAY
            me.materials.append(mat)
        me.polygons.foreach_set("material_index", self.mats)
        me.update()
        ob = bpy.data.objects.new(name, me)
        collection.objects.link(ob)
        return ob


def covered(rects, x, y):
    return any(r[0] < x < r[2] and r[1] < y < r[3] for r in rects)


def hole_rect(st, shell_room):
    """The floor opening over the flights on one floor (it reaches the core walls where only a slot is left)."""
    k = 1 if st["axis"] == "y" else 0
    o = 1 - k
    zone = st["zone"]
    hole = list(stair_local(st, st["landing"], st["length"], 0.0, zone[o + 2] - zone[o]))
    bb = reg_bbox(shell_room)
    inner = [bb[0] + TC / 2, bb[1] + TC / 2, bb[2] - TC / 2, bb[3] - TC / 2]
    far = (k + 2) if st["end"] == "lo" else k
    for side in (o, o + 2, far):
        if abs(inner[side] - hole[side]) < 0.45 or side == far and abs(inner[side] - hole[side]) < 0.6:
            hole[side] = r4(bb[side])
    return tuple(hole)


def build_slab(shell, graph, level, spec, collection):
    st = graph["stair"]
    z = floor_base(spec, level)
    thick = min(SLAB, max(0.1, storey(spec, max(0, level - 1)) - 2.6))
    rects = list(shell.region)
    holes = []
    if tall.slab_rects(spec, level) == "core":           # P370: between two shut floors only the stair has a floor
        rects = [tuple(st["core"])]
        shell = None
    if level > 0 and st is not None:
        rid = f"r{min(level, spec['floors'] - 1)}_stair"
        room = next(r for r in graph["rooms"] if r["id"] == rid)
        holes = [hole_rect(st, [tuple(r) for r in room["rects"]])]
    mesh = Mesh()
    solid = reg_sub(rects, holes) if holes else rects
    mesh.prism(shell, solid + holes, [z - thick, z], lambda k, x, y: covered(solid, x, y),
               ("floor", "interior_wall", "interior_wall"))
    mesh.make(f"{spec['id']}_int_floor_{level}", collection)
    return holes


def build_walls(shell, graph, level, spec, collection):
    walls = [tuple(w) for w in graph["walls"][level]]
    if not walls:
        return
    z0 = floor_base(spec, level)
    z1 = floor_base(spec, level + 1) - min(SLAB, max(0.1, storey(spec, level) - 2.6))
    doors = [d for d in graph["doors"] if d["floor"] == level]
    gaps = []
    for d in doors:
        h, w = d["t"] / 2 + 0.002, d["hole_w"] / 2
        gaps.append((r4(d["c"] - h), r4(d["u"] - w), r4(d["c"] + h), r4(d["u"] + w)) if d["axis"] == "x" else
                    (r4(d["u"] - w), r4(d["c"] - h), r4(d["u"] + w), r4(d["c"] + h)))
    mesh = Mesh()
    mesh.prism(shell, walls + gaps, [z0, z0 + HOLE_H, z1],
               lambda k, x, y: covered(walls, x, y) and not (k == 0 and covered(gaps, x, y)),
               ("interior_wall", "interior_wall", "interior_wall"))
    mesh.make(f"{spec['id']}_int_walls_{level}", collection)

    frames = Mesh()
    if tall.is_tall(spec):
        shut_doors(frames, graph["stair"], spec, level, z0)
    for d in doors:
        c, u, t = d["c"], d["u"], d["t"]
        w, hh = d["hole_w"] / 2, d["hole_h"]

        def rect(u0, u1, v0, v1, axis=d["axis"]):
            return (v0, u0, v1, u1) if axis == "x" else (u0, v0, u1, v1)

        face = t / 2
        frames.box(rect(u - w, u - w + LINING, c - face, c + face), z0, z0 + hh - LINING, "frame")
        frames.box(rect(u + w - LINING, u + w, c - face, c + face), z0, z0 + hh - LINING, "frame")
        frames.box(rect(u - w, u + w, c - face, c + face), z0 + hh - LINING, z0 + hh, "frame")
        # architraves lap 3 cm past the hole: that is all the room a door has before the next wall
        for v0, v1 in ((c - face - 0.015, c - face), (c + face, c + face + 0.015)):
            frames.box(rect(u - w - SIDE, u - w + 0.04, v0, v1), z0, z0 + hh - 0.02, "trim")
            frames.box(rect(u + w - 0.04, u + w + SIDE, v0, v1), z0, z0 + hh - 0.02, "trim")
            frames.box(rect(u - w - SIDE, u + w + SIDE, v0, v1), z0 + hh - 0.02, z0 + hh + 0.08, "trim")
    frames.make(f"{spec['id']}_int_frames_{level}", collection)


def shut_doors(frames, st, spec, level, z0):
    """P370: a tall building's dead lift doors in the stair lobby, and the locked steel door of a shut floor."""
    k, c, u, way = tall.shut_door(st, TC)

    def slab(a0, a1, c0, c1, z1, z2, slot):
        c0, c1 = sorted((c0, c1))
        frames.box((a0, c0, a1, c1) if k == 1 else (c0, a0, c1, a1), z1, z2, slot)

    if tall.shut(spec, level):
        for a0, a1, h0, h1 in ((u - 0.58, u - 0.48, 0.0, 2.18), (u + 0.48, u + 0.58, 0.0, 2.18), (u - 0.48, u + 0.48, 2.08, 2.18)):
            slab(a0, a1, c, c + way * 0.05, z0 + h0, z0 + h1, "trim")
        slab(u - 0.48, u + 0.48, c, c + way * 0.03, z0 + 0.01, z0 + 2.08, "metal")
        slab(u + 0.32, u + 0.40, c + way * 0.03, c + way * 0.09, z0 + 1.02, z0 + 1.08, "wall_alt")
        slab(u - 0.40, u + 0.40, c + way * 0.03, c + way * 0.036, z0 + 0.10, z0 + 0.42, "trim")
    for w in lobby_wall(st):
        o = 1 - k
        zone, lobby = st["zone"], st["lobby"]
        side = 1 if lobby[o] > zone[o] else -1             # the lobby side of the wall between it and the flights
        face = w[o + 2] if side > 0 else w[o]
        mid = (w[k] + w[k + 2]) / 2

        def leaf(a0, a1, d0, d1, z1, z2, slot):
            c0, c1 = sorted((face + side * d0, face + side * d1))
            frames.box((c0, a0, c1, a1) if k == 1 else (a0, c0, a1, c1), z1, z2, slot)

        if w[k + 2] - w[k] < 1.6:
            continue
        leaf(mid - 0.66, mid - 0.55, 0.0, 0.04, z0, z0 + 2.26, "trim")
        leaf(mid + 0.55, mid + 0.66, 0.0, 0.04, z0, z0 + 2.26, "trim")
        leaf(mid - 0.55, mid + 0.55, 0.0, 0.04, z0 + 2.15, z0 + 2.26, "trim")
        leaf(mid - 0.55, mid - 0.006, 0.0, 0.022, z0 + 0.01, z0 + 2.15, "metal")
        leaf(mid + 0.006, mid + 0.55, 0.0, 0.022, z0 + 0.01, z0 + 2.15, "metal")
        leaf(mid + 0.78, mid + 0.88, 0.0, 0.02, z0 + 1.0, z0 + 1.2, "metal")


def build_stair(shell, graph, level, spec, collection):
    """Two flights and a half landing from floor `level` to the one above, with their balustrade."""
    st = graph["stair"]
    f = st["floors"][level]
    z0, z1 = floor_base(spec, level), floor_base(spec, level + 1)
    n, rise, go, up = f["risers"], f["rise"], f["going"], f["up"]
    down = n - up
    land, length, lane = st["landing"], st["length"], st["lane"]
    k = 1 if st["axis"] == "y" else 0
    o = 1 - k
    width = st["zone"][o + 2] - st["zone"][o]
    box = st["box"]

    def point(s, w, z):
        a = box[k] + s if st["end"] == "lo" else box[k + 2] - s
        b = st["zone"][o] + w
        return (b, a, z) if k == 1 else (a, b, z)

    flip = (st["end"] == "hi") != (k == 0)        # whether (s, w) is a mirrored frame

    def extrude(mesh, profile, w0, w1, slot):
        """A solid from a side profile [(s, z)] swept across w0..w1, normals outwards."""
        area = sum(a[0] * b[1] - b[0] * a[1] for a, b in edges_of(profile))
        if area < 0:
            profile = profile[::-1]
        m = len(profile)
        low = [point(s, w0, z) for s, z in profile]
        high = [point(s, w1, z) for s, z in profile]
        base = len(mesh.verts)
        mesh.verts += [tuple(round(v, 4) for v in p) for p in low + high]
        if slot not in mesh.slots:
            mesh.slots.append(slot)
        mat = mesh.slots.index(slot)
        faces = [[base + i for i in range(m)], [base + m + i for i in reversed(range(m))]]
        for i in range(m):
            j = (i + 1) % m
            faces.append([base + j, base + i, base + m + i, base + m + j])
        # check the winding against the sweep and turn everything over if it came out inside out
        pts = mesh.verts
        vol = 0.0
        for face in faces:
            p0 = pts[face[0]]
            for a, b in zip(face[1:], face[2:]):
                p1, p2 = pts[a], pts[b]
                vol += (p0[0] * (p1[1] * p2[2] - p1[2] * p2[1]) - p0[1] * (p1[0] * p2[2] - p1[2] * p2[0])
                        + p0[2] * (p1[0] * p2[1] - p1[1] * p2[0]))
        if vol < 0:
            faces = [face[::-1] for face in faces]
        mesh.faces += faces
        mesh.mats += [mat] * len(faces)

    zh = z0 + up * rise
    s1 = land + (up - 1) * go          # last riser of the first flight
    s2 = land + (down - 1) * go        # first riser of the second
    mesh = Mesh()
    waist = 0.18
    # first flight, lane 0
    prof = [(land, z0)]
    for i in range(1, up):
        prof += [(land + (i - 1) * go, z0 + i * rise), (land + i * go, z0 + i * rise)]
    prof += [(s1, zh), (s1, zh - waist)]
    foot = s1 - (zh - waist - z0) * go / rise
    prof.append((max(land + 0.02, foot), z0))
    extrude(mesh, prof, 0.0, lane, "floor")
    # second flight, lane 1, climbing back to the floor landing's edge
    prof = [(s2, zh)]
    for j in range(1, down):
        prof += [(s2 - (j - 1) * go, zh + j * rise), (s2 - j * go, zh + j * rise)]
    prof += [(land, z1), (land, z1 - SLAB), (s2, zh - waist)]
    extrude(mesh, prof, width - lane, width, "floor")
    # half landing
    parts = [stair_local(st, s1, length, 0.0, lane), stair_local(st, s2, length, width - lane, width),
             stair_local(st, s1, length, lane, width - lane)]
    mesh.prism(None, parts, [zh - waist, zh], lambda kk, x, y: covered(parts, x, y), ("floor", "floor", "floor"))
    mesh.make(f"{spec['id']}_int_stair_{level}", collection)

    rail = Mesh()

    def bar(p, q, size):
        """A square bar between two (s, w, z) points that differ in s or in w."""
        h = size / 2
        along_s = abs(q[0] - p[0]) >= abs(q[1] - p[1])
        def ring(pt):
            s, w, z = pt
            if along_s:
                return [point(s, w - h, z - h), point(s, w + h, z - h), point(s, w + h, z + h), point(s, w - h, z + h)]
            return [point(s - h, w, z - h), point(s + h, w, z - h), point(s + h, w, z + h), point(s - h, w, z + h)]
        a, b = ring(p), ring(q)
        base = len(rail.verts)
        rail.verts += [tuple(round(v, 4) for v in v3) for v3 in a + b]
        if "metal" not in rail.slots:
            rail.slots.append("metal")
        quads = [[0, 1, 2, 3], [7, 6, 5, 4], [1, 0, 4, 5], [2, 1, 5, 6], [3, 2, 6, 7], [0, 3, 7, 4]]
        pts = [rail.verts[base + i] for i in range(8)]
        cx, cy, cz = (sum(v[i] for v in pts) / 8 for i in range(3))
        for quad in quads:
            a0, a1, a2 = pts[quad[0]], pts[quad[1]], pts[quad[2]]
            u = [a1[i] - a0[i] for i in range(3)]
            v = [a2[i] - a0[i] for i in range(3)]
            nrm = (u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0])
            mid = [sum(pts[i][j] for i in quad) / 4 for j in range(3)]
            if sum(nrm[j] * (mid[j] - (cx, cy, cz)[j]) for j in range(3)) < 0:
                quad = quad[::-1]
            rail.faces.append([base + i for i in quad])
            rail.mats.append(0)

    def post(s, w, z, height=0.98):
        rail.box(stair_local(st, s - 0.016, s + 0.016, w - 0.016, w + 0.016), z, z + height, "metal")

    # balustrades on the well side of both flights
    w_a, w_b = lane - 0.04, width - lane + 0.04
    few = 4 if tall.shut(spec, level) else 1      # P370: a shut floor's stair keeps every fourth post
    bar((land, w_a, z0 + 0.98 + rise * 0.5), (s1, w_a, zh + 0.98), 0.055)
    for i in range(0, up, few):
        s = land + i * go + go * 0.4
        if s < s1 - 0.02:
            post(s, w_a, z0 + (i + 1) * rise, 0.98 - rise * 0.1)
    bar((s2, w_b, zh + 0.98 + rise * 0.5), (land, w_b, z1 + 0.98), 0.055)
    for j in range(0, down, few):
        s = s2 - j * go - go * 0.4
        if s > land + 0.02:
            post(s, w_b, zh + (j + 1) * rise, 0.98 - rise * 0.1)
    post(s1 + 0.05, w_a, zh, 1.0)
    post(s2 + 0.05, w_b, zh, 1.0)
    bar((s1 + 0.05, w_a, zh + 0.98), (s1 + 0.05, w_b, zh + 0.98), 0.055)
    post(land - 0.03, w_a, z0, 1.02)
    post(land - 0.03, w_b, z1, 1.02)
    # at the top floor the first lane is a drop: close it off
    if level == len(st["floors"]) - 1:
        for height in (1.0, 0.55):
            bar((land - 0.03, 0.0, z1 + height), (land - 0.03, w_b, z1 + height), 0.05)
        for w in (0.04, lane / 2, w_a):
            post(land - 0.03, w, z1, 1.02)
    # guard any edge of the floor opening that has floor beside it
    room = next(r for r in graph["rooms"] if r["id"] == f"r{level}_stair")
    bb = reg_bbox([tuple(r) for r in room["rects"]])
    hole = hole_rect(st, [tuple(r) for r in room["rects"]])
    if st["lobby"] is None:
        far = (k + 2) if st["end"] == "lo" else k
        for side in (o, o + 2, far):
            inner = bb[side] + (TC / 2 if side < 2 else -TC / 2)
            if abs(inner - hole[side]) < 0.45 or abs(bb[side] - hole[side]) < 1e-3:
                continue
            if side == far:
                s = length + 0.03
                ends = ((s, 0.0), (s, width))
            else:
                w = -0.03 if side == o else width + 0.03
                ends = ((land, w), (length, w))
            for height in (1.0, 0.55):
                bar((ends[0][0], ends[0][1], z1 + height), (ends[1][0], ends[1][1], z1 + height), 0.05)
            for t in (0.0, 0.25, 0.5, 0.75, 1.0):
                post(ends[0][0] + (ends[1][0] - ends[0][0]) * t, ends[0][1] + (ends[1][1] - ends[0][1]) * t, z1, 1.02)
    rail.make(f"{spec['id']}_int_rail_{level}", collection)


def build_interior(spec, openings, collection):
    """Make the floors, walls, frames and stairs of one building in `collection` (lot space); the room graph."""
    shell = Shell(spec["footprint"], spec["wall_t"])
    graph = plan_rooms(spec, openings)
    shells = {}
    for level in range(spec["floors"] + 1):
        # a slab is as wide as the floor under it: where a tall building steps in it carries the terrace
        build_slab(shell_at(spec, max(0, level - 1), shells), graph, level, spec, collection)
    for level in range(spec["floors"]):
        build_walls(None if tall.shut(spec, level) else shell_at(spec, level, shells), graph, level, spec, collection)
        if graph["stair"] is not None:
            build_stair(shell, graph, level, spec, collection)
    return graph
