"""The library book cart (S107 batch 46), not lootable: `book_cart`. 0.98 x 1.07 x 0.44 m.

Free standing in the school library: a double-sided trolley with three pairs of shelves sloping down from a
central ridge towards the front and back lips, solid end panels, a push handle over the right end and four
castors. Books stand on the inclined trays, spines out, leaning with the slope; the back shelves carry fewer.
The loaded, sloping, double-sided shelves are what say book cart, not a plain utility trolley."""
import math

import common as c
from common import kit

W, H, D = 0.98, 1.07, 0.44
HW, BACK, FRONT = W / 2, -D / 2, D / 2
TIERS = (0.310, 0.570, 0.830)          # tray centres (the ridge is 0.050 above each)
TILT = 0.30
BOOK_SLOTS = ("fabric", "plastic", "wood", "paper", "enamel")


def castor(p, x, z):
    p.add("body", kit.cyl(0.052, x - 0.016, x + 0.016, (0.052, z), "x", 16, slot="plastic", bev=0.002))
    p.add("body", kit.cyl(0.011, x - 0.024, x + 0.024, (0.052, z), "x", 10, slot="metal", bev=0.001))
    for s in (-1, 1):
        xa, xb = sorted((x + s * 0.018, x + s * 0.026))
        p.add("body", c.box(xa, xb, 0.055, 0.135, z - 0.015, z + 0.015, slot="metal", bev=0.001, seg=1))
    p.add("body", c.box(x - 0.027, x + 0.027, 0.135, 0.155, z - 0.027, z + 0.027, slot="metal", bev=0.002, seg=1))
    # low frame rail between the castors on each side
    p.add("body", c.box(-0.400, 0.400, 0.150, 0.175, z - 0.013, z + 0.013, slot="metal", bev=0.002, seg=1))


def ends(p):
    # solid end panels in the y-z plane, their profile following the sloping trays
    prof = [(-0.205, 0.170), (0.205, 0.170), (0.205, 0.380), (0.120, 0.640),
            (0.205, 0.900), (0.205, 0.980), (-0.205, 0.980), (-0.205, 0.900),
            (-0.120, 0.640), (-0.205, 0.380)]
    for s in (-1, 1):
        x0, x1 = sorted((s * 0.415, s * 0.435))
        p.add("body", kit.prism(prof, x0, x1, slot="metal", bev=0.003, seg=1))
    # the ridge spine all the trays hang from, and a base tray above the castors
    p.add("body", c.box(-0.415, 0.415, 0.175, 0.215, -0.200, 0.200, slot="metal", bev=0.003, seg=1))
    for y in (0.270, 0.530, 0.790):
        p.add("body", c.box(-0.415, 0.415, y, y + 0.040, -0.030, 0.030, slot="metal", bev=0.002, seg=1))
    # push handle over the right end: arms out of the end panel, a grip bar across z
    for sz in (-1, 1):
        p.add("body", kit.cyl(0.011, 0.435, 0.465, (0.960, sz * 0.150), "x", 10, slot="metal", bev=0.001))
    p.add("body", kit.cyl(0.014, -0.160, 0.160, (0.465, 0.960), "z", 12, slot="metal", bev=0.001))
    p.add("body", kit.cyl(0.017, -0.115, 0.115, (0.465, 0.960), "z", 12, slot="plastic", bev=0.002))


def tray(p, yc, side):
    """One sloping tray: side +1 faces the front (+z), -1 the back. Drawn level, then tilted about its centre."""
    zc = side * 0.085
    ang = side * TILT
    tray_b = c.box(-0.415, 0.415, yc - 0.009, yc + 0.009, zc - 0.115, zc + 0.115, slot="metal", bev=0.002, seg=1)
    p.add("body", tray_b.rot("X", ang, (0.0, yc, zc)))
    # the retaining lip at the low (outer) edge, standing up from the tray
    lip = c.box(-0.415, 0.415, yc + 0.004, yc + 0.052, zc + side * 0.104, zc + side * 0.118, slot="metal",
                bev=0.002, seg=1)
    p.add("body", lip.rot("X", ang, (0.0, yc, zc)))
    # a divider upright at each end of the tray
    for s in (-1, 1):
        x0, x1 = sorted((s * 0.395, s * 0.415))
        div = c.box(x0, x1, yc + 0.002, yc + 0.060, zc - 0.090, zc + 0.090, slot="metal", bev=0.001, seg=1)
        p.add("body", div.rot("X", ang, (0.0, yc, zc)))


def book(p, x, yc, side, thick, high, deep, slot, band_slot):
    """An upright book on a sloping tray: spine out (+z for the front shelves), tilted with the tray."""
    zc = side * 0.085
    ang = side * TILT
    pivot = (x, yc, zc)
    spine = c.box(x - thick / 2, x + thick / 2, yc + 0.010, yc + 0.010 + high, zc - deep / 2, zc + deep / 2,
                  slot=slot, bev=0.0015, seg=1)
    p.add("body", spine.rot("X", ang, pivot))
    # a raised band near the head of the spine and a page block showing at the fore-edge
    zo = zc + side * (deep / 2 - 0.001)
    zlo, zhi = sorted((zo, zo + side * 0.004))
    band = c.box(x - thick / 2 - 0.001, x + thick / 2 + 0.001, yc + 0.010 + high * 0.72,
                 yc + 0.010 + high * 0.72 + 0.018, zlo, zhi, slot=band_slot, bev=0.0005, seg=1)
    p.add("body", band.rot("X", ang, pivot))
    zf = zc - side * (deep / 2 - 0.001)
    zflo, zfhi = sorted((zf - side * 0.003, zf + side * 0.001))
    pages = c.box(x - thick / 2 + 0.003, x + thick / 2 - 0.003, yc + 0.016, yc + 0.010 + high - 0.006,
                  zflo, zfhi, slot="paper", bev=0.0005, seg=1)
    p.add("body", pages.rot("X", ang, pivot))


def books(p):
    # front shelves fuller, back shelves sparser; a leaning book closes each row
    front_rows = ((-0.390, 15), (-0.385, 14), (-0.390, 16))
    back_rows = ((-0.380, 9), (-0.360, 12), (-0.370, 11))
    k = 0
    for ti, yc in enumerate(TIERS):
        for side, rows in ((1, front_rows), (-1, back_rows)):
            x, n = rows[ti]
            for _ in range(n):
                thick = 0.030 + 0.006 * ((k * 7) % 3)
                high = 0.175 + 0.012 * ((k * 5) % 3)
                slot = BOOK_SLOTS[k % len(BOOK_SLOTS)]
                book(p, x + thick / 2, yc, side, thick, high, 0.150, slot, BOOK_SLOTS[(k + 2) % len(BOOK_SLOTS)])
                x += thick + 0.003
                k += 1
        # the last (right-hand) book on the top front tray leans into the gap
        if ti == 2:
            tray_book = c.box(0.335, 0.368, TIERS[ti] + 0.010, TIERS[ti] + 0.215, 0.045, 0.175,
                              slot="fabric", bev=0.002, seg=1)
            p.add("body", tray_book.rot("X", TILT - 0.14, (0.350, TIERS[ti], 0.085)).rot("Z", 0.10, (0.350, TIERS[ti], 0.085)))


def book_cart():
    p = c.Prop("book_cart", "book_cart")
    for sx in (-1, 1):
        for sz in (-1, 1):
            castor(p, sx * 0.400, sz * 0.150)
    ends(p)
    for yc in TIERS:
        tray(p, yc, 1)
        tray(p, yc, -1)
    # the top ridge rail between the two top trays
    p.add("body", kit.cyl(0.012, -0.415, 0.415, (0.915, 0.0), "x", 10, slot="metal", bev=0.001))
    books(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.50)
    p.anchors["interact"] = (0.0, 0.62, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"book_cart": book_cart}
