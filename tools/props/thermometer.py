"""The wall thermometer (S107 batch 54), not lootable: `thermometer`. 0.10 x 0.45 x 0.07 m.

A spirit thermometer on its backing board for the cold-storage rooms: a pale board flat backed for the wall,
a vertical glass tube down its centre with a dark liquid column and bulb at the bottom, tick marks down
both sides of the tube (no numbers), a dark heading band at the top and a hanging loop. The tube, column
and bulb are the read, distinct from the round `wall_clock`."""
import math

import common as c
from common import kit

W, H, D = 0.10, 0.45, 0.07
HW, BACK, FRONT = W / 2, -D / 2, D / 2
BOARD_Y0, BOARD_Y1 = 0.0, 0.420
FACE = 0.004                       # the board's front face
COLS = (-HW, 0.0, HW)
ROWS = (0.0, 0.105, 0.210, 0.315, 0.420)


def board(p):
    # back panel and the pale board face, both tiled on the same grid
    for i in range(2):
        for j in range(4):
            p.add("body", c.box(COLS[i], COLS[i + 1], ROWS[j], ROWS[j + 1], BACK, -0.012, slot="plastic",
                                bev=0, seg=1))
            p.add("body", c.box(COLS[i], COLS[i + 1], ROWS[j], ROWS[j + 1], -0.012, FACE, slot="enamel",
                                bev=0.0008, seg=1))
    # the dark heading band at the top, split on the tile columns, with a pale bar in it
    for i in range(2):
        p.add("body", c.box(COLS[i], COLS[i + 1], 0.385, 0.415, FACE, FACE + 0.003, slot="plastic", bev=0.0008,
                            seg=1))
    for a, b in ((-0.028, 0.0), (0.0, 0.028)):
        p.add("body", c.box(a, b, 0.396, 0.404, FACE + 0.003, FACE + 0.005, slot="enamel", bev=0, seg=1))
    # screws through the board corners
    for x in (-0.036, 0.036):
        for y in (0.030, 0.360):
            p.add("body", kit.cyl(0.005, FACE, FACE + 0.003, (x, y), "z", 10, slot="metal", bev=0))
    # the hanging loop over the board's top edge
    pts = []
    for i in range(9):
        a = math.pi * i / 8
        pts.append((-0.020 * math.cos(a), BOARD_Y1 + 0.004 + 0.020 * math.sin(a), -0.004))
    p.add("body", c.tube(pts, 0.0035, 8, closed=False, slot="metal"))


def tube(p):
    # the glass tube down the centre, its dark liquid column standing proud of the tube's front
    p.add("body", kit.cyl(0.0105, 0.085, 0.375, (0.0, 0.015), "y", 14, slot="enamel", bev=0))
    p.add("body", kit.cyl(0.006, 0.088, 0.235, (0.0, 0.020), "y", 12, slot="plastic", bev=0))
    # the bulb at the foot of the tube, a turned swelling (poles top and bottom)
    prof = [(0.038, 0.0), (0.048, 0.014), (0.066, 0.019), (0.082, 0.013), (0.090, 0.0105)]
    p.add("body", kit.lathe(prof, (0.0, 0.0, 0.015), "y", 16, slot="plastic", bev=0))
    # a collar where the tube leaves the bulb
    p.add("body", kit.cyl(0.013, 0.078, 0.090, (0.0, 0.015), "y", 14, slot="metal", bev=0.0008))
    # tick marks down both sides of the tube, long every fifth, short between: bars, no numbers
    for i in range(15):
        y = 0.075 + i * 0.020
        long_tick = i % 5 == 0
        xl = 0.034 if long_tick else 0.026
        p.add("body", c.box(0.016, xl, y - 0.0015, y + 0.0015, FACE, FACE + 0.002, slot="plastic", bev=0,
                            seg=1))
        p.add("body", c.box(-xl, -0.016, y - 0.0015, y + 0.0015, FACE, FACE + 0.002, slot="plastic", bev=0,
                            seg=1))
    # a marker band at the column's top, where the liquid stands (split on the board's centre tile edge)
    for a, b in ((-0.040, 0.0), (0.0, 0.040)):
        p.add("body", c.box(a, b, 0.228, 0.242, FACE, FACE + 0.002, slot="plastic", bev=0, seg=1))


def thermometer():
    p = c.Prop("thermometer", "thermometer")
    board(p)
    tube(p)
    p.anchors["front"] = (0.0, 0.20, FRONT + 0.35)
    p.anchors["interact"] = (0.0, 0.20, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"thermometer": thermometer}
