"""The entry mirror (S107 batch 61), not lootable: `entry_mirror`. 0.58 x 1.40 x 0.05 m.

A tall wall mirror for a hallway, flat backed, origin at its own bottom (hung with its foot about 0.3 m up the wall):
a wooden frame with a stepped moulding, a dark mirror glass, a back board, two small brass-grey hanging eyes at the
top and two rubber bumpers at the bottom."""
import common as c

W, H, D = 0.58, 1.40, 0.05
HW, BACK, FRONT = W / 2, -D / 2, D / 2


def mirror(p):
    z0, z1 = BACK, FRONT
    # the back board and the glass
    p.add("body", c.box(-HW + 0.006, HW - 0.006, 0.006, H - 0.006, z0, z0 + 0.012, slot="wood", bev=0.001, seg=1))
    p.add("body", c.box(-HW + 0.048, HW - 0.048, 0.048, H - 0.048, z0 + 0.012, z0 + 0.030, slot="metal", bev=0.0008, seg=1))
    # the frame: a stepped moulding, mitred at the corners
    p.add("body", c.frame_loft(-HW, HW, 0.0, H, [(0.0, z0), (0.0, z1 - 0.008), (0.006, z1 - 0.004), (0.012, z1),
                                                     (0.030, z1), (0.034, z1 - 0.012), (0.048, z1 - 0.018), (0.048, z0)],
                               slot="wood"))
    # hanging eyes up in the back and the bumpers at the foot
    for x in (-0.20, 0.20):
        p.add("body", c.box(x - 0.012, x + 0.012, H - 0.092, H - 0.068, z0, z0 + 0.012, slot="metal", bev=0.002, seg=1))
        p.add("body", c.box(x - 0.015, x + 0.015, 0.006, 0.026, z0, z0 + 0.010, slot="plastic", bev=0.002, seg=1))


def entry_mirror():
    p = c.Prop("entry_mirror", "entry_mirror")
    mirror(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.6)
    p.anchors["interact"] = (0.0, 0.7, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"entry_mirror": entry_mirror}
