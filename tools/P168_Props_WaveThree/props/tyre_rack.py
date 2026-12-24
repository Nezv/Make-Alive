"""The steel tyre rack of a garage (P373 batch 65), not lootable: `tyre_rack`. 1.56 x 1.90 x 0.66 m.

Flat backed against a wall: four bolted uprights with foot plates and punched holes, two tiers of a front and a back
tube the tyres stand in, side ties, a back brace, six upright tyres below and five above with paper tags."""
import math

import common as c
from common import kit
from tyre_stack import R, tyre

W, H, D = 1.56, 1.90, 0.66
HW, BACK, FRONT = W / 2, -D / 2, D / 2
PX, PZ = 0.755, 0.290
TIERS = (0.170, 1.090)     # the axis height of the rails
RZ = 0.185                 # front and back rail


def frame(p):
    for sx in (-1, 1):
        for sz in (-1, 1):
            x, z = sx * PX, sz * PZ
            p.add("body", c.box(x - 0.022, x + 0.022, 0.0, H, z - 0.022, z + 0.022, slot="metal", bev=0.003, seg=1))
            p.add("body", c.box(x - 0.025, x + 0.025, 0.0, 0.008, z - 0.040, z + 0.040, slot="metal", bev=0.002, seg=1))
            for i in range(14):
                p.add("body", c.disc((x, 0.16 + 0.125 * i, z + 0.0225 if sz > 0 else z - 0.0225),
                                     "+z" if sz > 0 else "-z", 0.007, 6, slot="plastic"))
        for y in (0.170, 1.090, 1.860):
            p.add("body", c.box(sx * PX - 0.014, sx * PX + 0.014, y - 0.018, y + 0.018, -PZ, PZ, slot="metal",
                                bev=0.002, seg=1))
    for y in TIERS:
        for z in (-RZ, RZ):
            p.add("body", kit.cyl(0.022, -PX, PX, (y, z), "x", 12, slot="metal", bev=0))
        for sx in (-1, 1):
            p.add("body", c.box(sx * PX - 0.030, sx * PX + 0.030, y - 0.030, y + 0.030, -RZ - 0.030, RZ + 0.030,
                                slot="plastic", bev=0.004, seg=1))
    for s in (-1, 1):
        p.add("body", c.tube([(-PX, 0.21, -PZ - 0.012), (PX, 1.83, -PZ - 0.012)] if s > 0 else
                             [(PX, 0.21, -PZ - 0.022), (-PX, 1.83, -PZ - 0.022)], 0.008, 6, closed=False,
                             slot="metal"))
    p.add("body", c.box(-PX, PX, 1.840, 1.880, -PZ - 0.018, -PZ, slot="metal", bev=0.002, seg=1))


def tyres(p):
    # the tyre rests on both rails: its axle's height above the rails
    lift = math.sqrt((R + 0.022) ** 2 - RZ ** 2)
    for k, y in enumerate(TIERS):
        xs = [-0.590 + 0.236 * i for i in range(6)]
        if k == 1:
            xs = xs[:3] + xs[4:]
        for i, x in enumerate(xs):
            at = (x + (0.006 if (i + k) % 2 else -0.004), y + lift, 0.0)
            p.add("body", *tyre(at, "x", 22, turn=0.37 * i, lugs=False))
            if (i + k) % 3 == 0:
                p.add("body", c.box(at[0] - 0.028, at[0] + 0.028, at[1] - 0.050, at[1] + 0.050, R - 0.003, R + 0.004,
                                    slot="paper", bev=0.001, seg=1))


def tyre_rack():
    p = c.Prop("tyre_rack", "tyre_rack")
    frame(p)
    tyres(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.60)
    p.anchors["interact"] = (0.0, 1.00, FRONT)
    p.col = [(-HW - 0.006, HW + 0.006, 0.0, H, BACK, FRONT + 0.005)]
    return p


BUILDERS = {"tyre_rack": tyre_rack}
