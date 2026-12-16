"""The floor drain grate (S107 batch 41), not lootable: `drain_grate`. 0.32 x 0.025 x 0.32 m.

A square shower drain set into the floor: a dark recess plate, a flat steel frame round it, five bars across
the opening with dark slots between them, a cross strip over the middle and four screws in the corners."""
import common as c
from common import kit

W, H, D = 0.32, 0.025, 0.32
HW, BACK, FRONT = W / 2, -D / 2, D / 2


def drain_grate():
    p = c.Prop("drain_grate", "drain_grate")
    p.add("body", c.box(-HW, HW, 0.0, 0.006, BACK, FRONT, slot="plastic", bev=0.002, seg=1))
    # the frame: four strips round the opening
    for sz in (-1, 1):
        z0, z1 = sorted((sz * 0.125, sz * HW))
        p.add("body", c.box(-HW, HW, 0.006, 0.020, z0, z1, slot="metal", bev=0.002, seg=1))
    for sx in (-1, 1):
        x0, x1 = sorted((sx * 0.125, sx * HW))
        p.add("body", c.box(x0, x1, 0.006, 0.020, -0.125, 0.125, slot="metal", bev=0.002, seg=1))
    # the bars across the opening, front to back, with the dark recess showing between them
    for cx in (-0.084, -0.042, 0.0, 0.042, 0.084):
        p.add("body", c.box(cx - 0.010, cx + 0.010, 0.006, 0.020, -0.125, 0.125, slot="metal", bev=0.001, seg=1))
    p.add("body", c.box(-0.125, 0.125, 0.020, 0.024, -0.011, 0.011, slot="metal", bev=0.001, seg=1))
    for sx in (-1, 1):
        for sz in (-1, 1):
            p.add("body", kit.cyl(0.009, 0.020, 0.024, (sx * 0.139, sz * 0.139), "y", 12, slot="plastic", bev=0))
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.40)
    p.anchors["interact"] = (0.0, H, 0.0)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"drain_grate": drain_grate}
