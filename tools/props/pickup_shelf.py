"""The order pickup shelf (S107 batch 56), not lootable: `pickup_shelf`. 1.20 x 1.40 x 0.40 m.

The shelf customers collect from: a steel rack against the counter wall with a kick plate, two open lower shelves and
a counter-height pickup ledge under three cubbies divided by uprights, a top rail and a few paper bags waiting."""
import common as c
from common import kit

W, H, D = 1.20, 1.40, 0.40
HW, BACK, FRONT = W / 2, -D / 2, D / 2


def rack(p):
    # a back board takes the wall plane; everything else stands in front of it
    p.add("body", c.box(-HW, HW, 0.10, H, BACK, BACK + 0.012, slot="wood", bev=0.002, seg=1))
    p.add("body", c.box(-HW + 0.02, HW - 0.02, 0.0, 0.10, BACK, FRONT - 0.03, slot="plastic", bev=0.003))
    z0 = BACK + 0.012
    for x in (-HW, -0.20, 0.20, HW - 0.022):                          # uprights
        p.add("body", c.box(x, x + 0.022, 0.10, H, z0, FRONT, slot="metal", bev=0.003))
    for y in (0.10, 0.52, 0.95):                                       # shelves between the uprights
        for a, b in ((-HW + 0.022, -0.20), (-0.178, 0.20), (0.222, HW - 0.022)):
            p.add("body", c.box(a, b, y, y + 0.025, z0, FRONT, slot="metal", bev=0.003))
    p.add("body", c.box(-HW + 0.022, HW - 0.022, 0.52 + 0.025, 0.52 + 0.060, FRONT - 0.014, FRONT, slot="metal",
                        bev=0.002, seg=1))
    p.add("body", c.box(-HW, HW, H - 0.03, H, z0, FRONT, slot="metal", bev=0.004))
    # the ledge's lip, and cubby number plates (blank)
    p.add("body", c.box(-HW + 0.022, HW - 0.022, 0.975, 1.000, FRONT - 0.012, FRONT, slot="metal", bev=0.002, seg=1))
    for cx in (-0.40, 0.0, 0.40):
        p.add("body", c.box(cx - 0.05, cx + 0.05, 1.31, 1.36, FRONT - 0.010, FRONT - 0.004, slot="enamel", bev=0.001,
                            seg=1))


def bag(p, cx, y0, z, w=0.20, h=0.28, d=0.11):
    p.add("clutter", c.box(cx - w / 2, cx + w / 2, y0, y0 + h, z - d / 2, z + d / 2, slot="paper", bev=0.006, seg=1))
    p.add("clutter", c.box(cx - w / 2 + 0.01, cx + w / 2 - 0.01, y0 + h, y0 + h + 0.020, z - d / 2 + 0.012,
                           z + d / 2 - 0.012, slot="paper", bev=0.003, seg=1))
    p.add("clutter", c.box(cx - w / 2 - 0.0005, cx + w / 2 + 0.0005, y0 + h - 0.045, y0 + h - 0.040, z - d / 2 - 0.0005,
                           z + d / 2 + 0.0005, slot="plastic", bev=0, seg=1))


def pickup_shelf():
    p = c.Prop("pickup_shelf", "pickup_shelf")
    rack(p)
    bag(p, -0.40, 0.975, 0.0, 0.22, 0.30, 0.13)
    bag(p, 0.0, 0.975, -0.02, 0.18, 0.25, 0.10)
    bag(p, 0.40, 0.975, 0.02, 0.20, 0.30, 0.12)
    bag(p, -0.42, 0.545, -0.02, 0.22, 0.32, 0.13)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.6)
    p.anchors["interact"] = (0.0, 1.0, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"pickup_shelf": pickup_shelf}
