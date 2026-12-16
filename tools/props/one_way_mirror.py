"""The one-way mirror (S107 batch 51), not lootable: `one_way_mirror`. 1.80 x 1.24 x 0.10 m.

It hangs in the wall of a police interview room: the origin is at its own bottom, flat backed. A dark casing
frame with a sill lip at the foot holds a recessed pane of mirrored glass in six tiles, a bright trim line
round the pane and screw heads in the frame corners. From the interview side (+z) it reads as a dark mirror."""
import common as c
from common import kit

W, H, D = 1.80, 1.24, 0.10
HW, BACK, FRONT = W / 2, -D / 2, D / 2
PANE_Z = 0.018                                 # the front of the glass, recessed in the frame


def casing(p):
    p.add("body", c.box(-0.860, 0.860, 0.040, 1.200, BACK, -0.022, slot="plastic", bev=0.002, seg=1))
    for sx in (-1, 1):
        x0, x1 = sorted((sx * 0.800, sx * HW))
        p.add("body", c.box(x0, x1, 0.060, 1.180, BACK, 0.035, slot="plastic", bev=0.004, seg=1))
    p.add("body", c.box(-HW, HW, 1.120, 1.240, BACK, 0.035, slot="plastic", bev=0.004, seg=1))
    p.add("body", c.box(-HW, HW, 0.0, 0.075, BACK, 0.045, slot="plastic", bev=0.004, seg=1))


def pane(p):
    for i in range(3):
        xa = -0.792 + i * (1.584 / 3)
        for ya, yb in ((0.140, 0.616), (0.622, 1.100)):
            p.add("body", c.box(xa, xa + 1.584 / 3 - 0.006, ya, yb, -0.022, PANE_Z, slot="metal",
                                bev=0.001, seg=1))
    # the bright trim round the pane, standing a step proud of the glass
    for xa, xb, ya, yb in ((-0.800, 0.800, 1.104, 1.122), (-0.800, 0.800, 0.118, 0.136),
                           (-0.800, -0.782, 0.118, 1.122), (0.782, 0.800, 0.118, 1.122)):
        p.add("body", c.box(xa, xb, ya, yb, PANE_Z, PANE_Z + 0.008, slot="enamel", bev=0.001, seg=1))
    for sx in (-1, 1):
        for sy in (0.098, 1.142):
            p.add("body", kit.cyl(0.008, 0.035, 0.041, (sx * 0.850, sy), "z", 10, slot="metal", bev=0.001))


def one_way_mirror():
    p = c.Prop("one_way_mirror", "one_way_mirror")
    casing(p)
    pane(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.50)
    p.anchors["interact"] = (0.0, 0.62, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"one_way_mirror": one_way_mirror}
