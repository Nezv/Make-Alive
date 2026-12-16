"""The desk computer monitor (S107), not lootable: `computer_monitor`. 0.54 x 0.46 x 0.22 m.

Origin at its own bottom: it stands on a desk. A flat panel with a dark screen and a thin bezel, tilted a touch
back, on a leaning neck over a wide foot, the cable looping down behind the neck to the foot."""

import common as c
from common import kit

W, H, D = 0.54, 0.46, 0.22
HW, BACK, FRONT = W / 2, -D / 2, D / 2
PANEL_Y, PANEL_Z = 0.285, -0.055
TILT = -0.07


def foot(p):
    p.add("body", kit.plan(kit.rrect(0.26, 0.20, 0.035, 0.0, 0.005), 0.0, 0.016, slot="plastic", bev=0.004, seg=2))
    p.add("body", kit.plan(kit.rrect(0.22, 0.16, 0.028, 0.0, 0.002), 0.016, 0.026, slot="plastic", bev=0.003, seg=2))
    # the leaning neck, and the plate it meets the panel at
    prof = [(-0.100, 0.020), (-0.045, 0.020), (-0.058, 0.205), (-0.098, 0.205)]
    p.add("body", kit.prism(prof, -0.032, 0.032, slot="plastic", bev=0.004, seg=2))
    p.add("body", c.box(-0.060, 0.060, 0.180, 0.250, -0.098, -0.058, slot="plastic", bev=0.004))
    # the cable, looped down the back of the neck and along the foot
    p.add("body", c.tube([(0.020, 0.185, -0.096), (0.058, 0.110, -0.100), (0.052, 0.035, -0.082),
                          (0.020, 0.022, -0.045), (0.010, 0.020, 0.010)], 0.005, 8, closed=False, slot="plastic"))


def panel(p):
    # panel and screen in matching tiles (each screen tile on a panel tile of the same footprint):
    # single wide faces there paint the back vents and the screen across each other
    xs = (-0.265, -0.248, -0.149, -0.050, 0.050, 0.149, 0.248, 0.265)
    ys = tuple(PANEL_Y + v for v in (-0.165, -0.148, -0.074, 0.0, 0.074, 0.148, 0.165))
    for i in range(7):
        for j in range(6):
            t = c.box(xs[i], xs[i + 1], ys[j], ys[j + 1], PANEL_Z - 0.012, PANEL_Z + 0.011, slot="plastic",
                      bev=0, seg=1)
            p.add("body", t.rot("X", TILT, (0.0, PANEL_Y, PANEL_Z)))
            if 1 <= i <= 5 and 1 <= j <= 4:
                s = c.box(xs[i], xs[i + 1], ys[j], ys[j + 1], PANEL_Z + 0.011, PANEL_Z + 0.0135, slot="plastic",
                          bev=0, seg=1)
                p.add("body", s.rot("X", TILT, (0.0, PANEL_Y, PANEL_Z)))
    # vents low on the back, one bar per screen tile column, standing proud of the back face
    for i in range(4):
        y = PANEL_Y - 0.135 + i * 0.018
        for x0, x1 in zip(xs[1:6], xs[2:7]):
            v = c.box(x0, x1, y, y + 0.007, PANEL_Z - 0.020, PANEL_Z - 0.0115, slot="fabric", bev=0)
            p.add("body", v.rot("X", TILT, (0.0, PANEL_Y, PANEL_Z)))
    # the blank maker's plate under the screen
    plate = c.box(-0.035, 0.035, PANEL_Y - 0.162, PANEL_Y - 0.148, PANEL_Z + 0.011, PANEL_Z + 0.0130,
                  slot="enamel", bev=0.0008, seg=1)
    p.add("body", plate.rot("X", TILT, (0.0, PANEL_Y, PANEL_Z)))
    led = kit.cyl(0.0035, PANEL_Z + 0.011, PANEL_Z + 0.014, (0.245, PANEL_Y - 0.155), "z", 8, slot="enamel", bev=0)
    p.add("body", led.rot("X", TILT, (0.0, PANEL_Y, PANEL_Z)))


def computer_monitor():
    p = c.Prop("computer_monitor", "computer_monitor")
    foot(p)
    panel(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.55)
    p.anchors["interact"] = (0.0, 0.26, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"computer_monitor": computer_monitor}
