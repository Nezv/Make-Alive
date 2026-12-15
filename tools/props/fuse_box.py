"""The wall fuse box (S107 batch 34), not lootable: `fuse_box`. 0.56 x 0.78 x 0.20 m.

Wall hung in the plant room, flat backed, so the origin is at its own bottom and the room lifts it: a shallow steel
box whose front is the exposed board, two DIN rails of dark breaker switches with pale toggles, the big main
isolator with its lever at the top, a status lamp, and label plates under the rails."""

import common as c
from common import kit

W, H, D = 0.56, 0.78, 0.20
HW, BACK, FRONT = W / 2, -D / 2, D / 2
FACE = 0.045                        # the front of the inner board the rails sit on


def box_(p):
    # the shallow steel case: back at the wall, cheeks, top and bottom, the board recessed behind the front rim
    p.add("body", c.box(-HW, HW, 0.0, H, BACK, BACK + 0.012, slot="metal", bev=0.002, seg=1))
    for s in (-1, 1):
        x0, x1 = sorted((s * (HW - 0.022), s * HW))
        p.add("body", c.box(x0, x1, 0.0, H, BACK, FRONT, slot="metal", bev=0.004))
    p.add("body", c.box(-HW, HW, H - 0.022, H, BACK, FRONT, slot="metal", bev=0.004))
    p.add("body", c.box(-HW, HW, 0.0, 0.022, BACK, FRONT, slot="metal", bev=0.003, seg=1))
    p.add("body", c.box(-0.258, 0.258, 0.022, H - 0.022, BACK + 0.012, FACE, slot="enamel", bev=0.002, seg=1))
    # the front rim round the board, and the cover screws in its corners
    p.add("body", c.frame_loft(-HW + 0.012, HW - 0.012, 0.012, H - 0.012,
                               [(0.0, FRONT - 0.010), (0.003, FRONT - 0.002), (0.008, FRONT - 0.002),
                                (0.010, FRONT - 0.010)], slot="metal"))
    for x in (-0.245, 0.245):
        for y in (0.045, H - 0.045):
            p.add("body", kit.lathe([(0.0, 0.008), (0.002, 0.007), (0.003, 0.0)], (x, y, FRONT - 0.004), "z", 10,
                                    slot="plastic", bev=0))
    # cable entries in the top cheek
    for x in (-0.160, 0.0, 0.160):
        p.add("body", kit.cyl(0.020, H - 0.022, H, (x, 0.0), "y", 12, slot="plastic", bev=0.001))


def board(p):
    # the main isolator at the top: a wide switch body with its lever thrown up
    p.add("body", c.box(-0.170, 0.170, 0.600, 0.700, FACE, FACE + 0.040, slot="plastic", bev=0.006))
    lever = c.box(-0.018, 0.018, 0.615, 0.730, FACE + 0.030, FACE + 0.046, slot="fabric", bev=0.004)
    p.add("body", lever.rot("X", -0.15, (0.0, 0.630, FACE + 0.038)))
    p.add("body", c.box(-0.120, 0.120, 0.715, 0.745, FACE, FACE + 0.030, slot="enamel", bev=0.003))
    # the status lamp beside it
    p.add("body", kit.cyl(0.016, FACE, FACE + 0.020, (0.215, 0.680), "z", 14, slot="plastic", bev=0.001))
    p.add("body", kit.cyl(0.011, FACE + 0.018, FACE + 0.026, (0.215, 0.680), "z", 14, slot="enamel", bev=0.001))
    p.add("body", c.box(-0.245, -0.195, 0.665, 0.695, FACE, FACE + 0.006, slot="paper", bev=0.001, seg=1))
    # two DIN rails of breakers, toggles down on the upper rail and up on the lower
    for rail_y, down in ((0.500, True), (0.300, False)):
        p.add("body", c.box(-0.240, 0.240, rail_y - 0.012, rail_y + 0.012, FACE, FACE + 0.010, slot="metal",
                            bev=0.001, seg=1))
        for i in range(8):
            x = -0.210 + 0.060 * i
            p.add("body", c.box(x - 0.024, x + 0.024, rail_y - 0.052, rail_y + 0.052, FACE + 0.008, FACE + 0.036,
                                slot="plastic", bev=0.003))
            ty = rail_y - 0.028 if down else rail_y + 0.020
            p.add("body", c.box(x - 0.009, x + 0.009, ty, ty + 0.030, FACE + 0.034, FACE + 0.046,
                                slot="enamel" if i % 3 else "fabric", bev=0.002, seg=1))
            p.add("body", c.box(x - 0.018, x + 0.018, rail_y + (0.032 if down else -0.048),
                                rail_y + (0.042 if down else -0.038), FACE + 0.036, FACE + 0.038, slot="paper",
                                bev=0))
    # the label strip under the lower rail and an earth bar along the bottom
    p.add("body", c.box(-0.220, 0.220, 0.180, 0.215, FACE, FACE + 0.005, slot="paper", bev=0.001, seg=1))
    for i in range(8):
        x = -0.210 + 0.060 * i
        p.add("body", c.box(x - 0.016, x + 0.016, 0.196, 0.200, FACE + 0.005, FACE + 0.007, slot="plastic", bev=0))
    p.add("body", c.box(-0.240, 0.240, 0.070, 0.095, FACE, FACE + 0.016, slot="metal", bev=0.002, seg=1))
    for x in (-0.200, -0.100, 0.0, 0.100, 0.200):
        p.add("body", kit.cyl(0.008, FACE + 0.014, FACE + 0.024, (x, 0.082), "z", 10, slot="plastic", bev=0))


def fuse_box():
    p = c.Prop("fuse_box", "fuse_box")
    box_(p)
    board(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.50)
    p.anchors["interact"] = (0.0, 0.42, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"fuse_box": fuse_box}
