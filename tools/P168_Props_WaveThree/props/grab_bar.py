"""The grab bar (S107 batch 50), not lootable: `grab_bar`. 0.62 x 0.52 x 0.10 m.

An L-shaped accessible grab bar hung on the wall beside a pan, flat backed
so the origin is at its own bottom and the room lifts it: a horizontal arm
with a vertical drop at its front end, the tube bending through a rounded
elbow, returning to oval wall plates at the back end and at the foot of the
drop on collared stand-offs. The L silhouette sets it apart from the
straight horizontal `grab_rail`."""
import math

import common as c
from common import kit

W, H, D = 0.62, 0.52, 0.10
HW, BACK, FRONT = W / 2, -D / 2, D / 2
TOP_Y = 0.450                       # centreline of the horizontal arm
END_X = 0.220                       # centreline of the vertical drop
BAR_Z = 0.028                       # centreline of the bar, off the wall
R = 0.019


def mount(p, x, y, plate_h=0.140, plate_w=0.070):
    """One oval wall plate at (x, y) with its stand-off neck and collar to the bar line."""
    plate = kit.section(kit.ellipse(plate_w / 2, plate_h / 2, 20, x, y), BACK, BACK + 0.016,
                        slot="metal", bev=0.001, seg=1)
    p.add("body", plate)
    for dy in (-plate_h / 2 + 0.025, plate_h / 2 - 0.025):
        p.add("body", kit.cyl(0.007, BACK + 0.015, BACK + 0.019, (x, y + dy), "z", 10,
                              slot="plastic", bev=0))
    p.add("body", kit.cyl(0.013, BACK + 0.014, BAR_Z, (x, y), "z", 12, slot="metal", bev=0.001))
    p.add("body", kit.cyl(0.021, BAR_Z - 0.014, BAR_Z + 0.002, (x, y), "z", 12, slot="metal", bev=0.001))


def bar(p):
    # one bent tube: out from the back plate, along the arm, round the elbow
    # (two points on the bend), down the drop, and back to the lower plate
    foot_y = 0.075
    pts = [(-HW + 0.040, TOP_Y, BACK + 0.014), (-HW + 0.040, TOP_Y, BAR_Z),
           (END_X - 0.050, TOP_Y, BAR_Z), (END_X - 0.012, TOP_Y - 0.010, BAR_Z),
           (END_X, TOP_Y - 0.038, BAR_Z), (END_X, foot_y + 0.040, BAR_Z),
           (END_X, foot_y, BAR_Z), (END_X, foot_y, BACK + 0.014)]
    p.add("body", c.tube(pts, R, 12, closed=False, slot="metal"))


def grab_bar():
    p = c.Prop("grab_bar", "grab_bar")
    mount(p, -HW + 0.040, TOP_Y)
    mount(p, END_X, 0.075, plate_h=0.150)
    bar(p)
    p.anchors["front"] = (0.0, TOP_Y, FRONT + 0.35)
    p.anchors["interact"] = (0.0, TOP_Y, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"grab_bar": grab_bar}
