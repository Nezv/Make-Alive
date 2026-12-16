"""The cubicle partition (S107 batch 50), not lootable: `cubicle_partition`. 1.40 x 1.50 x 0.32 m.

A straight floor-standing office cubicle panel for the police bullpen: a
fabric core in four tiled fields inside a metal frame with a rounded top
cap, a cable grommet low in one field, and flat foot plates at both ends
running front-to-back so the single panel stands alone in a row of cubicles.
One straight rigid panel, unlike the hinged V of the `partition_screen`."""
import common as c
from common import kit

W, H, D = 1.40, 1.50, 0.32
HW, BACK, FRONT = W / 2, -D / 2, D / 2
IX = 0.620                        # inside face of the end stiles
IY0, IY1 = 0.140, 1.400           # the fabric field between bottom and top rails


def panel(p):
    # fabric core: two columns by two rows of tiles, their edges split at the frame
    xs = (-IX, 0.0, IX)
    for i in range(2):
        for ya, yb in ((IY0, 0.760), (0.780, IY1)):
            p.add("body", c.box(xs[i] + 0.004, xs[i + 1] - 0.004, ya, yb, -0.026, 0.026,
                                slot="fabric", bev=0.003, seg=1))
    # frame: end stiles, bottom and top rails, a mid rail between the fabric rows
    for s in (-1, 1):
        x0, x1 = sorted((s * IX, s * HW))
        p.add("body", c.box(x0, x1, 0.055, IY1, -0.034, 0.034, slot="metal", bev=0.003, seg=1))
    for ya, yb in ((0.055, IY0), (IY1, 1.460), (0.760, 0.780)):
        p.add("body", c.box(-HW, HW, ya, yb, -0.034, 0.034, slot="metal", bev=0.003, seg=1))
    # the rounded top cap, a flattened cylinder along the top rail
    p.add("body", kit.cyl(0.022, -HW, HW, (1.472, 0.0), "x", 12, slot="metal", bev=0.001))
    p.add("body", c.box(-HW, HW, 1.460, 1.500, -0.030, 0.030, slot="metal", bev=0.002, seg=1))
    # a cable grommet low in the right-hand lower field
    p.add("body", kit.cyl(0.032, -0.030, 0.030, (0.320, 0.280), "z", 16, slot="plastic", bev=0.001))
    p.add("body", kit.cyl(0.018, -0.032, 0.032, (0.320, 0.280), "z", 12, slot="metal", bev=0.001))
    # end caps on the stiles' feet and a maker's plate on the front top rail
    for s in (-1, 1):
        p.add("body", c.box(s * (HW - 0.040), s * HW if s > 0 else s * (HW - 0.040) + 0.040,
                            0.0, 0.055, -0.036, 0.036, slot="plastic", bev=0.002, seg=1))
    plate = c.box(-0.090, 0.090, 1.415, 1.445, 0.034, 0.038, slot="enamel", bev=0.001, seg=1)
    p.add("body", plate)


def feet(p):
    # flat foot plates front-to-back under each stile, with jacking screws at their ends
    for s in (-1, 1):
        x = s * (HW - 0.040)
        p.add("body", c.box(min(x - 0.035, x + 0.035), max(x - 0.035, x + 0.035), 0.0, 0.030,
                            -0.150, 0.150, slot="metal", bev=0.003, seg=1))
        for z in (-0.125, 0.125):
            p.add("body", kit.cyl(0.016, 0.0, 0.020, (x, z), "y", 10, slot="plastic", bev=0.001))
            p.add("body", kit.cyl(0.008, 0.018, 0.055, (x, z), "y", 8, slot="metal", bev=0.001))


def cubicle_partition():
    p = c.Prop("cubicle_partition", "cubicle_partition")
    panel(p)
    feet(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.45)
    p.anchors["interact"] = (0.0, 0.90, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"cubicle_partition": cubicle_partition}
