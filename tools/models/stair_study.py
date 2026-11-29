"""Stair A of the hospital (plan room stair_a0) as six look studies, rendered small in Blender.

The cage is the plan's: 6 x 8.6 m, floors 4 m apart, the door in the middle of the front (south)
wall at both levels, two flights round a half landing at the back, the court's wall behind it.
What changes between the studies is everything people look at: steps, strings, balustrades,
the layers of the walls, the window, the ceiling, the lights, the things left there.

  tools\\blender.ps1 tools\\models\\stair_study.py [--only=1,4] [--views=up,down,landing]
                                                   [--samples=96] [--size=640x360] [--wire]

Writes references/shots/stair_study/v<N>_<view>.png. Clay render (greys only) so the form is
judged, not the paint. Local frame: X across the cage (0 west .. 6 east, mirrored so the first
flight is on your right going up, as in the game), Y from the front wall (0) to the court (8.6),
Z up. Not used by the game: a study for how the maps should be dressed.
"""
import bpy
import math
import os
import random
import sys
from mathutils import Vector as V, Matrix

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(ROOT, "references", "shots", "stair_study")

# --- The cage (from the plan and Config.PLAN_*) ------------------------------------------------
W, L, H = 6.0, 8.6, 4.0
TOP = 8.0                 # the roof slab's underside: the well runs up through floor 1
BAND = 2.0                # Config.PLAN_STAIR_BAND: the floor at the front, both levels
N = 12                    # risers a flight
R = H / 2 / N             # 0.1667 rise
G = 0.30                  # going (the game's ramps are 0.43 deep: part of the blocky look)
RUN = (N - 1) * G         # 3.3
LF = BAND + RUN           # 5.3: the landing's front edge
SLAB = 0.25
DOOR_W, DOOR_H = 1.2, 2.2
PITCH = math.atan2(R, G)


def args():
    a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    o = {"only": [1, 2, 3, 4, 5, 6], "views": ["up", "down", "landing"], "samples": 96, "size": (640, 360), "wire": False}
    for x in a:
        if x.startswith("--only="):
            o["only"] = [int(v) for v in x[7:].split(",")]
        elif x.startswith("--views="):
            o["views"] = x[8:].split(",")
        elif x.startswith("--samples="):
            o["samples"] = int(x[10:])
        elif x.startswith("--size="):
            w, h = x[7:].split("x")
            o["size"] = (int(w), int(h))
        elif x == "--wire":
            o["wire"] = True
    return o


# =============================================================================================
# Geometry kit: everything goes into per-material buckets, one object each at the end.
# =============================================================================================

class Geo:
    def __init__(self):
        self.b = {}

    def _bk(self, mat):
        if mat not in self.b:
            self.b[mat] = {"v": [], "f": [], "s": [], "t": []}
        return self.b[mat]

    def add(self, mat, verts, faces, smooth=False, tone=1.0, smooth_faces=None):
        bk = self._bk(mat)
        base = len(bk["v"])
        bk["v"].extend([tuple(p) for p in verts])
        for i, f in enumerate(faces):
            bk["f"].append([base + k for k in f])
            bk["s"].append(smooth if smooth_faces is None else smooth_faces[i])
            bk["t"].append(tone)

    # --- boxes ----------------------------------------------------------------------------
    def box(self, mat, center, size, c=0.0, rot=None, tone=1.0):
        hx, hy, hz = size[0] / 2, size[1] / 2, size[2] / 2
        c = min(c, hx * 0.49, hy * 0.49, hz * 0.49)
        M = rot if rot is not None else Matrix.Identity(3)
        C = V(center)
        if c <= 1e-5:
            vs = [C + M @ V((sx * hx, sy * hy, sz * hz)) for sx in (-1, 1) for sy in (-1, 1) for sz in (-1, 1)]
            fs = [[0, 1, 3, 2], [4, 6, 7, 5], [0, 4, 5, 1], [2, 3, 7, 6], [0, 2, 6, 4], [1, 5, 7, 3]]
            self.add(mat, vs, fs, tone=tone)
            return
        vs = []
        for sx in (-1, 1):
            for sy in (-1, 1):
                for sz in (-1, 1):
                    vs.append(C + M @ V((sx * hx, sy * (hy - c), sz * (hz - c))))
                    vs.append(C + M @ V((sx * (hx - c), sy * hy, sz * (hz - c))))
                    vs.append(C + M @ V((sx * (hx - c), sy * (hy - c), sz * hz)))

        def k(sx, sy, sz, w):
            return (((sx > 0) * 4 + (sy > 0) * 2 + (sz > 0)) * 3) + w
        fs = []
        for s in (-1, 1):
            fs.append([k(s, -1, -1, 0), k(s, 1, -1, 0), k(s, 1, 1, 0), k(s, -1, 1, 0)])
            fs.append([k(-1, s, -1, 1), k(1, s, -1, 1), k(1, s, 1, 1), k(-1, s, 1, 1)])
            fs.append([k(-1, -1, s, 2), k(1, -1, s, 2), k(1, 1, s, 2), k(-1, 1, s, 2)])
        for a in (-1, 1):
            for b in (-1, 1):
                fs.append([k(a, b, -1, 0), k(a, b, 1, 0), k(a, b, 1, 1), k(a, b, -1, 1)])
                fs.append([k(a, -1, b, 0), k(a, 1, b, 0), k(a, 1, b, 2), k(a, -1, b, 2)])
                fs.append([k(-1, a, b, 1), k(1, a, b, 1), k(1, a, b, 2), k(-1, a, b, 2)])
        for sx in (-1, 1):
            for sy in (-1, 1):
                for sz in (-1, 1):
                    fs.append([k(sx, sy, sz, 0), k(sx, sy, sz, 1), k(sx, sy, sz, 2)])
        self.add(mat, vs, fs, tone=tone)

    def bx(self, mat, x0, y0, z0, x1, y1, z1, c=0.0, tone=1.0):
        self.box(mat, ((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2), (abs(x1 - x0), abs(y1 - y0), abs(z1 - z0)), c, tone=tone)

    # --- prisms and slabs -------------------------------------------------------------------
    def prism(self, mat, poly, e1, e2, origin, d0, d1, tone=1.0, inset=0.0, smooth=False):
        """A polygon in the plane (origin, e1, e2) pushed from depth d0 to d1 along e1 x e2;
        with inset > 0 the far face is the polygon shrunk by it (a chamfered or raised slab)."""
        if area(poly) < 0:
            poly = poly[::-1]
        if len(poly) < 3 or abs(area(poly)) < 1e-6:
            return
        e1, e2 = V(e1), V(e2)
        e3 = e1.cross(e2)
        o = V(origin)
        top = inset_poly(poly, inset) if inset > 0 else poly
        if top is None:
            top = poly
        n = len(poly)
        vs = [o + e1 * p[0] + e2 * p[1] + e3 * d0 for p in poly] + [o + e1 * p[0] + e2 * p[1] + e3 * d1 for p in top]
        fs = [list(range(n))[::-1], list(range(n, 2 * n))]
        for i in range(n):
            j = (i + 1) % n
            fs.append([i, j, n + j, n + i])
        self.add(mat, vs, fs, tone=tone, smooth=smooth)

    # --- sweeps ---------------------------------------------------------------------------
    def sweep(self, mat, profile, path, ref, smooth=False, tone=1.0, caps=True, closed=False):
        """A closed profile (u, v) carried along a polyline with true mitres. u runs along
        side = t x ref, v along side x t (for a wall moulding: ref = the wall's normal, u is up
        the wall, v out of it)."""
        path = [V(p) for p in path]
        if closed:
            path = path + [path[0]]
        ref = V(ref)
        segs = []
        for i in range(len(path) - 1):
            t = (path[i + 1] - path[i])
            if t.length < 1e-6:
                continue
            t.normalize()
            side = t.cross(ref)
            if side.length < 1e-6:
                side = t.cross(V((0, 0, 1)) if abs(t.z) < 0.9 else V((1, 0, 0)))
            side.normalize()
            up = side.cross(t)
            segs.append((path[i], path[i + 1], t, side, up))
        if not segs:
            return

        def plain(J, s):
            return [J + s[3] * u + s[4] * v for (u, v) in profile]

        def mitre(J, a, b):
            ta = a[2] + b[2]
            if ta.length < 1e-6:
                return plain(J, a)
            ta.normalize()
            out = []
            for (u, v) in profile:
                off = a[3] * u + a[4] * v
                lam = -off.dot(ta) / max(1e-6, a[2].dot(ta))
                out.append(J + off + a[2] * lam)
            return out
        ns = len(segs)
        if closed:
            rings = [mitre(segs[i][0], segs[i - 1], segs[i]) for i in range(ns)]
        else:
            rings = [plain(segs[0][0], segs[0])]
            rings += [mitre(segs[i][0], segs[i - 1], segs[i]) for i in range(1, ns)]
            rings.append(plain(segs[-1][1], segs[-1]))
        n = len(profile)
        nr = len(rings)
        vs = [p for r in rings for p in r]
        fs = []
        for k in range(nr if closed else nr - 1):
            k2 = (k + 1) % nr
            for i in range(n):
                j = (i + 1) % n
                fs.append([k * n + i, k * n + j, k2 * n + j, k2 * n + i])
        sm = [smooth] * len(fs)
        if caps and not closed:
            fs.append(list(range(n)))
            fs.append([(nr - 1) * n + i for i in range(n)][::-1])
            sm += [False, False]
        self.add(mat, vs, fs, tone=tone, smooth_faces=sm)

    def tube(self, mat, path, r, n=12, ref=(0, 0, 1), tone=1.0, caps=True):
        prof = [(r * math.cos(2 * math.pi * i / n), r * math.sin(2 * math.pi * i / n)) for i in range(n)]
        p0, p1 = V(path[0]), V(path[1])
        t = (p1 - p0).normalized()
        ref = V(ref)
        if abs(t.dot(ref.normalized())) > 0.95:
            ref = V((1, 0, 0)) if abs(t.x) < 0.9 else V((0, 1, 0))
        self.sweep(mat, prof, path, ref, smooth=True, tone=tone, caps=caps)

    def lathe(self, mat, prof, center, n=16, tone=1.0, smooth=True, rot=None):
        """Turned shape: prof is [(r, z), ...] bottom to top round the Z axis at center."""
        C = V(center)
        M = rot if rot is not None else Matrix.Identity(3)
        vs, fs, rows = [], [], []
        for (r, z) in prof:
            if r < 1e-5:
                rows.append([len(vs)])
                vs.append(C + M @ V((0, 0, z)))
            else:
                row = []
                for i in range(n):
                    a = 2 * math.pi * i / n
                    row.append(len(vs))
                    vs.append(C + M @ V((r * math.cos(a), r * math.sin(a), z)))
                rows.append(row)
        for a, b in zip(rows, rows[1:]):
            if len(a) == 1 and len(b) == 1:
                continue
            for i in range(n):
                j = (i + 1) % n
                if len(a) == 1:
                    fs.append([a[0], b[i], b[j]])
                elif len(b) == 1:
                    fs.append([a[i], a[j], b[0]])
                else:
                    fs.append([a[i], a[j], b[j], b[i]])
        caps = []
        if len(rows[0]) > 1:
            fs.append(rows[0][::-1])
            caps.append(len(fs) - 1)
        if len(rows[-1]) > 1:
            fs.append(rows[-1])
            caps.append(len(fs) - 1)
        sm = [smooth and (i not in caps) for i in range(len(fs))]
        self.add(mat, vs, fs, tone=tone, smooth_faces=sm)

    def torus(self, mat, center, R_, r, axis_rot, n=20, m=8, tone=1.0):
        C = V(center)
        vs, fs = [], []
        for i in range(n):
            a = 2 * math.pi * i / n
            for j in range(m):
                b = 2 * math.pi * j / m
                p = V(((R_ + r * math.cos(b)) * math.cos(a), (R_ + r * math.cos(b)) * math.sin(a), r * math.sin(b)))
                vs.append(C + axis_rot @ p)
        for i in range(n):
            for j in range(m):
                i2, j2 = (i + 1) % n, (j + 1) % m
                fs.append([i * m + j, i2 * m + j, i2 * m + j2, i * m + j2])
        self.add(mat, vs, fs, smooth=True, tone=tone)


def area(poly):
    s = 0.0
    for i in range(len(poly)):
        x0, y0 = poly[i]
        x1, y1 = poly[(i + 1) % len(poly)]
        s += x0 * y1 - x1 * y0
    return s / 2


def inset_poly(poly, k):
    """A convex CCW polygon shrunk by k (None if it collapses)."""
    n = len(poly)
    lines = []
    for i in range(n):
        x0, y0 = poly[i]
        x1, y1 = poly[(i + 1) % n]
        dx, dy = x1 - x0, y1 - y0
        ln = math.hypot(dx, dy)
        if ln < 1e-9:
            continue
        nx, ny = -dy / ln, dx / ln
        lines.append(((x0 + nx * k, y0 + ny * k), (dx / ln, dy / ln)))
    out = []
    m = len(lines)
    for i in range(m):
        (p, d), (q, e) = lines[i - 1], lines[i]
        den = d[0] * e[1] - d[1] * e[0]
        if abs(den) < 1e-9:
            out.append(q)
            continue
        t = ((q[0] - p[0]) * e[1] - (q[1] - p[1]) * e[0]) / den
        out.append((p[0] + d[0] * t, p[1] + d[1] * t))
    if area(out) <= 1e-7:
        return None
    return out


def clip(poly, a, b, c):
    """Keep the part of a polygon where a*x + b*y <= c."""
    out = []
    n = len(poly)
    for i in range(n):
        p, q = poly[i], poly[(i + 1) % n]
        fp, fq = a * p[0] + b * p[1] - c, a * q[0] + b * q[1] - c
        if fp <= 0:
            out.append(p)
        if (fp < 0) != (fq < 0) and abs(fp - fq) > 1e-12:
            t = fp / (fp - fq)
            out.append((p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t))
    return out


def rect(s0, z0, s1, z1):
    return [(s0, z0), (s1, z0), (s1, z1), (s0, z1)]


# =============================================================================================
# Walls: a face is a plane seen from the room; s along it (left to right as you face it), z up,
# d out into the room. Every layer (tiles, panels, rails, skirting) is laid in (s, z).
# =============================================================================================

class Face:
    def __init__(self, origin, normal, length, floor, openings=(), ceiling=None):
        self.o = V(origin)
        self.n = V(normal)
        self.a = self.n.cross(V((0, 0, 1)))
        self.len = length
        self.floor = floor          # [(s, z), ...]: the floor line along the face (rakes included)
        self.ops = list(openings)   # [(s0, s1, z0, z1)]
        self.ceiling = ceiling      # [(s, z), ...] the top line (None: TOP)

    def p(self, s, z, d=0.0):
        return self.o + self.a * s + V((0, 0, z)) + self.n * d

    def floor_z(self, s):
        return interp(self.floor, s)

    def slab(self, g, mat, poly, d0, d1, inset=0.0, tone=1.0):
        # a x Z is the face's inward normal: depths are negated so d grows into the room
        g.prism(mat, poly, self.a, V((0, 0, 1)), self.o, -d0, -d1, tone=tone, inset=inset)

    def run(self, g, mat, profile, line, lift=0.0, gap_ops=True, tone=1.0, smooth=False, pad=0.1):
        """A moulding along a polyline of the face (s, z), raised by `lift` (perpendicular),
        broken where an opening crosses it."""
        pieces = [offset_line(line, lift)]
        if gap_ops and self.ops:
            pieces = cut_line(pieces[0], self.ops, pad)
        for pc in pieces:
            if len(pc) >= 2:
                g.sweep(mat, profile, [self.p(s, z) for (s, z) in pc], self.n, smooth=smooth, tone=tone)

    def in_opening(self, poly, pad=0.0):
        cx = sum(p[0] for p in poly) / len(poly)
        cz = sum(p[1] for p in poly) / len(poly)
        for (s0, s1, z0, z1) in self.ops:
            if s0 - pad < cx < s1 + pad and z0 - pad < cz < z1 + pad:
                return True
        return False

    def grid(self, g, mat, w, h, gap, depth, lo_lift=0.0, hi_lift=0.0, bond=0.0, inset=0.004, tone_j=0.0,
             rng=None, s_range=None, lo_abs=None, hi_abs=None, clip_ops=True, depth_j=0.25):
        """Tiles, bricks or boards on a running grid, between the floor line + lo_lift (or lo_abs)
        and the floor line + hi_lift (or hi_abs), cut along rakes and under the ceiling line."""
        rng = rng or random.Random(7)
        s_a, s_b = s_range or (0.0, self.len)
        zmin = (min(z for _, z in self.floor) + lo_lift) if lo_abs is None else lo_abs
        zmax = (max(z for _, z in self.floor) + hi_lift) if hi_abs is None else hi_abs
        z = math.floor(zmin / h) * h if lo_abs is None else zmin
        row = int(round(z / h))
        while z < zmax:
            off = (row % 2) * bond * w
            s = s_a - off
            while s < s_b:
                poly = rect(max(s, s_a) + gap / 2, z + gap / 2, min(s + w, s_b) - gap / 2, z + h - gap / 2)
                if poly[1][0] - poly[0][0] > 0.01:
                    cs = (poly[0][0] + poly[1][0]) / 2
                    if lo_abs is None:
                        poly = clip_above(poly, self.floor, lo_lift, cs)
                    else:
                        poly = clip(poly, 0, -1, -lo_abs)
                    if poly and hi_abs is None:
                        poly = clip_below(poly, self.floor, hi_lift, cs)
                    elif poly:
                        poly = clip(poly, 0, 1, hi_abs)
                    if poly and self.ceiling:
                        poly = clip_below(poly, self.ceiling, 0.0, cs)
                    if poly and len(poly) >= 3 and area(poly) > 2e-4 and not (clip_ops and self.in_opening(poly, min(w, h) * 0.3)):
                        t = 1.0 + (rng.uniform(-tone_j, tone_j) if tone_j else 0)
                        dd = depth * (1 + rng.uniform(-depth_j, depth_j)) if tone_j else depth
                        self.slab(g, mat, poly, 0.0, dd, inset=inset if area(poly) > (inset * 6) ** 2 else 0, tone=t)
                s += w
            z += h
            row += 1


def interp(line, s):
    if s <= line[0][0]:
        return line[0][1]
    for (s0, z0), (s1, z1) in zip(line, line[1:]):
        if s0 <= s <= s1:
            return z0 if s1 - s0 < 1e-9 else z0 + (z1 - z0) * (s - s0) / (s1 - s0)
    return line[-1][1]


def offset_line(line, d):
    """A polyline in (s, z) moved by d perpendicular to it (up the wall), with mitres."""
    if abs(d) < 1e-9:
        return list(line)
    out = []
    n = len(line)
    for i in range(n):
        ns = []
        for j in (i - 1, i):
            if 0 <= j < n - 1:
                (s0, z0), (s1, z1) = line[j], line[j + 1]
                ln = math.hypot(s1 - s0, z1 - z0)
                ns.append((-(z1 - z0) / ln, (s1 - s0) / ln))
        nx = sum(v[0] for v in ns) / len(ns)
        nz = sum(v[1] for v in ns) / len(ns)
        k = math.hypot(nx, nz)
        nx, nz = nx / k, nz / k
        cosh = nx * ns[0][0] + nz * ns[0][1]
        out.append((line[i][0] + nx * d / cosh, line[i][1] + nz * d / cosh))
    return out


def cut_line(pts, ops, pad):
    """Pieces of a polyline (s, z) outside the openings (each widened by pad at the sides and
    reaching 0.3 below their sill)."""
    def inside(p):
        return any(s0 - pad < p[0] < s1 + pad and z0 - 0.3 < p[1] < z1 for (s0, s1, z0, z1) in ops)
    dense = []
    for a, b in zip(pts, pts[1:]):
        n = max(1, int(math.ceil(math.hypot(b[0] - a[0], b[1] - a[1]) / 0.02)))
        for k in range(n):
            dense.append((a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n))
    dense.append(pts[-1])
    runs, cur = [], []
    for p in dense:
        if inside(p):
            if len(cur) >= 2:
                runs.append(cur)
            cur = []
        else:
            cur.append(p)
    if len(cur) >= 2:
        runs.append(cur)
    return [collinear(r) for r in runs]


# =============================================================================================
# Profiles (u up the wall, v out of it), metres.
# =============================================================================================

def prof_skirting(h=0.16, d=0.018):
    return [(0, 0), (0, d), (h - 0.03, d), (h - 0.012, d - 0.008), (h, d - 0.01), (h, 0)]


def prof_skirting_cove(h=0.10, d=0.02):
    pts = [(0, 0), (0, d)]
    for i in range(1, 6):
        a = i / 6 * math.pi / 2
        pts.append((d - d * math.cos(a) + 0.002, d - d * math.sin(a) + 0.002))
    pts += [(h, 0.003), (h, 0)]
    return pts


def prof_dado(h=0.07, d=0.03):
    return [(0, 0), (0.005, 0.012), (0.018, d * 0.8), (0.035, d), (0.052, d * 0.8), (h - 0.005, 0.012), (h, 0)]


def prof_crash(h=0.20, d=0.035):
    return [(0, 0), (0.01, d - 0.008), (0.02, d), (h - 0.02, d), (h - 0.01, d - 0.008), (h, 0)]


def prof_cornice(h=0.30, d=0.26):
    """A ceiling cornice in (u toward the wall, v up) as swept round the room: from the
    ceiling down the ogee to the wall."""
    return [(0.0, 0.0), (-d, 0.0), (-d, -0.03), (-d * 0.86, -0.035), (-d * 0.8, -0.06), (-d * 0.62, -0.08),
            (-d * 0.5, -0.11), (-d * 0.42, -0.15), (-d * 0.3, -0.18), (-d * 0.2, -0.21), (-d * 0.14, -0.235),
            (-d * 0.1, -0.27), (-0.03, -h + 0.02), (-0.02, -h), (0.0, -h)]


def prof_cap(w=0.30, h=0.06):
    # a sloping wall's coping, symmetric about v = 0 (straddles the wall's top)
    return [(-w / 2, 0), (w / 2, 0), (w / 2, h - 0.012), (w / 2 - 0.012, h), (-w / 2 + 0.012, h), (-w / 2, h - 0.012)]


def prof_round(r, n=10):
    return [(r * math.cos(2 * math.pi * i / n), r * math.sin(2 * math.pi * i / n)) for i in range(n)]


def prof_mushroom(w=0.075, h=0.06):
    # a moulded wooden handrail, its section (u across, v up)
    return [(-w * 0.25, 0), (w * 0.25, 0), (w * 0.3, h * 0.25), (w * 0.5, h * 0.45), (w * 0.5, h * 0.7),
            (w * 0.38, h * 0.92), (w * 0.15, h), (-w * 0.15, h), (-w * 0.38, h * 0.92), (-w * 0.5, h * 0.7),
            (-w * 0.5, h * 0.45), (-w * 0.3, h * 0.25)]


def prof_rect(w, h, c=0.0):
    if c <= 0:
        return [(-w / 2, 0), (w / 2, 0), (w / 2, h), (-w / 2, h)]
    return [(-w / 2 + c, 0), (w / 2 - c, 0), (w / 2, c), (w / 2, h - c), (w / 2 - c, h), (-w / 2 + c, h), (-w / 2, h - c), (-w / 2, c)]


def prof_architrave(w=0.10, d=0.025):
    return [(0, 0), (0, d * 0.7), (0.012, d), (0.03, d), (0.045, d * 0.75), (0.06, d * 0.8), (w - 0.012, d * 0.55),
            (w, d * 0.35), (w, 0)]


# =============================================================================================
# The cage's faces, floor lines and openings.
# =============================================================================================

class Cage:
    def __init__(self, v):
        self.v = v
        well = v.get("well", 0.0)   # open well width (0: a wall between the flights)
        self.well = well
        half = 0.15 if well <= 0 else well / 2
        self.x2 = W / 2 - half       # flight 2 (the upper) is x 0 .. x2
        self.x1 = W / 2 + half       # flight 1 (the lower) is x1 .. W
        self.win = v.get("window", (W / 2 - 1.1, W / 2 + 1.1, 2.75, 6.4))

    def faces(self):
        right = Face((W, 0, 0), (-1, 0, 0), L, [(0, 0), (BAND, 0), (BAND + (H / 2) / R * G, H / 2), (L, H / 2)])
        left = Face((0, L, 0), (1, 0, 0), L, [(0, H / 2), (L - LF, H / 2), (L - LF + (H / 2) / R * G, H), (L, H)])
        left.lower = [(L - LF, 0), (L, 0)]
        wx0, wx1, wz0, wz1 = self.win
        back = Face((W, L, 0), (0, -1, 0), W, [(0, H / 2), (W, H / 2)], openings=[(W - wx1, W - wx0, wz0, wz1)])
        dx0, dx1 = W / 2 - DOOR_W / 2, W / 2 + DOOR_W / 2
        front = Face((0, 0, 0), (0, 1, 0), W, [(0, 0), (W, 0)], openings=[(dx0, dx1, 0, DOOR_H), (dx0, dx1, H, H + DOOR_H)])
        front.upper = [(0, H), (W, H)]
        out = {"right": right, "left": left, "back": back, "front": front}
        if self.well <= 0:
            # the wall between the flights, both faces, under its raking top
            out["well2"] = Face((self.x2, 0, 0), (-1, 0, 0), L, [(BAND, 0), (LF, 0)], ceiling=[(BAND, H + 1.0), (LF, H / 2 + 1.0)])
            out["well1"] = Face((self.x1, L, 0), (1, 0, 0), L, [(L - LF, 0), (L - BAND, 0)], ceiling=[(L - LF, H / 2 + 1.0), (L - BAND, H + 1.0)])
        return out


def flight_line_y(y, flight):
    """Inner-corner height of a flight above y."""
    if flight == 1:
        return max(0.0, min(H / 2, (y - BAND) * R / G))
    return max(H / 2, min(H, H / 2 + (LF - y) * R / G))


# =============================================================================================
# Building blocks of the stair itself.
# =============================================================================================

def build_flights(g, cage, v):
    st = v["steps"]
    nos = st.get("nosing", 0.03)
    tread_t = st.get("tread_t", 0.045)
    ch = st.get("chamfer", 0.008)
    mat_t, mat_r, mat_body = st["tread"], st["riser"], st.get("body", "concrete")
    waist = st.get("waist", 0.2) / math.cos(PITCH)
    for f, (xa, xb) in ((1, (cage.x1, W)), (2, (0.0, cage.x2))):
        dirn = 1 if f == 1 else -1
        zb = 0.0 if f == 1 else H / 2
        for k in range(N):
            y_r = BAND + k * G if f == 1 else LF - k * G
            z0 = zb + k * R
            z1 = z0 + R
            if k == N - 1:
                # the last riser is the landing's (or the upper band's) nosed edge
                ya, yb = sorted((y_r, y_r + dirn * 0.25))
                g.bx(mat_r, xa, ya, z0, xb, yb, z1 - tread_t)
                ya2, yb2 = sorted((y_r - dirn * nos, y_r + dirn * 0.30))
                g.bx(st.get("landing_edge", mat_t), xa, ya2, z1 - tread_t, xb, yb2, z1 + 0.001, c=ch)
                continue
            ya, yb = sorted((y_r - dirn * nos, y_r + dirn * G))
            g.bx(mat_t, xa + 0.002, ya, z1 - tread_t, xb - 0.002, yb, z1, c=ch)
            ra, rb = sorted((y_r, y_r + dirn * 0.03))
            g.bx(mat_r, xa + 0.004, ra, z0 - 0.01, xb - 0.004, rb, z1 - tread_t, c=0.002)
            if st.get("strip"):
                # a nosing insert: a plate with ridges at the tread's front
                sa, sb = sorted((y_r - dirn * nos + dirn * 0.008, y_r - dirn * nos + dirn * 0.065))
                g.bx(st["strip"], xa + 0.07, sa, z1 - 0.002, xb - 0.07, sb, z1 + 0.003, c=0.0015)
                for q in (0.022, 0.038, 0.054):
                    yq = y_r - dirn * nos + dirn * q
                    g.bx(st["strip"], xa + 0.07, yq - 0.003, z1 + 0.003, xb - 0.07, yq + 0.003, z1 + 0.006, c=0.001)
        # the flight's body: a waist slab with a raking soffit parallel to the pitch
        poly = []
        for k in range(N - 1):
            # the body's risers sit 12 mm behind the riser boards (coplanar faces shade black)
            if f == 1:
                y0, y1 = BAND + k * G + 0.012, BAND + (k + 1) * G + 0.012
            else:
                y0, y1 = LF - k * G - 0.012, LF - (k + 1) * G - 0.012
            zt = zb + (k + 1) * R - 0.03
            poly += [(y0, zt), (y1, zt)]
        if f == 1:
            y_ground = BAND + waist / (R / G)
            poly = [(BAND, 0.0)] + poly + [(LF, H / 2 - SLAB), (y_ground, 0.0)]
        else:
            poly = poly + [(BAND, H - SLAB), (LF, H / 2 - SLAB)]
        g.prism(mat_body, poly, (0, 1, 0), (0, 0, 1), (xa + 0.01, 0, 0), 0, xb - xa - 0.02)
    # landing and the upper band
    g.bx(st.get("landing", mat_t), 0, LF, H / 2 - SLAB, W, L, H / 2, c=0.01)
    g.bx(st.get("landing", mat_t), 0, -0.01, H - SLAB, W, BAND, H, c=0.01)


def build_strings(g, cage, v):
    """Open well: a string board along each flight's inner edge, its top above the nosings and
    its foot below the soffit, with a moulded edge; fascias on the landing's and band's edges."""
    st = v["strings"]
    mat = st["mat"]
    waist = v["steps"].get("waist", 0.2) / math.cos(PITCH)
    above, below = 0.07, 0.06
    ya, yb = BAND - 0.03, LF + 0.03
    for flight in (1, 2):
        if flight == 1:
            top = lambda y: nosing1(y) + above
            bot = lambda y: flight_line_y(y, 1) - waist - below
            x = cage.x1 - 0.05
            y_foot = BAND + (waist + below) / (R / G)
            poly = [(ya, top(ya)), (yb, top(yb)), (yb, bot(yb)), (y_foot, 0.0), (ya, 0.0)]
        else:
            top = lambda y: nosing2(y) + above
            bot = lambda y: flight_line_y(y, 2) - waist - below
            x = cage.x2 - 0.01
            poly = [(ya, top(ya)), (yb, top(yb)), (yb, bot(yb)), (ya, bot(ya))]
        g.prism(mat, poly, (0, 1, 0), (0, 0, 1), (x, 0, 0), 0, 0.06)
        if st.get("bead"):
            g.sweep(st["bead"], prof_rect(0.085, 0.03, 0.008), [V((x + 0.03, ya, top(ya))), V((x + 0.03, yb, top(yb)))], (0, 0, 1))
    # fascias over the well: the landing's edge and the upper band's edge
    g.bx(mat, cage.x2 - 0.01, LF - 0.04, H / 2 - SLAB - 0.08, cage.x1 + 0.01, LF + 0.02, H / 2 + 0.07, c=0.01)
    g.bx(mat, cage.x2 - 0.01, BAND - 0.02, H - SLAB - 0.08, W, BAND + 0.04, H + 0.07, c=0.01)
    if st.get("bead"):
        g.sweep(st["bead"], prof_rect(0.085, 0.03, 0.008), [V((cage.x2, LF - 0.01, H / 2 + 0.07)), V((cage.x1, LF - 0.01, H / 2 + 0.07))], (0, 0, 1))
        g.sweep(st["bead"], prof_rect(0.085, 0.03, 0.008), [V((cage.x2, BAND + 0.01, H + 0.07)), V((W, BAND + 0.01, H + 0.07))], (0, 0, 1))


def build_well_wall(g, cage, v):
    """No open well: the wall between the flights, rising to a raking parapet with a coping."""
    ww = v["wellwall"]
    x2, x1 = cage.x2, cage.x1
    poly = [(BAND, 0), (LF, 0), (LF, H / 2 + 1.0), (BAND, H + 1.0)]
    g.prism(ww["mat"], poly, (0, 1, 0), (0, 0, 1), (x2, 0, 0), 0, x1 - x2)
    if ww.get("cap"):
        g.sweep(ww["cap"], prof_cap(x1 - x2 + 0.07, 0.07), [V((W / 2, BAND - 0.035, H + 1.0)), V((W / 2, LF + 0.035, H / 2 + 1.0))], (0, 0, 1))
    if ww.get("nose"):
        g.box(ww["nose"], (W / 2, BAND - 0.015, (H + 1.0) / 2), (x1 - x2 + 0.05, 0.06, H + 1.0), c=0.02)


# =============================================================================================
# Balustrades and handrails.
# =============================================================================================

def rail_path(cage, height=0.9):
    """The handrail over the well: up flight 1, across the well at the landing, up flight 2,
    then along the upper band's edge over flight 1."""
    xa = cage.x1 - 0.02
    xb = cage.x2 + 0.02
    yl = LF + 0.07
    return [V((xa, BAND - 0.35, R + height - 0.12)), V((xa, BAND, nosing1(BAND) + height)), V((xa, LF, nosing1(LF) + height)),
            V((xa, yl, nosing1(LF) + height)), V((xb, yl, nosing1(LF) + height)), V((xb, LF - 0.1, nosing2(LF - 0.1) + height)),
            V((xb, BAND - 0.03, nosing2(BAND) + height)), V((W - 0.04, BAND - 0.03, nosing2(BAND) + height))]


def build_balustrade(g, cage, v):
    b = v["balustrade"]
    hgt = b.get("height", 0.95)
    if cage.well > 0:
        path = rail_path(cage, hgt)
    else:
        # closed: the parapet does the work; a guard only along the upper band's edge over flight 1
        path = [V((cage.x1 + 0.02, BAND + 0.01, H + hgt)), V((W - 0.04, BAND + 0.01, H + hgt))]
        g.bx(v["wellwall"]["mat"], cage.x1 - 0.02, BAND - 0.02, H - SLAB - 0.3, W, BAND + 0.12, H + 0.12, c=0.01)
    rail_mat = b["rail"]
    prof = {"mushroom": prof_mushroom(0.072, 0.062), "flat": prof_rect(0.05, 0.014, 0.003)}.get(b.get("profile"), prof_round(b.get("r", 0.022), 14))
    sweep_rail(g, rail_mat, prof, path, smooth=b.get("profile") != "flat")
    kind = b["kind"]
    broken = b.get("broken")
    rng = random.Random(9)
    for si, (p0, p1) in enumerate(zip(path, path[1:])):
        dv = p1 - p0
        ln = dv.length
        if ln < 0.3:
            continue
        flat = abs(dv.z) < 1e-3
        posts = kind in ("posts_infill", "glass")
        spacing = (1.1 if flat else G * 3) if posts else (0.12 if flat else G / 2)
        nb = max(1, int(round(ln / spacing)))
        for i in range(nb + (1 if posts else 0)):
            t = i / nb if posts else (i + 0.5) / nb
            p = p0 + dv * t
            base = floor_under(cage, p)
            top = p.z - 0.03
            if broken and si in (3, 4, 5) and rng.random() < 0.6:
                continue
            if kind == "balusters":
                g.lathe(b["mat"], baluster_profile(top - base), (p.x, p.y, base), n=10)
            elif kind == "bars":
                g.box(b["mat"], (p.x, p.y, (base + top) / 2), (0.016, 0.016, top - base))
                if i % 2 == 0:
                    for zc in (base + 0.14, top - 0.2):
                        g.box(b["mat"], (p.x, p.y, zc), (0.03, 0.03, 0.022), c=0.004)
            elif kind == "rods":
                g.tube(b["mat"], [(p.x, p.y, base), (p.x, p.y, top)], 0.009, n=8)
            elif posts:
                g.box(b["post"], (p.x, p.y, (base + top) / 2), (0.05, 0.05, top - base), c=0.006)
                g.box(b["post"], (p.x, p.y, base + 0.01), (0.12, 0.12, 0.02), c=0.004)
        if kind == "glass":
            glass_band(g, b, cage, p0, p1)
        if kind == "posts_infill":
            for k in (0.33, 0.66):
                q0 = V((p0.x, p0.y, floor_under(cage, p0) + (p0.z - floor_under(cage, p0)) * k))
                q1 = V((p1.x, p1.y, floor_under(cage, p1) + (p1.z - floor_under(cage, p1)) * k))
                sweep_rail(g, b["rail"], prof_round(0.017, 10), [q0, q1], smooth=True)
        if kind in ("bars", "rods", "balusters"):
            lo0 = V((p0.x, p0.y, floor_under(cage, p0) + 0.04))
            lo1 = V((p1.x, p1.y, floor_under(cage, p1) + 0.04))
            sweep_rail(g, b["mat"], prof_rect(0.03, 0.014, 0.003), [lo0, lo1])
        if kind == "bars":
            sweep_rail(g, b["mat"], prof_rect(0.026, 0.012), [p0 - V((0, 0, 0.12)), p1 - V((0, 0, 0.12))])
            nsc = max(1, int(ln / 0.24))
            for i in range(nsc):
                c = p0 + dv * ((i + 0.5) / nsc) - V((0, 0, 0.075))
                g.torus(b["mat"], c, 0.045, 0.006, frame_rot(dv), n=14, m=5)
    if b.get("newel") and cage.well > 0:
        g.lathe(b["newel"], newel_profile(hgt + 0.15), (cage.x1 - 0.02, BAND - 0.35, 0.0), n=12)
        g.lathe(b["newel"], newel_profile(hgt + 0.15), (cage.x2 + 0.02, BAND + 0.01, H + 0.07), n=12)
    if b.get("wall_rail"):
        wall_rails(g, cage, v)


def floor_under(cage, p):
    """What a baluster stands on under a point of the rail: the string's top or the edge."""
    if p.y <= BAND + 0.02:
        return H + 0.07 if p.z > H else 0.0
    if p.y >= LF:
        return H / 2 + 0.07
    if p.x > W / 2:
        return nosing1(p.y) + 0.07
    return nosing2(p.y) + 0.07


def baluster_profile(h):
    k = h / 0.85
    pts = [(0.022, 0), (0.022, 0.05 * k), (0.016, 0.06 * k), (0.012, 0.09 * k), (0.026, 0.2 * k), (0.028, 0.26 * k),
           (0.02, 0.34 * k), (0.011, 0.42 * k), (0.011, 0.62 * k), (0.018, 0.68 * k), (0.012, 0.74 * k), (0.012, 0.79 * k),
           (0.02, 0.8 * k), (0.02, h), (0.0, h)]
    return [(0.0, 0)] + pts


def newel_profile(h):
    return [(0, 0), (0.07, 0), (0.07, 0.08), (0.055, 0.1), (0.055, h - 0.22), (0.07, h - 0.2), (0.07, h - 0.14),
            (0.05, h - 0.12), (0.04, h - 0.1), (0.055, h - 0.06), (0.045, h - 0.02), (0.02, h), (0, h + 0.01)]


def frame_rot(d):
    """A rotation whose Z is perpendicular to the rail and horizontal (a scroll stands in the rail's plane)."""
    t = d.normalized()
    side = t.cross(V((0, 0, 1)))
    if side.length < 1e-6:
        side = V((1, 0, 0))
    side.normalize()
    up = side.cross(t)
    return Matrix((t, up, side)).transposed()


def sweep_rail(g, mat, prof, path, smooth=False):
    # rails: u across (horizontal, perpendicular), v up; ref = Z keeps u horizontal on rakes
    g.sweep(mat, [(u, v - 0.03) for (u, v) in prof], path, (0, 0, 1), smooth=smooth)


def glass_band(g, b, cage, p0, p1):
    dv = p1 - p0
    if dv.length < 0.2:
        return
    lo0 = floor_under(cage, p0) + 0.1
    lo1 = floor_under(cage, p1) + 0.1
    t = dv.normalized()
    side = t.cross(V((0, 0, 1)))
    if side.length < 1e-6:
        return
    side.normalize()
    # quad slab: four corners, thickness 12 mm
    a0 = V((p0.x, p0.y, lo0))
    a1 = V((p1.x, p1.y, lo1))
    b0 = p0 - V((0, 0, 0.08))
    b1 = p1 - V((0, 0, 0.08))
    e = side * 0.006
    vs = [a0 - e, a1 - e, b1 - e, b0 - e, a0 + e, a1 + e, b1 + e, b0 + e]
    fs = [[0, 1, 2, 3], [7, 6, 5, 4], [0, 4, 5, 1], [1, 5, 6, 2], [2, 6, 7, 3], [3, 7, 4, 0]]
    g.add("glass", vs, fs)


def wall_rails(g, cage, v):
    """Handrails on brackets along the walls of each flight."""
    mat = v["balustrade"]["wall_rail"]
    hgt = 0.9
    off = 0.075
    lines = []
    xs1 = [(W - off, W)] + ([(cage.x1 + off, cage.x1)] if cage.well <= 0 else [])
    xs2 = [(off, 0.0)] + ([(cage.x2 - off, cage.x2)] if cage.well <= 0 else [])
    for x, wx in xs1:
        lines.append((wx, [V((x, BAND - 0.3, nosing1(BAND) + hgt)), V((x, BAND, nosing1(BAND) + hgt)), V((x, LF, nosing1(LF) + hgt)),
                           V((x, LF + 0.3, nosing1(LF) + hgt))]))
    for x, wx in xs2:
        lines.append((wx, [V((x, LF + 0.3, nosing2(LF) + hgt)), V((x, LF, nosing2(LF) + hgt)), V((x, BAND, nosing2(BAND) + hgt)),
                           V((x, BAND - 0.3, nosing2(BAND) + hgt))]))
    for wx, pts in lines:
        sweep_rail(g, mat, prof_round(0.021, 12), pts, smooth=True)
        p0, p1 = pts[1], pts[2]
        for i in range(4):
            p = p0.lerp(p1, (i + 0.5) / 4) - V((0, 0, 0.03))
            g.tube(mat, [(p.x, p.y, p.z), (p.x, p.y, p.z - 0.06), (wx, p.y, p.z - 0.06)], 0.008, n=8)
            sgn = 1 if wx < p.x else -1
            g.lathe(mat, [(0, 0), (0.032, 0), (0.032, 0.012), (0, 0.014)], (wx, p.y, p.z - 0.06), n=12,
                    rot=Matrix.Rotation(sgn * math.pi / 2, 3, 'Y'))
        for end in (pts[0], pts[-1]):
            g.tube(mat, [(end.x, end.y, end.z - 0.03), (wx, end.y, end.z - 0.03)], 0.021, n=12)


# =============================================================================================
# Walls, windows, doors, ceiling.
# =============================================================================================

def build_shell(g, cage, v):
    """The structural shell: walls behind the faces, floor, roof, door and window holes, what
    lies beyond them."""
    m = "shell"
    t = 0.3
    wx0, wx1, wz0, wz1 = cage.win
    g.bx(m, -t, -t, 0, 0, L + 0.4, TOP + 0.3)
    g.bx(m, W, -t, 0, W + t, L + 0.4, TOP + 0.3)
    dx0, dx1 = W / 2 - DOOR_W / 2, W / 2 + DOOR_W / 2
    g.bx(m, 0, -t, 0, dx0, 0, TOP)
    g.bx(m, dx1, -t, 0, W, 0, TOP)
    g.bx(m, dx0, -t, DOOR_H, dx1, 0, H)
    g.bx(m, dx0, -t, H + DOOR_H, dx1, 0, TOP)
    g.bx(m, 0, L, 0, wx0, L + 0.4, TOP)
    g.bx(m, wx1, L, 0, W, L + 0.4, TOP)
    g.bx(m, wx0, L, 0, wx1, L + 0.4, wz0)
    g.bx(m, wx0, L, wz1, wx1, L + 0.4, TOP)
    g.bx(v.get("floor_mat", "floor"), -0.5, -0.5, -0.3, W + 0.5, L + 0.5, 0)
    g.bx(m, -0.3, -0.3, TOP, W + 0.3, L + 0.4, TOP + 0.3)
    g.bx("dark", dx0 - 1, -3, -0.01, dx1 + 1, -t, 3)
    g.bx("dark", dx0 - 1, -3, H - 0.01, dx1 + 1, -t, H + 3)
    g.bx("outside", -12, L + 15, 0, W + 12, L + 16, 7.5)
    g.bx("outside", -12, L + 0.4, -0.3, W + 12, L + 16, 0)
    # the space under the landing is shut off (the nook under flight 2 stays open)
    g.bx(m, 0, LF + 0.02, 0, W, LF + 0.1, H / 2 - SLAB)


def build_window(g, cage, v):
    w = v["win"]
    wx0, wx1, wz0, wz1 = cage.win
    depth = 0.4
    frame = w.get("mat", "iron")
    yf = L + w.get("set", 0.15)          # the frame's plane, set back in the reveal
    # reveal lining and sill
    if w.get("sill"):
        g.bx(w["sill"], wx0 - 0.06, L - 0.06, wz0 - 0.06, wx1 + 0.06, yf + 0.02, wz0, c=0.012)
    if w.get("arch"):
        pass
    # frame
    fw = w.get("frame", 0.06)
    g.bx(frame, wx0, yf, wz0, wx0 + fw, yf + 0.06, wz1, c=0.004)
    g.bx(frame, wx1 - fw, yf, wz0, wx1, yf + 0.06, wz1, c=0.004)
    g.bx(frame, wx0, yf, wz0, wx1, yf + 0.06, wz0 + fw, c=0.004)
    g.bx(frame, wx0, yf, wz1 - fw, wx1, yf + 0.06, wz1, c=0.004)
    cols, rows = w.get("grid", (3, 6))
    bar = w.get("bar", 0.025)
    for i in range(1, cols):
        x = wx0 + (wx1 - wx0) * i / cols
        g.bx(frame, x - bar / 2, yf + 0.005, wz0, x + bar / 2, yf + 0.05, wz1, c=0.003)
    trans = w.get("transoms")
    zs = trans if trans else [wz0 + (wz1 - wz0) * j / rows for j in range(1, rows)]
    for z in zs:
        thick = bar * (2.2 if trans else 1.0)
        g.bx(frame, wx0, yf + 0.005, z - thick / 2, wx1, yf + 0.05, z + thick / 2, c=0.003)
    if w.get("fins"):
        # concrete fins in front of the glass (brutalist)
        for i in range(w["fins"] + 1):
            x = wx0 + (wx1 - wx0) * i / w["fins"]
            g.bx("concrete", x - 0.05, L + 0.25, wz0 - 0.2, x + 0.05, L + 0.9, wz1 + 0.2, c=0.01)
    if w.get("broken"):
        # a few panes gone, the rest cracked: glass only in some cells
        rng = random.Random(3)
        for i in range(cols):
            for j in range(rows):
                if rng.random() < 0.55:
                    x0 = wx0 + (wx1 - wx0) * i / cols
                    x1 = wx0 + (wx1 - wx0) * (i + 1) / cols
                    z0 = wz0 + (wz1 - wz0) * j / rows
                    z1 = wz0 + (wz1 - wz0) * (j + 1) / rows
                    g.bx("glass", x0, yf + 0.03, z0, x1, yf + 0.034, z1)
    else:
        g.bx("glass", wx0, yf + 0.03, wz0, wx1, yf + 0.034, wz1)
    if w.get("boards"):
        # planks nailed across the inside of the reveal, light coming between them
        rng = random.Random(11)
        z = wz0 + 0.3
        while z < wz1 - 0.3:
            ang = rng.uniform(-0.12, 0.12)
            rot = Matrix.Rotation(ang, 3, 'Y')
            g.box("wood", ((wx0 + wx1) / 2 + rng.uniform(-0.08, 0.08), L - 0.04, z), (wx1 - wx0 + 0.5, 0.03, rng.uniform(0.15, 0.22)), c=0.006, rot=rot, tone=rng.uniform(0.75, 1.2))
            z += rng.uniform(0.32, 0.5)
        for zz in (wz0 + 0.8, wz1 - 0.9):
            g.box("wood", ((wx0 + wx1) / 2, L - 0.075, zz), (wx1 - wx0 + 0.6, 0.035, 0.19), c=0.006, rot=Matrix.Rotation(0.7, 3, 'Y'), tone=0.9)


def build_door(g, x0, z0, v, open_amt=0.25, face_y=0.0):
    d = v["door"]
    x1 = x0 + DOOR_W
    # lining and architrave round the opening, seen from the stair
    if d.get("architrave"):
        path = [V((x0, face_y, z0)), V((x0, face_y, z0 + DOOR_H)), V((x1, face_y, z0 + DOOR_H)), V((x1, face_y, z0))]
        g.sweep(d["architrave"], prof_architrave(d.get("arch_w", 0.1), 0.025), path, (0, 1, 0))
        if d.get("pediment"):
            g.bx(d["architrave"], x0 - 0.16, face_y, z0 + DOOR_H + 0.1, x1 + 0.16, face_y + 0.06, z0 + DOOR_H + 0.16, c=0.01)
            g.sweep(d["architrave"], prof_rect(0.06, 0.035, 0.008), [V((x0 - 0.18, face_y + 0.06, z0 + DOOR_H + 0.16)), V((x1 + 0.18, face_y + 0.06, z0 + DOOR_H + 0.16))], (0, 0, 1))
    if d.get("frame"):
        g.bx(d["frame"], x0 - 0.05, face_y - 0.01, z0, x0, face_y + 0.03, z0 + DOOR_H + 0.05, c=0.006)
        g.bx(d["frame"], x1, face_y - 0.01, z0, x1 + 0.05, face_y + 0.03, z0 + DOOR_H + 0.05, c=0.006)
        g.bx(d["frame"], x0 - 0.05, face_y - 0.01, z0 + DOOR_H, x1 + 0.05, face_y + 0.03, z0 + DOOR_H + 0.05, c=0.006)
    # the leaf, hinged on the left, swung into the stair by open_amt
    ang = open_amt * math.pi / 2
    rot = Matrix.Rotation(ang, 3, 'Z')
    hinge = V((x0 + 0.02, face_y - 0.15, z0))
    lw = DOOR_W - 0.04
    leaf_c = hinge + rot @ V((lw / 2, 0.02, DOOR_H / 2 - 0.005))
    g.box(d["leaf"], leaf_c, (lw, 0.045, DOOR_H - 0.01), c=0.006, rot=rot)
    style = d.get("style", "flush")
    fy = 0.045 / 2 + 0.003
    if style == "panel":
        for (a, b, c_, e) in ((0.12, lw - 0.12, 0.15, 0.95), (0.12, lw - 0.12, 1.12, DOOR_H - 0.15)):
            for sgn in (1,):
                poly = rect(a - lw / 2, c_ - DOOR_H / 2, b - lw / 2, e - DOOR_H / 2)
                g.prism(d["leaf"], poly, rot @ V((1, 0, 0)), V((0, 0, 1)), leaf_c + rot @ V((0, fy, 0)), 0, -0.012, inset=0.03)
    elif style == "fire":
        # vision panel (wired glass) and a push bar
        g.box("iron", leaf_c + rot @ V((0.0, fy, 0.35)), (0.34, 0.012, 0.62), c=0.004, rot=rot)
        g.box("glass", leaf_c + rot @ V((0.0, fy + 0.004, 0.35)), (0.28, 0.006, 0.56), rot=rot)
        g.box("steel", leaf_c + rot @ V((0.0, fy + 0.06, -0.12)), (lw - 0.2, 0.035, 0.05), c=0.008, rot=rot)
        for sx in (-1, 1):
            g.box("steel", leaf_c + rot @ V((sx * (lw / 2 - 0.12), fy + 0.03, -0.12)), (0.06, 0.06, 0.12), c=0.008, rot=rot)
        g.box("steel", leaf_c + rot @ V((0, fy, -DOOR_H / 2 + 0.15)), (lw - 0.02, 0.004, 0.25), rot=rot)
        # the closer arm on top
        g.box("iron", hinge + rot @ V((0.3, 0.06, DOOR_H - 0.1)), (0.3, 0.06, 0.07), c=0.01, rot=rot)
    elif style == "glazed":
        poly = rect(-lw / 2 + 0.1, -0.1, lw / 2 - 0.1, DOOR_H / 2 - 0.12)
        g.box("glass", leaf_c + rot @ V((0, 0.0, 0.43)), (lw - 0.2, 0.05, 0.86), rot=rot)
        g.box(d["leaf"], leaf_c + rot @ V((0.0, fy, -0.02)), (lw - 0.18, 0.012, 0.06), c=0.004, rot=rot)
    # handle
    g.box("steel", leaf_c + rot @ V((lw / 2 - 0.08, fy + 0.04, -0.1)), (0.13, 0.02, 0.02), c=0.004, rot=rot)
    g.box("steel", leaf_c + rot @ V((lw / 2 - 0.03, fy + 0.02, -0.1)), (0.03, 0.04, 0.16), c=0.006, rot=rot)


def build_ceiling(g, cage, v):
    c = v["ceiling"]
    kind = c["kind"]
    if kind == "beams":
        for i in range(1, 4):
            y = L * i / 4
            g.bx(c["mat"], -0.01, y - 0.15, TOP - 0.4, W + 0.01, y + 0.15, TOP, c=0.02)
    elif kind == "coffers":
        nx, ny = 3, 4
        for i in range(nx + 1):
            x = W * i / nx
            g.bx(c["mat"], x - 0.09, 0, TOP - 0.25, x + 0.09, L, TOP, c=0.012)
        for j in range(ny + 1):
            y = L * j / ny
            g.bx(c["mat"], 0, y - 0.09, TOP - 0.25, W, y + 0.09, TOP, c=0.012)
    elif kind == "grid":
        # a suspended ceiling of 600 tiles in a T-bar grid; LED panels lit
        zc = TOP - 0.35
        tile = 0.6
        rng = random.Random(5)
        nx, ny = int(W / tile), int(L / tile) + 1
        for i in range(nx):
            for j in range(ny):
                x0, y0 = i * tile, j * tile
                if y0 >= L:
                    continue
                y1 = min(L, y0 + tile)
                lit = (i % 3 == 1 and j % 4 == 2)
                if c.get("missing") and rng.random() < 0.18:
                    continue
                drop = (rng.random() < 0.08) if c.get("missing") else False
                if lit:
                    g.bx("emit", x0 + 0.02, y0 + 0.02, zc - 0.01, x0 + tile - 0.02, y1 - 0.02, zc + 0.01)
                else:
                    g.bx(c["mat"], x0 + 0.012, y0 + 0.012, zc - 0.002, x0 + tile - 0.012, y1 - 0.012, zc + 0.012, c=0.004,
                         tone=1 + rng.uniform(-0.05, 0.05))
        for i in range(nx + 1):
            g.bx("steel", i * tile - 0.012, 0, zc - 0.01, i * tile + 0.012, L, zc + 0.005)
        for j in range(ny + 1):
            g.bx("steel", 0, j * tile - 0.012, zc - 0.01, W, j * tile + 0.012, zc + 0.005)
    elif kind == "skylight":
        # a lantern in the roof over the well
        sx0, sx1, sy0, sy1 = 1.2, W - 1.2, 2.6, L - 2.2
        g.bx(c["mat"], -0.01, -0.01, TOP - 0.2, W + 0.01, sy0, TOP)
        g.bx(c["mat"], -0.01, sy1, TOP - 0.2, W + 0.01, L + 0.01, TOP)
        g.bx(c["mat"], -0.01, sy0, TOP - 0.2, sx0, sy1, TOP)
        g.bx(c["mat"], sx1, sy0, TOP - 0.2, W + 0.01, sy1, TOP)
        g.bx("glass", sx0, sy0, TOP + 0.6, sx1, sy1, TOP + 0.62)
        for i in range(7):
            x = sx0 + (sx1 - sx0) * i / 6
            g.bx("iron", x - 0.02, sy0, TOP + 0.5, x + 0.02, sy1, TOP + 0.6)
        for j in range(5):
            y = sy0 + (sy1 - sy0) * j / 4
            g.bx("iron", sx0, y - 0.02, TOP + 0.52, sx1, y + 0.02, TOP + 0.6)
        # the upwell's lining
        for (a, b) in ((sy0, sy0 + 0.02), (sy1 - 0.02, sy1)):
            g.bx(c["mat"], sx0, a, TOP, sx1, b, TOP + 0.6)
        for (a, b) in ((sx0, sx0 + 0.02), (sx1 - 0.02, sx1)):
            g.bx(c["mat"], a, sy0, TOP, b, sy1, TOP + 0.6)
    # under the upper band's slab: a cornice or a plain edge
    if c.get("band_beam"):
        g.bx(c["band_beam"], cage.x2 if cage.well > 0 else cage.x1, BAND - 0.25, H - SLAB - 0.25, W, BAND + 0.02, H - SLAB + 0.01, c=0.015)


# =============================================================================================
# Wall dressing: the stack of layers on every face.
# =============================================================================================

def dress_walls(g, cage, v):
    fc = cage.faces()
    wl = v["walls"]
    rng = random.Random(21)
    for name, f in fc.items():
        if name.startswith("well"):
            continue
        lines = [f.floor]
        if name == "left":
            lines.append(f.lower)
        if name == "front":
            lines.append(f.upper)
        for line in lines:
            lf = Face(f.o, f.n, f.len, line, f.ops)
            lower = wl.get("lower")
            top = wl.get("lower_h", 1.1)
            if lower == "tiles":
                lf.grid(g, wl.get("tile_mat", "tile"), wl.get("tile_w", 0.15), wl.get("tile_h", 0.15), 0.003, 0.008,
                        wl.get("skirt_h", 0.1) - 0.02, top, bond=wl.get("tile_bond", 0.0), inset=0.004, tone_j=0.04, rng=rng, depth_j=0.0)
                if wl.get("tile_band"):
                    lf.grid(g, wl["tile_band"], 0.30, 0.06, 0.003, 0.012, top - 0.2, top - 0.14, inset=0.004, rng=rng)
                if wl.get("tile_cap"):
                    lf.run(g, wl["tile_cap"], [(0, 0), (0, 0.012), (0.012, 0.024), (0.035, 0.026), (0.05, 0.016), (0.055, 0)], line, lift=top - 0.005)
            elif lower == "panels":
                wainscot_panels(g, lf, wl, line, top)
            elif lower == "crash":
                lf.grid(g, "hpl", 1.2, top, 0.004, 0.006, 0.08, top, inset=0.002, rng=rng)
                lf.run(g, wl.get("crash_mat", "pvc"), prof_crash(0.2, 0.03), line, lift=0.82)
                lf.run(g, wl.get("crash_mat", "pvc"), prof_crash(0.12, 0.025), line, lift=0.3)
            if wl.get("skirting"):
                prof = prof_skirting_cove() if wl.get("skirting") == "cove" else prof_skirting(wl.get("skirt_h", 0.16))
                lf.run(g, wl.get("skirt_mat", "trim"), prof, line)
            if wl.get("dado"):
                lf.run(g, wl.get("dado_mat", "trim"), prof_dado(), line, lift=top)
            if wl.get("frames") and line is f.floor:
                upper_frames(g, lf, wl, line, top)
            if wl.get("ribs"):
                deco_ribs(g, lf, wl, line, top)
            if wl.get("band"):
                wayfinding(g, lf, line, wl)
    for name, f in fc.items():
        upper = wl.get("upper")
        if upper == "bricks":
            brick_face(g, f, wl, name)
        elif upper == "boardformed":
            board_face(g, f, wl, name)
        if wl.get("pilasters") and name in ("left", "right"):
            pilasters(g, f, wl)
    if wl.get("cornice"):
        g.sweep(wl.get("cornice_mat", "trim"), prof_cornice(), [V((0, 0, TOP)), V((W, 0, TOP)), V((W, L, TOP)), V((0, L, TOP))], (0, 0, 1), closed=True)
    if wl.get("band_cornice"):
        z = H + DOOR_H + 0.35
        prof = [(u * 0.5, v * 0.5 + 0.08) for (u, v) in prof_cornice()]
        g.sweep(wl.get("cornice_mat", "trim"), prof, [V((0, 0, z)), V((W, 0, z)), V((W, L, z)), V((0, L, z))], (0, 0, 1), closed=True)


def wainscot_panels(g, f, wl, line, top):
    """Raised panels along the floor line: stiles and rails as a frame, panels between, all
    raking with the stair."""
    mat = wl.get("panel_mat", "trim")
    sk = 0.2
    pw = wl.get("panel_w", 0.6)
    # back board
    for (s0, z0), (s1, z1) in zip(line, line[1:]):
        if s1 - s0 < 1e-6:
            continue
        m = (z1 - z0) / (s1 - s0)
        k = math.sqrt(1 + m * m)
        n = max(1, int(round((s1 - s0) / pw)))
        for i in range(n):
            a = s0 + (s1 - s0) * i / n
            b = s0 + (s1 - s0) * (i + 1) / n
            za, zb = z0 + m * (a - s0), z0 + m * (b - s0)
            frame = [(a, za + sk * k), (b, zb + sk * k), (b, zb + (top - 0.06) * k), (a, za + (top - 0.06) * k)]
            if f.in_opening(frame):
                continue
            f.slab(g, mat, frame, 0.0, 0.012)
            inner = [(a + 0.07, za + m * 0.07 + (sk + 0.07) * k), (b - 0.07, zb - m * 0.07 + (sk + 0.07) * k),
                     (b - 0.07, zb - m * 0.07 + (top - 0.13) * k), (a + 0.07, za + m * 0.07 + (top - 0.13) * k)]
            if area(inner) > 0.01:
                f.slab(g, mat, inner, 0.0, 0.028, inset=0.03)
                # a bead round the panel
                ring = inner + [inner[0]]
                for p, q in zip(ring, ring[1:]):
                    pass


def pilasters(g, f, wl):
    mat = wl.get("pil_mat", "trim")
    every = wl.get("pil_every", 2.15)
    n = int(f.len / every)
    for i in range(1, n + 1):
        s = f.len * i / (n + 1)
        if f.in_opening([(s, 3.0)]):
            continue
        z0 = f.floor_z(s) + wl.get("lower_h", 1.1) + 0.05
        poly = rect(s - 0.18, z0, s + 0.18, TOP - 0.35)
        f.slab(g, mat, poly, 0.0, 0.05, inset=0.012)
        # capital and base blocks
        f.slab(g, mat, rect(s - 0.23, TOP - 0.5, s + 0.23, TOP - 0.36), 0.0, 0.08, inset=0.015)
        f.slab(g, mat, rect(s - 0.22, z0 - 0.02, s + 0.22, z0 + 0.14), 0.0, 0.07, inset=0.012)


def brick_face(g, f, wl, name):
    rng = random.Random(len(name) * 31 + 7)
    zmin = H / 2 if name == "back" else 0.0
    ff = Face(f.o, f.n, f.len, [(0, zmin), (f.len, zmin)], f.ops, ceiling=getattr(f, "ceiling", None))
    s_rng = None
    top = TOP - 0.01
    if name.startswith("well"):
        s_rng = (BAND, LF) if name == "well2" else (L - LF, L - BAND)
        top = H + 1.0
    ff.grid(g, "brick", 0.235, 0.075, 0.011, 0.02, bond=0.5, inset=0.005, tone_j=0.22, rng=rng, lo_abs=zmin, hi_abs=top, s_range=s_rng)
    if not name.startswith("well"):
        fill_around(f, g, "mortar", 0, zmin, f.len, TOP, -0.01, 0.006)
    if name in ("back", "front"):
        for (s0, s1, z0, z1) in f.ops:
            n = int((s1 - s0 + 0.24) / 0.085)
            for i in range(n):
                s = s0 - 0.12 + i * 0.085
                ff.slab(g, "brick", rect(s + 0.005, z1, s + 0.08, z1 + 0.23), 0.0, 0.03, inset=0.006, tone=1 + rng.uniform(-0.2, 0.2))


def board_face(g, f, wl, name):
    rng = random.Random(len(name) * 7)
    zmin = H / 2 - 0.1 if name == "back" else 0.0
    ff = Face(f.o, f.n, f.len, [(0, zmin), (f.len, zmin)], f.ops, ceiling=getattr(f, "ceiling", None))
    s_lo, s_hi = 0.0, f.len
    top = TOP
    if name.startswith("well"):
        s_lo, s_hi = (BAND, LF) if name == "well2" else (L - LF, L - BAND)
        top = H + 1.0
    z = zmin
    while z < top:
        h = 0.1 + rng.choice((0.0, 0.0, 0.02, -0.01))
        s = s_lo
        while s < s_hi:
            w = rng.uniform(1.2, 2.6)
            poly = rect(s + 0.002, z + 0.002, min(s + w, s_hi) - 0.002, min(z + h, top) - 0.002)
            if ff.ceiling:
                poly = clip_below(poly, ff.ceiling, 0.0, (poly[0][0] + poly[1][0]) / 2)
            if poly and len(poly) >= 3 and not ff.in_opening(poly, 0.05) and area(poly) > 1e-3:
                ff.slab(g, "concrete", poly, 0.0, 0.006 + rng.uniform(0, 0.008), inset=0.002, tone=1 + rng.uniform(-0.08, 0.08))
            s += w
        z += h
    for s in [x * 0.9 + 0.45 for x in range(int(f.len / 0.9))]:
        if not (s_lo < s < s_hi):
            continue
        for zz in [x * 0.6 + 0.3 for x in range(int(top / 0.6))]:
            if zz > zmin and not ff.in_opening([(s, zz)], 0.1) and (not ff.ceiling or zz < interp(ff.ceiling, s) - 0.1):
                g.lathe("dark", [(0, 0), (0.014, 0), (0.014, 0.018), (0, 0.018)], f.p(s, zz, 0.0), n=8, rot=rot_to(f.n))


def rot_to(n):
    """A rotation taking +Z to the direction n."""
    return V((0, 0, 1)).rotation_difference(V(n)).to_matrix()


# =============================================================================================
# Fittings and props.
# =============================================================================================

def pendant(g, at, drop, kind="globe", ceil=TOP):
    x, y, z = at
    g.tube("iron", [(x, y, ceil), (x, y, z + 0.15)], 0.004, n=6)
    g.lathe("iron", [(0, 0), (0.05, 0), (0.05, 0.03), (0, 0.04)], (x, y, ceil - 0.04), n=12)
    if kind == "globe":
        g.lathe("iron", [(0.0, 0.0), (0.03, 0.0), (0.035, 0.05), (0.02, 0.08), (0, 0.08)], (x, y, z + 0.1), n=12)
        prof = [(0.0, -0.17)] + [(0.17 * math.sin(math.pi * i / 10), -0.17 * math.cos(math.pi * i / 10)) for i in range(1, 10)] + [(0.06, 0.12), (0.0, 0.12)]
        g.lathe("emit", prof, (x, y, z - 0.05), n=16)
    elif kind == "cone":
        g.lathe("iron", [(0.0, 0.25), (0.04, 0.25), (0.06, 0.2), (0.28, 0.0), (0.27, -0.005), (0.05, 0.19), (0.0, 0.2)], (x, y, z - 0.1), n=20)
        g.lathe("emit", [(0, 0), (0.07, 0), (0.07, 0.05), (0, 0.06)], (x, y, z - 0.05), n=12)
    elif kind == "lantern":
        # a hall lantern: a glazed hexagonal cage with a cap and finial
        g.lathe("iron", [(0, 0.28), (0.16, 0.28), (0.19, 0.25), (0.05, 0.36), (0.02, 0.42), (0, 0.44)], (x, y, z - 0.15), n=6, smooth=False)
        g.lathe("glass", [(0, 0), (0.12, 0.0), (0.16, 0.27), (0, 0.27)], (x, y, z - 0.15), n=6, smooth=False)
        g.lathe("emit", [(0, 0), (0.04, 0), (0.05, 0.08), (0.02, 0.14), (0, 0.14)], (x, y, z - 0.08), n=10)
        for i in range(6):
            a = math.pi * 2 * i / 6
            g.tube("iron", [(x + 0.12 * math.cos(a), y + 0.12 * math.sin(a), z - 0.15), (x + 0.16 * math.cos(a), y + 0.16 * math.sin(a), z + 0.12)], 0.006, n=5)
        g.lathe("iron", [(0, -0.05), (0.13, -0.05), (0.13, 0.0), (0, 0.0)], (x, y, z - 0.15), n=6, smooth=False)
    elif kind == "cage":
        g.lathe("emit", [(0, 0), (0.06, 0.02), (0.07, 0.1), (0.04, 0.16), (0, 0.16)], (x, y, z - 0.08), n=12)
        g.lathe("iron", [(0, 0.08), (0.1, 0.08), (0.1, 0.13), (0.03, 0.16), (0, 0.16)], (x, y, z + 0.02), n=14)
        for i in range(6):
            a = math.pi * 2 * i / 6
            g.tube("iron", [(x + 0.09 * math.cos(a), y + 0.09 * math.sin(a), z - 0.1), (x + 0.09 * math.cos(a), y + 0.09 * math.sin(a), z + 0.1)], 0.004, n=5)
        g.torus("iron", (x, y, z - 0.1), 0.09, 0.005, Matrix.Identity(3), n=16, m=5)
        g.torus("iron", (x, y, z), 0.09, 0.005, Matrix.Identity(3), n=16, m=5)


def wall_lamp(g, f, s, z, kind="bulkhead"):
    rot = rot_to(f.n)
    if kind == "bulkhead":
        g.lathe("iron", [(0, 0), (0.13, 0), (0.13, 0.03), (0, 0.03)], f.p(s, z, 0), n=16, rot=rot)
        g.lathe("emit", [(0, 0), (0.1, 0), (0.1, 0.05), (0.06, 0.08), (0, 0.085)], f.p(s, z, 0.02), n=16, rot=rot)
        for k in range(3):
            g.box("iron", f.p(s, z - 0.06 + k * 0.06, 0.07), (0.2 if abs(f.n.x) < 0.5 else 0.012, 0.012 if abs(f.n.x) < 0.5 else 0.2, 0.012))
    elif kind == "sconce":
        g.lathe("trim", [(0, 0), (0.06, 0), (0.06, 0.02), (0, 0.025)], f.p(s, z, 0), n=12, rot=rot)
        g.tube("steel", [f.p(s, z, 0.02), f.p(s, z + 0.08, 0.16)], 0.008, n=8)
        g.lathe("emit", [(0.0, 0.0), (0.05, 0.0), (0.11, 0.16), (0.0, 0.16)], f.p(s, z + 0.03, 0.16), n=16)


def batten(g, x0, y0, x1, y1, z, chains=True):
    g.bx("steel", x0, y0 - 0.06, z, x1, y1 + 0.06, z + 0.06, c=0.01)
    g.bx("emit", x0 + 0.05, y0 - 0.035, z - 0.035, x1 - 0.05, y1 + 0.035, z, c=0.012)
    if chains:
        for x in (x0 + 0.2, x1 - 0.2):
            g.tube("iron", [(x, (y0 + y1) / 2, z + 0.06), (x, (y0 + y1) / 2, TOP)], 0.004, n=5)


def pipe_run(g, pts, r, mat="steel", brackets=0.9, wall_n=None):
    g.sweep(mat, prof_round(r, 14), [V(p) for p in pts], (0, 0, 1) if abs(V(pts[1]).z - V(pts[0]).z) < 1e-3 else (1, 0, 0), smooth=True)
    # flanges at the corners
    for p in pts[1:-1]:
        g.lathe(mat, [(0, -r * 1.5), (r * 1.35, -r * 1.5), (r * 1.35, r * 1.5), (0, r * 1.5)], p, n=14)


def extinguisher(g, at, rot_z=0.0):
    x, y, z = at
    g.lathe("red", [(0, 0), (0.08, 0), (0.085, 0.02), (0.085, 0.45), (0.07, 0.52), (0.03, 0.55), (0, 0.55)], (x, y, z), n=16)
    g.lathe("steel", [(0, 0), (0.025, 0), (0.025, 0.06), (0, 0.06)], (x, y, z + 0.55), n=10)
    g.box("iron", (x + 0.05 * math.cos(rot_z), y + 0.05 * math.sin(rot_z), z + 0.63), (0.12, 0.03, 0.02), c=0.004)
    g.tube("rubber", [(x + 0.03, y, z + 0.58), (x + 0.1, y, z + 0.4), (x + 0.1, y, z + 0.2)], 0.008, n=6)


def sign(g, f, s, z, w, h, mat="trim", text_rows=2):
    f.slab(g, mat, rect(s - w / 2, z - h / 2, s + w / 2, z + h / 2), 0.0, 0.012, inset=0.003)
    for i in range(text_rows):
        zz = z + h / 2 - h * (i + 1) / (text_rows + 1)
        f.slab(g, "dark", rect(s - w * 0.38, zz - h * 0.07, s + w * (0.1 if i else 0.38), zz + h * 0.07), 0.012, 0.014)


def radiator(g, f, s, z, n=14):
    for i in range(n):
        ss = s + (i - n / 2) * 0.06
        f.slab(g, "iron", rect(ss - 0.025, z, ss + 0.025, z + 0.7), 0.04, 0.16, inset=0.012)
    g.tube("iron", [f.p(s - n * 0.03 - 0.1, z + 0.08, 0.1), f.p(s + n * 0.03 + 0.1, z + 0.08, 0.1)], 0.018, n=10)
    for sgn in (-1, 1):
        g.box("iron", f.p(s + sgn * (n * 0.03 - 0.02), z - 0.06, 0.1), (0.04, 0.04, 0.14) if abs(f.n.x) < 0.5 else (0.04, 0.04, 0.14), c=0.006)


def wheelchair(g, at, yaw=0.0, fallen=False):
    C = V(at)
    rot = Matrix.Rotation(yaw, 3, 'Z')
    if fallen:
        rot = rot @ Matrix.Rotation(math.pi / 2, 3, 'Y')
        C = C + V((0, 0, 0.33))

    def P(x, y, z):
        return C + rot @ V((x, y, z))
    for sx in (-1, 1):
        g.torus("rubber", P(sx * 0.3, 0.1, 0.3), 0.3, 0.018, rot @ Matrix.Rotation(math.pi / 2, 3, 'Y'), n=24, m=6)
        g.torus("steel", P(sx * 0.33, 0.1, 0.3), 0.26, 0.006, rot @ Matrix.Rotation(math.pi / 2, 3, 'Y'), n=24, m=5)
        g.tube("steel", [P(sx * 0.24, -0.35, 0.45), P(sx * 0.24, 0.15, 0.45), P(sx * 0.24, 0.2, 0.95)], 0.012, n=8)
        g.tube("steel", [P(sx * 0.24, -0.35, 0.45), P(sx * 0.24, -0.4, 0.1)], 0.01, n=8)
        g.torus("rubber", P(sx * 0.24, -0.4, 0.07), 0.07, 0.015, rot @ Matrix.Rotation(math.pi / 2, 3, 'Y'), n=14, m=5)
        g.tube("steel", [P(sx * 0.24, 0.2, 0.95), P(sx * 0.24, 0.32, 0.97)], 0.012, n=8)
    g.box("fabric", P(0, -0.1, 0.47), (0.46, 0.46, 0.04), c=0.012, rot=rot)
    g.box("fabric", P(0, 0.17, 0.72), (0.46, 0.03, 0.42), c=0.01, rot=rot @ Matrix.Rotation(-0.15, 3, 'X'))


def gurney(g, at, yaw=0.0, tilt=0.0):
    C = V(at)
    rot = Matrix.Rotation(yaw, 3, 'Z') @ Matrix.Rotation(tilt, 3, 'X')

    def P(x, y, z):
        return C + rot @ V((x, y, z))
    g.box("steel", P(0, 0, 0.62), (0.62, 1.95, 0.05), c=0.015, rot=rot)
    g.box("fabric", P(0, 0.05, 0.69), (0.58, 1.85, 0.09), c=0.04, rot=rot)
    g.box("fabric", P(0, 0.75, 0.76), (0.45, 0.3, 0.1), c=0.045, rot=rot)
    for sx in (-1, 1):
        for sy in (-1, 1):
            g.tube("steel", [P(sx * 0.25, sy * 0.85, 0.6), P(sx * 0.25, sy * 0.85, 0.1)], 0.014, n=8)
            g.torus("rubber", P(sx * 0.25, sy * 0.85, 0.06), 0.05, 0.015, rot @ Matrix.Rotation(math.pi / 2, 3, 'Y'), n=12, m=5)
        g.tube("steel", [P(sx * 0.33, -0.7, 0.66), P(sx * 0.33, -0.7, 0.85), P(sx * 0.33, 0.7, 0.85), P(sx * 0.33, 0.7, 0.66)], 0.01, n=6)


def debris(g, rng, cx, cy, cz, spread, n, mat="concrete", big=0.18):
    for i in range(n):
        s = rng.uniform(0.03, big) * (1 if rng.random() < 0.8 else 1.8)
        rot = Matrix.Rotation(rng.uniform(0, 6.3), 3, 'Z') @ Matrix.Rotation(rng.uniform(-0.6, 0.6), 3, 'X')
        r = math.sqrt(rng.random()) * spread
        a = rng.uniform(0, 2 * math.pi)
        g.box(mat if rng.random() < 0.7 else "brick", (cx + r * math.cos(a), cy + r * math.sin(a), cz + s * 0.25),
              (s, s * rng.uniform(0.5, 1.2), s * rng.uniform(0.3, 0.7)), c=s * 0.15, rot=rot, tone=rng.uniform(0.75, 1.25))


def papers(g, rng, cx, cy, cz, spread, n):
    for i in range(n):
        rot = Matrix.Rotation(rng.uniform(0, 6.3), 3, 'Z') @ Matrix.Rotation(rng.uniform(-0.08, 0.08), 3, 'X')
        g.box("paper", (cx + rng.uniform(-spread, spread), cy + rng.uniform(-spread, spread), cz + 0.002 + i * 0.0005),
              (0.21, 0.297, 0.002), rot=rot, tone=rng.uniform(0.85, 1.1))


def boxes_stack(g, rng, x, y, z, n=3):
    zz = z
    for i in range(n):
        w = rng.uniform(0.35, 0.55)
        h = rng.uniform(0.25, 0.4)
        rot = Matrix.Rotation(rng.uniform(-0.2, 0.2), 3, 'Z')
        g.box("cardboard", (x + rng.uniform(-0.05, 0.05), y + rng.uniform(-0.05, 0.05), zz + h / 2), (w, w * 0.8, h), c=0.008, rot=rot, tone=rng.uniform(0.85, 1.1))
        g.box("cardboard", (x, y, zz + h), (w * 0.95, 0.06, 0.004), rot=rot, tone=0.8)
        zz += h


def cable_tray(g, f, z, s0, s1):
    w = 0.3
    for (d0, d1, h) in ((0.02, w, 0.004), (0.02, 0.024, 0.06), (w - 0.004, w, 0.06)):
        f.slab(g, "steel", rect(s0, z, s1, z + h), d0, d1)
    rng = random.Random(int(z * 100))
    for k in range(6):
        d = 0.05 + k * 0.04 + rng.uniform(-0.01, 0.01)
        g.tube("rubber", [f.p(s0, z + 0.02, d), f.p(s1, z + 0.02, d)], rng.uniform(0.009, 0.016), n=8)
    s = s0 + 0.3
    while s < s1:
        f.slab(g, "steel", rect(s - 0.02, z - 0.08, s + 0.02, z), 0.0, w)
        s += 1.0


def conduit(g, f, s0, s1, z, box_every=2.0):
    g.tube("steel", [f.p(s0, z, 0.03), f.p(s1, z, 0.03)], 0.012, n=8)
    s = s0 + 0.5
    while s < s1:
        g.box("steel", f.p(s, z, 0.018), (0.012 if abs(f.n.x) > 0.5 else 0.04, 0.04 if abs(f.n.x) > 0.5 else 0.012, 0.03))
        s += 0.7
    s = s0 + box_every / 2
    while s < s1:
        f.slab(g, "steel", rect(s - 0.06, z - 0.06, s + 0.06, z + 0.06), 0.0, 0.06, inset=0.006)
        s += box_every


def exit_sign(g, at, facing_y=1):
    x, y, z = at
    g.bx("trim", x - 0.2, y, z - 0.08, x + 0.2, y + 0.06 * facing_y, z + 0.08, c=0.008)
    g.bx("emit_green", x - 0.17, y + 0.061 * facing_y, z - 0.06, x + 0.17, y + 0.063 * facing_y, z + 0.06)


# =============================================================================================
# The six studies.
# =============================================================================================

def studies():
    base_steps = {"tread": "stone", "riser": "stone", "body": "concrete", "nosing": 0.03, "tread_t": 0.05, "chamfer": 0.01}
    UB = H - SLAB   # the underside of the upper band, over the ground floor's band
    return {
        1: {
            "title": "1930s hospital: glazed tile dado, terrazzo, steel window, open well",
            "well": 0.8,
            "steps": dict(base_steps, tread="terrazzo", riser="terrazzo", landing="terrazzo", landing_edge="terrazzo_dark", chamfer=0.012),
            "strings": {"mat": "terrazzo", "bead": "terrazzo_dark"},
            "soffit": "ribs", "soffit_mat": "plaster",
            "floor": {"kind": "terrazzo", "grid": 1.0},
            "balustrade": {"kind": "rods", "mat": "iron", "rail": "wood", "profile": "mushroom", "height": 0.95, "wall_rail": "wood", "newel": "iron"},
            "walls": {"lower": "tiles", "lower_h": 1.5, "tile_w": 0.2, "tile_h": 0.1, "tile_bond": 0.5, "tile_cap": "tile_dark", "tile_band": "tile_dark",
                      "skirting": "cove", "skirt_mat": "tile_dark", "skirt_h": 0.12, "band_cornice": True, "cornice": True, "ribs": True},
            "win": {"mat": "iron", "grid": (4, 9), "bar": 0.022, "sill": "terrazzo", "frame": 0.05},
            "door": {"leaf": "wood", "style": "glazed", "frame": "iron", "architrave": "tile_dark", "arch_w": 0.08},
            "ceiling": {"kind": "beams", "mat": "plaster", "band_beam": "plaster"},
            "lights": [("pendant", "globe", (W / 2, (LF + L) / 2, H + 1.7)), ("pendant", "globe", (1.3, 1.0, UB - 0.55), UB)],
            "props": ["radiator_landing", "extinguisher_band", "sign_band", "bench_under"],
        },
        2: {
            "title": "1900 wing: stone steps, wrought iron, raised panels, pilasters, cornice",
            "well": 0.9,
            "steps": dict(base_steps, tread="stone", riser="stone", landing="stone", landing_edge="stone", nosing=0.04, tread_t=0.06, chamfer=0.018),
            "strings": {"mat": "stone", "bead": "stone"},
            "soffit": "panels", "soffit_mat": "plaster",
            "floor": {"kind": "tiles", "size": 0.2, "checker": True, "dark": 0.55, "border": 0.2, "border_mat": "stone"},
            "balustrade": {"kind": "bars", "mat": "iron", "rail": "wood", "profile": "mushroom", "height": 0.95, "newel": "wood"},
            "walls": {"lower": "panels", "lower_h": 1.0, "panel_w": 0.75, "panel_mat": "wood_paint", "skirting": "board", "skirt_h": 0.2,
                      "skirt_mat": "wood_paint", "dado": True, "dado_mat": "wood_paint", "pilasters": True, "pil_every": 2.0,
                      "cornice": True, "band_cornice": True, "frames": True, "frame_mat": "trim"},
            "win": {"mat": "wood_paint", "grid": (2, 4), "bar": 0.045, "sill": "stone", "frame": 0.08, "transoms": [5.5]},
            "door": {"leaf": "wood_paint", "style": "panel", "architrave": "wood_paint", "arch_w": 0.12, "pediment": True},
            "ceiling": {"kind": "coffers", "mat": "plaster", "band_beam": "plaster"},
            "lights": [("pendant", "lantern", (W / 2, (LF + L) / 2, H + 2.0)), ("pendant", "lantern", (1.3, 1.0, UB - 0.6), UB),
                       ("sconce", "left", 6.2, H / 2 + 2.0)],
            "props": ["radiator_landing", "bench_landing", "notice_band"],
        },
        3: {
            "title": "1970s concrete: board-formed walls, steel nosings, wall rails, fins, fire doors",
            "well": 0.0,
            "steps": dict(base_steps, tread="concrete", riser="concrete", landing="concrete", strip="steel", chamfer=0.006, tread_t=0.04),
            "strings": {"mat": "concrete"},
            "wellwall": {"mat": "concrete", "cap": "concrete", "nose": "concrete"},
            "floor": {"kind": "joints", "size": 1.5},
            "balustrade": {"kind": "rods", "mat": "steel", "rail": "steel", "r": 0.024, "height": 1.0, "wall_rail": "steel"},
            "walls": {"lower": None, "upper": "boardformed", "lower_h": 1.2},
            "win": {"mat": "iron", "grid": (3, 3), "bar": 0.03, "frame": 0.06, "fins": 4, "sill": "concrete"},
            "door": {"leaf": "door_paint", "style": "fire", "frame": "steel"},
            "ceiling": {"kind": "beams", "mat": "concrete"},
            "lights": [("batten", (1.2, 6.5, 4.6, 6.5, TOP - 0.7)), ("bulkhead", "right", 1.0, 2.7), ("bulkhead", "left", 1.3, H + 2.4),
                       ("bulkhead", "back", 1.0, H / 2 + 2.3)],
            "props": ["cable_tray", "conduits", "exit", "extinguisher_band", "level_number", "call_points"],
        },
        4: {
            "title": "2010s refurb: wall protection, crash rails, coved vinyl, glass balustrade, suspended ceiling, signage",
            "well": 0.8,
            "exposure": -0.9,
            "steps": dict(base_steps, tread="vinyl", riser="vinyl", landing="vinyl", strip="rubber_y", chamfer=0.01, tread_t=0.045),
            "strings": {"mat": "plaster"},
            "soffit": "light", "soffit_mat": "plaster",
            "balustrade": {"kind": "glass", "mat": "steel", "post": "steel", "rail": "steel", "r": 0.024, "height": 1.0, "wall_rail": "steel"},
            "walls": {"lower": "crash", "lower_h": 1.2, "skirting": "cove", "skirt_mat": "vinyl", "crash_mat": "pvc", "band": True},
            "win": {"mat": "alu", "grid": (2, 3), "bar": 0.05, "frame": 0.07, "sill": "trim", "transoms": [4.2, 5.6]},
            "door": {"leaf": "door_paint", "style": "fire", "frame": "alu"},
            "ceiling": {"kind": "grid", "mat": "ceiling_tile"},
            "lights": [("downlight", (1.4, 1.0, UB)), ("downlight", (4.6, 1.0, UB))],
            "props": ["exit", "extinguisher_cabinet", "level_number", "plan_frame", "sprinklers", "wheelchair_band", "services4", "hose_reel"],
        },
        5: {
            "title": "Industrial: brick walls, steel stair on channel strings, chequer plate, pipe runs, cage lamps",
            "well": 0.6,
            "steel": True,
            "floor": {"kind": "joints", "size": 1.2},
            "steps": {"tread": "steel_dark", "riser": "steel_dark", "body": "steel_dark", "landing": "steel_dark", "nosing": 0.02, "tread_t": 0.03, "chamfer": 0.003},
            "strings": {"mat": "steel_dark"},
            "balustrade": {"kind": "posts_infill", "post": "steel_dark", "mat": "steel_dark", "rail": "steel_dark", "r": 0.024, "height": 1.0},
            "walls": {"lower": None, "upper": "bricks"},
            "win": {"mat": "steel_dark", "grid": (5, 10), "bar": 0.02, "frame": 0.05, "sill": "concrete"},
            "door": {"leaf": "steel_dark", "style": "fire", "frame": "steel_dark"},
            "ceiling": {"kind": "skylight", "mat": "concrete"},
            "lights": [("cage", (W / 2, (LF + L) / 2, H + 1.6)), ("cage", (1.3, 1.0, UB - 0.45), UB), ("cage", (4.7, 1.0, UB - 0.45), UB)],
            "props": ["pipes", "conduits", "exit", "pallets"],
        },
        6: {
            "title": "Overrun: the 1900 wing after the outbreak: boarded window, fallen plaster, debris",
            "well": 0.9,
            "exposure": 1.1,
            "steps": dict(base_steps, tread="stone", riser="stone", landing="stone", landing_edge="stone", nosing=0.04, tread_t=0.06, chamfer=0.018),
            "strings": {"mat": "stone", "bead": "stone"},
            "soffit": "panels", "soffit_mat": "plaster",
            "floor": {"kind": "tiles", "size": 0.2, "checker": True, "dark": 0.55, "border": 0.2, "border_mat": "stone"},
            "balustrade": {"kind": "bars", "mat": "iron", "rail": "wood", "profile": "mushroom", "height": 0.95, "newel": "wood", "broken": True},
            "walls": {"lower": "panels", "lower_h": 1.0, "panel_w": 0.75, "panel_mat": "wood_paint", "skirting": "board", "skirt_h": 0.2,
                      "skirt_mat": "wood_paint", "dado": True, "dado_mat": "wood_paint", "cornice": True, "frames": True, "frame_mat": "trim"},
            "win": {"mat": "wood_paint", "grid": (2, 4), "bar": 0.045, "sill": "stone", "frame": 0.08, "transoms": [5.5], "broken": True, "boards": True},
            "door": {"leaf": "wood_paint", "style": "panel", "architrave": "wood_paint", "arch_w": 0.12},
            "ceiling": {"kind": "coffers", "mat": "plaster"},
            "lights": [("lamp_floor", (4.4, 6.4, H / 2)), ("bulkhead", "left", 7.4, 2.5)],
            "props": ["debris", "gurney_landing", "wheelchair_fallen", "papers", "boxes_under", "cables", "plaster_holes", "barricade_band"],
        },
    }


def build(v):
    g = Geo()
    cage = Cage(v)
    build_shell(g, cage, v)
    if v.get("steel"):
        steel_flights(g, cage, v)
    else:
        build_flights(g, cage, v)
    if cage.well > 0:
        if not v.get("steel"):
            build_strings(g, cage, v)
    else:
        build_well_wall(g, cage, v)
    soffit(g, cage, v)
    build_balustrade(g, cage, v)
    build_window(g, cage, v)
    build_door(g, W / 2 - DOOR_W / 2, 0.0, v, open_amt=0.4)
    build_door(g, W / 2 - DOOR_W / 2, H, v, open_amt=0.3)
    build_ceiling(g, cage, v)
    dress_walls(g, cage, v)
    floors(g, cage, v)
    lights = []
    fc = cage.faces()
    for lt in v.get("lights", []):
        if lt[0] == "pendant":
            ceil = lt[3] if len(lt) > 3 else TOP
            pendant(g, lt[2], 0.0, lt[1], ceil=ceil)
            lights.append(("point", V(lt[2]) - V((0, 0, 0.1)), 70 if ceil == TOP else 35))
        elif lt[0] == "cage":
            ceil = lt[2] if len(lt) > 2 else TOP
            pendant(g, lt[1], 0.0, "cage", ceil=ceil)
            lights.append(("point", V(lt[1]) - V((0, 0, 0.05)), 50 if ceil == TOP else 30))
        elif lt[0] == "sconce":
            f = fc[lt[1]]
            wall_lamp(g, f, lt[2], lt[3], "sconce")
            lights.append(("point", f.p(lt[2], lt[3] + 0.1, 0.25), 25))
        elif lt[0] == "bulkhead":
            f = fc[lt[1]]
            wall_lamp(g, f, lt[2], lt[3], "bulkhead")
            lights.append(("point", f.p(lt[2], lt[3], 0.2), 30))
        elif lt[0] == "batten":
            x0, y0, x1, y1, z = lt[1]
            batten(g, x0, y0, x1, y1, z)
            lights.append(("area", V(((x0 + x1) / 2, y0, z - 0.05)), 120))
        elif lt[0] == "downlight":
            x, y, z = lt[1]
            g.bx("alu", x - 0.33, y - 0.33, z - 0.02, x + 0.33, y + 0.33, z, c=0.004)
            g.bx("emit", x - 0.3, y - 0.3, z - 0.022, x + 0.3, y + 0.3, z - 0.02)
            lights.append(("area", V((x, y, z - 0.05)), 70))
        elif lt[0] == "lamp_floor":
            # a battery work lamp left on the landing
            x, y, z = lt[1]
            g.bx("steel_dark", x - 0.12, y - 0.08, z, x + 0.12, y + 0.08, z + 0.14, c=0.012)
            g.bx("emit", x - 0.1, y - 0.085, z + 0.03, x + 0.1, y - 0.08, z + 0.12)
            g.tube("steel_dark", [(x - 0.1, y, z + 0.14), (x - 0.1, y, z + 0.24), (x + 0.1, y, z + 0.24), (x + 0.1, y, z + 0.14)], 0.01, n=8)
            lights.append(("point", V((x, y - 0.2, z + 0.1)), 40))
    if v["ceiling"]["kind"] == "grid":
        for (x, y) in ((1.5, 3.0), (4.5, 7.2), (1.5, 7.2), (4.5, 4.2)):
            lights.append(("area", V((x, y, TOP - 0.4)), 90))
    props(g, cage, v, fc)
    return g, lights


def props(g, cage, v, fc):
    rng = random.Random(42)
    P = v.get("props", [])
    right, left, back, front = fc["right"], fc["left"], fc["back"], fc["front"]
    if "bench_under" in P:
        g.bx("wood", 0.1, 2.6, 0.42, 0.55, 4.6, 0.46, c=0.01)
        for y in (2.75, 4.45):
            g.bx("iron", 0.15, y - 0.02, 0.0, 0.5, y + 0.02, 0.42, c=0.004)
        g.bx("wood", 0.06, 2.6, 0.55, 0.1, 4.6, 0.9, c=0.008)
    if "notice_band" in P:
        services(g, left, 7.6, 1.55, "notice")
    if "call_points" in P:
        services(g, front, 1.0, 1.4, "call_point")
        services(g, front, 1.0, H + 1.4, "call_point")
        services(g, right, 0.5, 1.3, "switch")
    if "services4" in P:
        services(g, right, 1.1, 2.9, "grille")
        services(g, back, 1.0, H / 2 + 2.6, "emergency")
        services(g, front, 4.8, 2.5, "emergency")
        services(g, left, 7.4, 3.2, "cctv")
        services(g, right, 0.35, 1.3, "call_point")
        g.lathe("trim", [(0, 0), (0.06, 0), (0.05, 0.03), (0, 0.035)], (1.5, 1.5, H - SLAB), n=12, rot=Matrix.Rotation(math.pi, 3, 'X'))
    if "hose_reel" in P:
        services(g, left, 7.3, 1.25, "hose_reel")
    if "pallets" in P:
        for (x, y, n) in ((0.7, 3.4, 3), (1.6, 4.4, 2)):
            for k in range(n):
                z = k * 0.145
                for yy in (-0.45, 0.0, 0.45):
                    g.bx("wood", x - 0.4, y + yy - 0.05, z, x + 0.4, y + yy + 0.05, z + 0.1, c=0.006, tone=rng.uniform(0.8, 1.2))
                for xx in range(5):
                    g.bx("wood", x - 0.4 + xx * 0.19, y - 0.6, z + 0.1, x - 0.4 + xx * 0.19 + 0.1, y + 0.6, z + 0.122, c=0.004, tone=rng.uniform(0.8, 1.2))
        g.lathe("steel_dark", [(0, 0), (0.29, 0), (0.3, 0.02), (0.3, 0.86), (0.29, 0.88), (0, 0.88)], (1.8, 2.7, 0.0), n=20)
        for z in (0.29, 0.59):
            g.torus("steel_dark", (1.8, 2.7, z), 0.302, 0.012, Matrix.Identity(3), n=24, m=5)
    if "barricade_band" in P:
        # a desk and planks dragged across the foot of the stair
        g.box("wood", (4.9, 1.7, 0.4), (1.5, 0.7, 0.05), c=0.01, rot=Matrix.Rotation(0.3, 3, 'Z') @ Matrix.Rotation(0.12, 3, 'Y'), tone=0.9)
        for k in range(4):
            a = 0.35 + k * 0.07
            g.box("wood", (4.7 + k * 0.05, 1.9 + k * 0.03, 0.12 + k * 0.03), (2.2, 0.17, 0.03), c=0.005,
                  rot=Matrix.Rotation(a, 3, 'Z') @ Matrix.Rotation(-0.08 * k, 3, 'X'), tone=rng.uniform(0.75, 1.2))
    if "radiator_landing" in P:
        radiator(g, back, 0.9, H / 2 + 0.15, n=12)
    if "extinguisher_band" in P:
        g.bx("iron", 0.0, 1.2, 0.95, 0.03, 1.35, 1.05)
        extinguisher(g, (0.13, 1.28, 0.42))
    if "sign_band" in P:
        sign(g, left, 7.9, 2.2, 0.5, 0.3, "tile_dark", 2)
    if "bench_landing" in P:
        x0 = W - 0.55
        g.bx("wood", x0, LF + 0.6, H / 2 + 0.42, W - 0.1, L - 0.6, H / 2 + 0.47, c=0.01)
        for y in (LF + 0.7, L - 0.7):
            g.bx("iron", x0 + 0.05, y - 0.02, H / 2, W - 0.15, y + 0.02, H / 2 + 0.42, c=0.005)
        g.bx("wood", W - 0.12, LF + 0.6, H / 2 + 0.55, W - 0.06, L - 0.6, H / 2 + 0.9, c=0.01)
    if "cable_tray" in P:
        cable_tray(g, right, 3.4, 0.0, L)
        cable_tray(g, left, H + 2.9, 0.0, L)
    if "conduits" in P:
        conduit(g, right, 0.2, L - 0.2, 2.55 if "cable_tray" not in P else 2.9)
        conduit(g, left, 0.2, L - 0.2, H + 2.4)
        g.tube("steel", [right.p(1.0, 2.9, 0.03), right.p(1.0, 1.45, 0.03)], 0.012, n=8)
        right.slab(g, "steel", rect(0.94, 1.3, 1.06, 1.45), 0.0, 0.05, inset=0.006)
    if "exit" in P:
        exit_sign(g, (W / 2, 0.0, DOOR_H + 0.25))
        exit_sign(g, (W / 2, 0.0, H + DOOR_H + 0.25))
    if "level_number" in P:
        # big painted numbers on the landing wall and by the upper door
        for (s, z, txt) in ((1.2, H / 2 + 1.4, "1"), (4.9, H / 2 + 1.4, "A")):
            big_glyph(g, back, s, z, txt)
        big_glyph(g, front, 1.3, H + 1.5, "1")
        big_glyph(g, front, 1.3, 1.6, "0")
    if "extinguisher_cabinet" in P:
        right.slab(g, "red", rect(0.6, 1.0, 1.15, 1.9), 0.0, 0.18, inset=0.01)
        right.slab(g, "glass", rect(0.65, 1.05, 1.1, 1.85), 0.18, 0.19)
        extinguisher(g, (W - 0.1, 0.88, 1.05))
    if "plan_frame" in P:
        back.slab(g, "alu", rect(4.3, H / 2 + 1.0, 5.3, H / 2 + 1.7), 0.0, 0.02, inset=0.004)
        back.slab(g, "paper", rect(4.33, H / 2 + 1.03, 5.27, H / 2 + 1.67), 0.02, 0.022)
        for i in range(5):
            back.slab(g, "dark", rect(4.4 + i * 0.17, H / 2 + 1.15, 4.5 + i * 0.17, H / 2 + 1.55 - (i % 2) * 0.15), 0.022, 0.024)
    if "sprinklers" in P:
        for (x, y) in ((1.5, 1.2), (4.5, 1.2), (1.5, 4.8), (4.5, 4.8), (1.5, 7.8), (4.5, 7.8)):
            g.lathe("steel", [(0, 0), (0.012, 0), (0.012, 0.05), (0.035, 0.05), (0.035, 0.055), (0, 0.06)], (x, y, TOP - 0.42), n=10,
                    rot=Matrix.Rotation(math.pi, 3, 'X'))
        g.bx("steel", 0.05, 0.6, 1.0, 0.18, 0.8, 1.3, c=0.01)
    if "wheelchair_band" in P:
        wheelchair(g, (1.0, 1.0, 0.0), yaw=0.6)
    if "pipes" in P:
        pipe_run(g, [right.p(-0.1, 3.2, 0.12), right.p(L + 0.1, 3.2, 0.12)], 0.055, "steel")
        pipe_run(g, [right.p(-0.1, 3.45, 0.1), right.p(5.0, 3.45, 0.1), right.p(5.0, TOP + 0.1, 0.1)], 0.035, "red")
        pipe_run(g, [left.p(-0.1, H + 3.0, 0.1), left.p(L + 0.1, H + 3.0, 0.1)], 0.07, "steel")
        pipe_run(g, [back.p(-0.1, TOP - 0.5, 0.15), back.p(W + 0.1, TOP - 0.5, 0.15)], 0.09, "steel")
        for s in (0.8, 2.6, 4.4, 6.2, 8.0):
            right.slab(g, "steel_dark", rect(s - 0.02, 3.05, s + 0.02, 3.55), 0.0, 0.2)
        # a valve wheel
        g.torus("red", right.p(5.0, 2.4, 0.2), 0.12, 0.012, rot_to(right.n), n=18, m=6)
    if "debris" in P:
        debris(g, rng, 4.6, 0.8, 0.0, 0.7, 40)
        debris(g, rng, 1.4, 7.6, H / 2, 0.6, 30)
        debris(g, rng, 4.0, 3.4, 1.0, 0.5, 6)
        for k in range(6):
            y = BAND + 0.4 + k * 0.5
            debris(g, rng, rng.uniform(3.7, 5.6), y, flight_line_y(y, 1) + R, 0.12, 3)
    if "papers" in P:
        papers(g, rng, 1.0, 1.0, 0.0, 0.6, 14)
        papers(g, rng, 3.0, 7.0, H / 2, 0.9, 10)
    if "gurney_landing" in P:
        gurney(g, (3.6, 7.3, H / 2), yaw=1.35)
    if "wheelchair_fallen" in P:
        wheelchair(g, (1.2, 6.8, H / 2), yaw=2.2, fallen=True)
    if "boxes_under" in P:
        boxes_stack(g, rng, 0.6, 3.6, 0.0, 3)
        boxes_stack(g, rng, 1.3, 4.3, 0.0, 2)
        boxes_stack(g, rng, 0.5, 2.6, 0.0, 4)
    if "cables" in P:
        for (x, y) in ((2.0, 3.3), (4.1, 4.9)):
            pts = [(x, y, TOP - 0.05), (x + 0.1, y - 0.2, TOP - 1.2), (x + 0.15, y - 0.5, TOP - 2.0)]
            g.sweep("rubber", prof_round(0.01, 6), [V(p) for p in pts], (1, 0, 0), smooth=True)
    if "plaster_holes" in P:
        for (f, s, z, w, h) in ((right, 3.6, 2.6, 1.3, 0.9), (left, 2.6, H / 2 + 1.9, 1.1, 1.3), (back, 1.0, 5.6, 0.9, 0.8)):
            # the plaster gone in a ragged patch: bricks behind, the edge of the plaster as a lip
            hole = [(s + w / 2 * math.cos(a) * (0.8 + 0.3 * math.sin(a * 3 + s)), z + h / 2 * math.sin(a) * (0.85 + 0.25 * math.cos(a * 5 + z)))
                    for a in [2 * math.pi * i / 14 for i in range(14)]]
            ff = Face(f.o - f.n * 0.0, f.n, f.len, [(0, 0), (f.len, 0)])
            ss0 = min(p[0] for p in hole)
            ss1 = max(p[0] for p in hole)
            zz0 = min(p[1] for p in hole)
            zz1 = max(p[1] for p in hole)
            sub = Face(f.o, f.n, f.len, [(0, 0), (f.len, 0)])
            sub.grid(g, "brick", 0.235, 0.075, 0.012, 0.022, 0.0, 0.0, bond=0.5, inset=0.004, tone_j=0.2, rng=rng,
                     s_range=(ss0 + 0.08, ss1 - 0.08), lo_abs=zz0 + 0.08, hi_abs=zz1 - 0.08, clip_ops=False)
            f.slab(g, "mortar", rect(ss0, zz0, ss1, zz1), -0.01, 0.003)
            # the plaster's broken edge: a ring of chunks
            for (p, q) in zip(hole, hole[1:] + hole[:1]):
                mid = ((p[0] + q[0]) / 2, (p[1] + q[1]) / 2)
                f.slab(g, "plaster", rect(mid[0] - 0.09, mid[1] - 0.06, mid[0] + 0.09, mid[1] + 0.06), 0.0, 0.03, inset=0.01)
            debris(g, rng, (f.p(s, 0, 0.4)).x, (f.p(s, 0, 0.4)).y, f.floor_z(s) + 0.0, 0.35, 12, "plaster", big=0.12)


GLYPHS = {
    "0": ["111", "101", "101", "101", "111"],
    "1": ["010", "110", "010", "010", "111"],
    "A": ["010", "101", "111", "101", "101"],
}


def big_glyph(g, f, s, z, ch):
    rows = GLYPHS[ch]
    px = 0.09
    for r, line in enumerate(rows):
        for c, bit in enumerate(line):
            if bit == "1":
                ss = s + (c - 1) * px
                zz = z + (2 - r) * px
                f.slab(g, "dark", rect(ss - px / 2, zz - px / 2, ss + px / 2, zz + px / 2), 0.0, 0.003)


# =============================================================================================
# Blender: meshes, materials, light, cameras, render.
# =============================================================================================

GREYS = {
    # name: (base grey, roughness, metallic, extra)
    "shell": (0.62, 0.8, 0.0), "plaster": (0.66, 0.8, 0.0), "floor": (0.5, 0.5, 0.0),
    "trim": (0.75, 0.35, 0.0), "wood_paint": (0.7, 0.35, 0.0), "door_paint": (0.45, 0.4, 0.0),
    "stone": (0.62, 0.45, 0.0), "terrazzo": (0.58, 0.25, 0.0), "terrazzo_dark": (0.28, 0.25, 0.0),
    "concrete": (0.48, 0.75, 0.0), "tile": (0.74, 0.12, 0.0), "tile_dark": (0.22, 0.12, 0.0),
    "wood": (0.3, 0.45, 0.0), "iron": (0.05, 0.45, 0.5), "steel": (0.62, 0.28, 1.0), "steel_dark": (0.32, 0.45, 0.6),
    "alu": (0.7, 0.3, 1.0), "rubber": (0.04, 0.8, 0.0), "rubber_y": (0.55, 0.6, 0.0), "brick": (0.36, 0.85, 0.0),
    "mortar": (0.6, 0.9, 0.0), "pvc": (0.7, 0.3, 0.0), "vinyl": (0.42, 0.3, 0.0), "ceiling_tile": (0.8, 0.85, 0.0),
    "red": (0.35, 0.35, 0.0), "paper": (0.85, 0.7, 0.0), "fabric": (0.5, 0.9, 0.0), "cardboard": (0.5, 0.85, 0.0),
    "dark": (0.03, 0.9, 0.0), "outside": (0.55, 0.9, 0.0), "hpl": (0.66, 0.3, 0.0), "brass": (0.55, 0.3, 1.0),
}


def material(name):
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    if name == "glass":
        tr = nt.nodes.new("ShaderNodeBsdfTransparent")
        gl = nt.nodes.new("ShaderNodeBsdfGlossy")
        gl.inputs["Roughness"].default_value = 0.02
        mix = nt.nodes.new("ShaderNodeMixShader")
        mix.inputs[0].default_value = 0.12
        nt.links.new(tr.outputs[0], mix.inputs[1])
        nt.links.new(gl.outputs[0], mix.inputs[2])
        nt.links.new(mix.outputs[0], out.inputs[0])
        return m
    if name.startswith("emit"):
        em = nt.nodes.new("ShaderNodeEmission")
        em.inputs["Strength"].default_value = 6.0
        em.inputs["Color"].default_value = (0.4, 1.0, 0.5, 1) if name == "emit_green" else (1.0, 0.97, 0.92, 1)
        nt.links.new(em.outputs[0], out.inputs[0])
        return m
    grey, rough, metal = GREYS.get(name, (0.6, 0.6, 0.0))
    bs = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bs.inputs["Roughness"].default_value = rough
    bs.inputs["Metallic"].default_value = metal
    at = nt.nodes.new("ShaderNodeAttribute")
    at.attribute_name = "tone"
    at.attribute_type = 'GEOMETRY'
    mul = nt.nodes.new("ShaderNodeMath")
    mul.operation = 'MULTIPLY'
    mul.inputs[1].default_value = grey
    nt.links.new(at.outputs["Fac"], mul.inputs[0])
    comb = nt.nodes.new("ShaderNodeCombineColor")
    for k in range(3):
        nt.links.new(mul.outputs[0], comb.inputs[k])
    nt.links.new(comb.outputs[0], bs.inputs["Base Color"])
    nt.links.new(bs.outputs[0], out.inputs[0])
    return m


def to_blender(g, wire):
    import bmesh
    for mat, bk in g.b.items():
        if not bk["f"]:
            continue
        me = bpy.data.meshes.new(mat)
        me.from_pydata(bk["v"], [], bk["f"])
        me.update()
        bm = bmesh.new()
        bm.from_mesh(me)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm.to_mesh(me)
        bm.free()
        n = len(me.polygons)
        sm = bk["s"][:n] + [False] * max(0, n - len(bk["s"]))
        try:
            me.polygons.foreach_set("use_smooth", sm)
        except Exception:
            sf = me.attributes.get("sharp_face") or me.attributes.new("sharp_face", 'BOOLEAN', 'FACE')
            sf.data.foreach_set("value", [not x for x in sm])
        tone = me.attributes.new("tone", 'FLOAT', 'FACE')
        tone.data.foreach_set("value", (bk["t"][:n] + [1.0] * max(0, n - len(bk["t"]))))
        if wire:
            fe = me.attributes.new("freestyle_edge", 'BOOLEAN', 'EDGE')
            fe.data.foreach_set("value", [True] * len(me.edges))
        ob = bpy.data.objects.new(mat, me)
        ob.data.materials.append(material(mat))
        bpy.context.scene.collection.objects.link(ob)


def setup_scene(o, lights, v):
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'
    sc.cycles.samples = o["samples"]
    sc.cycles.use_denoising = True
    sc.cycles.max_bounces = 6
    sc.cycles.diffuse_bounces = 4
    sc.cycles.glossy_bounces = 3
    sc.cycles.transparent_max_bounces = 8
    sc.render.resolution_x, sc.render.resolution_y = o["size"]
    sc.render.resolution_percentage = 100
    sc.view_settings.view_transform = 'AgX'
    sc.view_settings.exposure = 0.6 + v.get("exposure", 0.0)
    sc.render.film_transparent = False
    world = bpy.data.worlds.new("w")
    world.use_nodes = True
    bg = world.node_tree.nodes["Background"]
    bg.inputs["Color"].default_value = (0.85, 0.88, 0.95, 1)
    bg.inputs["Strength"].default_value = 1.6
    sc.world = world
    # the sun through the court window
    sun = bpy.data.lights.new("sun", 'SUN')
    sun.energy = 5.5
    sun.angle = math.radians(1.2)
    so = bpy.data.objects.new("sun", sun)
    d = V((0.5, -0.55, -0.67)).normalized()
    so.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
    sc.collection.objects.link(so)
    # a portal in the window so the sky's light is found
    wx0, wx1, wz0, wz1 = Cage(v).win
    po = bpy.data.lights.new("portal", 'AREA')
    po.shape = 'RECTANGLE'
    po.size, po.size_y = wx1 - wx0, wz1 - wz0
    po.cycles.is_portal = True
    pob = bpy.data.objects.new("portal", po)
    pob.location = ((wx0 + wx1) / 2, L + 0.05, (wz0 + wz1) / 2)
    pob.rotation_euler = (math.radians(-90), 0, 0)
    sc.collection.objects.link(pob)
    if v["ceiling"]["kind"] == "skylight":
        po2 = bpy.data.lights.new("portal2", 'AREA')
        po2.size, po2.size_y = W - 2.4, L - 4.8
        po2.shape = 'RECTANGLE'
        po2.cycles.is_portal = True
        p2 = bpy.data.objects.new("portal2", po2)
        p2.location = (W / 2, (2.6 + L - 2.2) / 2, TOP + 0.65)
        p2.rotation_euler = (math.pi, 0, 0)
        sc.collection.objects.link(p2)
    # light spilling in from the corridors through both doors
    for i, z in enumerate((1.1, H + 1.1)):
        ld = bpy.data.lights.new("door%d" % i, 'AREA')
        ld.shape = 'RECTANGLE'
        ld.size, ld.size_y = DOOR_W, DOOR_H
        ld.energy = 220
        ld.color = (1.0, 0.95, 0.88)
        lo = bpy.data.objects.new("door%d" % i, ld)
        lo.location = (W / 2, -0.35, z)
        lo.rotation_euler = (math.radians(90), 0, 0)
        sc.collection.objects.link(lo)
    for i, (kind, at, power) in enumerate(lights):
        if kind == "point":
            ld = bpy.data.lights.new("l%d" % i, 'POINT')
            ld.energy = power
            ld.shadow_soft_size = 0.12
            ld.color = (1.0, 0.92, 0.82)
            lo = bpy.data.objects.new("l%d" % i, ld)
            lo.location = at
        else:
            ld = bpy.data.lights.new("l%d" % i, 'AREA')
            ld.energy = power
            ld.size = 0.6
            ld.color = (0.95, 0.97, 1.0)
            lo = bpy.data.objects.new("l%d" % i, ld)
            lo.location = at
        sc.collection.objects.link(lo)
    if o["wire"]:
        sc.render.use_freestyle = True
        sc.render.line_thickness_mode = 'ABSOLUTE'
        sc.render.line_thickness = 0.5
        vl = sc.view_layers[0]
        ls = vl.freestyle_settings.linesets[0]
        ls.select_by_edge_types = True
        ls.select_edge_mark = True
        ls.select_silhouette = True
        ls.select_border = False
        ls.select_crease = False
        ls.linestyle.color = (0.02, 0.02, 0.02)
        ls.linestyle.alpha = 0.45


VIEWS = {
    # name: (eye, look-at): the game's eye height 1.65, Config.FOV 75 vertical
    "up": ((3.85, 0.55, 1.65), (3.6, 6.0, 3.0)),
    "down": ((5.2, 0.7, H + 1.65), (2.6, 7.4, 2.4)),
    "landing": ((5.0, 8.1, H / 2 + 1.65), (2.4, 0.5, 2.6)),
}


def camera(name):
    eye, at = VIEWS[name]
    cd = bpy.data.cameras.new(name)
    cd.sensor_fit = 'VERTICAL'
    cd.angle_y = math.radians(75 if name == "up" else 68)
    cd.clip_start = 0.05
    co = bpy.data.objects.new(name, cd)
    co.location = eye
    d = V(at) - V(eye)
    co.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
    bpy.context.scene.collection.objects.link(co)
    return co


def clear():
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob, do_unlink=True)
    for coll in (bpy.data.meshes, bpy.data.materials, bpy.data.lights, bpy.data.cameras, bpy.data.worlds):
        for x in list(coll):
            coll.remove(x)


def seg_at(line, s):
    for (s0, z0), (s1, z1) in zip(line, line[1:]):
        if s1 - s0 > 1e-6 and s0 - 1e-6 <= s <= s1 + 1e-6:
            return s0, z0, s1, z1
    (s0, z0), (s1, z1) = (line[0], line[1]) if s < line[0][0] else (line[-2], line[-1])
    return s0, z0, s1, z1


def clip_above(poly, line, lift, cs):
    """Keep z >= line(s) + lift (perpendicular)."""
    s0, z0, s1, z1 = seg_at(line, cs)
    m = (z1 - z0) / (s1 - s0)
    b = z0 - m * s0 + lift * math.sqrt(1 + m * m)
    return clip(poly, m, -1, -b)


def clip_below(poly, line, lift, cs):
    s0, z0, s1, z1 = seg_at(line, cs)
    m = (z1 - z0) / (s1 - s0)
    b = z0 - m * s0 + lift * math.sqrt(1 + m * m)
    return clip(poly, -m, 1, b)


def collinear(r):
    out = [r[0]]
    for i in range(1, len(r) - 1):
        a, b, c = out[-1], r[i], r[i + 1]
        cross = (b[0] - a[0]) * (c[1] - b[1]) - (b[1] - a[1]) * (c[0] - b[0])
        if abs(cross) > 1e-7:
            out.append(b)
    out.append(r[-1])
    return out


def nosing1(y):
    """Height of flight 1's nosing line over y (rises from the band to the landing)."""
    return R + (y - BAND) * R / G


def nosing2(y):
    return H / 2 + R + (LF - y) * R / G


def fill_around(f, g, mat, s0, z0, s1, z1, d0, d1, pad=0.0):
    """A rectangle of the face with its openings left out (as up to four pieces each)."""
    pieces = [(s0, z0, s1, z1)]
    for (a, b, c, d) in f.ops:
        a, b, c, d = a - pad, b + pad, c - pad, d + pad
        nxt = []
        for (p0, q0, p1, q1) in pieces:
            if b <= p0 or a >= p1 or d <= q0 or c >= q1:
                nxt.append((p0, q0, p1, q1))
                continue
            if a > p0:
                nxt.append((p0, q0, a, q1))
            if b < p1:
                nxt.append((b, q0, p1, q1))
            if c > q0:
                nxt.append((max(a, p0), q0, min(b, p1), c))
            if d < q1:
                nxt.append((max(a, p0), d, min(b, p1), q1))
        pieces = nxt
    for (p0, q0, p1, q1) in pieces:
        if p1 - p0 > 1e-3 and q1 - q0 > 1e-3:
            f.slab(g, mat, rect(p0, q0, p1, q1), d0, d1)


def soffit(g, cage, v):
    """The underside of flight 2 seen from the ground: panels, ribs or a light strip."""
    kind = v.get("soffit")
    if not kind:
        return
    waist = v["steps"].get("waist", 0.2) / math.cos(PITCH)
    z0 = flight_line_y(BAND, 2) - waist
    z1 = flight_line_y(LF, 2) - waist
    o = V((0.0, BAND, z0))
    e1 = V((1, 0, 0))
    e2 = V((0, LF - BAND, z1 - z0))
    ln = e2.length
    e2.normalize()
    w = cage.x2
    mat = v.get("soffit_mat", "plaster")
    if kind == "panels":
        cols, rows = 2, 3
        for i in range(cols):
            for j in range(rows):
                a, b = 0.12 + (w - 0.24) * i / cols + 0.05, 0.12 + (w - 0.24) * (i + 1) / cols - 0.05
                c, d = 0.15 + (ln - 0.3) * j / rows + 0.05, 0.15 + (ln - 0.3) * (j + 1) / rows - 0.05
                g.prism(mat, rect(a, c, b, d), e1, e2, o, 0.0, -0.02)
                g.prism(mat, rect(a + 0.07, c + 0.07, b - 0.07, d - 0.07), e1, e2, o, 0.0, -0.045, inset=0.025)
    elif kind == "ribs":
        # beams down the soffit's length, a cove at each side
        n = 4
        for j in range(n):
            c = 0.15 + (w - 0.3) * j / (n - 1)
            g.prism(mat, rect(c - 0.06, 0.0, c + 0.06, ln), e1, e2, o, 0.0, -0.09, inset=0.012)
    elif kind == "light":
        g.prism(mat, rect(0.08, 0.1, w - 0.08, ln - 0.1), e1, e2, o, 0.0, -0.03, inset=0.01)
        g.prism("emit", rect(w / 2 - 0.04, 0.4, w / 2 + 0.04, ln - 0.4), e1, e2, o, -0.03, -0.035)


def upper_frames(g, f, wl, line, top):
    """Moulded rectangles on the wall above the dado (boiserie), raking with the stair."""
    mat = wl.get("frame_mat", "trim")
    pw = wl.get("frame_w", 1.5)
    h = wl.get("frame_h", 1.6)
    gap = 0.35
    for (s0, z0), (s1, z1) in zip(line, line[1:]):
        if s1 - s0 < 1e-6:
            continue
        m = (z1 - z0) / (s1 - s0)
        k = math.sqrt(1 + m * m)
        n = max(1, int(round((s1 - s0) / pw)))
        for i in range(n):
            a = s0 + (s1 - s0) * i / n + 0.12
            b = s0 + (s1 - s0) * (i + 1) / n - 0.12
            za = z0 + m * (a - s0) + (top + gap) * k
            zb = z0 + m * (b - s0) + (top + gap) * k
            quad = [(a, za), (b, zb), (b, zb + h), (a, za + h)]
            if f.in_opening(quad, 0.2) or max(za, zb) + h > TOP - 0.4:
                continue
            path = [f.p(s, z) for (s, z) in quad]
            g.sweep(mat, [(0, 0), (0, 0.012), (0.012, 0.022), (0.03, 0.022), (0.04, 0.01), (0.045, 0)], path, f.n, closed=True)


def deco_ribs(g, f, wl, line, z_from):
    """Three thin horizontal ribs above the tiles (1930s banding), following the floor line."""
    for k in range(3):
        f.run(g, wl.get("rib_mat", "plaster"), prof_rect(0.022, 0.012, 0.003), line, lift=z_from + 0.12 + k * 0.07)


def services(g, f, s, z, kind):
    rot = rot_to(f.n)
    if kind == "grille":
        f.slab(g, "alu", rect(s - 0.3, z - 0.15, s + 0.3, z + 0.15), 0.0, 0.025, inset=0.006)
        for i in range(9):
            zz = z - 0.12 + i * 0.03
            f.slab(g, "dark", rect(s - 0.26, zz - 0.006, s + 0.26, zz + 0.006), 0.025, 0.027)
    elif kind == "call_point":
        f.slab(g, "red", rect(s - 0.045, z - 0.045, s + 0.045, z + 0.045), 0.0, 0.05, inset=0.006)
        f.slab(g, "trim", rect(s - 0.03, z - 0.03, s + 0.03, z + 0.03), 0.05, 0.053)
    elif kind == "emergency":
        f.slab(g, "trim", rect(s - 0.17, z - 0.05, s + 0.17, z + 0.05), 0.0, 0.06, inset=0.01)
        f.slab(g, "emit", rect(s - 0.13, z - 0.03, s + 0.13, z + 0.01), 0.06, 0.062)
    elif kind == "cctv":
        g.box("trim", f.p(s, z, 0.02), (0.12 if abs(f.n.x) < 0.5 else 0.04, 0.04 if abs(f.n.x) < 0.5 else 0.12, 0.12), c=0.01)
        g.box("trim", f.p(s, z - 0.08, 0.16), (0.1, 0.1, 0.1), c=0.02)
        g.lathe("dark", [(0, 0), (0.03, 0), (0.03, 0.04), (0, 0.04)], f.p(s, z - 0.1, 0.2), n=10, rot=rot)
    elif kind == "switch":
        f.slab(g, "trim", rect(s - 0.04, z - 0.04, s + 0.04, z + 0.04), 0.0, 0.012, inset=0.003)
    elif kind == "hose_reel":
        f.slab(g, "red", rect(s - 0.4, z - 0.4, s + 0.4, z + 0.4), 0.0, 0.25, inset=0.01)
        f.slab(g, "glass", rect(s - 0.33, z - 0.33, s + 0.33, z + 0.33), 0.25, 0.255)
        g.torus("red", f.p(s, z, 0.13), 0.22, 0.04, rot, n=20, m=8)
    elif kind == "notice":
        f.slab(g, "wood", rect(s - 0.45, z - 0.3, s + 0.45, z + 0.3), 0.0, 0.02, inset=0.006)
        rng = random.Random(int(s * 10 + z))
        for i in range(6):
            ss = s - 0.35 + rng.uniform(0, 0.7)
            zz = z - 0.2 + rng.uniform(0, 0.4)
            f.slab(g, "paper", rect(ss - 0.1, zz - 0.14, ss + 0.1, zz + 0.14), 0.02, 0.022 + i * 0.0005, tone=rng.uniform(0.85, 1.1))


def wayfinding(g, f, line, wl):
    """A painted band at shoulder height following the floor line, raised a hair."""
    pieces = cut_line(offset_line(line, 1.45), f.ops, 0.15)
    for pc in pieces:
        for (s0, z0), (s1, z1) in zip(pc, pc[1:]):
            if s1 - s0 < 1e-4:
                continue
            m = (z1 - z0) / (s1 - s0)
            k = math.sqrt(1 + m * m)
            quad = [(s0, z0), (s1, z1), (s1, z1 + 0.18 * k), (s0, z0 + 0.18 * k)]
            f.slab(g, wl.get("band_mat", "tile_dark"), quad, 0.0, 0.003)
            quad2 = [(s0, z0 + 0.22 * k), (s1, z1 + 0.22 * k), (s1, z1 + 0.25 * k), (s0, z0 + 0.25 * k)]
            f.slab(g, wl.get("band_mat", "tile_dark"), quad2, 0.0, 0.003)


def chequer(g, xa, xb, ya, yb, z, mat):
    """Raised dashes of a chequer plate, alternating directions."""
    p = 0.045
    i = 0
    y = ya + p / 2
    while y < yb - p / 4:
        x = xa + p / 2 + (p / 2 if i % 2 else 0)
        j = 0
        while x < xb - p / 4:
            if (i + j) % 2:
                g.box(mat, (x, y, z + 0.0015), (0.026, 0.007, 0.003))
            else:
                g.box(mat, (x, y, z + 0.0015), (0.007, 0.026, 0.003))
            x += p
            j += 1
        y += p / 2
        i += 1


def steel_flights(g, cage, v):
    """A steel stair: chequer plate treads on angle cleats, open risers, channel stringers, the
    landing a plate on joists."""
    m = v["steps"]["tread"]
    for f, (xa, xb) in ((1, (cage.x1, W - 0.04)), (2, (0.04, cage.x2))):
        dirn = 1 if f == 1 else -1
        zb = 0.0 if f == 1 else H / 2
        for k in range(N - 1):
            y_r = BAND + k * G if f == 1 else LF - k * G
            z1 = zb + (k + 1) * R
            ya, yb = sorted((y_r - dirn * 0.02, y_r + dirn * (G - 0.0)))
            g.bx(m, xa + 0.06, ya, z1 - 0.008, xb - 0.06, yb, z1, c=0.002)
            g.bx(m, xa + 0.06, ya, z1 - 0.05, xb - 0.06, ya + 0.008, z1, c=0.001)   # the bent nosing
            chequer(g, xa + 0.08, xb - 0.08, ya + 0.01, yb - 0.01, z1, m)
            for x in (xa + 0.065, xb - 0.065):
                g.bx(m, x - 0.004, ya + 0.02, z1 - 0.06, x + 0.004, yb - 0.02, z1 - 0.008)
        # the channel stringers along both edges, top and foot parallel to the pitch
        for x in (xa, xb):
            line = (lambda y: flight_line_y(y, f))
            if f == 1:
                y0, y1 = BAND - 0.05, LF + 0.05
            else:
                y0, y1 = LF + 0.05, BAND - 0.05
            pts = []
            for (yy, top) in ((y0, True), (y1, True), (y1, False), (y0, False)):
                zc = line(min(max(yy, BAND), LF)) + (0.12 if top else -0.18)
                pts.append((yy, max(zc, 0.0) if f == 1 else zc))
            g.prism(m, pts, (0, 1, 0), (0, 0, 1), (x - 0.06, 0, 0), 0, 0.012)
            for zz in (0.12, -0.18):
                pa = V((x - 0.06, y0, line(min(max(y0, BAND), LF)) + zz))
                pb = V((x - 0.06, y1, line(min(max(y1, BAND), LF)) + zz))
                g.prism(m, [(pa.y, pa.z - 0.006), (pb.y, pb.z - 0.006), (pb.y, pb.z + 0.006), (pa.y, pa.z + 0.006)], (0, 1, 0), (0, 0, 1),
                        (x - 0.06 - (0.07 if x == xa else -0.012), 0, 0), 0, 0.07)
    # the landing and the upper band: plate on joists
    for (y0, y1, z) in ((LF, L, H / 2), (-0.01, BAND, H)):
        g.bx(m, 0, y0, z - 0.01, W, y1, z, c=0.002)
        chequer(g, 0.05, W - 0.05, y0 + 0.05, y1 - 0.05, z, m) if y0 > 0 else None
        nj = int((y1 - y0) / 0.6)
        for j in range(nj + 1):
            y = y0 + 0.05 + (y1 - y0 - 0.1) * j / max(1, nj)
            g.bx(m, 0, y - 0.04, z - 0.25, W, y + 0.04, z - 0.01)
        g.bx(m, 0, (y0 if y0 > 0 else y1) - 0.06, z - 0.3, W, (y0 if y0 > 0 else y1) + 0.06, z - 0.01)
    # posts carrying the landing
    for x in (cage.x2, cage.x1):
        g.bx(m, x - 0.05, LF - 0.05, 0, x + 0.05, LF + 0.05, H / 2 - 0.3)
        g.bx(m, x - 0.12, LF - 0.12, 0, x + 0.12, LF + 0.12, 0.015)


def floors(g, cage, v):
    """The walking surfaces' finish: the ground (band and the nook under flight 2), the landing
    and the upper band. Tiles with joints, a border, or sawn joints in a slab."""
    fl = v.get("floor")
    if not fl:
        return
    rng = random.Random(17)
    areas = [(0.0, 0.0, W, LF, 0.0), (0.0, LF, W, L, H / 2), (0.0, 0.0, W, BAND, H)]
    kind = fl["kind"]
    for (x0, y0, x1, y1, z) in areas:
        if v.get("steel") and z > 0:
            continue
        def skip(x, y):
            return z == 0.0 and x > cage.x1 - 0.05 and y > BAND - 0.05 and not v.get("steel")
        if kind == "tiles":
            t = fl.get("size", 0.2)
            border = fl.get("border", 0.0)
            j = 0
            y = y0 + border
            while y < y1 - border - 1e-3:
                i = 0
                x = x0 + border
                while x < x1 - border - 1e-3:
                    xa, ya = x + 0.0015, y + 0.0015
                    xb, yb = min(x + t, x1 - border) - 0.0015, min(y + t, y1 - border) - 0.0015
                    if not skip((xa + xb) / 2, (ya + yb) / 2) and xb > xa and yb > ya:
                        tone = (fl.get("dark", 0.55) if (i + j) % 2 and fl.get("checker") else 1.0) * (1 + rng.uniform(-0.04, 0.04))
                        g.bx(fl.get("mat", "floor"), xa, ya, z, xb, yb, z + 0.006, c=0.0015, tone=tone)
                    x += t
                    i += 1
                y += t
                j += 1
            if border:
                bm = fl.get("border_mat", "terrazzo_dark")
                for (a, b, c, d) in ((x0, y0, x1, y0 + border), (x0, y1 - border, x1, y1), (x0, y0, x0 + border, y1), (x1 - border, y0, x1, y1)):
                    if not skip((a + c) / 2, (b + d) / 2):
                        g.bx(bm, a + 0.002, b + 0.002, z, c - 0.002, d - 0.002, z + 0.006, c=0.0015)
        elif kind == "terrazzo":
            # one poured field with brass strips in a grid and a dark border
            mat = fl.get("mat", "terrazzo")
            g.bx(mat, x0, y0, z, x1, y1, z + 0.004)
            bw = 0.25
            g.bx(fl.get("border_mat", "terrazzo_dark"), x0, y0, z, x1, y0 + bw, z + 0.005)
            g.bx(fl.get("border_mat", "terrazzo_dark"), x0, y1 - bw, z, x1, y1, z + 0.005)
            g.bx(fl.get("border_mat", "terrazzo_dark"), x0, y0, z, x0 + bw, y1, z + 0.005)
            g.bx(fl.get("border_mat", "terrazzo_dark"), x1 - bw, y0, z, x1, y1, z + 0.005)
            step = fl.get("grid", 1.0)
            x = x0 + bw + step
            while x < x1 - bw - 0.1:
                g.bx("brass", x - 0.003, y0 + bw, z, x + 0.003, y1 - bw, z + 0.0055)
                x += step
            y = y0 + bw + step
            while y < y1 - bw - 0.1:
                g.bx("brass", x0 + bw, y - 0.003, z, x1 - bw, y + 0.003, z + 0.0055)
                y += step
        elif kind == "joints":
            step = fl.get("size", 1.5)
            x = x0
            while x < x1 - 1e-3:
                y = y0
                while y < y1 - 1e-3:
                    xb, yb = min(x + step, x1), min(y + step, y1)
                    if not skip((x + xb) / 2, (y + yb) / 2):
                        g.bx(fl.get("mat", "concrete"), x + 0.004, y + 0.004, z, xb - 0.004, yb - 0.004, z + 0.008, c=0.003,
                             tone=1 + rng.uniform(-0.06, 0.06))
                    y += step
                x += step


def main():
    o = args()
    os.makedirs(OUT, exist_ok=True)
    allv = studies()
    for k in o["only"]:
        v = allv[k]
        clear()
        g, lights = build(v)
        to_blender(g, o["wire"])
        setup_scene(o, lights, v)
        tris = sum(len(bk["f"]) for bk in g.b.values())
        print("study %d: %d faces, %d materials" % (k, tris, len(g.b)))
        for vn in o["views"]:
            cam = camera(vn)
            bpy.context.scene.camera = cam
            path = os.path.join(OUT, "v%d_%s.png" % (k, vn))
            bpy.context.scene.render.filepath = path
            bpy.ops.render.render(write_still=True)
            print("wrote", path)


main()
