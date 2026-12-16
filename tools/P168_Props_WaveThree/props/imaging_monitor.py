"""The radiology imaging monitor (S107 batch 35), not lootable: `imaging_monitor`. 0.70 x 0.59 x 0.24 m.

Its origin is at its own bottom: it stands on the imaging desk. A large diagnostic panel, tilted a touch back,
on a neck over a broad foot, its screen showing a chest radiograph in greys (dark lung fields, bright spine,
angled ribs; no text), grip handles down both sides of the panel and status lamps in the lower bezel."""
import math

import common as c
from common import kit

W, H, D = 0.70, 0.59, 0.24
HW, BACK, FRONT = W / 2, -D / 2, D / 2
PANEL_Y, PANEL_Z = 0.395, -0.045
TILT = -0.05


def stand(p):
    p.add("body", kit.plan(kit.rrect(0.36, 0.24, 0.040), 0.0, 0.018, slot="plastic", bev=0.004, seg=2))
    p.add("body", kit.plan(kit.rrect(0.30, 0.20, 0.030, 0.0, 0.002), 0.018, 0.032, slot="plastic", bev=0.003, seg=2))
    prof = [(-0.095, 0.026), (-0.040, 0.026), (-0.055, 0.225), (-0.092, 0.225)]
    p.add("body", kit.prism(prof, -0.048, 0.048, slot="plastic", bev=0.004, seg=2))
    p.add("body", c.box(-0.095, 0.095, 0.195, 0.285, -0.095, -0.055, slot="plastic", bev=0.004))
    # the cable looped down behind the neck to the foot
    p.add("body", c.tube([(0.025, 0.200, -0.098), (0.065, 0.115, -0.102), (0.055, 0.038, -0.080),
                          (0.020, 0.024, -0.040), (0.010, 0.020, 0.020)], 0.005, 8, closed=False, slot="plastic"))


def panel(p):
    box = c.box(-0.320, 0.320, PANEL_Y - 0.185, PANEL_Y + 0.185, PANEL_Z - 0.018, PANEL_Z + 0.018,
                slot="plastic", bev=0.008, seg=2)
    p.add("body", box.rot("X", TILT, (0.0, PANEL_Y, PANEL_Z)))
    # grip handles down both sides, carried with the panel's tilt
    for s in (-1, 1):
        grip = kit.cyl(0.013, PANEL_Y - 0.110, PANEL_Y + 0.110, (s * 0.333, PANEL_Z), "y", 12, slot="plastic",
                       bev=0.001)
        p.add("body", grip.rot("X", TILT, (0.0, PANEL_Y, PANEL_Z)))
        for y in (PANEL_Y - 0.095, PANEL_Y + 0.095):
            arm = kit.cyl(0.009, s * 0.315, s * 0.333, (y, PANEL_Z), "x", 10, slot="plastic", bev=0)
            p.add("body", arm.rot("X", TILT, (0.0, PANEL_Y, PANEL_Z)))
    # the screen: a dark bezel, then the radiograph itself in flat greys
    scr = c.box(-0.295, 0.295, PANEL_Y - 0.160, PANEL_Y + 0.160, PANEL_Z + 0.017, PANEL_Z + 0.021,
                slot="plastic", bev=0.001, seg=1)
    p.add("body", scr.rot("X", TILT, (0.0, PANEL_Y, PANEL_Z)))
    field = c.box(-0.250, 0.250, PANEL_Y - 0.135, PANEL_Y + 0.135, PANEL_Z + 0.0205, PANEL_Z + 0.0235,
                  slot="fabric", bev=0.001, seg=1)
    p.add("body", field.rot("X", TILT, (0.0, PANEL_Y, PANEL_Z)))
    for s in (-1, 1):
        # the two dark lung fields
        lung = c.box(min(s * 0.035, s * 0.225), max(s * 0.035, s * 0.225), PANEL_Y - 0.105, PANEL_Y + 0.110,
                     PANEL_Z + 0.023, PANEL_Z + 0.0255, slot="plastic", bev=0.001, seg=1)
        p.add("body", lung.rot("X", TILT, (0.0, PANEL_Y, PANEL_Z)))
        # three ribs per side, angled down away from the spine
        for i in range(3):
            y = PANEL_Y + 0.075 - i * 0.055
            rib = c.box(s * 0.045, s * 0.210, y, y + 0.012, PANEL_Z + 0.025, PANEL_Z + 0.027, slot="enamel", bev=0)
            p.add("body", rib.rot("Z", -s * 0.28, (s * 0.045, y + 0.006, PANEL_Z + 0.026))
                    .rot("X", TILT, (0.0, PANEL_Y, PANEL_Z)))
    # the bright spine down the middle, and the clavicles at the top
    spine = c.box(-0.032, 0.032, PANEL_Y - 0.130, PANEL_Y + 0.105, PANEL_Z + 0.023, PANEL_Z + 0.026,
                  slot="paper", bev=0.001, seg=1)
    p.add("body", spine.rot("X", TILT, (0.0, PANEL_Y, PANEL_Z)))
    for i in range(4):
        y = PANEL_Y + 0.075 - i * 0.048
        disc = c.box(-0.038, 0.038, y, y + 0.016, PANEL_Z + 0.025, PANEL_Z + 0.0275, slot="enamel", bev=0, seg=1)
        p.add("body", disc.rot("X", TILT, (0.0, PANEL_Y, PANEL_Z)))
    for s in (-1, 1):
        clav = c.box(s * 0.035, s * 0.170, PANEL_Y + 0.118, PANEL_Y + 0.128, PANEL_Z + 0.023, PANEL_Z + 0.0255,
                     slot="paper", bev=0, seg=1)
        p.add("body", clav.rot("Z", s * 0.12, (s * 0.035, PANEL_Y + 0.123, PANEL_Z + 0.024))
                .rot("X", TILT, (0.0, PANEL_Y, PANEL_Z)))
    # vents low on the back, and status lamps in the lower bezel
    for i in range(4):
        y = PANEL_Y - 0.150 + i * 0.020
        v = c.box(-0.220, 0.220, y, y + 0.009, PANEL_Z - 0.0195, PANEL_Z - 0.0175, slot="fabric", bev=0)
        p.add("body", v.rot("X", TILT, (0.0, PANEL_Y, PANEL_Z)))
    for i in range(4):
        led = kit.cyl(0.006, PANEL_Z + 0.017, PANEL_Z + 0.021, (0.190 + i * 0.030, PANEL_Y - 0.172), "z", 10,
                      slot="enamel" if i else "fabric", bev=0)
        p.add("body", led.rot("X", TILT, (0.0, PANEL_Y, PANEL_Z)))


def imaging_monitor():
    p = c.Prop("imaging_monitor", "imaging_monitor")
    stand(p)
    panel(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.55)
    p.anchors["interact"] = (0.0, 0.38, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"imaging_monitor": imaging_monitor}
