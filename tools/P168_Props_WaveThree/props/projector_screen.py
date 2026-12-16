"""The pull-down projector screen (S107 batch 32), not lootable: `projector_screen`. 1.80 x 1.44 x 0.09 m.

It hangs on a wall, flat backed, so the origin is at its own bottom, the bottom bar. A roller housing along the
top with end caps, the plain screen hanging from it inside a dark border, the bottom bar it hangs on, and a short
pull cord at the right end."""
import common as c
from common import kit

W, H, D = 1.80, 1.44, 0.09
HW, BACK, FRONT = W / 2, -D / 2, D / 2


def screen(p):
    # the hanging sheet, blank, and the dark border printed round its viewing area
    p.add("body", c.box(-0.845, 0.845, 0.055, 1.280, 0.002, 0.010, slot="enamel", bev=0.001, seg=1))
    for xa, xb, ya, yb in ((-0.775, 0.775, 1.210, 1.245), (-0.775, 0.775, 0.130, 0.165),
                           (-0.775, -0.740, 0.130, 1.245), (0.740, 0.775, 0.130, 1.245)):
        p.add("body", c.box(xa, xb, ya, yb, 0.010, 0.0135, slot="plastic", bev=0.0006, seg=1))
    # the bottom bar the sheet hangs on, with its end caps
    p.add("body", c.box(-0.870, 0.870, 0.0, 0.055, -0.012, 0.024, slot="metal", bev=0.006, seg=2))
    for s in (-1, 1):
        xa, xb = sorted((s * 0.870, s * (HW - 0.005)))
        p.add("body", c.box(xa, xb, 0.0, 0.055, -0.012, 0.024, slot="plastic", bev=0.004, seg=1))


def housing(p):
    # the roller case: a box back against the wall and a round front rolled over the top of the sheet
    p.add("body", c.box(-0.895, 0.895, 1.300, 1.405, BACK, 0.010, slot="enamel", bev=0.008))
    p.add("body", kit.cyl(0.040, -HW + 0.010, HW - 0.010, (1.352, 0.002), "x", 20, slot="enamel", bev=0.001))
    p.add("body", c.box(-0.895, 0.895, 1.405, 1.440, BACK, 0.030, slot="enamel", bev=0.006, seg=1))
    for s in (-1, 1):                       # end caps and wall brackets
        xa, xb = sorted((s * 0.885, s * HW))
        p.add("body", c.box(xa, xb, 1.300, 1.440, BACK, 0.034, slot="plastic", bev=0.006, seg=1))
        xb2, xa2 = sorted((s * 0.300, s * 0.360))
        p.add("body", c.box(xa2, xb2, 1.415, 1.440, BACK, -0.020, slot="metal", bev=0.002, seg=1))
    # the pull cord hanging from the housing at the right-hand end
    cord = [(0.820, 1.310, 0.028), (0.820, 1.100, 0.032), (0.812, 0.980, 0.030)]
    p.add("body", c.tube(cord, 0.0035, 6, closed=False, slot="plastic"))
    p.add("body", kit.cyl(0.008, 0.792, 0.832, (0.965, 0.030), "x", 10, slot="plastic", bev=0.001))


def projector_screen():
    p = c.Prop("projector_screen", "projector_screen")
    screen(p)
    housing(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.65)
    p.anchors["interact"] = (0.0, 0.72, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"projector_screen": projector_screen}
