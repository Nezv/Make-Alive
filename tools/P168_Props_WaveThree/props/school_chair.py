"""The school chair (S107 batch 48), not lootable: `school_chair`. 0.46 x 0.82 x 0.46 m.

A pupil's chair for classroom rows, facing +z: a moulded plastic seat shell and back shell in tiles, carried on
bent tubular steel side frames with stretchers between the legs and plastic foot caps. The plain shell and tube
frame set it apart from the wooden `dining_chair` and the castor `office_chair`."""
import math

import common as c
from common import kit

W, H, D = 0.46, 0.82, 0.46
HW, BACK, FRONT = W / 2, -D / 2, D / 2
SEAT0, SEAT1 = 0.435, 0.460       # seat shell underside and top
LX = 0.195
FZ, BZ = 0.185, -0.185            # feet
BACK_TILT = -0.13


def shell(p):
    # seat: three moulded tiles across, with a rolled front edge strip below the front tile
    for i in range(3):
        x = -0.210 + i * 0.420 / 3
        p.add("body", c.box(x, x + 0.420 / 3 - 0.002, SEAT0, SEAT1, -0.190, 0.200, slot="plastic", bev=0.004,
                            seg=1))
    for i in range(3):
        x = -0.210 + i * 0.420 / 3
        p.add("body", c.box(x, x + 0.420 / 3 - 0.002, SEAT0 - 0.014, SEAT0 + 0.002, 0.188, 0.206,
                            slot="plastic", bev=0.003, seg=1))
    # back shell: two rows of tiles, tipped back about its foot, on the rear frame tubes
    pivot = (0.0, 0.520, -0.172)
    for (y0, y1) in ((0.540, 0.660), (0.664, 0.800)):
        for i in range(3):
            x = -0.205 + i * 0.410 / 3
            tile = c.box(x, x + 0.410 / 3 - 0.002, y0, y1, -0.184, -0.160, slot="plastic", bev=0.004, seg=1)
            p.add("body", tile.rot("X", BACK_TILT, pivot))
    # a hand hole shadow strip across the top row's middle tile is left plain: the tilt and seams read instead


def frame(p):
    for s in (-1, 1):
        x = s * LX
        # side frame tube: front foot up to the seat, back along under the seat, down to the back foot
        path = [(x, 0.024, FZ), (x, 0.260, 0.162), (x, SEAT0 - 0.012, 0.150),
                (x, SEAT0 - 0.012, -0.150), (x, 0.260, -0.162), (x, 0.024, BZ)]
        p.add("body", c.tube(path, 0.0135, 10, closed=False, slot="metal"))
        # the back upright continuing from the seat's back edge up behind the shell, tipped with it
        up = [(x, SEAT0 - 0.010, -0.155), (x, 0.640, -0.186), (x, 0.785, -0.202)]
        p.add("body", c.tube(up, 0.0125, 10, closed=False, slot="metal"))
        for z in (FZ, BZ):
            p.add("body", kit.cyl(0.019, 0.0, 0.026, (x, z), "y", 12, slot="plastic", bev=0.001))
        # bolts through the seat tiles into the frame rails
        for z in (0.130, -0.130):
            p.add("body", kit.cyl(0.008, SEAT0 - 0.020, SEAT0 - 0.002, (x, z), "y", 8, slot="metal", bev=0))
    # under-seat rails and the stretchers between the side frames
    for s in (-1, 1):
        x0, x1 = sorted((s * (LX - 0.014), s * (LX + 0.014)))
        p.add("body", c.box(x0, x1, SEAT0 - 0.028, SEAT0, -0.150, 0.150, slot="metal", bev=0.002, seg=1))
    p.add("body", kit.cyl(0.011, -LX, LX, (0.180, 0.158), "x", 10, slot="metal", bev=0.001))
    p.add("body", kit.cyl(0.011, -LX, LX, (0.180, -0.158), "x", 10, slot="metal", bev=0.001))
    p.add("body", kit.cyl(0.011, -LX, LX, (0.640, -0.204), "x", 10, slot="metal", bev=0.001))


def school_chair():
    p = c.Prop("school_chair", "school_chair")
    shell(p)
    frame(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.55)
    p.anchors["interact"] = (0.0, SEAT1 + 0.04, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"school_chair": school_chair}
