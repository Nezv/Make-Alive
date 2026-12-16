"""The keyboard and mouse (S107 batch 47), not lootable: `keyboard_mouse`. 0.60 x 0.06 x 0.20 m.

For the school computer room, standing on a desk (the origin is at its own bottom, the room sets it on the
desk): a full-width keyboard at the left, light case with a grid of dark keys in five rows, a long space bar
in the front row and a cable looping out of its back; a rounded mouse at the right with a scroll wheel, a
button split down its front and its own cable joining the keyboard's."""
import math

import common as c
from common import kit

W, H, D = 0.60, 0.060, 0.20
HW, BACK, FRONT = W / 2, -D / 2, D / 2
KB_X0, KB_X1 = -0.300, 0.140       # the keyboard case, 0.44 m wide
KB_TOP = 0.020


def keyboard(p):
    # rubber feet and the pale case, its front edge bevelled down toward the user
    for x in (-0.260, 0.100):
        for z in (-0.055, 0.055):
            p.add("body", c.box(x - 0.020, x + 0.020, 0.0, 0.005, z - 0.012, z + 0.012, slot="fabric",
                                bev=0.002, seg=1))
    p.add("body", c.box(KB_X0, KB_X1, 0.004, KB_TOP, -0.075, 0.075, slot="enamel", bev=0.005, seg=2))
    # the key grid: four rows of dark keys embedded 2 mm into the case top, a function row behind them and the
    # front row (below) carrying the space bar; the third row ends in one wide enter key
    rows_z = (-0.042, -0.018, 0.006, 0.030)
    for ri, rz in enumerate(rows_z):
        for i in range(15):
            x = KB_X0 + 0.023 + i * 0.0285
            if ri == 2 and i >= 13:      # the wide enter key takes the last two places of this row
                continue
            p.add("body", c.box(x - 0.012, x + 0.012, KB_TOP - 0.002, KB_TOP + 0.009, rz - 0.0115, rz + 0.0115,
                                slot="plastic", bev=0.002, seg=1))
    # function keys along the back, half height and narrower front to back
    for i in range(12):
        x = KB_X0 + 0.023 + i * 0.0285
        p.add("body", c.box(x - 0.011, x + 0.010, KB_TOP - 0.002, KB_TOP + 0.004, -0.068, -0.059,
                            slot="fabric", bev=0.001, seg=1))
    # the front row: a few keys, the long space bar, a few more
    fz = 0.056
    for x0, x1 in ((-0.282, -0.230), (-0.218, -0.166), (-0.154, -0.102)):
        p.add("body", c.box(x0, x1, KB_TOP - 0.002, KB_TOP + 0.009, fz - 0.0115, fz + 0.0115, slot="plastic",
                            bev=0.002, seg=1))
    p.add("body", c.box(-0.085, 0.045, KB_TOP - 0.002, KB_TOP + 0.009, fz - 0.0115, fz + 0.0115,
                        slot="plastic", bev=0.002, seg=1))
    for x0, x1 in ((0.058, 0.086), (0.098, 0.126)):
        p.add("body", c.box(x0, x1, KB_TOP - 0.002, KB_TOP + 0.009, fz - 0.0115, fz + 0.0115, slot="plastic",
                            bev=0.002, seg=1))
    # a wide enter key at the right of the third row and a thin indicator cluster at the case's top right
    p.add("body", c.box(0.088, 0.128, KB_TOP - 0.002, KB_TOP + 0.009, -0.004, 0.018, slot="plastic",
                        bev=0.002, seg=1))
    for i in range(3):
        x = 0.092 + i * 0.020
        p.add("body", kit.cyl(0.0035, KB_TOP, KB_TOP + 0.003, (x, -0.065), "y", 10, slot="fabric", bev=0))


def mouse(p):
    cx, cz = 0.225, 0.008
    body = c.soft_box((0.063, 0.041, 0.118), 0.019, flat=(3, 2, 6), slot="plastic")
    p.add("body", body.move(cx, 0.0205, cz))
    # the button split down the front half and the scroll wheel sitting in it
    p.add("body", c.box(cx - 0.0015, cx + 0.0015, 0.030, 0.042, -0.010, 0.058, slot="fabric", bev=0.001,
                        seg=1))
    p.add("body", kit.cyl(0.0085, cx - 0.006, cx + 0.006, (0.0405, 0.038), "x", 12, slot="metal", bev=0.001))
    # the cable out of the mouse's back, curving left to join the keyboard's own cable behind the case
    p.add("body", c.tube([(cx, 0.024, cz - 0.058), (0.205, 0.018, -0.078), (0.150, 0.012, -0.088),
                          (0.090, 0.010, -0.092)], 0.0042, 8, closed=False, slot="fabric"))
    p.add("body", kit.cyl(0.007, -0.090, -0.048, (cx, 0.024), "z", 10, slot="plastic", bev=0.001))


def cable(p):
    # the keyboard cable out of its back centre, looping right and away behind the desk edge of the prop
    p.add("body", c.tube([(-0.070, 0.014, -0.074), (-0.040, 0.010, -0.090), (0.030, 0.008, -0.094),
                          (0.090, 0.009, -0.090)], 0.0042, 8, closed=False, slot="fabric"))


def keyboard_mouse():
    p = c.Prop("keyboard_mouse", "keyboard_mouse")
    keyboard(p)
    mouse(p)
    cable(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.35)
    p.anchors["interact"] = (0.0, 0.03, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"keyboard_mouse": keyboard_mouse}
