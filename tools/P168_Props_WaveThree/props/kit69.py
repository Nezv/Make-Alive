"""Shapes shared by the warehouse and factory props (P373 batch 69)."""
import math

import common as c
from common import kit
from mathutils import Matrix, Vector


def prop(name):
    return c.Prop(name, name)


def done(p, w, h, d, col=None, interact_y=1.0, reach=0.6):
    """Anchors and collision. w, h, d is the outline; `col` boxes must together reach it."""
    p.anchors["front"] = (0.0, 0.0, d / 2 + reach)
    p.anchors["interact"] = (0.0, interact_y, d / 2)
    p.col = col or [(-w / 2, w / 2, 0.0, h, -d / 2, d / 2)]
    return p


def bx(p, x0, x1, y0, y1, z0, z1, slot="metal", bev=0.003, seg=1):
    p.add("body", c.box(x0, x1, y0, y1, z0, z1, slot=slot, bev=bev, seg=seg))


def cyl(p, r, a0, a1, at, axis="y", n=16, slot="metal", bev=0.002):
    p.add("body", kit.cyl(r, a0, a1, at, axis, n, slot=slot, bev=bev, seg=1))


def lathe(p, prof, at=(0, 0, 0), axis="y", n=20, slot="metal", closed=False, bev=0.0):
    p.add("body", kit.lathe(prof, at, axis, n, closed=closed, slot=slot, bev=bev, seg=1))


def rod(p, a, b, r, slot="metal", n=8):
    """A round bar from point a to point b."""
    a, b = Vector(a), Vector(b)
    d = b - a
    piece = kit.cyl(r, 0.0, d.length, (0, 0), "z", n, slot=slot, bev=0, seg=1)
    piece.transform(Matrix.Translation(a) @ Vector((0, 0, 1)).rotation_difference(d.normalized()).to_matrix().to_4x4())
    p.add("body", piece)


def beam(p, a, b, w, h, slot="metal", bev=0.003):
    """A rectangular bar from a to b: w across (level), h the other way."""
    a, b = Vector(a), Vector(b)
    t = (b - a).normalized()
    side = Vector((0, 1, 0)).cross(t)
    side = side.normalized() if side.length > 1e-4 else Vector((1, 0, 0))
    up = t.cross(side)
    rings = [[tuple(q + side * sx * w / 2 + up * sy * h / 2) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
             for q in (a, b)]
    piece = c.loft(rings, slot, bev, 1)
    import bmesh
    bmesh.ops.recalc_face_normals(piece.bm, faces=piece.bm.faces)
    p.add("body", piece)


def hose(p, points, r, slot="plastic", n=6):
    """A smooth cable through the points (Catmull-Rom)."""
    P = [Vector(q) for q in points]
    out = []
    for i in range(len(P) - 1):
        p0, p1, p2, p3 = P[max(i - 1, 0)], P[i], P[i + 1], P[min(i + 2, len(P) - 1)]
        for k in range(5):
            t = k / 5
            out.append(0.5 * (2 * p1 + (p2 - p0) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t
                              + (3 * p1 - p0 - 3 * p2 + p3) * t * t * t))
    out.append(P[-1])
    p.add("body", c.tube(out, r, n, closed=False, slot=slot))


def bolts(p, pts, axis="z", r=0.010, h=0.008, slot="metal"):
    """Hex heads standing on a face; pts are on the face, `axis` with a sign: '+z', '-x', '+y'."""
    s = 1 if axis[0] == "+" else -1
    a = "xyz".index(axis[1])
    for q in pts:
        at = [q[i] for i in range(3) if i != a]
        lo, hi = sorted((q[a], q[a] + s * h))
        p.add("body", kit.cyl(r, lo, hi, at, axis[1], 6, slot=slot, bev=0.0012, seg=1))


def handwheel(p, centre, r, axis="z", slot="metal", tube_r=0.011):
    """A spoked wheel facing along `axis`, with a knob on its rim."""
    cx, cy, cz = centre
    a = "xyz".index(axis)
    u, v = [(1, 2), (2, 0), (0, 1)][a]

    def at(t, rad, off=0.0):
        q = [cx, cy, cz]
        q[u] += rad * math.cos(t)
        q[v] += rad * math.sin(t)
        q[a] += off
        return tuple(q)

    p.add("body", c.tube([at(2 * math.pi * i / 24, r) for i in range(24)], tube_r, 6, slot=slot))
    for k in range(3):
        rod(p, at(0, 0), at(2 * math.pi * k / 3 + 0.5, r), tube_r * 0.7, slot)
    rod(p, at(0, 0, -0.03), at(0, 0, 0.015), tube_r * 2.0, slot, 12)
    rod(p, at(0.5, r, 0.0), at(0.5, r, 0.055), tube_r * 0.9, "plastic")


def wheel(p, x, y, z, r, w, hub="metal", n=20):
    """A tyre on an axle along x."""
    h = w / 2
    lathe(p, [(-h, r * 0.62), (-h, r * 0.90), (-h * 0.72, r), (h * 0.72, r), (h, r * 0.90), (h, r * 0.62)],
          (x, y, z), "x", n, "plastic")
    lathe(p, [(-h * 0.80, r * 0.10), (-h * 0.80, r * 0.63), (h * 0.80, r * 0.63), (h * 0.80, r * 0.10)],
          (x, y, z), "x", n, hub)
    for s in (-1, 1):
        lathe(p, [(s * h * 0.80, r * 0.22), (s * h * 1.02, r * 0.14)], (x, y, z), "x", 10, hub)


def carton(p, x, y, z, w, h, d, slot="paper"):
    """A taped cardboard box standing on y."""
    bx(p, x - w / 2, x + w / 2, y, y + h, z - d / 2, z + d / 2, slot, 0.006)
    bx(p, x - 0.030, x + 0.030, y + h - 0.002, y + h + 0.002, z - d / 2 - 0.0015, z + d / 2 + 0.0015, "wood", 0)
    bx(p, x - 0.030, x + 0.030, y + h * 0.62, y + h, z + d / 2, z + d / 2 + 0.002, "wood", 0)
    bx(p, x - w * 0.34, x - w * 0.06, y + h * 0.20, y + h * 0.48, z + d / 2, z + d / 2 + 0.0015, "enamel", 0)
    for i in range(5):
        bx(p, x - w * 0.31 + i * 0.022, x - w * 0.31 + i * 0.022 + 0.010, y + h * 0.23, y + h * 0.33,
           z + d / 2 + 0.0012, z + d / 2 + 0.0025, "plastic", 0)


def pallet(p, x, y, z, w=1.0, d=1.0):
    """A wooden pallet, its underside at y, 0.14 high."""
    for dz in (-d / 2 + 0.05, 0.0, d / 2 - 0.05):
        bx(p, x - w / 2, x + w / 2, y, y + 0.020, z + dz - 0.045, z + dz + 0.045, "wood", 0)
        for dx in (-w / 2 + 0.06, 0.0, w / 2 - 0.06):
            bx(p, x + dx - 0.055, x + dx + 0.055, y + 0.020, y + 0.115, z + dz - 0.045, z + dz + 0.045, "wood", 0)
    for i in range(7):
        cx = x - w / 2 + 0.055 + i * (w - 0.11) / 6
        bx(p, cx - 0.052, cx + 0.052, y + 0.115, y + 0.140, z - d / 2, z + d / 2, "wood", 0)


def drum(p, x, y, z, r=0.29, h=0.87, slot="plastic"):
    prof = [(0.0, r * 0.95), (0.012, r)]
    for t in (0.32, 0.66):
        prof += [(h * t - 0.022, r), (h * t, r * 1.045), (h * t + 0.022, r)]
    prof += [(h - 0.012, r), (h, r * 0.95), (h - 0.018, r * 0.90), (h - 0.018, r * 0.2)]
    lathe(p, prof, (x, y, z), "y", 24, slot)
    cyl(p, 0.030, y + h - 0.018, y + h - 0.004, (x + r * 0.55, z), "y", 10, "metal")
    lathe(p, [(h * 0.40, r + 0.003), (h * 0.58, r + 0.003)], (x, y, z), "y", 24, "paper")
