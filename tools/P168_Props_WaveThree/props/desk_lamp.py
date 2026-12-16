"""The jointed desk lamp (S107 batch 25), not lootable: `desk_lamp`. 0.20 x 0.45 x 0.45 m.

A weighted round base at the back, a lower arm rising forward to an elbow, a second arm reaching forward and down to the
head, balance springs along both arms, pivot discs at every joint, and a cone head with a ribbed hood and a bulb that
points down at the work. The flex leaves the base at the back. The anchor `light` is the middle of the bulb."""
import math

import common as c
from common import kit

W, H, D = 0.20, 0.45, 0.45
HW, HD = W / 2, D / 2
BASE_Z = -0.130                  # base centre
A = (BASE_Z, 0.050)              # lower pivot (z, y)
B = (-0.010, 0.428)              # the elbow
C = (0.095, 0.340)               # the head pivot
HEAD_TILT = math.radians(38)     # the head's axis, from straight down towards +z


def lerp(p, q, t):
    return (p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t)


def pair_of_bars(p, a, b, r=0.0050, gap=0.016, slot="metal"):
    for s in (-1, 1):
        p.add("body", c.tube([(s * gap / 2, a[1], a[0]), (s * gap / 2, b[1], b[0])], r, 8, closed=False, slot=slot))


def desk_lamp():
    p = c.Prop("desk_lamp", "desk_lamp")
    # the base: a weighted disc with a rubber ring on the floor
    p.add("body", kit.lathe([(0.0, 0.0), (0.0, 0.082), (0.004, 0.090), (0.014, 0.092), (0.026, 0.084), (0.034, 0.060),
                             (0.040, 0.034), (0.052, 0.026)], (0, 0, BASE_Z), "y", 32, slot="metal", bev=0))
    p.add("body", kit.lathe([(0.0, 0.084), (0.003, 0.092), (0.006, 0.086)], (0, 0, BASE_Z), "y", 32, slot="plastic", bev=0))
    # the pivot post on the base
    p.add("body", c.box(-0.016, 0.016, 0.040, 0.062, BASE_Z - 0.014, BASE_Z + 0.014, slot="metal", bev=0.003, seg=2))
    # arms: pairs of tubes, with a gap that shows the springs
    pair_of_bars(p, A, B)
    pair_of_bars(p, B, C)
    # springs: coil along the lower and the upper arm, a little off the bars
    for a, b, off in ((A, B, 0.012), (B, C, -0.012)):
        pts = []
        n = 36
        for i in range(n + 1):
            t = i / n
            q = lerp(lerp(a, b, 0.14), lerp(a, b, 0.86), t)
            ang = i * 1.6 * math.pi
            # the coil: an offset circle seen from the side, in the bar plane's normal direction (x) and up
            dz = b[0] - a[0]
            dy = b[1] - a[1]
            ln = math.hypot(dz, dy)
            nz, ny = -dy / ln, dz / ln
            r = 0.0075
            pts.append((r * math.cos(ang), q[1] + ny * (off + r * math.sin(ang)), q[0] + nz * (off + r * math.sin(ang))))
        p.add("body", c.tube(pts, 0.0011, 4, closed=False, slot="metal"))
    # joints: a disc on each side
    for pt in (A, B, C):
        for lo, hi in ((0.0095, 0.0160), (-0.0160, -0.0095)):
            p.add("body", kit.cyl(0.0120, lo, hi, (pt[1], pt[0]), "x", 14, slot="metal", bev=0.0008))
    # the head: a cone hood on a short stem, turned about the head pivot
    hood = kit.lathe([(0.0, 0.020), (0.024, 0.022), (0.048, 0.034), (0.074, 0.060), (0.096, 0.074), (0.104, 0.074),
                      (0.104, 0.070), (0.096, 0.070), (0.074, 0.056), (0.048, 0.030), (0.024, 0.018), (0.0, 0.016)],
                     (0, 0, 0), "y", 28, closed=True, slot="metal", bev=0)
    bulb = kit.lathe([(0.014, 0.012), (0.022, 0.015), (0.044, 0.026), (0.068, 0.030), (0.084, 0.023), (0.092, 0.0)],
                     (0, 0, 0), "y", 14, slot="enamel", bev=0)
    socket = kit.lathe([(0.0, 0.014), (0.016, 0.014), (0.022, 0.010)], (0, 0, 0), "y", 12, slot="plastic", bev=0)
    stem = kit.cyl(0.0095, -0.010, 0.030, (0.0, 0.0), "y", 12, slot="metal", bev=0.0008)
    # the head is built pointing +y (cone opening up): flip it to point down, tilt it forward, then put it at C
    for q in (hood, bulb, socket, stem):
        q.rot("X", math.pi)                  # the opening points down
        q.rot("X", -HEAD_TILT)               # and swings forward
        q.move(0.0, C[1], C[0])
        p.add("body", q)
    for s in (-1, 1):
        p.add("body", c.box(s * 0.0100 - 0.003, s * 0.0100 + 0.003, C[1] - 0.012, C[1] + 0.012, C[0] - 0.012, C[0] + 0.012,
                            slot="metal", bev=0.0008, seg=1))
    # the switch on the base, and the flex
    p.add("body", kit.cyl(0.0060, -0.012, 0.012, (0.020, BASE_Z + 0.0), "x", 10, slot="plastic", bev=0.0008))
    p.add("body", c.tube([(0.0, 0.020, BASE_Z - 0.088), (0.004, 0.008, BASE_Z - 0.092), (0.010, 0.006, -HD + 0.004)],
                         0.0030, 6, closed=False, slot="plastic"))
    p.anchors["light"] = (0.0, C[1] - 0.060 * math.cos(HEAD_TILT), C[0] + 0.060 * math.sin(HEAD_TILT))
    p.anchors["front"] = (0.0, 0.0, HD + 0.45)
    p.anchors["interact"] = (0.0, 0.020, BASE_Z)
    p.col = [(-0.100, 0.100, 0.0, 0.092, -HD, -0.038), (-0.030, 0.030, 0.092, H, -0.150, 0.020),
             (-0.080, 0.080, 0.205, 0.360, 0.000, HD)]
    return p


BUILDERS = {"desk_lamp": desk_lamp}
