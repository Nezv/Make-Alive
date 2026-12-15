"""The pill counter (S107 batch 37), not lootable: `pill_counter`. 0.48 x 0.44 x 0.44 m.

Its origin is at its own bottom: the room lifts it onto the pharmacy counter.
An electronic tablet-counting machine for the pharmacy: a cabinet body on feet
with its counts display and buttons on the front, a square hopper funnel on top
with pills showing inside it, a gated chute below the hopper, and the sloped
counting tray out in front with its side lips, counting grooves, a spatula, a
row of counted pills and a filled bottle at its back corner."""
import math

import common as c
from common import kit

W, H, D = 0.48, 0.44, 0.44
HW, BACK, FRONT = W / 2, -D / 2, D / 2
TRAY_Z = 0.020                         # the tray's back edge, where its slope pivots
TRAY_Y = 0.120
TILT = 0.06


def tray_surf(z):
    return TRAY_Y - (z - TRAY_Z) * math.tan(TILT)


def body(p):
    for x in (-0.150, 0.150):
        for z in (-0.140, 0.010):
            p.add("body", kit.cyl(0.018, 0.0, 0.028, (x, z), "y", 12, slot="plastic", bev=0.001))
    p.add("body", c.box(-0.190, 0.190, 0.025, 0.300, -0.180, 0.030, slot="enamel", bev=0.008))
    p.add("body", c.box(-0.190, 0.190, 0.025, 0.060, -0.180, 0.030, slot="plastic", bev=0.004, seg=1))
    # feet of the body's front face: the control panel with display and buttons
    p.add("body", c.box(-0.140, 0.140, 0.220, 0.290, 0.030, 0.046, slot="plastic", bev=0.004))
    p.add("body", c.box(-0.105, 0.015, 0.242, 0.278, 0.046, 0.052, slot="metal", bev=0.001, seg=1))
    p.add("body", c.box(-0.098, 0.008, 0.248, 0.272, 0.052, 0.054, slot="enamel", bev=0.001, seg=1))
    for x in (0.050, 0.085, 0.120):
        p.add("body", kit.cyl(0.009, 0.046, 0.057, (x, 0.260), "z", 12, slot="enamel", bev=0.001))
    # the gated chute opening below the panel, dark slot with a metal gate lip
    p.add("body", c.box(-0.080, 0.080, 0.160, 0.205, 0.030, 0.038, slot="plastic", bev=0.002, seg=1))
    p.add("body", c.box(-0.085, 0.085, 0.155, 0.168, 0.030, 0.052, slot="metal", bev=0.002, seg=1))
    # a vent slot row low on the right flank
    for i in range(4):
        p.add("body", c.box(0.190, 0.194, 0.100 + i * 0.030, 0.112 + i * 0.030, -0.120, -0.020, slot="plastic",
                            bev=0.001, seg=1))


def hopper(p):
    cz = -0.090
    def ring(hx, hz, y):
        return [(-hx, y, cz - hz), (hx, y, cz - hz), (hx, y, cz + hz), (-hx, y, cz + hz)]
    p.add("body", c.loft([ring(0.130, 0.090, 0.295), ring(0.170, 0.130, 0.420)], slot="plastic", bev=0.003,
                         seg=1, cap0=False, cap1=False))
    # the rim round the open top
    for z0, z1 in ((cz - 0.130, cz - 0.114), (cz + 0.114, cz + 0.130)):
        p.add("body", c.box(-0.172, 0.172, 0.420, 0.433, z0, z1, slot="plastic", bev=0.002, seg=1))
    for x0, x1 in ((-0.172, -0.156), (0.156, 0.172)):
        p.add("body", c.box(x0, x1, 0.420, 0.433, cz - 0.130, cz + 0.130, slot="plastic", bev=0.002, seg=1))
    # the neck from the hopper throat down into the body
    p.add("body", c.box(-0.095, 0.095, 0.285, 0.310, cz - 0.060, cz + 0.060, slot="metal", bev=0.002, seg=1))
    # the pill surface inside the hopper, with individual tablets on it
    p.add("body", c.box(-0.142, 0.142, 0.372, 0.388, cz - 0.104, cz + 0.104, slot="enamel", bev=0.004, seg=1))
    for i, (x, z) in enumerate(((-0.100, -0.150), (-0.045, -0.135), (0.010, -0.150), (0.065, -0.132),
                                (0.115, -0.148), (-0.075, -0.070), (-0.015, -0.055), (0.045, -0.068),
                                (0.100, -0.058), (-0.100, 0.000), (-0.030, 0.012), (0.040, -0.002),
                                (0.105, 0.010), (-0.060, -0.100), (0.020, -0.095))):
        slot = "fabric" if i % 3 else "paper"
        p.add("body", kit.cyl(0.0085, 0.388, 0.392, (x, z), "y", 12, slot=slot, bev=0.001))


def tray(p):
    # the sloped counting tray out in front, lips round it and grooves across it
    floor = c.box(-0.210, 0.210, TRAY_Y - 0.015, TRAY_Y, TRAY_Z, FRONT - 0.010, slot="enamel", bev=0.003, seg=1)
    p.add("body", floor.rot("X", TILT, (0.0, TRAY_Y, TRAY_Z)))
    for x0, x1 in ((-0.210, -0.196), (0.196, 0.210)):
        lip = c.box(x0, x1, TRAY_Y, TRAY_Y + 0.028, TRAY_Z + 0.012, FRONT - 0.010, slot="enamel", bev=0.002, seg=1)
        p.add("body", lip.rot("X", TILT, (0.0, TRAY_Y, TRAY_Z)))
    lip = c.box(-0.210, 0.210, TRAY_Y, TRAY_Y + 0.028, FRONT - 0.024, FRONT - 0.010, slot="enamel", bev=0.002, seg=1)
    p.add("body", lip.rot("X", TILT, (0.0, TRAY_Y, TRAY_Z)))
    for x in (-0.120, -0.040, 0.040, 0.120):
        groove = c.box(x - 0.004, x + 0.004, TRAY_Y, TRAY_Y + 0.005, TRAY_Z + 0.030, FRONT - 0.040,
                       slot="plastic", bev=0, seg=1)
        p.add("body", groove.rot("X", TILT, (0.0, TRAY_Y, TRAY_Z)))
    # a spatula lying on the tray, angled across the grooves, handle joined to its blade
    cx, zc = 0.070, 0.105
    yc = tray_surf(zc) + 0.004
    spat = [c.box(cx - 0.030, cx + 0.030, yc - 0.003, yc + 0.003, zc - 0.075, zc + 0.018, slot="metal", bev=0.001,
                  seg=1),
            c.box(cx - 0.045, cx + 0.045, yc - 0.004, yc + 0.002, zc + 0.010, zc + 0.065, slot="metal", bev=0.001,
                  seg=1)]
    for q in spat:
        p.add("body", q.rot("Y", 0.45, (cx, yc, zc)))
    # the counted row of tablets waiting at the tray's back-left, and a filled bottle
    for i in range(6):
        x = -0.165 + i * 0.028
        z = 0.070
        p.add("body", kit.cyl(0.0075, tray_surf(z), tray_surf(z) + 0.004, (x, z), "y", 12, slot="paper",
                              bev=0.001))
    bx, bz = 0.155, 0.055
    by = tray_surf(bz)
    p.add("body", kit.cyl(0.028, by, by + 0.075, (bx, bz), "y", 18, slot="enamel", bev=0.001))
    p.add("body", kit.cyl(0.019, by + 0.075, by + 0.097, (bx, bz), "y", 14, slot="plastic", bev=0.001))
    p.add("body", kit.cyl(0.0295, by + 0.022, by + 0.058, (bx, bz), "y", 18, slot="paper", bev=0))


def pill_counter():
    p = c.Prop("pill_counter", "pill_counter")
    body(p)
    hopper(p)
    tray(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.45)
    p.anchors["interact"] = (0.0, 0.12, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"pill_counter": pill_counter}
