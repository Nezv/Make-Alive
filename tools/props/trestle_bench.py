"""The trestle bench (S107 batch 49), not lootable: `trestle_bench`. 1.80 x 0.45 x 0.34 m.

A long bench for the school canteen: three seat planks in tiles on two wooden trestles, each trestle a
top bearer with legs splayed front to back, a crossbar between the legs and a long stretcher joining the
trestles underneath. Solid timber trestles, not the steel end frames of the locker-room `bench`."""
import math

import common as c
from common import kit

W, H, D = 1.80, 0.45, 0.34
HW, BACK, FRONT = W / 2, -D / 2, D / 2
SEAT0 = 0.418                      # underside of the seat planks
TX = 0.620                         # the trestles' centres along x
LEAN = math.radians(10)            # how far the legs splay


def seat(p):
    for zc in (-0.112, 0.0, 0.112):
        for i in range(3):
            x = -HW + i * W / 3
            p.add("body", c.box(x, x + W / 3 - 0.003, SEAT0, H, zc - 0.047, zc + 0.047, slot="wood",
                                bev=0.003, seg=1))
    for sx in (-1, 1):             # bolt heads through the planks over each bearer
        for zc in (-0.112, 0.0, 0.112):
            p.add("body", kit.cyl(0.009, H - 0.006, H, (sx * TX, zc), "y", 10, slot="metal", bev=0.0006))


def trestle(p, s):
    x = s * TX
    # the bearer under the seat running front to back, and the legs splayed from it
    p.add("body", c.box(x - 0.045, x + 0.045, 0.345, SEAT0, -0.165, 0.165, slot="wood", bev=0.003, seg=1))
    for sz in (-1, 1):
        zc = sz * 0.085
        leg = c.box(x - 0.038, x + 0.038, 0.020, 0.360, zc - 0.024, zc + 0.024, slot="wood", bev=0.003,
                    seg=1)
        p.add("body", leg.rot("X", -sz * LEAN, (x, 0.190, zc)))
        # a foot pad the splayed leg lands on
        p.add("body", c.box(x - 0.055, x + 0.055, 0.0, 0.026, sz * 0.115 - 0.042, sz * 0.115 + 0.042,
                            slot="wood", bev=0.003, seg=1))
    # the crossbar between the legs of this trestle
    p.add("body", c.box(x - 0.026, x + 0.026, 0.115, 0.160, -0.125, 0.125, slot="wood", bev=0.002, seg=1))
    for sz in (-1, 1):             # bolt heads on the bearer ends
        p.add("body", kit.cyl(0.010, x - 0.055, x - 0.040, (0.380, sz * 0.150), "x", 10, slot="metal",
                              bev=0.0006) if s < 0 else
              kit.cyl(0.010, x + 0.040, x + 0.055, (0.380, sz * 0.150), "x", 10, slot="metal", bev=0.0006))


def trestle_bench():
    p = c.Prop("trestle_bench", "trestle_bench")
    seat(p)
    trestle(p, -1)
    trestle(p, 1)
    # the long stretcher between the trestles, low and central
    for i in range(3):
        x = -TX + i * 2 * TX / 3
        p.add("body", c.box(x, x + 2 * TX / 3 - 0.003, 0.105, 0.150, -0.022, 0.022, slot="wood",
                            bev=0.002, seg=1))
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.55)
    p.anchors["interact"] = (0.0, H, 0.0)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"trestle_bench": trestle_bench}
