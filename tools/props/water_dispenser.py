"""The water dispenser (S107 batch 45), not lootable: `water_dispenser`. 0.46 x 1.08 x 0.38 m.

Free standing in the military mess hall: a narrow plumbed dispenser cabinet
on a dark plinth with a two-tap bay recessed in its upper front (hot and
cold spigots with push paddles over a slotted drip tray, a paper cup under
one tap), a framed service panel and vent slits low on the front, and a
tube cup dispenser stacked with cups mounted on its right side. Plumbed
and bottleless, unlike the bottled `water_cooler`."""
import math

import common as c
from common import kit

W, H, D = 0.46, 1.08, 0.38
HW, BACK, FRONT = W / 2, -D / 2, D / 2
BAY_Y0, BAY_Y1 = 0.680, 0.980


def body(p):
    p.add("body", c.box(-0.150, 0.150, 0.0, 0.080, BACK + 0.030, FRONT - 0.060, slot="plastic", bev=0.004,
                        seg=1))
    p.add("body", c.box(-0.170, 0.170, 0.080, 1.020, BACK + 0.020, FRONT - 0.045, slot="enamel", bev=0.008,
                        seg=2))
    # the top deck, dark inset panel on it
    p.add("body", c.box(-HW, HW, 1.020, 1.065, BACK, FRONT, slot="metal", bev=0.006, seg=1))
    p.add("body", c.box(-0.120, 0.120, 1.065, 1.072, -0.110, 0.110, slot="plastic", bev=0.002, seg=1))
    p.add("body", c.box(-HW, HW, 1.065, H, BACK, FRONT - 0.020, slot="enamel", bev=0.003, seg=1))
    # the framed service panel low on the front, and vent slits under it
    p.add("body", c.frame_loft(-0.120, 0.120, 0.180, 0.540,
                               [(0.0, FRONT - 0.048), (0.005, FRONT - 0.033), (0.014, FRONT - 0.033),
                                (0.016, FRONT - 0.048)], slot="plastic"))
    for i in range(4):
        y = 0.105 + 0.018 * i
        p.add("body", c.box(-0.110, 0.110, y, y + 0.008, FRONT - 0.045, FRONT - 0.038, slot="plastic",
                            bev=0.0005, seg=1))
    # a small dark control strip above the panel
    p.add("body", c.box(-0.090, 0.090, 0.575, 0.615, FRONT - 0.045, FRONT - 0.036, slot="plastic",
                        bev=0.002, seg=1))
    for x in (-0.050, 0.0, 0.050):
        p.add("body", kit.cyl(0.008, FRONT - 0.036, FRONT - 0.028, (x, 0.595), "z", 10, slot="enamel",
                              bev=0.001))


def tap_bay(p):
    # the bay on the body's front face: a dark back panel, a metal frame standing
    # proud of it round the opening, and the drip tray shelf at its foot
    p.add("body", c.box(-0.112, 0.112, BAY_Y0 + 0.025, BAY_Y1 - 0.025, FRONT - 0.045, FRONT - 0.035,
                        slot="plastic", bev=0.001, seg=1))
    for xa, xb, ya, yb in ((-0.130, -0.112, BAY_Y0, BAY_Y1), (0.112, 0.130, BAY_Y0, BAY_Y1),
                           (-0.130, 0.130, BAY_Y1 - 0.018, BAY_Y1), (-0.130, 0.130, BAY_Y0, BAY_Y0 + 0.018)):
        p.add("body", c.box(xa, xb, ya, yb, FRONT - 0.045, FRONT - 0.008, slot="metal", bev=0.002, seg=1))
    p.add("body", c.box(-0.125, 0.125, BAY_Y0 - 0.018, BAY_Y0 + 0.004, 0.075, FRONT, slot="metal",
                        bev=0.003, seg=1))
    for i in range(5):
        x = -0.084 + 0.042 * i
        p.add("body", c.box(x - 0.011, x + 0.011, BAY_Y0 + 0.004, BAY_Y0 + 0.007, 0.090, FRONT - 0.015,
                            slot="plastic", bev=0, seg=1))
    # the two spigots hanging in the frame, nozzles down over the tray, push paddles above them
    for sx, hot in ((-1, True), (1, False)):
        x = sx * 0.062
        z = FRONT - 0.028
        p.add("body", kit.cyl(0.020, BAY_Y1 - 0.060, BAY_Y1 - 0.020, (x, z), "y", 14,
                              slot="metal", bev=0.001))
        p.add("body", kit.cyl(0.011, 0.815, BAY_Y1 - 0.055, (x, z), "y", 12, slot="metal",
                              bev=0.001))
        p.add("body", kit.lathe([(0.800, 0.0135), (0.815, 0.011)], (x, 0, z), "y", 12,
                                slot="plastic", bev=0))
        p.add("body", kit.cyl(0.008, BAY_Y1 - 0.055, BAY_Y1 - 0.010, (x, z), "y", 10, slot="metal",
                              bev=0.001))
        p.add("body", c.box(x - 0.027, x + 0.027, BAY_Y1 - 0.012, BAY_Y1 + 0.002, FRONT - 0.052,
                            FRONT - 0.018, slot="plastic" if hot else "fabric", bev=0.003, seg=1))
        p.add("body", kit.cyl(0.007, FRONT - 0.038, FRONT - 0.026, (sx * 0.105, BAY_Y1 - 0.045), "z", 10,
                              slot="enamel" if hot else "metal", bev=0.001))
    # a paper cup standing on the drip tray under the left tap
    cx, cz = -0.062, FRONT - 0.032
    p.add("body", kit.lathe([(BAY_Y0 + 0.004, 0.0), (BAY_Y0 + 0.004, 0.022), (BAY_Y0 + 0.009, 0.026),
                             (BAY_Y0 + 0.088, 0.032), (BAY_Y0 + 0.091, 0.029), (BAY_Y0 + 0.012, 0.024),
                             (BAY_Y0 + 0.012, 0.0)], (cx, 0, cz), "y", 16, slot="enamel", bev=0))


def cup_tube(p):
    # the cup dispenser tube mounted on the body's right side: a clear-grey
    # tube on two brackets, cup rims stacked inside it, outlet plate low on its front
    cx, cz = 0.185, 0.0
    for y in (0.600, 0.905):
        p.add("body", c.box(0.155, cx + 0.010, y, y + 0.028, cz - 0.016, cz + 0.016, slot="metal",
                            bev=0.001, seg=1))
    p.add("body", kit.cyl(0.042, 0.560, 0.950, (cx, cz), "y", 18, slot="fabric", bev=0.001))
    p.add("body", kit.cyl(0.044, 0.940, 0.965, (cx, cz), "y", 18, slot="plastic", bev=0.002))
    p.add("body", kit.cyl(0.034, 0.545, 0.565, (cx, cz), "y", 16, slot="plastic", bev=0.001))
    for i in range(6):
        y = 0.600 + 0.055 * i
        ring = [(cx + 0.036 * math.cos(2 * math.pi * k / 14), y, cz + 0.036 * math.sin(2 * math.pi * k / 14))
                for k in range(14)]
        p.add("body", c.tube(ring, 0.0045, 6, closed=True, slot="enamel"))
    # the dispensing outlet plate low on the tube's front
    p.add("body", c.box(cx - 0.028, cx + 0.028, 0.575, 0.600, cz + 0.028, cz + 0.050, slot="plastic",
                        bev=0.001, seg=1))


def water_dispenser():
    p = c.Prop("water_dispenser", "water_dispenser")
    body(p)
    tap_bay(p)
    cup_tube(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.45)
    p.anchors["interact"] = (0.0, 0.85, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"water_dispenser": water_dispenser}
