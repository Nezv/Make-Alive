"""The cleaning cart (S107 batch 46), not lootable: `cleaning_cart`. 0.98 x 1.05 x 0.46 m.

Free standing in the school store and janitor's room: an open three-shelf utility trolley (no closed cabinet,
unlike the `janitor_cart`) on small castors, four corner posts with a push handle across the right end, tray
shelves with raised lips all round. Spray bottles, a detergent jug, a bucket, cloths and rolls ride on the
shelves. Open trays and supplies up top, not a box body, are the read."""
import math

import common as c
from common import kit

W, H, D = 0.98, 1.05, 0.46
HW, BACK, FRONT = W / 2, -D / 2, D / 2
SHELVES = (0.205, 0.475, 0.745)        # tray floors, bottom to top
PX, PZ = 0.400, 0.180


def castor(p, x, z):
    p.add("body", kit.cyl(0.045, x - 0.014, x + 0.014, (0.045, z), "x", 16, slot="plastic", bev=0.002))
    p.add("body", kit.cyl(0.010, x - 0.021, x + 0.021, (0.045, z), "x", 10, slot="metal", bev=0.001))
    for s in (-1, 1):
        xa, xb = sorted((x + s * 0.016, x + s * 0.023))
        p.add("body", c.box(xa, xb, 0.048, 0.115, z - 0.013, z + 0.013, slot="metal", bev=0.001, seg=1))
    p.add("body", c.box(x - 0.024, x + 0.024, 0.115, 0.132, z - 0.024, z + 0.024, slot="metal", bev=0.002, seg=1))


def frame(p):
    for sx in (-1, 1):
        for sz in (-1, 1):
            castor(p, sx * PX, sz * PZ)
            p.add("body", kit.cyl(0.016, 0.130, 0.880, (sx * PX, sz * PZ), "y", 12, slot="metal", bev=0.001))
            p.add("body", kit.cyl(0.021, 0.880, 0.895, (sx * PX, sz * PZ), "y", 12, slot="plastic", bev=0.001))
    # side rails between the posts at each shelf level, front and back
    for y in SHELVES:
        for sz in (-1, 1):
            p.add("body", kit.cyl(0.009, -PX, PX, (y + 0.055, sz * PZ), "x", 10, slot="metal", bev=0.001))
    # the push handle across the right end, standing out beyond the posts
    p.add("body", c.tube([(PX, 0.835, -PZ), (0.475, 0.900, -PZ), (0.475, 0.900, PZ), (PX, 0.835, PZ)],
                         0.013, 10, closed=False, slot="metal"))
    p.add("body", kit.cyl(0.016, -PZ + 0.055, PZ - 0.055, (0.475, 0.900), "z", 12, slot="plastic", bev=0.002))


def tray(p, y):
    # a tray floor with a raised lip round all four edges
    p.add("body", c.box(-0.420, 0.420, y, y + 0.022, -0.205, 0.205, slot="plastic", bev=0.003, seg=1))
    for sz in (-1, 1):
        z0, z1 = sorted((sz * 0.190, sz * 0.205))
        p.add("body", c.box(-0.420, 0.420, y + 0.006, y + 0.058, z0, z1, slot="plastic", bev=0.003, seg=1))
    for sx in (-1, 1):
        x0, x1 = sorted((sx * 0.405, sx * 0.420))
        p.add("body", c.box(x0, x1, y + 0.006, y + 0.058, -0.190, 0.190, slot="plastic", bev=0.003, seg=1))


def spray_bottle(p, x, y, z, slot, turn):
    parts = [kit.lathe([(0.0, 0.0), (0.0, 0.034), (0.010, 0.038), (0.150, 0.038), (0.170, 0.022),
                        (0.185, 0.016)], (0, 0, 0), "y", 14, slot=slot, bev=0),
             kit.cyl(0.016, 0.185, 0.205, (0.0, 0.0), "y", 10, slot="plastic", bev=0.001)]
    # trigger head: a block forward with a nozzle, and the trigger angled down from it
    parts.append(c.box(-0.016, 0.016, 0.200, 0.228, -0.010, 0.055, slot="plastic", bev=0.002, seg=1))
    parts.append(kit.cyl(0.007, 0.045, 0.060, (0.0, 0.215), "z", 8, slot="plastic", bev=0))
    trig = c.box(-0.004, 0.004, 0.150, 0.205, 0.038, 0.048, slot="plastic", bev=0.001, seg=1)
    parts.append(trig.rot("X", 0.35, (0.0, 0.205, 0.043)))
    # label band
    parts.append(kit.cyl(0.0395, 0.055, 0.105, (0.0, 0.0), "y", 14, slot="paper", bev=0))
    for q in parts:
        q.rot("Y", turn, (0.0, 0.0, 0.0)).move(x, y, z)
        p.add("body", q)


def supplies(p):
    top, mid, bot = SHELVES[2] + 0.022, SHELVES[1] + 0.022, SHELVES[0] + 0.022
    # top tray: two spray bottles at the back, a detergent jug with a handle, folded cloths at the front
    spray_bottle(p, -0.300, top, -0.100, "enamel", 0.3)
    spray_bottle(p, -0.150, top, -0.110, "paper", -0.2)
    jug = [kit.lathe([(0.0, 0.0), (0.0, 0.052), (0.012, 0.058), (0.195, 0.058), (0.215, 0.040),
                      (0.225, 0.030)], (0, 0, 0), "y", 16, slot="plastic", bev=0),
           kit.cyl(0.020, 0.225, 0.245, (0.0, 0.0), "y", 12, slot="fabric", bev=0.001),
           kit.cyl(0.060, 0.080, 0.120, (0.0, 0.0), "y", 16, slot="paper", bev=0)]
    # the jug's carrying handle: an arch over the top from neck to shoulder
    arch = c.tube([(0.010, 0.235, 0.0), (0.045, 0.275, 0.0), (0.075, 0.240, 0.0)], 0.009, 8, closed=False,
                  slot="plastic")
    jug.append(arch)
    for q in jug:
        q.move(0.060, top, -0.095)
        p.add("body", q)
    for i, (turn, dx) in enumerate(((0.08, 0.0), (-0.06, 0.012), (0.14, -0.008))):
        cloth = c.soft_box((0.210, 0.024, 0.150), 0.010, flat=(6, 1, 4), round_=2,
                           slot="fabric" if i == 1 else "paper")
        p.add("body", cloth.rot("Y", turn, (0.0, 0.0, 0.0)).move(0.240 + dx, top + 0.012 + i * 0.025, 0.070))
    # middle tray: a small bucket, a roll of bags and a box of gloves
    rings = []
    for hw_, hd, yy in ((0.085, 0.065, mid), (0.108, 0.085, mid + 0.115)):
        pts = kit.fillet(kit.rrect(2 * hw_, 2 * hd, 0.030))
        rings.append([(q.x - 0.240, yy, q.y + 0.030) for q in pts])
    p.add("body", c.loft(rings, "fabric", bev=0.001))
    p.add("body", kit.lathe([(0.0, 0.052), (0.004, 0.056), (0.110, 0.056), (0.115, 0.050)], (-0.030, mid, 0.080),
                            "y", 14, slot="paper", bev=0))
    p.add("body", kit.cyl(0.022, mid, mid + 0.115, (-0.030, 0.080), "y", 12, slot="plastic", bev=0))
    p.add("body", c.box(0.180, 0.350, mid, mid + 0.085, -0.140, -0.040, slot="paper", bev=0.003, seg=1))
    p.add("body", c.box(0.210, 0.320, mid + 0.085, mid + 0.088, -0.125, -0.055, slot="plastic", bev=0.001, seg=1))
    # bottom tray: a spare bucket nested stack, two jugs lying by their sides upright, and a folded tarp
    for i in range(2):
        yy = bot + i * 0.105
        rr = []
        for hw_, hd, y2 in ((0.105, 0.080, yy), (0.125, 0.098, yy + 0.110)):
            pts = kit.fillet(kit.rrect(2 * hw_, 2 * hd, 0.035))
            rr.append([(q.x + 0.190, y2, q.y - 0.020) for q in pts])
        p.add("body", c.loft(rr, "plastic" if i == 0 else "fabric", bev=0.001))
    tarp = c.soft_box((0.300, 0.070, 0.220), 0.028, flat=(6, 2, 5), round_=2, slot="fabric")
    p.add("body", tarp.move(-0.190, bot + 0.035, 0.060))


def cleaning_cart():
    p = c.Prop("cleaning_cart", "cleaning_cart")
    frame(p)
    for y in SHELVES:
        tray(p, y)
    supplies(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.55)
    p.anchors["interact"] = (0.0, 0.75, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"cleaning_cart": cleaning_cart}
