"""The wooden crate on castors (S107, batch 17), lootable: `crate_wheels_closed` and `crate_wheels_open`.
0.70 x 0.45 x 0.50 m.

Three planks a side between corner battens, a capping rim, a grip at each end, four plate castors. It has no lid:
closed is heaped with goods above the rim, open is bare. crate_legs takes its goods' shapes from here."""
import math

import common as c
from common import kit

W, H, D = 0.70, 0.45, 0.50
HW, BACK, FRONT = W / 2, -D / 2, D / 2
Y0, RIM = 0.112, 0.360
OX, OZ, T = 0.338, 0.238, 0.018     # the outside of the planks and their thickness


# ------------------------------------------------------------------ goods

def can(p, x, y, z, r=0.036, h=0.100, part="clutter"):
    p.add(part, kit.lathe([(0.0, r - 0.003), (0.004, r), (0.012, r - 0.002), (h - 0.012, r - 0.002), (h - 0.004, r),
                           (h, r - 0.004)], (x, y, z), "y", 14, slot="metal", bev=0))
    p.add(part, kit.lathe([(0.022, r - 0.0008), (h - 0.022, r - 0.0008)], (x, y, z), "y", 14, slot="paper", bev=0))


def bottle(p, x, y, z, r=0.034, h=0.230, slot="plastic", part="clutter"):
    p.add(part, kit.lathe([(0.0, r - 0.006), (0.008, r), (h * 0.62, r), (h * 0.76, 0.013), (h * 0.92, 0.012),
                           (h * 0.92, 0.015), (h, 0.015)], (x, y, z), "y", 14, slot=slot, bev=0))


def jar(p, x, y, z, r=0.042, h=0.120, part="clutter"):
    p.add(part, kit.lathe([(0.0, r - 0.005), (0.007, r), (h - 0.030, r), (h - 0.018, r - 0.007)], (x, y, z), "y", 14,
                          slot="enamel", bev=0))
    p.add(part, kit.lathe([(h - 0.019, r - 0.004), (h, r - 0.004)], (x, y, z), "y", 14, slot="metal", bev=0.0015))


def packet(p, x, y, z, w, h, d, turn=0.0, slot="paper", part="boxes"):
    b = c.box(-w / 2, w / 2, 0.0, h, -d / 2, d / 2, slot=slot, bev=0.004, seg=1)
    band = c.box(-w / 2 - 0.0012, w / 2 + 0.0012, h * 0.35, h * 0.65, -d / 2 - 0.0012, d / 2 + 0.0012,
                 slot="fabric" if slot != "fabric" else "paper", bev=0)
    for piece in (b, band):
        piece.transform(kit.Matrix.Rotation(turn, 4, "Y"))
        piece.move(x, y, z)
        p.add(part, piece)


def bundle(p, x, y, z, size, r, part="clutter"):
    """A soft folded bundle, its bottom at y."""
    def sag(v):
        v.y += 0.008 * math.sin(v.x * 23.0) * math.cos(v.z * 19.0)
        return v
    b = c.soft_box(size, r, deform=sag, flat=(6, 1, 5), round_=3)
    b.move(x, y + size[1] / 2, z)
    p.add(part, b)


# ------------------------------------------------------------------ the crate

def castor(p, x, z):
    r = 0.042
    p.add("body", c.box(x - 0.030, x + 0.030, Y0 - 0.008, Y0, z - 0.036, z + 0.036, slot="metal", bev=0.001, seg=1))
    p.add("body", kit.lathe([(0.0, 0.024), (0.012, 0.020)], (x, Y0 - 0.019, z), "y", 14, slot="metal", bev=0.001))
    for s in (-1, 1):
        x0, x1 = sorted((x + s * 0.016, x + s * 0.024))
        cheek = [(z - 0.022, Y0 - 0.017), (z + 0.022, Y0 - 0.017), (z + 0.011, r - 0.008), (z - 0.011, r - 0.008)]
        p.add("body", kit.prism(cheek, x0, x1, slot="metal", bev=0.001, seg=1))
    p.add("body", kit.lathe([(-0.014, r - 0.009), (-0.009, r), (0.009, r), (0.014, r - 0.009)], (x, r, z), "x", 18,
                            slot="plastic", bev=0))
    p.add("body", kit.lathe([(-0.028, 0.008), (0.028, 0.008)], (x, r, z), "x", 10, slot="metal", bev=0.001))


def crate(p):
    ph = (RIM - 0.014 - Y0) / 3
    for i in range(3):
        y0, y1 = Y0 + i * ph, Y0 + (i + 1) * ph - 0.001
        for z0, z1 in ((-OZ, -OZ + T), (OZ - T, OZ)):
            p.add("body", c.box(-OX, OX, y0, y1, z0, z1, bev=0.004, seg=1))
        for x0, x1 in ((-OX, -OX + T), (OX - T, OX)):
            p.add("body", c.box(x0, x1, y0, y1, -OZ + T, OZ - T, bev=0.004, seg=1))
    p.add("body", c.box(-OX + T, OX - T, Y0, Y0 + 0.016, -OZ + T, OZ - T, bev=0.001, seg=1))
    # corner battens, each an L of two boards, with their screws
    for sx in (-1, 1):
        for sz in (-1, 1):
            x0, x1 = sorted((sx * (OX - 0.040), sx * HW))
            z0, z1 = sorted((sz * OZ, sz * FRONT))
            p.add("body", c.box(x0, x1, Y0, RIM - 0.012, z0, z1, bev=0.0025))
            x0, x1 = sorted((sx * OX, sx * HW))
            z0, z1 = sorted((sz * (OZ - 0.040), sz * OZ))
            p.add("body", c.box(x0, x1, Y0, RIM - 0.012, z0, z1, bev=0.0025))
            for i in range(3):
                y = Y0 + (i + 0.5) * ph
                if sz > 0:
                    p.add("body", c.disc((sx * (OX - 0.016), y, FRONT + 0.0004), "+z", 0.006, n=8))
    # the rim
    for z0, z1 in ((BACK, -OZ + T + 0.004), (OZ - T - 0.004, FRONT)):
        p.add("body", c.box(-HW, HW, RIM - 0.014, RIM, z0, z1, bev=0.004))
    for x0, x1 in ((-HW, -OX + T + 0.004), (OX - T - 0.004, HW)):
        p.add("body", c.box(x0, x1, RIM - 0.014, RIM, -OZ + T + 0.004, OZ - T - 0.004, bev=0.004))
    for sx in (-1, 1):
        x = sx * (OX + 0.006)
        for z in (-0.060, 0.060):
            x0, x1 = sorted((sx * OX, x))
            p.add("body", c.box(x0, x1, 0.268, 0.284, z - 0.008, z + 0.008, slot="metal", bev=0.001, seg=1))
        p.add("body", c.tube([(x, 0.276, -0.068), (x, 0.276, 0.068)], 0.006, n=8, closed=False, slot="metal"))
    for sx in (-1, 1):
        for sz in (-1, 1):
            castor(p, sx * 0.285, sz * 0.185)


def goods(p):
    floor = Y0 + 0.016
    bundle(p, 0.0, floor, 0.0, (0.620, 0.155, 0.420), 0.045)
    y = floor + 0.148
    # a rolled blanket along the back, tied twice
    p.add("clutter", kit.lathe([(-0.230, 0.040), (-0.215, 0.056), (0.215, 0.056), (0.230, 0.040)],
                               (-0.040, y + 0.058, -0.125), "x", 16, slot="fabric", bev=0))
    for x in (-0.170, 0.090):
        p.add("clutter", kit.lathe([(-0.009, 0.059), (0.009, 0.059)], (x, y + 0.058, -0.125), "x", 16,
                                   slot="plastic", bev=0))
    packet(p, -0.190, y, 0.065, 0.200, 0.095, 0.150, 0.18)
    packet(p, -0.185, y + 0.095, 0.060, 0.120, 0.040, 0.090, -0.35, slot="plastic")
    packet(p, 0.215, y, -0.090, 0.150, 0.130, 0.110, -0.25)
    bottle(p, 0.015, y, 0.020, h=0.195, slot="enamel")
    bottle(p, 0.075, y, 0.095, r=0.030, h=0.180)
    can(p, 0.170, y, 0.090)
    can(p, 0.250, y, 0.055, h=0.130)
    can(p, -0.040, y, 0.125, r=0.042, h=0.085)
    jar(p, 0.262, y, 0.145, r=0.038, h=0.105)


def crate_wheels(state):
    other = {"closed": "open", "open": "closed"}[state]
    p = c.Prop(f"crate_wheels_{state}", "crate_wheels", state, f"crate_wheels_{other}", lootable=True)
    crate(p)
    if state == "closed":
        goods(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.65)
    p.anchors["interact"] = (0.0, RIM, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"crate_wheels_closed": lambda: crate_wheels("closed"), "crate_wheels_open": lambda: crate_wheels("open")}
