"""The fingerprint station (S107 batch 50), not lootable: `fingerprint_station`.
0.80 x 1.45 x 0.55 m.

A booking-room livescan station against the wall, flat backed: a pedestal
console with a sloped top carrying a dark glass fingerprint platen with
finger-guide ridges and a wrist pad in front of it, a small monitor on a
short neck at the back of the top tilted to the operator, an ink pad and
card tray on a side shelf, and a cable down the back to a floor outlet box.
The sloped platen on its pedestal sets it apart from a plain desk and from
the flat `control_console` slope."""
import math

import common as c
from common import kit

W, H, D = 0.80, 1.45, 0.55
HW, BACK, FRONT = W / 2, -D / 2, D / 2
TOP0, TOP1 = 0.950, 1.070           # sloped console top: front edge low, back edge high
SZ0, SZ1 = 0.210, -0.190            # front / back edge z of the slope


def on_slope(t, lift=0.0):
    return SZ0 + (SZ1 - SZ0) * t, TOP0 + (TOP1 - TOP0) * t + lift


def pedestal(p):
    # plinth, tiled carcass sides and front, a recessed toe kick at the front foot
    p.add("body", c.box(-0.360, 0.360, 0.0, 0.060, BACK + 0.020, FRONT - 0.020,
                        slot="plastic", bev=0.004, seg=1))
    for s in (-1, 1):
        x0, x1 = sorted((s * 0.330, s * 0.370))
        for ya, yb in ((0.060, 0.450), (0.450, 0.880)):
            p.add("body", c.box(x0, x1, ya, yb, BACK, 0.150, slot="metal", bev=0.003, seg=1))
    xs = (-0.330, -0.110, 0.110, 0.330)
    for i in range(3):
        for ya, yb in ((0.060, 0.450), (0.450, 0.880)):
            p.add("body", c.box(xs[i] + 0.002, xs[i + 1] - 0.002, ya, yb, 0.150, 0.185,
                                slot="metal", bev=0.002, seg=1))
    # the back panel across the carcass, tiled, with vent slots low on it
    for i in range(3):
        p.add("body", c.box(xs[i] + 0.002, xs[i + 1] - 0.002, 0.060, 0.880, BACK, BACK + 0.030,
                            slot="fabric", bev=0.001, seg=1))
    for yy in (0.160, 0.205):
        p.add("body", c.box(-0.200, 0.200, yy, yy + 0.018, BACK + 0.030, BACK + 0.034,
                            slot="plastic", bev=0.001, seg=1))
    # a front door seam frame on the centre field, with its pull
    p.add("body", c.frame_loft(-0.085, 0.085, 0.120, 0.820,
                               [(0.0, 0.184), (0.004, 0.188), (0.010, 0.188), (0.012, 0.184)],
                               slot="plastic"))
    p.add("body", c.box(0.045, 0.075, 0.560, 0.580, 0.185, 0.205, slot="plastic", bev=0.002, seg=1))
    # the floor outlet box at the back foot
    p.add("body", c.box(0.180, 0.330, 0.0, 0.110, BACK, BACK + 0.070, slot="plastic", bev=0.003, seg=1))


def slope_top(p):
    tilt = math.atan2(TOP1 - TOP0, SZ0 - SZ1)
    # a solid wedge from the carcass top up to the sloped surface, so nothing
    # hollow shows under the slope from behind
    prof = [(SZ0 + 0.020, 0.860), (SZ0, TOP0), (SZ1, TOP1), (SZ1 - 0.020, 0.860)]
    p.add("body", kit.prism(prof, -0.330, 0.330, slot="enamel", bev=0.004, seg=2))
    for s in (-1, 1):
        x0, x1 = sorted((s * 0.330, s * 0.370))
        p.add("body", kit.prism(prof, x0, x1, slot="metal", bev=0.002, seg=1))
    # the glass platen: a dark slab on the slope with three thin bright finger-guide ridges
    z, y = on_slope(0.45, 0.004)
    platen = c.box(-0.150, 0.150, y - 0.010, y + 0.004, z - 0.090, z + 0.090, slot="plastic",
                   bev=0.003, seg=1)
    p.add("body", platen.rot("X", tilt, (0.0, y, z)))
    for dx in (-0.100, 0.0, 0.100):
        zz, yy = on_slope(0.45, 0.007)
        ridge = c.box(dx - 0.006, dx + 0.006, yy - 0.004, yy + 0.002, zz - 0.065, zz + 0.065,
                      slot="enamel", bev=0.001, seg=1)
        p.add("body", ridge.rot("X", tilt, (dx, yy, zz)))
    # the wrist pad in front of the platen, proud of the slope, and the status strip at its back edge
    z, y = on_slope(0.14, 0.010)
    pad = c.box(-0.180, 0.180, y - 0.010, y + 0.006, z - 0.055, z + 0.055, slot="fabric",
                bev=0.004, seg=1)
    p.add("body", pad.rot("X", tilt, (0.0, y, z)))
    z, y = on_slope(0.88, 0.008)
    strip = c.box(-0.220, 0.220, y - 0.006, y + 0.002, z - 0.030, z + 0.030, slot="plastic",
                  bev=0.002, seg=1)
    p.add("body", strip.rot("X", tilt, (0.0, y, z)))
    for i in range(4):
        zz, yy = on_slope(0.88, 0.013)
        p.add("body", kit.cyl(0.007, yy, yy + 0.004, (-0.150 + i * 0.100, zz), "y", 10,
                              slot="enamel" if i == 0 else "fabric", bev=0))


def monitor(p):
    # a short neck at the back of the slope and a full-height monitor over it,
    # tilted back to the operator standing at the front
    p.add("body", c.box(-0.060, 0.060, TOP1 - 0.030, 1.220, -0.210, -0.150, slot="plastic",
                        bev=0.004, seg=1))
    cy, cz = 1.260, -0.170
    panel = c.box(-0.300, 0.300, cy - 0.170, cy + 0.170, cz - 0.016, cz + 0.012, slot="plastic",
                  bev=0.005, seg=2)
    p.add("body", panel.rot("X", -0.10, (0.0, cy, cz)))
    scr = c.box(-0.270, 0.270, cy - 0.135, cy + 0.145, cz + 0.012, cz + 0.015, slot="enamel",
                bev=0.001, seg=1)
    p.add("body", scr.rot("X", -0.10, (0.0, cy, cz)))
    # a blank fingerprint glyph on the screen: nested blocks, no text
    for xx, ww, yy, hh in ((-0.180, 0.110, cy - 0.060, 0.090), (-0.040, 0.090, cy - 0.040, 0.120),
                           (0.090, 0.070, cy - 0.020, 0.080)):
        g = c.box(xx, xx + ww, yy, yy + hh, cz + 0.015, cz + 0.017, slot="fabric", bev=0.002, seg=1)
        p.add("body", g.rot("X", -0.10, (0.0, cy, cz)))
    # camera puck on top of the monitor, pointing down the slope
    p.add("body", kit.cyl(0.020, 1.410, H, (0.0, cz + 0.020), "y", 12, slot="plastic", bev=0.001))
    p.add("body", c.box(-0.035, 0.035, 1.400, 1.430, cz, cz + 0.040, slot="plastic", bev=0.003, seg=1))


def side_shelf(p):
    # a side shelf at the right flank carrying an ink pad and a card tray
    x = 0.400
    p.add("body", c.box(0.350, x, 0.900, 0.920, -0.050, 0.200, slot="metal", bev=0.002, seg=1))
    p.add("body", c.box(0.365, 0.385, 0.760, 0.900, 0.150, 0.170, slot="metal", bev=0.002, seg=1))
    p.add("body", c.box(x - 0.070, x - 0.010, 0.920, 0.945, 0.020, 0.110, slot="plastic", bev=0.002, seg=1))
    p.add("body", c.box(x - 0.065, x - 0.015, 0.945, 0.952, 0.030, 0.100, slot="fabric", bev=0.001, seg=1))
    # card tray: a shallow open tray with two blank cards
    p.add("body", c.box(x - 0.075, x, 0.920, 0.930, -0.040, 0.060, slot="enamel", bev=0.001, seg=1))
    for i in range(2):
        p.add("body", c.box(x - 0.060, x - 0.012, 0.930 + i * 0.004, 0.934 + i * 0.004, -0.025, 0.045,
                            slot="paper", bev=0.0005, seg=1))
    # the power cable from the back panel down to the outlet box
    p.add("body", c.tube([(0.220, 0.300, BACK + 0.036), (0.240, 0.180, BACK + 0.050),
                          (0.255, 0.110, BACK + 0.060)], 0.006, 8, closed=False, slot="plastic"))


def fingerprint_station():
    p = c.Prop("fingerprint_station", "fingerprint_station")
    pedestal(p)
    slope_top(p)
    monitor(p)
    side_shelf(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.45)
    p.anchors["interact"] = (0.0, 1.00, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"fingerprint_station": fingerprint_station}
