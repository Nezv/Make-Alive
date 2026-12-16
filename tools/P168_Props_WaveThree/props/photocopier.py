"""The office photocopier (S107 batch 61), not lootable: `photocopier`. 0.66 x 1.10 x 0.66 m.

A floor standing multifunction copier against a wall: a light grey cabinet on four small casters with three paper
drawers (dark seams and a handle recess each), an open output tray under the scanner on the right, a flat scanner deck
with a dark glass platen, a document feeder on top with its input tray, and a tilted control panel at the front right
with a dark display and a field of buttons. Blank, no logos."""
import common as c
from common import kit

W, H, D = 0.66, 1.10, 0.66
HW, BACK, FRONT = W / 2, -D / 2, D / 2
F = FRONT - 0.020          # the cabinet's front


def cabinet(p):
    for x in (-0.28, 0.28):
        for z in (BACK + 0.06, F - 0.06):
            p.add("body", kit.cyl(0.026, 0.0, 0.045, (x, z), "y", 12, slot="plastic", bev=0.001))
    p.add("body", c.box(-HW, HW, 0.045, 0.700, BACK, F, slot="enamel", bev=0.004, seg=2))
    # three paper drawers: dark seams, handle recesses
    for y0, y1 in ((0.065, 0.250), (0.255, 0.440), (0.445, 0.630)):
        p.add("body", c.box(-HW + 0.012, HW - 0.012, y0 - 0.004, y0, F, F + 0.003, slot="plastic", bev=0.0005, seg=1))
        p.add("body", c.box(-0.095, 0.095, y1 - 0.052, y1 - 0.022, F, F + 0.003, slot="plastic", bev=0.004, seg=1))
    p.add("body", c.box(-HW + 0.012, HW - 0.012, 0.630, 0.634, F, F + 0.003, slot="plastic", bev=0.0005, seg=1))
    # the output cavity under the scanner: a back block, a left post, and the dark tray floor on the right
    p.add("body", c.box(-HW, HW, 0.700, 0.810, BACK, BACK + 0.200, slot="enamel", bev=0.004, seg=2))
    p.add("body", c.box(-HW, -HW + 0.060, 0.700, 0.810, BACK, F, slot="enamel", bev=0.004, seg=2))
    p.add("body", c.box(-HW + 0.060, HW, 0.700, 0.708, BACK + 0.200, F - 0.010, slot="plastic", bev=0.002, seg=1))
    p.add("body", c.box(-HW + 0.060, HW, 0.708, 0.722, BACK + 0.200, BACK + 0.206, slot="plastic", bev=0.0, seg=1))


def scanner(p):
    p.add("body", c.box(-HW, HW, 0.810, 0.880, BACK, F, slot="enamel", bev=0.004, seg=2))
    # the glass platen, a dark deck on top of it
    p.add("body", c.box(-0.290, 0.290, 0.880, 0.884, BACK + 0.040, F - 0.040, slot="plastic", bev=0.001, seg=1))
    # the document feeder: a lid hinged at the back, the input tray sloping out of its left, the output slot under it
    p.add("body", c.box(-HW + 0.010, HW - 0.010, 0.884, 1.060, BACK + 0.010, F - 0.140, slot="enamel", bev=0.006, seg=2))
    p.add("body", c.box(-HW + 0.040, HW - 0.040, 0.940, 0.960, F - 0.140, F - 0.134, slot="plastic", bev=0.001, seg=1))
    p.add("body", kit.prism([(F - 0.140, 1.000), (F - 0.040, 0.990), (F - 0.040, 0.996), (F - 0.140, 1.040)],
                            -0.290, -0.040, slot="plastic", bev=0.002, seg=1))


def panel(p):
    # the tilted control panel on the front right of the scanner deck: the slope falls towards the front
    p.add("body", kit.prism([(0.175, 0.880), (F, 0.880), (F, 0.905), (0.195, 0.950), (0.175, 0.950)],
                            0.040, 0.305, 0.004, slot="plastic", bev=0.003, seg=1))

    def slope(z):
        return 0.905 + (F - z) / (F - 0.195) * 0.045

    p.add("body", kit.prism([(0.200, slope(0.200) + 0.001), (0.285, slope(0.285) + 0.001),
                             (0.285, slope(0.285) + 0.004), (0.200, slope(0.200) + 0.004)], 0.060, 0.190,
                            slot="fabric", bev=0.0008, seg=1))
    for col in range(3):
        for row in range(3):
            x = 0.210 + col * 0.028
            z = 0.212 + row * 0.027
            p.add("body", c.box(x, x + 0.020, slope(z) - 0.001, slope(z) + 0.005, z, z + 0.018, slot="paper", bev=0.001, seg=1))


def photocopier():
    p = c.Prop("photocopier", "photocopier")
    cabinet(p)
    scanner(p)
    panel(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.7)
    p.anchors["interact"] = (0.0, 0.9, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"photocopier": photocopier}
