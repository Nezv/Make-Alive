"""The laboratory sink (S107 batch 47), not lootable: `lab_sink`. 0.90 x 1.30 x 0.62 m.

A bench-top sink unit in the school science lab, flat backed at its upstand: a cupboard on a recessed kick
under a pale worktop, a dark resin bowl inset in the top with its drain, a swan-neck tap arcing out of the
upstand over the bowl and two pillar taps with cross handles on the deck behind it. The deep rectangular
bowl set into a cabinet top sets it apart from the legged `utility_sink` and the wall trough `scrub_sink`."""
import math

import common as c
from common import kit

W, H, D = 0.90, 1.30, 0.62
HW, BACK, FRONT = W / 2, -D / 2, D / 2
TOP = 0.940                        # the worktop's top face
CZ = 0.020                         # the bowl's centre in z
FACE = 0.265                       # the carcass front; the doors stand proud of it


def ring(hx, hz, r, y, n=3):
    """A rounded-rectangle ring about the bowl centre, at height y."""
    pts = []
    for cx, cz, a0 in ((hx - r, hz - r, 0), (-(hx - r), hz - r, 90), (-(hx - r), -(hz - r), 180),
                       (hx - r, -(hz - r), 270)):
        for i in range(n + 1):
            a = math.radians(a0 + 90 * i / n)
            pts.append((cx + r * math.cos(a), y, CZ + cz + r * math.sin(a)))
    return pts


def cabinet(p):
    p.add("body", c.box(-0.380, 0.380, 0.0, 0.100, BACK + 0.045, FRONT - 0.135, slot="plastic", bev=0.004))
    for s in (-1, 1):
        x0, x1 = sorted((s * (HW - 0.040), s * HW))
        p.add("body", c.box(x0, x1, 0.100, 0.900, BACK, FRONT - 0.025, slot="enamel", bev=0.004, seg=2))
    p.add("body", c.box(-HW + 0.040, HW - 0.040, 0.100, 0.900, BACK, BACK + 0.018, slot="enamel", bev=0.002,
                        seg=1))
    p.add("body", c.box(-HW + 0.040, HW - 0.040, 0.100, 0.900, FACE - 0.020, FACE, slot="fabric", bev=0.001,
                        seg=1))
    # two cupboard doors with inset fields and vertical bar pulls by the meeting edges
    for cx in (-0.215, 0.215):
        p.add("body", c.box(cx - 0.195, cx + 0.195, 0.135, 0.825, FACE - 0.002, FACE + 0.022, slot="enamel",
                            bev=0.004, seg=2))
        p.add("body", c.box(cx - 0.150, cx + 0.150, 0.200, 0.760, FACE + 0.021, FACE + 0.026, slot="fabric",
                            bev=0.001, seg=1))
    for s in (-1, 1):
        x = s * 0.045
        p.add("body", kit.cyl(0.009, FACE + 0.020, FACE + 0.036, (x, 0.700), "z", 10, slot="metal", bev=0.001))
        p.add("body", kit.cyl(0.010, 0.620, 0.740, (x, FACE + 0.034), "y", 12, slot="metal", bev=0.001))
        for y in (0.260, 0.480, 0.700):
            p.add("body", kit.lathe([(-0.034, 0.011), (0.034, 0.011)], (s * 0.412, y, FACE + 0.010), "y", 10,
                                    slot="metal", bev=0))
    # a drawer strip above the doors, its shadow gap under the worktop
    p.add("body", c.box(-0.410, 0.410, 0.840, 0.900, FACE - 0.002, FACE + 0.018, slot="enamel", bev=0.003,
                        seg=1))


def top_and_bowl(p):
    y0 = TOP - 0.040
    # the worktop in slabs round the bowl opening (its rim sits in the opening at TOP)
    p.add("body", c.box(-HW, HW, y0, TOP, 0.215, FRONT, slot="enamel", bev=0.004, seg=1))
    p.add("body", c.box(-HW, HW, y0, TOP, BACK, -0.175, slot="enamel", bev=0.004, seg=1))
    for a, b in ((-HW, -0.335), (0.335, HW)):
        p.add("body", c.box(a, b, y0, TOP, -0.175, 0.215, slot="enamel", bev=0.004, seg=1))
    # the dark resin bowl: one skin from its underside, over the rim and down to its floor
    rings = [ring(0.250, 0.150, 0.050, 0.640), ring(0.300, 0.190, 0.060, 0.760),
             ring(0.330, 0.210, 0.065, 0.900), ring(0.335, 0.215, 0.065, TOP - 0.018),
             ring(0.335, 0.215, 0.065, TOP - 0.006), ring(0.305, 0.190, 0.060, TOP - 0.006),
             ring(0.280, 0.170, 0.055, 0.840), ring(0.255, 0.150, 0.050, 0.735)]
    p.add("body", c.loft(rings, "plastic"))
    # the waste strainer in the bowl's floor, offset toward the back
    p.add("body", kit.lathe([(0.733, 0.032), (0.736, 0.029), (0.737, 0.015)], (0.0, 0, CZ - 0.030), "y", 16,
                            slot="metal", bev=0))
    p.add("body", kit.cyl(0.012, -0.280, 0.280, (TOP - 0.014, CZ + 0.208), "x", 12, slot="plastic",
                          bev=0.001))
    # the upstand along the back, flat on the wall, with a rolled top edge and panel seams
    p.add("body", c.box(-HW, HW, TOP, 1.140, BACK, BACK + 0.048, slot="enamel", bev=0.004, seg=2))
    p.add("body", kit.cyl(0.013, -HW, HW, (1.132, BACK + 0.020), "x", 12, slot="enamel", bev=0.001))
    for x in (-0.150, 0.150):
        p.add("body", c.box(x - 0.004, x + 0.004, TOP + 0.010, 1.120, BACK + 0.048, BACK + 0.052,
                            slot="plastic", bev=0, seg=1))


def taps(p):
    # the swan-neck tap out of the upstand: wall plate, rising neck, arc forward and down over the bowl
    p.add("body", c.box(-0.050, 0.050, 0.990, 1.110, BACK + 0.048, BACK + 0.072, slot="metal", bev=0.003,
                        seg=1))
    pts = [(0.0, 1.040, BACK + 0.085), (0.0, 1.200, BACK + 0.090), (0.0, 1.270, -0.140),
           (0.0, 1.260, -0.020), (0.0, 1.190, CZ + 0.010)]
    p.add("body", c.tube(pts, 0.014, 10, closed=False, slot="metal"))
    p.add("body", kit.lathe([(1.160, 0.020), (1.192, 0.017)], (0.0, 0, CZ + 0.010), "y", 14, slot="plastic",
                            bev=0))
    # the tap's lever on the right of its plate, angled up
    lever = c.box(-0.010, 0.010, 0.990, 1.190, BACK + 0.078, BACK + 0.098, slot="metal", bev=0.002, seg=1)
    p.add("body", lever.move(0.075, 0.0, 0.0).rot("Z", -0.38, (0.075, 1.010, BACK + 0.088)))
    p.add("body", kit.cyl(0.013, BACK + 0.070, BACK + 0.104, (0.075, 1.010), "z", 12, slot="plastic",
                          bev=0.001))
    # two pillar taps on the deck behind the bowl, cross handles over short stems
    for sx in (-1, 1):
        x = sx * 0.360
        p.add("body", kit.cyl(0.024, TOP, TOP + 0.035, (x, -0.230), "y", 14, slot="metal", bev=0.002))
        p.add("body", kit.cyl(0.012, TOP + 0.030, TOP + 0.085, (x, -0.230), "y", 10, slot="metal", bev=0.001))
        p.add("body", c.box(x - 0.045, x + 0.045, TOP + 0.082, TOP + 0.094, -0.236, -0.224, slot="metal",
                            bev=0.001, seg=1))
        p.add("body", c.box(x - 0.006, x + 0.006, TOP + 0.045, TOP + 0.120, -0.236, -0.224, slot="metal",
                            bev=0.001, seg=1))
        p.add("body", kit.lathe([(TOP + 0.090, 0.010), (TOP + 0.100, 0.0)], (x, 0, -0.230), "y", 12,
                                slot="plastic", bev=0))
    # a soap dish on a small ledge at the upstand's left end
    p.add("body", c.box(-0.400, -0.260, TOP + 0.008, TOP + 0.018, BACK + 0.048, -0.170, slot="metal",
                        bev=0.002, seg=1))
    p.add("body", c.box(-0.375, -0.305, TOP + 0.018, TOP + 0.038, -0.245, -0.190, slot="enamel", bev=0.006,
                        seg=2))


def lab_sink():
    p = c.Prop("lab_sink", "lab_sink")
    cabinet(p)
    top_and_bowl(p)
    taps(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.50)
    p.anchors["interact"] = (0.0, TOP, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"lab_sink": lab_sink}
