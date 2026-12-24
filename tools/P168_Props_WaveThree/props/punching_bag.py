"""The heavy bag on its own stand (batch 66), not lootable: `punching_bag`. 0.90 x 2.16 x 1.30 m.

A steel stand with its back to the wall: a base with weight plates on the pegs, one thick upright, an arm reaching
forward with a brace, and the stitched bag hanging on four chains from a swivel."""
import math

import common as c
from common import kit
import gym66kit as g

W, H, D = 0.90, 2.16, 1.30
HW, BACK, FRONT = W / 2, -D / 2, D / 2
BZ = 0.200                  # the bag hangs here
UZ = -0.450


def stand(p):
    for s in (-1, 1):
        g.bar(p, [(0, 0.045, UZ), (s * 0.400, 0.045, BZ), (s * 0.400, 0.045, BZ + 0.400)], 0.035, "metal", 0.12, 10)
        g.box(p, s * 0.400 - 0.045, s * 0.400 + 0.045, 0.0, 0.082, BZ + 0.360, FRONT, "plastic", 0.016, 2)
        g.bar(p, [(s * 0.060, 0.045, UZ), (s * 0.400, 0.045, BACK + 0.070)], 0.035, "metal", 0, 10)
        g.box(p, s * 0.400 - 0.045, s * 0.400 + 0.045, 0.0, 0.082, BACK, BACK + 0.100, "plastic", 0.016, 2)
        # a weight plate on a peg at each back corner
        x, z = s * 0.320, BACK + 0.140
        g.cyl(p, "y", 0.040, 0.230, (x, z), 0.022, "metal", 12)
        for k in range(2):
            p.add("body", kit.lathe([(0.082 + 0.045 * k, 0.024), (0.082 + 0.045 * k, 0.120), (0.092 + 0.045 * k, 0.130),
                                     (0.116 + 0.045 * k, 0.130), (0.124 + 0.045 * k, 0.120), (0.124 + 0.045 * k, 0.024)],
                                    (x, 0, z), "y", 24, slot="plastic", bev=0.002, seg=1, closed=True))
    g.box(p, -0.070, 0.070, 0.0, 0.095, UZ - 0.090, UZ + 0.070, "metal", 0.014, 2)
    g.box(p, -0.042, 0.042, 0.090, 2.120, UZ - 0.042, UZ + 0.042, "metal", 0.012, 2)
    g.box(p, -0.038, 0.038, 2.050, 2.126, UZ, BZ + 0.060, "metal", 0.012, 2)
    g.box(p, -0.045, 0.045, 2.115, H, UZ - 0.045, UZ + 0.045, "plastic", 0.008)
    g.bar(p, [(0, 1.690, UZ), (0, 2.070, UZ + 0.380)], 0.030, "metal", 0, 10)
    g.cyl(p, "y", 2.000, 2.055, (0.0, BZ), 0.022, "metal", 12)
    g.cyl(p, "y", 1.975, 2.000, (0.0, BZ), 0.032, "enamel", 14, 0.004)


def link(p, a, b, i):
    """One oval chain link from a towards b."""
    a, b = c.Vector(a), c.Vector(b)
    t = (b - a).normalized()
    u = t.orthogonal().normalized()
    if i % 2:
        u = t.cross(u)
    mid, half = (a + b) / 2, (b - a).length * 0.66
    pts = [mid + t * half * math.cos(k * math.pi / 5) + u * 0.011 * math.sin(k * math.pi / 5) for k in range(10)]
    p.add("body", c.tube(pts, 0.0035, 5, closed=True, slot="metal"))


def chain(p, a, b, n):
    a, b = c.Vector(a), c.Vector(b)
    for i in range(n):
        link(p, a.lerp(b, i / n), a.lerp(b, (i + 1) / n), i)


def bag(p):
    top, bottom, r = 1.640, 0.500, 0.185
    prof = [(bottom, 0.0), (bottom + 0.004, r - 0.070), (bottom + 0.020, r - 0.022), (bottom + 0.055, r - 0.004),
            (bottom + 0.200, r), (1.100, r + 0.006), (top - 0.140, r), (top - 0.045, r - 0.006), (top - 0.012, r - 0.028),
            (top, r - 0.075), (top + 0.004, 0.0)]
    p.add("body", kit.lathe(prof, (0, 0, BZ), "y", 32, slot="fabric", bev=0))
    for y, rr in ((bottom + 0.060, r - 0.002), (bottom + 0.200, r + 0.001), (top - 0.140, r + 0.001), (top - 0.050, r - 0.004)):
        pts = [(rr * math.cos(2 * math.pi * i / 36), y, BZ + rr * math.sin(2 * math.pi * i / 36)) for i in range(36)]
        p.add("body", c.tube(pts, 0.006, 5, closed=True, slot="plastic"))
    # the leather bands top and bottom, the seam down the side and a blank patch on the front
    for y0, y1, rr in ((top - 0.135, top - 0.055, r + 0.002), (bottom + 0.065, bottom + 0.195, r + 0.002)):
        p.add("body", kit.lathe([(y0, rr - 0.006), (y0, rr), (y1, rr), (y1, rr - 0.006)], (0, 0, BZ), "y", 32,
                                slot="plastic", bev=0, closed=True))
    g.bar(p, [(r + 0.005, bottom + 0.200, BZ), (r + 0.010, 1.100, BZ), (r + 0.004, top - 0.140, BZ)], 0.004, "plastic", 0, 5)
    ring = []
    for y in (0.980, 1.200):
        ring.append([((r + 0.008) * math.sin(a), y, BZ + (r + 0.008) * math.cos(a)) for a in
                     [-0.55 + 0.11 * i for i in range(11)]])
    ring = [ring[0] + list(reversed(ring[1]))]
    ring.append([(x * 0.99, y, BZ + (z - BZ) * 0.99) for x, y, z in ring[0]])
    for i in range(10):
        a, b = -0.55 + 0.11 * i, -0.55 + 0.11 * (i + 1)
        rr = r + 0.0085
        quad = [(rr * math.sin(t), y, BZ + rr * math.cos(t)) for t, y in ((a, 1.000), (b, 1.000), (b, 1.200), (a, 1.200))]
        bm = c.bmesh.new()
        bm.faces.new([bm.verts.new(q) for q in quad])
        p.add("body", c.piece(bm, "enamel"))
    # straps, rings and the four chains to the swivel
    ring_at = (0.0, 1.830, BZ)
    for i in range(4):
        a = math.pi / 4 + i * math.pi / 2
        x, z = math.cos(a), math.sin(a)
        g.bar(p, [(x * (r + 0.008), top - 0.110, BZ + z * (r + 0.008)), (x * (r - 0.010), top - 0.012, BZ + z * (r - 0.010)),
                  (x * (r - 0.030), top + 0.030, BZ + z * (r - 0.030))], 0.014, "plastic", 0.02, 6)
        chain(p, (x * (r - 0.030), top + 0.030, BZ + z * (r - 0.030)), ring_at, 7)
    chain(p, ring_at, (0.0, 1.980, BZ), 4)


def punching_bag():
    p = c.Prop("punching_bag", "punching_bag")
    stand(p)
    bag(p)
    return g.finish(p, W, H, D, 1.20, BZ + 0.20,
                    col=[(-0.195, 0.195, 0.50, 1.65, BZ - 0.195, BZ + 0.195), (-0.07, 0.07, 0.0, H, UZ - 0.09, UZ + 0.07),
                         (-0.05, 0.05, 2.04, H, UZ + 0.07, BZ + 0.06), (-HW, HW, 0.0, 0.09, BACK, BACK + 0.28),
                         (-HW, -0.355, 0.0, 0.09, BACK + 0.28, FRONT), (0.355, HW, 0.0, 0.09, BACK + 0.28, FRONT)])


BUILDERS = {"punching_bag": punching_bag}
