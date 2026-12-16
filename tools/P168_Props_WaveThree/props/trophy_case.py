"""The trophy case (S107 batch 49), not lootable: `trophy_case`. 1.35 x 1.92 x 0.42 m.

Against the school hall wall: a tall timber case on a panelled plinth, its boarded back holding shields,
three shelves of cups alternating with plaques, under a cornice head with a blank plate. The front is
framed with its glass left to the frame and rails only, as in the `display_fridge`, so the trophies read
through it. Freestanding and floor based, not the wall-hung `glassware_cabinet`."""
import math

import common as c
from common import kit

W, H, D = 1.35, 1.92, 0.42
HW, BACK, FRONT = W / 2, -D / 2, D / 2
BASE_TOP = 0.210
CASE0, CASE1 = 0.210, 1.780        # the display opening between base and head
SHELVES = (0.630, 1.060, 1.490)    # their top faces; the base top is the bottom shelf
IX = 0.605                         # half the inside width


def base(p):
    for i in range(3):
        x = -0.630 + i * 1.260 / 3
        p.add("body", c.box(x, x + 1.260 / 3 - 0.003, 0.0, 0.150, BACK + 0.015, 0.150, slot="wood",
                            bev=0.003, seg=1))
    # panel mouldings on the plinth front, in bars
    zf = 0.150
    for cx in (-0.420, 0.0, 0.420):
        x0, x1, y0, y1 = cx - 0.155, cx + 0.155, 0.035, 0.120
        for a, b, ya, yb in ((x0, x1, y1 - 0.018, y1), (x0, x1, y0, y0 + 0.018), (x0, x0 + 0.018, y0, y1),
                             (x1 - 0.018, x1, y0, y1)):
            p.add("body", c.box(a, b, ya, yb, zf, zf + 0.012, slot="wood", bev=0.0015, seg=1))
    for i in range(3):             # the base top slab, overhanging the plinth
        x = -HW + i * W / 3
        p.add("body", c.box(x, x + W / 3 - 0.003, 0.150, BASE_TOP, BACK, 0.190, slot="wood", bev=0.004,
                            seg=1))


def carcass(p):
    for s in (-1, 1):
        x0, x1 = sorted((s * IX, s * HW))
        p.add("body", c.box(x0, x1, BASE_TOP, CASE1, BACK, 0.170, slot="wood", bev=0.004, seg=2))
        # the front edge post of each side, standing proud to the front plane
        fx0, fx1 = sorted((s * (IX - 0.010), s * HW))
        p.add("body", c.box(fx0, fx1, BASE_TOP, CASE1, 0.170, FRONT, slot="wood", bev=0.002, seg=1))
    # the boarded back inside, in vertical tiles from the base top to the head
    for i in range(5):
        x = -IX + i * 2 * IX / 5
        p.add("body", c.box(x, x + 2 * IX / 5 - 0.003, BASE_TOP, CASE1, BACK, BACK + 0.018, slot="enamel",
                            bev=0.002, seg=1))
    # the head: a cornice slab over the case with a blank plate on its front
    for i in range(3):
        x = -HW + i * W / 3
        p.add("body", c.box(x, x + W / 3 - 0.003, CASE1, H, BACK, FRONT, slot="wood", bev=0.004, seg=1))
    p.add("body", c.box(-0.320, 0.320, 1.825, 1.895, FRONT - 0.006, FRONT, slot="enamel", bev=0.002, seg=1))
    # the shelves in two tiles each, with their front lips
    for y in SHELVES:
        for i in range(2):
            x = -IX + i * 2 * IX / 2
            p.add("body", c.box(x, x + IX - 0.003, y - 0.022, y, BACK + 0.018, 0.150, slot="enamel",
                                bev=0.002, seg=1))
        p.add("body", c.box(-IX, IX, y - 0.004, y + 0.012, 0.140, 0.152, slot="metal", bev=0.001, seg=1))
    # slim metal rails down the inside front edges and across the middle: the glass frame's hint
    for s in (-1, 1):
        xa, xb = sorted((s * (IX - 0.014), s * (IX - 0.002)))
        p.add("body", c.box(xa, xb, BASE_TOP, CASE1, 0.155, 0.168, slot="metal", bev=0.001, seg=1))
    p.add("body", c.box(-IX, IX, 0.995, 1.012, 0.155, 0.168, slot="metal", bev=0.001, seg=1))


def cup(p, x, y, z, h=0.210, r=0.058):
    prof = [(y, 0.001), (y, r * 0.78), (y + 0.008, r * 0.55), (y + 0.030, r * 0.30),
            (y + 0.055, r * 0.32), (y + 0.075, r * 0.62), (y + h * 0.72, r * 0.92), (y + h, r)]
    p.add("body", kit.lathe(prof, (x, 0, z), "y", 18, slot="metal", bev=0))
    for s in (-1, 1):             # the cup's two ear handles
        hx = x + s * r * 0.95
        pts = [(hx, y + h * 0.86, z), (hx + s * 0.034, y + h * 0.78, z), (hx + s * 0.034, y + h * 0.52, z),
               (hx + s * 0.010, y + h * 0.44, z)]
        p.add("body", c.tube(pts, 0.006, 8, closed=False, slot="metal"))


def plaque(p, x, y, z, w=0.190, h=0.240):
    p.add("body", c.box(x - w / 2, x + w / 2, y, y + h, z - 0.018, z + 0.018, slot="wood", bev=0.003,
                        seg=1))
    p.add("body", c.box(x - w / 2 + 0.025, x + w / 2 - 0.025, y + 0.030, y + h - 0.030, z + 0.016,
                        z + 0.022, slot="enamel", bev=0.0015, seg=1))
    p.add("body", c.box(x - 0.055, x + 0.055, y + h * 0.55, y + h * 0.72, z + 0.022, z + 0.026,
                        slot="metal", bev=0.001, seg=1))


def trophies(p):
    z = 0.010
    # bottom shelf on the base top: two big cups, a centre shield and a small cup each side
    cup(p, -0.460, BASE_TOP, z, 0.300, 0.075)
    cup(p, 0.460, BASE_TOP, z, 0.300, 0.075)
    plaque(p, 0.0, BASE_TOP, -0.020, 0.230, 0.310)
    cup(p, -0.200, BASE_TOP, z, 0.200, 0.052)
    cup(p, 0.200, BASE_TOP, z, 0.200, 0.052)
    # the three shelves: cups and plaques alternating
    rows = ((SHELVES[0], 0.190), (SHELVES[1], 0.215), (SHELVES[2], 0.185))
    for ri, (y, h) in enumerate(rows):
        places = ((-0.440, "cup"), (-0.230, "plaque"), (-0.020, "cup"), (0.200, "plaque"),
                  (0.430, "cup"))
        for x, kind in places:
            xx = x + (0.010 if ri % 2 else -0.010)
            if kind == "cup":
                cup(p, xx, y, z, h, 0.054)
            else:
                plaque(p, xx, y, z - 0.015, 0.165, h + 0.030)


def trophy_case():
    p = c.Prop("trophy_case", "trophy_case")
    base(p)
    carcass(p)
    trophies(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.55)
    p.anchors["interact"] = (0.0, 1.00, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"trophy_case": trophy_case}
