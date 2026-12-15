"""The ICU ventilator (S107 batch 39), not lootable: `ventilator`. 0.68 x 1.42 x 0.62 m.

Free standing at the ICU bed head on castors: an enamel cabinet on a chassis,
a tilted screen console at the top showing three breathing traces (no text),
knobs and a valve block on the front, a humidifier pot mounted at the front
left, and the breathing circuit looping from the console down to the pot and
back to the valve block. Unlike the `anesthesia_machine`, it has no
vaporizers, flowmeters or bellows box."""
import math

import common as c
from common import kit

W, H, D = 0.68, 1.42, 0.62
HW, BACK, FRONT = W / 2, -D / 2, D / 2
PANEL_Y, PANEL_Z = 1.150, -0.050
TILT = -0.28
FACE = 0.220


def segment(xa, ya, xb, yb, z, t=0.008, slot="enamel"):
    mx, my = (xa + xb) / 2, (ya + yb) / 2
    length = math.hypot(xb - xa, yb - ya)
    bar = c.box(mx - length / 2, mx + length / 2, my - t / 2, my + t / 2, z, z + 0.003, slot=slot, bev=0, seg=1)
    return bar.rot("Z", math.atan2(yb - ya, xb - xa), (mx, my, z))


def castors_and_body(p):
    for sx in (-1, 1):
        for sz in (-1, 1):
            x, z = sx * 0.255, sz * 0.185
            p.add("body", kit.cyl(0.055, x - 0.016, x + 0.016, (0.055, z), "x", 16, slot="plastic", bev=0.001))
            p.add("body", kit.cyl(0.014, 0.090, 0.145, (x, z), "y", 10, slot="metal", bev=0.0005))
            p.add("body", c.box(x - 0.028, x + 0.028, 0.100, 0.150, z - 0.040, z + 0.040, slot="metal",
                                bev=0.002, seg=1))
    p.add("body", c.box(-0.280, 0.280, 0.140, 0.205, -0.225, 0.225, slot="plastic", bev=0.005, seg=1))
    p.add("body", c.box(-0.270, 0.270, 0.200, 0.920, -0.240, FACE, slot="enamel", bev=0.008, seg=2))
    # front vents on the left, a door seam, and the control knobs on the right
    for i in range(5):
        y = 0.300 + i * 0.055
        p.add("body", c.box(-0.210, 0.020, y, y + 0.022, FACE - 0.001, FACE + 0.005, slot="fabric", bev=0.001,
                            seg=1))
    p.add("body", c.frame_loft(-0.235, 0.055, 0.255, 0.845,
                               [(0.0, FACE - 0.001), (0.001, FACE + 0.002), (0.005, FACE + 0.002),
                                (0.006, FACE - 0.001)], slot="metal"))
    for y in (0.470, 0.650):
        p.add("body", kit.cyl(0.027, FACE, FACE + 0.032, (0.170, y), "z", 16, slot="plastic", bev=0.002))
        p.add("body", kit.cyl(0.009, FACE + 0.030, FACE + 0.036, (0.170, y), "z", 10, slot="enamel", bev=0.001))
    for i in range(3):
        x = 0.105 + i * 0.065
        p.add("body", c.box(x - 0.014, x + 0.014, 0.790, 0.818, FACE - 0.001, FACE + 0.010,
                            slot="enamel" if i else "fabric", bev=0.002, seg=1))
    # side gas inlets on the right cheek, and the push handle at the back
    for y in (0.450, 0.600):
        p.add("body", kit.cyl(0.018, 0.268, 0.295, (y, -0.080), "x", 12, slot="metal", bev=0.001))
    for sx in (-1, 1):
        p.add("body", c.box(sx * 0.200 - 0.016, sx * 0.200 + 0.016, 0.920, 1.030, -0.258, -0.228, slot="metal",
                            bev=0.003, seg=1))
    p.add("body", kit.cyl(0.014, -0.200, 0.200, (1.030, -0.243), "x", 12, slot="plastic", bev=0.001))


def console(p):
    housing = c.box(-0.280, 0.280, PANEL_Y - 0.210, PANEL_Y + 0.210, PANEL_Z - 0.035, PANEL_Z + 0.035,
                    slot="enamel", bev=0.008, seg=2)
    p.add("body", housing.rot("X", TILT, (0.0, PANEL_Y, PANEL_Z)))
    scr = c.box(-0.245, 0.245, PANEL_Y - 0.150, PANEL_Y + 0.150, PANEL_Z + 0.034, PANEL_Z + 0.040,
                slot="plastic", bev=0.001, seg=1)
    p.add("body", scr.rot("X", TILT, (0.0, PANEL_Y, PANEL_Z)))
    z = PANEL_Z + 0.040
    # three breathing traces stacked on the screen
    for band, (ya, amp) in enumerate(((PANEL_Y + 0.095, 0.030), (PANEL_Y + 0.005, 0.022),
                                      (PANEL_Y - 0.085, 0.026))):
        pts = [(-0.225, ya), (-0.120, ya), (-0.095, ya + amp), (-0.065, ya - amp * 0.6),
               (-0.040, ya + amp * 0.4), (-0.015, ya), (0.075, ya), (0.100, ya + amp),
               (0.130, ya - amp * 0.6), (0.155, ya + amp * 0.4), (0.180, ya), (0.225, ya)]
        for (xa, y0), (xb, y1) in zip(pts, pts[1:]):
            p.add("body", segment(xa, y0, xb, y1, z, 0.007).rot("X", TILT, (0.0, PANEL_Y, PANEL_Z)))
    # status lamps in the strip under the screen, carried with the tilt
    for i in range(4):
        x = -0.060 + i * 0.040
        led = kit.cyl(0.007, PANEL_Z + 0.034, PANEL_Z + 0.040, (x, PANEL_Y - 0.180), "z", 10,
                      slot="enamel" if i != 1 else "fabric", bev=0)
        p.add("body", led.rot("X", TILT, (0.0, PANEL_Y, PANEL_Z)))
    # the neck tying the console to the cabinet top
    p.add("body", c.box(-0.090, 0.090, 0.900, 1.030, -0.120, -0.025, slot="enamel", bev=0.005, seg=1))


def humidifier_and_circuit(p):
    # humidifier pot on a bracket at the front left, water band and cap
    p.add("body", c.box(-0.230, -0.110, 0.620, 0.660, 0.160, 0.225, slot="metal", bev=0.002, seg=1))
    p.add("body", kit.cyl(0.062, 0.470, 0.720, (-0.170, 0.225), "y", 20, slot="enamel", bev=0.002))
    p.add("body", kit.cyl(0.063, 0.490, 0.575, (-0.170, 0.225), "y", 20, slot="fabric", bev=0.001))
    p.add("body", kit.cyl(0.040, 0.720, 0.760, (-0.170, 0.225), "y", 16, slot="plastic", bev=0.002))
    # expiratory valve block on the front right
    p.add("body", c.box(0.085, 0.245, 0.575, 0.675, FACE, 0.270, slot="metal", bev=0.004, seg=1))
    p.add("body", kit.cyl(0.022, FACE + 0.045, FACE + 0.065, (0.165, 0.625), "z", 14, slot="plastic", bev=0.001))
    # inspiratory limb from the console's right side, looping forward to the pot's cap
    pts = [(0.200, 0.960, 0.060), (0.305, 1.010, 0.170), (0.170, 0.910, 0.260),
           (-0.040, 0.845, 0.275), (-0.160, 0.795, 0.235)]
    p.add("body", c.tube(pts, 0.022, 10, closed=False, slot="fabric"))
    # expiratory limb back from the pot to the valve block
    pts2 = [(-0.110, 0.660, 0.255), (0.010, 0.600, 0.280), (0.120, 0.620, 0.265)]
    p.add("body", c.tube(pts2, 0.020, 10, closed=False, slot="fabric"))


def ventilator():
    p = c.Prop("ventilator", "ventilator")
    castors_and_body(p)
    console(p)
    humidifier_and_circuit(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.50)
    p.anchors["interact"] = (0.0, 1.000, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"ventilator": ventilator}
