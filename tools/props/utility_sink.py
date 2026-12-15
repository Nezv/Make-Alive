"""The utility sink (S107 batch 45), not lootable: `utility_sink`. 0.72 x 1.06 x 0.58 m.

Against the wall in the military laundry, the police storage room and the
school janitor's room, flat backed at its low back panel: a deep rectangular
laundry tub (nearly 0.4 m from rim to floor) on four steel legs with
stretchers, a centre waste with an exposed trap to the wall, and a wall
gooseneck tap with two cross handles over the back of the tub. Deeper and
legged, unlike the cabinet `washdown_sink`, the long surgical trough
`scrub_sink` and the vanity of the `kitchen_sink`."""
import math

import common as c
from common import kit

W, H, D = 0.72, 1.06, 0.58
HW, BACK, FRONT = W / 2, -D / 2, D / 2
RIM = 0.840
CZ = 0.020                      # the tub's centre in z


def ring(hx, hz, r, y, n=3):
    """A rounded-rectangle ring about the tub centre, at height y."""
    pts = []
    for cx, cz, a0 in ((hx - r, hz - r, 0), (-(hx - r), hz - r, 90), (-(hx - r), -(hz - r), 180),
                       (hx - r, -(hz - r), 270)):
        for i in range(n + 1):
            a = math.radians(a0 + 90 * i / n)
            pts.append((cx + r * math.cos(a), y, CZ + cz + r * math.sin(a)))
    return pts


def tub(p):
    # one skin: underside, up the outside, over the rim and down deep into the bowl
    rings = [ring(0.260, 0.190, 0.050, 0.400), ring(0.310, 0.235, 0.060, 0.500),
             ring(0.335, 0.255, 0.065, 0.720), ring(0.345, 0.265, 0.070, RIM - 0.025),
             ring(0.345, 0.265, 0.070, RIM), ring(0.315, 0.240, 0.065, RIM),
             ring(0.290, 0.215, 0.060, 0.760), ring(0.265, 0.195, 0.055, 0.550),
             ring(0.250, 0.180, 0.050, 0.485)]
    p.add("body", c.loft(rings, "enamel"))
    # the waste strainer in the bowl's floor, and the rolled front and back rim edges
    p.add("body", kit.lathe([(0.483, 0.034), (0.486, 0.031), (0.487, 0.016)], (0.0, 0, CZ), "y", 16,
                            slot="plastic", bev=0))
    p.add("body", kit.cyl(0.012, -0.300, 0.300, (RIM - 0.012, CZ + 0.258), "x", 12, slot="enamel", bev=0.001))
    p.add("body", kit.cyl(0.012, -0.300, 0.300, (RIM - 0.012, CZ - 0.258), "x", 12, slot="enamel", bev=0.001))
    # side handles: flat grip bars bolted on both ends of the tub
    for sx in (-1, 1):
        xa, xb = sorted((sx * 0.325, sx * (HW - 0.010)))
        p.add("body", c.box(xa, xb, 0.700, 0.745, CZ - 0.070, CZ + 0.070, slot="enamel", bev=0.004, seg=1))


def legs_and_trap(p):
    for sx in (-1, 1):
        for sz in (-1, 1):
            x, z = sx * 0.290, CZ + sz * 0.185
            p.add("body", c.box(x - 0.021, x + 0.021, 0.025, 0.470, z - 0.021, z + 0.021, slot="metal",
                                bev=0.002, seg=1))
            p.add("body", c.box(x - 0.032, x + 0.032, 0.0, 0.028, z - 0.032, z + 0.032, slot="plastic",
                                bev=0.002, seg=1))
    # stretchers round the legs low down, front, back and both ends
    for sz in (-1, 1):
        z = CZ + sz * 0.185
        p.add("body", c.box(-0.290, 0.290, 0.150, 0.185, z - 0.012, z + 0.012, slot="metal", bev=0.001, seg=1))
    for sx in (-1, 1):
        p.add("body", c.box(sx * 0.290 - 0.012, sx * 0.290 + 0.012, 0.150, 0.185, CZ - 0.185, CZ + 0.185,
                            slot="metal", bev=0.001, seg=1))
    # the exposed trap: down from the waste, a U-bend, and back into the wall
    pts = [(0.0, 0.480, CZ), (0.0, 0.270, CZ), (0.0, 0.210, CZ - 0.050), (0.0, 0.195, CZ - 0.110),
           (0.0, 0.210, CZ - 0.180), (0.0, 0.260, CZ - 0.220), (0.0, 0.280, BACK + 0.055),
           (0.0, 0.280, BACK + 0.008)]
    p.add("body", c.tube(pts, 0.021, 10, closed=False, slot="plastic"))
    p.add("body", kit.cyl(0.033, BACK + 0.008, BACK + 0.020, (0.0, 0.280), "z", 14, slot="metal", bev=0.001))
    p.add("body", kit.cyl(0.030, 0.470, 0.510, (0.0, CZ), "y", 12, slot="plastic", bev=0.002))


def back_panel_and_tap(p):
    # the low back panel the tap is mounted on, flat on the wall, with a rolled top edge
    p.add("body", c.box(-HW, HW, RIM - 0.030, H - 0.030, BACK, BACK + 0.045, slot="enamel", bev=0.004, seg=2))
    p.add("body", c.box(-HW, HW, H - 0.030, H, BACK, BACK + 0.035, slot="enamel", bev=0.003, seg=1))
    p.add("body", kit.cyl(0.013, -HW, HW, (H - 0.013, BACK + 0.020), "x", 12, slot="enamel", bev=0.001))
    for x in (-0.180, 0.180):
        p.add("body", c.box(x - 0.004, x + 0.004, RIM + 0.010, H - 0.050, BACK + 0.045, BACK + 0.049,
                            slot="plastic", bev=0, seg=1))
    # the gooseneck: up from its wall plate, arcing forward over the deep tub
    z = BACK + 0.095
    p.add("body", c.box(-0.050, 0.050, 0.905, 1.005, BACK + 0.045, BACK + 0.068, slot="metal", bev=0.003, seg=1))
    pts = [(0.0, 0.945, z), (0.0, 1.020, z), (0.0, 1.045, z + 0.050), (0.0, 1.030, z + 0.150),
           (0.0, 0.965, z + 0.195)]
    p.add("body", c.tube(pts, 0.015, 10, closed=False, slot="metal"))
    p.add("body", kit.lathe([(0.940, 0.020), (0.965, 0.018)], (0.0, 0, z + 0.195), "y", 14, slot="plastic",
                            bev=0))
    # two cross handles either side of it, on short valve stems out of the panel
    for sx in (-1, 1):
        x = sx * 0.170
        p.add("body", kit.cyl(0.016, BACK + 0.045, BACK + 0.085, (x, 0.945), "z", 12, slot="metal", bev=0.001))
        p.add("body", c.box(x - 0.048, x + 0.048, 0.938, 0.952, BACK + 0.080, BACK + 0.094, slot="metal",
                            bev=0.002, seg=1))
        p.add("body", c.box(x - 0.007, x + 0.007, 0.897, 0.993, BACK + 0.080, BACK + 0.094, slot="metal",
                            bev=0.002, seg=1))
        p.add("body", kit.lathe([(BACK + 0.088, 0.011), (BACK + 0.098, 0.0)], (x, 0.945, 0), "z", 12,
                                slot="enamel", bev=0))
    # a soap dish on a small ledge at the panel's right end
    p.add("body", c.box(0.230, 0.340, RIM + 0.008, RIM + 0.018, BACK + 0.045, -0.160, slot="metal",
                        bev=0.002, seg=1))
    p.add("body", c.box(0.255, 0.315, RIM + 0.018, RIM + 0.038, -0.235, -0.185, slot="enamel", bev=0.006, seg=2))


def utility_sink():
    p = c.Prop("utility_sink", "utility_sink")
    tub(p)
    legs_and_trap(p)
    back_panel_and_tap(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.50)
    p.anchors["interact"] = (0.0, RIM, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"utility_sink": utility_sink}
