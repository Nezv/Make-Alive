"""What batch 66 (gym and gun shop) shares: bent round bars, tapered limbs and the finishing of a prop."""
import math

from mathutils import Vector

import common as c
from common import kit


def rounded(points, bend, steps=5):
    """A 3D polyline with its inner corners rounded over `bend` metres."""
    P = [Vector(q) for q in points]
    out = [P[0]]
    for a, b, d in zip(P, P[1:], P[2:]):
        u, v = a - b, d - b
        k = min(bend, u.length * 0.49, v.length * 0.49)
        s, e = b + u.normalized() * k, b + v.normalized() * k
        for i in range(steps + 1):
            t = i / steps
            out.append(s * (1 - t) ** 2 + b * 2 * t * (1 - t) + e * t * t)
    out.append(P[-1])
    return out


def bar(p, points, r, slot="metal", bend=0.06, n=8, part="body", steps=5):
    pts = rounded(points, bend, steps) if len(points) > 2 and bend > 0 else points
    p.add(part, c.tube(pts, r, n, closed=False, slot=slot))


def cyl(p, axis, t0, t1, at, r, slot="metal", n=16, bev=0.0015, part="body"):
    """A cylinder along `axis` from t0 to t1; `at` is the other two coordinates (x: y,z; y: x,z; z: x,y)."""
    p.add(part, kit.cyl(r, t0, t1, at, axis, n, slot=slot, bev=bev, seg=1))


def box(p, x0, x1, y0, y1, z0, z1, slot="metal", bev=0.004, seg=1, part="body"):
    p.add(part, c.box(x0, x1, y0, y1, z0, z1, slot=slot, bev=bev, seg=seg))


def taper(points, radii, n=8, slot="paper"):
    """A round limb whose radius changes along its points."""
    P = [Vector(q) for q in points]
    rings, side = [], None
    for i, q in enumerate(P):
        t = (P[min(i + 1, len(P) - 1)] - P[max(i - 1, 0)]).normalized()
        side = t.orthogonal().normalized() if side is None else (side - t * side.dot(t)).normalized()
        up = t.cross(side)
        rings.append([q + (side * math.cos(2 * math.pi * k / n) + up * math.sin(2 * math.pi * k / n)) * radii[i]
                      for k in range(n)])
    return c.loft(rings, slot)


def finish(p, w, h, d, interact_y=None, interact_z=None, front=0.6, col=None):
    p.anchors["front"] = (0.0, 0.0, d / 2 + front)
    p.anchors["interact"] = (0.0, h / 2 if interact_y is None else interact_y, d / 2 if interact_z is None else interact_z)
    p.col = col or [(-w / 2, w / 2, 0.0, h, -d / 2, d / 2)]
    return p
