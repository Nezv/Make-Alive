"""The indoor palm (S107 batch 68): `potted_palm`. 1.16 x 1.88 x 1.16 m.

A tapered glazed pot with a rim on a saucer, soil and pebbles, a ringed trunk of old leaf bases, and arching fronds:
each a curved midrib with many narrow folded leaflets, young ones upright in the middle."""
import math
import random

import bmesh

import common as c
from common import kit

W, H, D = 1.16, 1.88, 1.16
HW = W / 2
Y = c.Vector((0.0, 1.0, 0.0))


def leaflet(a, along, side, length, width):
    """A narrow folded blade from a: two quads either side of its crease, both faces."""
    d = (side * 1.0 + along * 0.75 - Y * 0.30).normalized()
    across = d.cross(Y).normalized()
    mid = a + d * length * 0.45 - Y * length * 0.04
    tip = a + d * length - Y * length * 0.20
    bm = bmesh.new()
    pts = [a, mid + across * width / 2 + Y * 0.008, tip, mid - across * width / 2 + Y * 0.008, mid]
    for flip, drop in ((False, 0.0), (True, 0.0012)):
        v = [bm.verts.new(q - Y * drop) for q in pts]
        for tri in ((0, 1, 4), (4, 1, 2), (0, 4, 3), (4, 2, 3)):
            bm.faces.new([v[i] for i in (reversed(tri) if flip else tri)])
    return c.piece(bm, "fabric")


def frond(p, start, azimuth, rise, reach, droop, rng):
    out = c.Vector((math.sin(azimuth), 0.0, math.cos(azimuth)))

    def at(t):
        return start + out * reach * t + Y * (rise * math.sin(t * math.pi * 0.62) - droop * t * t)

    pts = [at(i / 10) for i in range(11)]
    p.add("body", c.tube(pts[:6], 0.009, 5, closed=False, slot="wood"))
    p.add("body", c.tube(pts[5:], 0.0045, 4, closed=False, slot="fabric"))
    n = 15
    for k in range(n):
        t = 0.16 + 0.82 * k / n
        a = at(t)
        along = (at(min(1.0, t + 0.05)) - a).normalized()
        side = along.cross(Y).normalized()
        length = 0.27 * math.sin(math.pi * (0.18 + 0.75 * t)) * rng.uniform(0.85, 1.1)
        for s in (-1, 1):
            p.add("body", leaflet(a, along, side * s, length, 0.034))
    end = at(1.0)
    p.add("body", leaflet(end, (end - at(0.93)).normalized(), out * 0.01, 0.14, 0.030))


def potted_palm():
    rng = random.Random(68)
    p = c.Prop("potted_palm", "potted_palm")
    add = lambda *q: p.add("body", *q)
    add(kit.lathe([(0.0, 0.215), (0.008, 0.235), (0.032, 0.240), (0.032, 0.195), (0.020, 0.190)], (0, 0, 0), "y", 32,
                  slot="plastic", bev=0))
    add(kit.lathe([(0.02, 0.165), (0.10, 0.178), (0.38, 0.225), (0.40, 0.245), (0.44, 0.245), (0.445, 0.232),
                   (0.44, 0.212), (0.38, 0.205)], (0, 0, 0), "y", 36, slot="enamel", bev=0))
    for y, r in ((0.12, 0.184), (0.15, 0.189)):
        add(kit.lathe([(y - 0.007, r - 0.004), (y, r + 0.002), (y + 0.007, r)], (0, 0, 0), "y", 36, slot="enamel", bev=0))
    add(kit.cyl(0.207, 0.385, 0.400, (0, 0), "y", 32, slot="plastic", bev=0))
    for _ in range(60):
        a, r = rng.uniform(0, 6.3), rng.uniform(0.07, 0.19)
        s = rng.uniform(0.010, 0.020)
        add(kit.lathe([(0.0, s), (s * 0.7, s * 0.7), (s, 0.0)], (r * math.cos(a), 0.398, r * math.sin(a)), "y", 6,
                      slot="wood" if rng.random() < 0.6 else "paper", bev=0))
    prof = []
    y, r = 0.39, 0.062
    while y < 1.15:
        prof += [(y, r * 0.82), (y + 0.050, r * 1.12), (y + 0.058, r * 0.80)]
        y += 0.062
        r *= 0.965
    add(kit.lathe(prof, (0, 0, 0), "y", 11, slot="wood", bev=0))
    top = c.Vector((0.0, y - 0.03, 0.0))
    add(kit.lathe([(y - 0.06, 0.040), (y + 0.06, 0.030), (y + 0.16, 0.012)], (0, 0, 0), "y", 10, slot="fabric", bev=0))
    for i in range(9):
        frond(p, top, i * 2 * math.pi / 9 + rng.uniform(-0.15, 0.15), rng.uniform(0.38, 0.50), rng.uniform(0.50, 0.56),
              rng.uniform(0.38, 0.55), rng)
    for i in range(5):
        frond(p, top + Y * 0.08, i * 2 * math.pi / 5 + 0.5, rng.uniform(0.66, 0.70), rng.uniform(0.24, 0.36), 0.12, rng)
    p.anchors["front"] = (0.0, 0.0, HW + 0.4)
    p.anchors["interact"] = (0.0, 1.0, 0.0)
    p.col = [(-HW, HW, 0.0, H, -HW, HW)]
    return p


BUILDERS = {"potted_palm": potted_palm}
