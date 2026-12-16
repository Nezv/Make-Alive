"""The weapon rack (S107 batch 45), not lootable: `weapon_rack`. 1.90 x 1.58 x 0.44 m.

Free standing against the wall in the military guard room, armoury, weapons
vault and issue counter and the police armoury: a steel frame on feet with
two cradle tiers, four rifles lying horizontal in the cradles (butt left,
muzzle right, the back row reversed), peg pairs between them and a locking
bar across the front of each tier with a padlock. Rifles lying flat in
tiers, unlike the butt-down vertical slots of the `rifle_rack`."""
import math

import common as c
from common import kit

W, H, D = 1.90, 1.58, 0.44
HW, BACK, FRONT = W / 2, -D / 2, D / 2
TIERS = (0.620, 1.220)           # each rifle's centre height
ROWS = (-0.100, 0.030)           # each rifle's centre in z, back row first


def rifle(p, y, z, s=1):
    """One rifle lying along x, side profile facing +z (s -1 reverses it, muzzle left)."""
    prof = [(-0.780, -0.090), (-0.780, 0.030), (-0.450, 0.055), (0.050, 0.050), (0.320, 0.025),
            (0.320, -0.030), (0.050, -0.035), (-0.020, -0.035), (-0.060, -0.110), (-0.140, -0.110),
            (-0.180, -0.035), (-0.550, -0.050)]
    if s < 0:
        prof = [(-x, yy) for x, yy in reversed(prof)]
    stock = kit.section(prof, z - 0.021, z + 0.021, slot="wood", bev=0.002, seg=1).move(0, y, 0)
    p.add("body", stock)
    # butt pad, receiver, magazine, barrel and sights
    bx0, bx1 = sorted((s * -0.800, s * -0.770))
    p.add("body", c.box(bx0, bx1, y - 0.095, y + 0.035, z - 0.024, z + 0.024, slot="plastic", bev=0.002, seg=1))
    rx0, rx1 = sorted((s * 0.000, s * 0.310))
    p.add("body", c.box(rx0, rx1, y - 0.032, y + 0.048, z - 0.026, z + 0.026, slot="metal", bev=0.002, seg=1))
    magx = sorted((s * 0.075, s * 0.155))
    m = c.box(magx[0], magx[1], y - 0.140, y - 0.030, z - 0.020, z + 0.020, slot="metal", bev=0.002, seg=1)
    p.add("body", m.rot("Z", -s * 0.18, (s * 0.115, y - 0.030, z)))
    gx0, gx1 = sorted((s * -0.160, s * -0.090))
    p.add("body", c.box(gx0, gx1, y - 0.085, y + 0.030, z - 0.024, z + 0.024, slot="plastic", bev=0.003, seg=1))
    a, b = sorted((s * 0.290, s * 0.845))
    p.add("body", kit.cyl(0.011, a, b, (y + 0.012, z), "x", 12, slot="metal", bev=0.001))
    mx0, mx1 = sorted((s * 0.780, s * 0.820))
    p.add("body", c.box(mx0, mx1, y + 0.027, y + 0.052, z - 0.008, z + 0.008, slot="plastic", bev=0.001, seg=1))
    sx0, sx1 = sorted((s * 0.120, s * 0.160))
    p.add("body", c.box(sx0, sx1, y + 0.048, y + 0.072, z - 0.007, z + 0.007, slot="plastic", bev=0.001, seg=1))
    ma, mb = sorted((s * 0.845, s * 0.865))
    p.add("body", kit.cyl(0.009, ma, mb, (y + 0.012, z), "x", 10, slot="plastic", bev=0.001))


def frame(p):
    for sx in (-1, 1):
        x = sx * 0.860
        p.add("body", c.box(x - 0.040, x + 0.040, 0.075, 1.500, -0.070, 0.010, slot="metal", bev=0.003, seg=1))
        # the long foot front to back, with glide shoes, and gussets up to the upright
        p.add("body", c.box(x - 0.050, x + 0.050, 0.022, 0.075, BACK, FRONT, slot="metal", bev=0.003, seg=1))
        for z in (-0.170, 0.170):
            p.add("body", c.box(x - 0.055, x + 0.055, 0.0, 0.024, z - 0.035, z + 0.035, slot="plastic",
                                bev=0.002, seg=1))
        for sz in (-1, 1):
            prof = [(sz * 0.010, 0.075), (sz * 0.010, 0.380), (sz * 0.160, 0.075)]
            p.add("body", kit.prism(prof, x - 0.008, x + 0.008, slot="metal", bev=0.001, seg=1))
        # wall brackets reaching back from the uprights
        for y in (0.500, 1.380):
            p.add("body", c.box(x - 0.030, x + 0.030, y - 0.035, y + 0.035, BACK, -0.040, slot="metal",
                                bev=0.002, seg=1))
    # top rail with a blank plate, and a low back rail tying the uprights
    p.add("body", c.box(-0.860, 0.860, 1.440, 1.500, -0.060, 0.020, slot="metal", bev=0.003, seg=1))
    p.add("body", c.box(-0.200, 0.200, 1.455, 1.525, 0.018, 0.026, slot="enamel", bev=0.001, seg=1))
    p.add("body", c.box(-0.860, 0.860, 0.120, 0.190, BACK + 0.010, -0.040, slot="metal", bev=0.002, seg=1))
    # the cradle tiers: a support rail under each row of rifles, and its back rest rail
    for ty in TIERS:
        for z in ROWS:
            p.add("body", c.box(-0.860, 0.860, ty - 0.145, ty - 0.115, z - 0.028, z + 0.028, slot="metal",
                                bev=0.002, seg=1))
        p.add("body", c.box(-0.860, 0.860, ty - 0.060, ty + 0.120, BACK + 0.045, BACK + 0.075, slot="metal",
                            bev=0.002, seg=1))
    # peg pairs cradling each rifle at three stations along its length
    for ty in TIERS:
        for z in ROWS:
            for x in (-0.500, 0.050, 0.600):
                for sz in (-1, 1):
                    p.add("body", kit.cyl(0.010, ty - 0.130, ty + 0.135, (x, z + sz * 0.048), "y", 10,
                                          slot="plastic", bev=0.001))


def locking_bars(p):
    for ty in TIERS:
        y = ty + 0.175
        p.add("body", kit.cyl(0.014, -0.870, 0.870, (y, 0.165), "x", 12, slot="metal", bev=0.001))
        for sx in (-1, 1):
            xa, xb = sorted((sx * 0.845, sx * 0.885))
            p.add("body", c.box(xa, xb, y - 0.050, y + 0.050, 0.145, 0.185, slot="metal", bev=0.002, seg=1))
            p.add("body", kit.cyl(0.011, 0.185, 0.198, (sx * 0.865, y), "z", 10, slot="plastic", bev=0.001))
        # the padlock at the bar's centre: body below the bar, shackle looping over it
        p.add("body", c.box(-0.048, 0.048, y - 0.150, y - 0.045, 0.150, 0.185, slot="plastic", bev=0.004, seg=1))
        p.add("body", c.tube([(-0.026, y - 0.055, 0.167), (-0.026, y + 0.018, 0.167),
                              (0.026, y + 0.018, 0.167), (0.026, y - 0.055, 0.167)], 0.0075, 8,
                             closed=False, slot="metal"))
        p.add("body", kit.cyl(0.009, 0.185, 0.190, (0.0, y - 0.095), "z", 10, slot="enamel", bev=0.001))


def weapon_rack():
    p = c.Prop("weapon_rack", "weapon_rack")
    frame(p)
    for ty in TIERS:
        rifle(p, ty, ROWS[1], 1)
        rifle(p, ty, ROWS[0], -1)
    locking_bars(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.45)
    p.anchors["interact"] = (0.0, 1.05, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"weapon_rack": weapon_rack}
