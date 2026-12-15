"""The wall hand dryer (S107), not lootable: `hand_dryer`. 0.30 x 0.32 x 0.18 m.

It hangs on a wall: the origin is at its own bottom, flat backed at z = -depth/2, and the room lifts it. An enamel
housing sloping down at the front, a dark panel with the sensor eye and the button, vents in both cheeks, and the
nozzle hood underneath, its outlet a dark slot."""

import common as c
from common import kit

W, H, D = 0.30, 0.32, 0.18
HW, BACK, FRONT = W / 2, -D / 2, D / 2


def housing(p):
    p.add("body", c.box(-0.135, 0.135, 0.0, H, BACK, BACK + 0.012, slot="metal", bev=0.002, seg=1))
    prof = [(-0.078, 0.018), (0.048, 0.018, 0.018), (0.082, 0.075, 0.028), (0.082, 0.235, 0.028),
            (0.038, 0.302, 0.030), (-0.078, 0.310)]
    p.add("body", kit.prism(prof, -0.145, 0.145, slot="enamel", bev=0.006, seg=2))
    # the front panel, its raised frame, the eye and the button (on the vertical part of the face)
    p.add("body", c.frame_loft(-0.108, 0.108, 0.075, 0.225,
                               [(0.0, 0.080), (0.0, 0.088), (0.010, 0.088), (0.010, 0.080)], slot="plastic"))
    p.add("body", kit.cyl(0.013, 0.086, 0.090, (0.0, 0.190), "z", 14, slot="metal", bev=0.001))
    p.add("body", kit.cyl(0.007, 0.089, 0.0905, (0.0, 0.190), "z", 10, slot="plastic", bev=0))
    p.add("body", kit.cyl(0.015, 0.086, 0.090, (0.0, 0.125), "z", 14, slot="plastic", bev=0.002))
    # vents in the cheeks, and screws in the back plate's visible foot
    for s in (-1, 1):
        x0, x1 = sorted((s * 0.144, s * HW))
        for i in range(5):
            y = 0.120 + i * 0.042
            p.add("body", c.box(x0, x1, y, y + 0.016, -0.045, 0.035, slot="plastic", bev=0.001, seg=1))
        p.add("body", c.box(x0, x1, 0.130, 0.200, 0.048, 0.080, slot="plastic", bev=0.001, seg=1))


def nozzle(p):
    # the hood under the front, hands go up into it: a dark outlet slot on its underside
    prof = [(-0.020, 0.012), (0.078, 0.012), (0.082, 0.088), (0.030, 0.105), (-0.020, 0.095)]
    p.add("body", kit.prism(prof, -0.105, 0.105, slot="enamel", bev=0.005, seg=2))
    p.add("body", c.box(-0.082, 0.082, 0.004, 0.020, 0.005, 0.068, slot="plastic", bev=0.002, seg=1))
    p.add("body", c.box(-0.105, 0.105, 0.075, 0.090, 0.076, FRONT - 0.002, slot="plastic", bev=0.002, seg=1))


def hand_dryer():
    p = c.Prop("hand_dryer", "hand_dryer")
    housing(p)
    nozzle(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.50)
    p.anchors["interact"] = (0.0, 0.05, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"hand_dryer": hand_dryer}
