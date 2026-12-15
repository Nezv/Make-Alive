"""The janitor's mop bucket with wringer (S107), not lootable: `mop_bucket`. 0.44 x 0.68 x 0.58 m.

A tapered plastic bucket on four casters, dark water below the rim, the wringer housing across the back top with
its pressing jaw and drainage slits, and the wringer handle rising behind it to a grip you push by."""

import common as c
from common import kit

W, H, D = 0.44, 0.68, 0.58
HW, BACK, FRONT = W / 2, -D / 2, D / 2


def ring(hw, hd, r, y):
    pts = kit.fillet(kit.rrect(2 * hw, 2 * hd, r))
    return [(q.x, y, q.y) for q in pts]


def bucket(p):
    rings = [ring(0.150, 0.185, 0.050, 0.075),
             ring(0.180, 0.228, 0.060, 0.290),
             ring(0.192, 0.245, 0.062, 0.378),
             ring(0.198, 0.252, 0.062, 0.395),
             ring(0.178, 0.228, 0.055, 0.378),
             ring(0.165, 0.210, 0.050, 0.120)]
    p.add("body", c.loft(rings, "plastic", bev=0.001))
    # dark water below the rim, and a band round the foot
    p.add("body", kit.plan(kit.rrect(0.350, 0.440, 0.050), 0.315, 0.323, slot="plastic", bev=0.001, seg=1))
    p.add("body", c.loft([ring(0.152, 0.187, 0.050, 0.078), ring(0.160, 0.197, 0.052, 0.110)], "plastic", bev=0.001))
    # ribs up the back face, leaning with the taper
    for x in (-0.120, 0.0, 0.120):
        rib = c.box(x - 0.007, x + 0.007, 0.130, 0.330, -0.232, -0.216, slot="plastic", bev=0.001, seg=1)
        p.add("body", rib.rot("X", -0.20, (x, 0.230, -0.224)))


def wringer(p):
    p.add("body", c.box(-0.195, 0.195, 0.390, 0.580, BACK, -0.095, slot="plastic", bev=0.010, seg=2))
    # the jaw that presses the mop, slanted, with its dark mouth below
    jaw = c.box(-0.150, 0.150, 0.430, 0.565, -0.115, -0.075, slot="fabric", bev=0.008, seg=2)
    p.add("body", jaw.rot("X", -0.22, (0.0, 0.500, -0.095)))
    p.add("body", c.box(-0.150, 0.150, 0.398, 0.435, -0.100, -0.072, slot="metal", bev=0.002, seg=1))
    for i in range(6):
        x = -0.125 + i * 0.050
        slit = c.box(x - 0.006, x + 0.006, 0.470, 0.545, -0.078, -0.062, slot="plastic", bev=0.001, seg=1)
        p.add("body", slit.rot("X", -0.22, (x, 0.500, -0.095)))
    # the handle: two arms up the back to the grip bar across their tops
    for s in (-1, 1):
        p.add("body", c.tube([(s * 0.190, 0.460, -0.240), (s * 0.195, 0.570, -0.255), (s * 0.195, 0.655, -0.262)],
                             0.011, 10, closed=False, slot="metal"))
    p.add("body", kit.cyl(0.020, -0.200, 0.200, (0.655, -0.262), "x", 12, slot="plastic", bev=0.003))


def casters(p):
    for sx in (-1, 1):
        for sz in (-1, 1):
            x, z = sx * 0.150, sz * 0.195
            p.add("body", c.box(x - 0.028, x + 0.028, 0.055, 0.085, z - 0.020, z + 0.020, slot="metal", bev=0.002,
                                seg=1))
            p.add("body", kit.cyl(0.035, x - 0.016, x + 0.016, (0.035, z), "x", 16, slot="plastic", bev=0.003))
            p.add("body", kit.cyl(0.012, x - 0.020, x + 0.020, (0.035, z), "x", 10, slot="metal", bev=0.001))


def mop_bucket():
    p = c.Prop("mop_bucket", "mop_bucket")
    bucket(p)
    wringer(p)
    casters(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.55)
    p.anchors["interact"] = (0.0, 0.42, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"mop_bucket": mop_bucket}
