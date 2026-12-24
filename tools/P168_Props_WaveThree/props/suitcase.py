"""The hard-shell suitcase lying flat (P373), lootable: `suitcase_closed` and `suitcase_open`. 0.72 x 0.27 x 0.60 m.

Ribbed two-half shell, corner guards, two latches and a carry handle at the front, four spinner wheels on one end, a
pull handle's sockets on the other, a luggage tag. The footprint keeps 14 cm behind the hinge for the open lid. Closed
it holds folded clothes; open it shows the lined, empty halves with their packing straps."""
import math

import common as c
from common import kit

W, H, D = 0.72, 0.27, 0.60     # the back 14 cm stay empty for the lid
BACK, FRONT = -D / 2, D / 2
HINGE_Z = -0.155
FZ = 0.245                      # the case's front face
HX = 0.320
SEAM = 0.120
T = 0.014                       # shell thickness


def walls(p, part, y0, y1):
    for x0, x1, z0, z1 in ((-HX, -HX + T, HINGE_Z, FZ), (HX - T, HX, HINGE_Z, FZ),
                           (-HX + T, HX - T, HINGE_Z, HINGE_Z + T), (-HX + T, HX - T, FZ - T, FZ)):
        p.add(part, c.box(x0, x1, y0, y1, z0, z1, slot="plastic", bev=0.005))
    # the aluminium rim at the seam
    ym = SEAM - 0.005 if y1 <= SEAM else SEAM + 0.001
    prof = [(HINGE_Z - 0.003, FZ + 0.003), (-HX - 0.003, HX + 0.003)]
    for x in (-HX - 0.002, HX - T - 0.001):
        p.add(part, c.box(x, x + T + 0.003, ym, ym + 0.004, prof[0][0], prof[0][1], slot="metal", bev=0.001, seg=1))
    for z in (HINGE_Z - 0.002, FZ - T - 0.001):
        p.add(part, c.box(-HX + T, HX - T, ym, ym + 0.004, z, z + T + 0.003, slot="metal", bev=0.001, seg=1))


def guards(p, part, y0, y1):
    for sx in (-1, 1):
        for z in (HINGE_Z + 0.030, FZ - 0.030):
            x0, x1 = sorted((sx * (HX - 0.050), sx * (HX + 0.006)))
            p.add(part, c.box(x0, x1, y0, y1, z - 0.036, z + 0.036, slot="metal", bev=0.012, seg=2))


def case(p):
    # base half
    p.add("body", c.box(-HX, HX, 0.012, 0.030, HINGE_Z, FZ, slot="plastic", bev=0.008))
    walls(p, "body", 0.022, SEAM)
    guards(p, "body", 0.008, 0.050)
    p.add("body", c.box(-HX + T, HX - T, 0.030, 0.033, HINGE_Z + T, FZ - T, slot="fabric", bev=0))
    for x in (-0.15, 0.15):       # packing straps lying loose in the bottom
        p.add("body", c.box(x - 0.018, x + 0.018, 0.033, 0.037, HINGE_Z + T, FZ - T, slot="paper", bev=0.001, seg=1))
    p.add("body", c.box(-0.175, -0.125, 0.036, 0.046, 0.010, 0.050, slot="plastic", bev=0.003))
    for sx in (-1, 1):            # feet on the underside
        for z in (-0.10, 0.19):
            p.add("body", kit.cyl(0.016, 0.0, 0.014, (sx * 0.27, z), "y", 10, slot="metal", bev=0.002))
    # spinner wheels on the right end
    for z in (HINGE_Z + 0.040, FZ - 0.040):
        for y in (0.045,):
            p.add("body", c.box(HX - 0.002, HX + 0.016, y - 0.022, y + 0.030, z - 0.022, z + 0.022, slot="plastic", bev=0.006))
            for dz in (-0.014, 0.014):
                p.add("body", kit.cyl(0.024, HX + 0.014, HX + 0.034, (y - 0.018 + 0.006, z + dz * 1.4), "x", 14, slot="metal", bev=0.003))
    # the pull handle on the left end
    for z in (0.000, 0.090):
        p.add("body", c.box(-HX - 0.020, -HX + 0.002, 0.055, 0.085, z - 0.014, z + 0.014, slot="metal", bev=0.003))
    p.add("body", c.box(-HX - 0.032, -HX - 0.012, 0.058, 0.082, -0.022, 0.112, slot="plastic", bev=0.008))
    # hinges at the back
    for x in (-0.20, 0.20):
        p.add("body", kit.cyl(0.009, x - 0.045, x + 0.045, (SEAM, HINGE_Z - 0.002), "x", 10, slot="metal", bev=0.001))
    # carry handle and the latch keepers on the front
    for x in (-0.085, 0.085):
        p.add("body", c.box(x - 0.014, x + 0.014, 0.062, 0.090, FZ - 0.004, FZ + 0.016, slot="metal", bev=0.004))
    p.add("body", c.tube([(-0.085, 0.076, FZ + 0.012), (-0.070, 0.076, FZ + 0.034), (-0.035, 0.076, FZ + 0.042),
                          (0.035, 0.076, FZ + 0.042), (0.070, 0.076, FZ + 0.034), (0.085, 0.076, FZ + 0.012)],
                         0.011, 8, closed=False, slot="fabric"))
    for x in (-0.215, 0.215):
        p.add("body", c.box(x - 0.026, x + 0.026, 0.072, 0.108, FZ - 0.001, FZ + 0.012, slot="metal", bev=0.003))


def lid(p):
    walls(p, "lid", SEAM + 0.001, 0.232)
    p.add("lid", c.box(-HX, HX, 0.222, 0.242, HINGE_Z, FZ, slot="plastic", bev=0.008))
    for x in (-0.23, -0.115, 0.0, 0.115, 0.23):     # ribs
        p.add("lid", c.box(x - 0.026, x + 0.026, 0.238, 0.252, HINGE_Z + 0.040, FZ - 0.040, slot="plastic", bev=0.006))
    guards(p, "lid", 0.205, 0.250)
    # lining, with a zipped mesh pocket
    p.add("lid", c.box(-HX + T, HX - T, 0.218, 0.222, HINGE_Z + T, FZ - T, slot="fabric", bev=0))
    p.add("lid", c.box(-0.270, 0.270, 0.212, 0.218, -0.090, 0.180, slot="paper", bev=0.002, seg=1))
    p.add("lid", c.box(-0.250, 0.250, 0.209, 0.213, 0.150, 0.160, slot="metal", bev=0.001, seg=1))
    p.add("lid", c.box(0.200, 0.230, 0.205, 0.210, 0.145, 0.166, slot="metal", bev=0.001, seg=1))
    for x in (-0.215, 0.215):      # the latches
        p.add("lid", c.box(x - 0.022, x + 0.022, 0.100, 0.160, FZ + 0.004, FZ + 0.020, slot="metal", bev=0.004))
        p.add("lid", c.box(x - 0.010, x + 0.010, 0.140, 0.152, FZ + 0.018, FZ + 0.024, slot="plastic", bev=0.001, seg=1))
    # a name tag on a loop
    p.add("lid", c.tube([(0.060, 0.250, 0.200), (0.075, 0.262, 0.215), (0.095, 0.256, 0.225)], 0.003, 5, closed=False, slot="fabric"))
    tag = c.box(0.085, 0.165, 0.2525, 0.258, 0.195, 0.245, slot="paper", bev=0.002, seg=1)
    p.add("lid", tag)


def clothes(p):
    for x, z, w, d, y0, y1, slot in ((-0.150, 0.045, 0.27, 0.34, 0.037, 0.074, "fabric"),
                                     (-0.150, 0.040, 0.25, 0.32, 0.075, 0.105, "paper"),
                                     (0.155, 0.045, 0.28, 0.34, 0.037, 0.068, "enamel"),
                                     (0.155, 0.050, 0.26, 0.33, 0.069, 0.108, "wood")):
        p.add("clutter", kit.plan(kit.rrect(w, d, 0.03, x, z), y0, y1, slot=slot, bev=0.010, seg=2))


def suitcase(state):
    other = {"closed": "open", "open": "closed"}[state]
    p = c.Prop(f"suitcase_{state}", "suitcase", state, f"suitcase_{other}", lootable=True)
    case(p)
    lid(p)
    p.hinge("lid", (0.0, SEAM, HINGE_Z), -math.radians(92) if state == "open" else 0.0, "x")
    if state == "closed":
        clothes(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.55)
    p.anchors["interact"] = (0.0, SEAM, FZ)
    p.col = [(-W / 2, W / 2, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"suitcase_closed": lambda: suitcase("closed"), "suitcase_open": lambda: suitcase("open")}
