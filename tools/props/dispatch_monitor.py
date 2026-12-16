"""The dispatch monitor (S107 batch 50), not lootable: `dispatch_monitor`. 1.08 x 0.565 x 0.34 m.

Its origin is at its own bottom: it stands on the dispatch desk. Two wide
panels side by side on a twin-arm stand over a heavy foot, each turned a
little towards the operator's seat and tilted back, their screens showing a
street map in flat greys (pale road lines and blocks on a dark field, no
text). A twin-screen dispatch workstation, unlike the single desk monitors
and the four-view `cctv_monitor`."""
import math

import common as c
from common import kit

W, H, D = 1.08, 0.565, 0.34
HW, BACK, FRONT = W / 2, -D / 2, D / 2
PANEL_Y, PANEL_Z = 0.390, -0.060
TILT = -0.06
YAW = 0.16                        # each panel turned in towards the seat


def stand(p):
    # a heavy foot, a central pole and two arms reaching to the panels' backs
    p.add("body", kit.plan(kit.rrect(0.42, 0.26, 0.040, 0.0, 0.005), 0.0, 0.020, slot="plastic", bev=0.004, seg=2))
    p.add("body", kit.plan(kit.rrect(0.34, 0.20, 0.030, 0.0, 0.002), 0.020, 0.034, slot="plastic", bev=0.003, seg=2))
    p.add("body", kit.cyl(0.028, 0.030, 0.330, (0.0, -0.055), "y", 14, slot="metal", bev=0.002))
    p.add("body", kit.cyl(0.040, 0.300, 0.350, (0.0, -0.055), "y", 14, slot="plastic", bev=0.002))
    for s in (-1, 1):
        # arm along x from the pole to this panel's back plate
        a = kit.cyl(0.015, min(0.0, s * 0.210), max(0.0, s * 0.210), (0.325, PANEL_Z - 0.025), "x", 10,
                    slot="metal", bev=0.001)
        p.add("body", a)
        p.add("body", c.box(s * 0.210 - 0.045, s * 0.210 + 0.045, PANEL_Y - 0.060, PANEL_Y + 0.060,
                            PANEL_Z - 0.055, PANEL_Z - 0.010, slot="plastic", bev=0.003, seg=1))
    # the cable loop down the pole to the foot
    p.add("body", c.tube([(0.025, 0.310, -0.085), (0.060, 0.180, -0.095), (0.055, 0.060, -0.075),
                          (0.020, 0.030, -0.020)], 0.005, 8, closed=False, slot="plastic"))


def panel(p, s):
    """One panel centred on (s*0.265, PANEL_Y, PANEL_Z), turned in by YAW and tilted back."""
    cx = s * 0.265
    yaw = -s * YAW

    def place(q):
        q.rot("Y", yaw, (cx, PANEL_Y, PANEL_Z)).rot("X", TILT, (cx, PANEL_Y, PANEL_Z))
        p.add("body", q)

    # the panel slab in a 3x2 tile grid, split at the screen's edges
    xs = (cx - 0.245, cx - 0.215, cx + 0.215, cx + 0.245)
    ys = (PANEL_Y - 0.170, PANEL_Y - 0.140, PANEL_Y + 0.140, PANEL_Y + 0.170)
    for i in range(3):
        for j in range(3):
            place(c.box(xs[i], xs[i + 1], ys[j], ys[j + 1], PANEL_Z - 0.014, PANEL_Z + 0.012,
                        slot="plastic", bev=0, seg=1))
    # the map screen: a dark field tile of the slab grid, then pale roads and blocks
    # one layer in front of it
    dark = c.box(xs[1], xs[2], ys[1], ys[2], PANEL_Z + 0.012, PANEL_Z + 0.015, slot="plastic", bev=0, seg=1)
    place(dark)
    for x in (cx - 0.110, cx + 0.030, cx + 0.140):
        place(c.box(x - 0.008, x + 0.008, ys[1], ys[2], PANEL_Z + 0.015, PANEL_Z + 0.017,
                    slot="paper", bev=0, seg=1))
    for y in (PANEL_Y - 0.070, PANEL_Y + 0.045, PANEL_Y + 0.105):
        place(c.box(xs[1], xs[2], y - 0.007, y + 0.007, PANEL_Z + 0.015, PANEL_Z + 0.017,
                    slot="paper", bev=0, seg=1))
    for bx, by in ((-0.160, -0.105), (0.070, -0.030), (-0.040, 0.075)):
        place(c.box(cx + bx - 0.035, cx + bx + 0.035, PANEL_Y + by - 0.020, PANEL_Y + by + 0.020,
                    PANEL_Z + 0.017, PANEL_Z + 0.019, slot="enamel", bev=0, seg=1))
    # status lamps in the lower bezel tile and vents low on the back
    for i in range(3):
        led = kit.cyl(0.006, PANEL_Z + 0.011, PANEL_Z + 0.014, (cx - 0.060 + i * 0.050, PANEL_Y - 0.155), "z", 10,
                      slot="enamel" if i == 1 else "fabric", bev=0)
        place(led)
    for i in range(3):
        y = PANEL_Y - 0.120 + i * 0.020
        place(c.box(cx - 0.200, cx + 0.200, y, y + 0.008, PANEL_Z - 0.016, PANEL_Z - 0.013,
                    slot="fabric", bev=0, seg=1))


def dispatch_monitor():
    p = c.Prop("dispatch_monitor", "dispatch_monitor")
    stand(p)
    panel(p, -1)
    panel(p, 1)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.45)
    p.anchors["interact"] = (0.0, 0.38, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"dispatch_monitor": dispatch_monitor}
