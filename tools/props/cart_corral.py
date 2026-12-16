"""The shopping-cart corral (S107 batch 52), not lootable: `cart_corral`. 2.40 x 1.08 x 1.10 m.

The tubular steel bay carts are pushed back into at the shop entrance: four corner posts on foot plates, three
horizontal rails down each long side with a mid post, an open mouth at each end widened by short flared stub rails,
and a blank sign plate on one side. Empty; the carts themselves are `shopping_cart`."""
import math

import common as c
from common import kit

W, H, D = 2.40, 1.08, 1.10
HW, BACK, FRONT = W / 2, -D / 2, D / 2
PX, PZ = 1.12, 0.48                   # the corner posts' centres
RAILS = (0.32, 0.62, 0.92)            # the side rails' centre heights


def tube_x(p, y, z, x0, x1, r=0.028):
    p.add("body", kit.cyl(r, x0, x1, (y, z), "x", 14, slot="metal", bev=0.001))


def tube_z(p, y, x, z0, z1, r=0.028):
    p.add("body", kit.cyl(r, z0, z1, (x, y), "z", 14, slot="metal", bev=0.001))


def cart_corral():
    p = c.Prop("cart_corral", "cart_corral")
    # corner posts with foot plates and dome caps
    for sx in (-1, 1):
        for sz in (-1, 1):
            x, z = sx * PX, sz * PZ
            p.add("body", kit.cyl(0.032, 0.012, H - 0.020, (x, z), "y", 14, slot="metal", bev=0.001))
            p.add("body", kit.lathe([(H - 0.020, 0.034), (H - 0.004, 0.028), (H, 0.0)], (x, 0, z), "y", 14,
                                    slot="plastic", bev=0))
            p.add("body", c.box(x - 0.075, x + 0.075, 0.0, 0.014, z - 0.065, z + 0.065, slot="metal", bev=0.002, seg=1))
            for dx in (-0.052, 0.052):
                for dz in (-0.052, 0.052):
                    p.add("body", kit.cyl(0.009, 0.012, 0.024, (x + dx, z + dz), "y", 8, slot="plastic", bev=0))
    # long side rails at three heights, with a mid post on each side
    for sz in (-1, 1):
        z = sz * PZ
        for y in RAILS:
            tube_x(p, y, z, -PX, PX)
        p.add("body", kit.cyl(0.028, 0.012, RAILS[-1], (0.0, z), "y", 14, slot="metal", bev=0.001))
        p.add("body", c.box(-0.065, 0.065, 0.0, 0.014, z - 0.065, z + 0.065, slot="metal", bev=0.002, seg=1))
        # diagonal brace in the front side's middle bay
        if sz > 0:
            brace = c.box(-0.52, 0.52, 0.44, 0.47, z - 0.014, z + 0.014, slot="metal", bev=0.001, seg=1)
            p.add("body", brace.rot("Z", math.atan2(0.30, 1.04), (0.0, 0.455, z)))
    # end mouths: a top rail across each short end and flared stub rails guiding carts in
    for sx in (-1, 1):
        x = sx * PX
        tube_z(p, RAILS[-1], x, -PZ, PZ)
        for sz in (-1, 1):
            for y in (RAILS[-1], RAILS[1]):
                # a short rail splayed outwards from the corner post, widening the mouth
                p.add("body", c.tube([(x - sx * 0.02, y, sz * PZ), (x + sx * 0.07, y, sz * (PZ + 0.02))],
                                     0.026, 12, closed=False, slot="metal"))
    # the blank sign plate bolted to the front side's top rail
    p.add("body", c.box(-0.34, 0.34, 0.74, 0.98, PZ + 0.012, PZ + 0.030, slot="enamel", bev=0.002, seg=1))
    for x in (-0.28, 0.28):
        for y in (0.78, 0.94):
            p.add("body", kit.cyl(0.010, PZ + 0.028, PZ + 0.038, (x, y), "z", 10, slot="metal", bev=0.001))
    # a bottom skid rail tying each side's feet together
    for sz in (-1, 1):
        tube_x(p, 0.055, sz * PZ, -PX, PX, r=0.020)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.55)
    p.anchors["interact"] = (0.0, 0.70, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"cart_corral": cart_corral}
