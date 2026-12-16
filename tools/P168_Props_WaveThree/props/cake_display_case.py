"""The bakery cake display case (S107 batch 52), not lootable: `cake_display_case`. 1.50 x 1.30 x 0.75 m.

A counter-height refrigerated display case against the bakery wall, flat backed: a deep base cabinet with two
doors and a vented kick, and above it a pitched glass front (its frame only, as on `display_fridge`, so the cakes
show) between glazed end cheeks, two white shelves of cakes on stands and plates, a lamp strip under the top and a
trimmed flat top."""
import math

import common as c
from common import kit

W, H, D = 1.50, 1.30, 0.75
HW, BACK, FRONT = W / 2, -D / 2, D / 2
DECK = 0.55                            # the case deck the cakes stand on
TOP0 = 1.22                            # underside of the top


def cake(p, x, y, z, r, h, slot):
    """A round cake on a plate: plate disc, cake cylinder and a smaller top tier."""
    p.add("body", kit.cyl(r + 0.025, y, y + 0.012, (x, z), "y", 20, slot="enamel", bev=0.001))
    p.add("body", kit.cyl(r, y + 0.010, y + h, (x, z), "y", 20, slot=slot, bev=0.003))
    p.add("body", kit.cyl(r * 0.62, y + h - 0.002, y + h + 0.045, (x, z), "y", 18, slot="paper", bev=0.002))
    p.add("body", kit.cyl(0.016, y + h + 0.043, y + h + 0.065, (x, z), "y", 10, slot="plastic", bev=0.001))


def base(p):
    p.add("body", c.box(-HW + 0.02, HW - 0.02, 0.0, 0.110, BACK + 0.03, FRONT - 0.05, slot="plastic", bev=0.003))
    for i in range(5):
        y = 0.030 + i * 0.015
        p.add("body", c.box(-0.45, 0.45, y, y + 0.007, FRONT - 0.052, FRONT - 0.049, slot="metal", bev=0.001, seg=1))
    p.add("body", c.box(-HW, HW, 0.105, DECK, BACK, FRONT - 0.02, slot="enamel", bev=0.005))
    # two cabinet doors on the front with a seam, pulls and hinges
    for s in (-1, 1):
        x0, x1 = sorted((s * 0.035, s * (HW - 0.045)))
        p.add("body", c.box(x0, x1, 0.150, DECK - 0.045, FRONT - 0.035, FRONT - 0.016, slot="enamel", bev=0.003, seg=1))
        p.add("body", c.frame_loft(x0 + 0.045, x1 - 0.045, 0.210, DECK - 0.105,
                                   [(0.0, FRONT - 0.034), (0.005, FRONT - 0.020), (0.004, FRONT - 0.016)],
                                   slot="enamel", bev=0.0008))
        hx = s * 0.085
        p.add("body", kit.cyl(0.011, FRONT - 0.016, FRONT - 0.010, (hx, DECK - 0.150), "z", 10, slot="metal", bev=0.001))
        p.add("body", kit.cyl(0.010, DECK - 0.200, DECK - 0.100, (hx, FRONT - 0.010), "y", 10, slot="metal", bev=0.001))
        for y in (0.230, DECK - 0.130):
            p.add("body", c.box(s * (HW - 0.075) - 0.014, s * (HW - 0.075) + 0.014, y, y + 0.055, FRONT - 0.030,
                                FRONT - 0.014, slot="metal", bev=0.001, seg=1))
    # the deck the display sits on, with its front lip
    p.add("body", c.box(-HW, HW, DECK - 0.020, DECK, BACK, FRONT, slot="enamel", bev=0.004, seg=1))
    p.add("body", c.box(-HW, HW, DECK, DECK + 0.030, FRONT - 0.030, FRONT, slot="enamel", bev=0.003, seg=1))


def case(p):
    # back and end cheeks with glazed panels in metal frames (the glass is the pale enamel inset)
    p.add("body", c.box(-HW + 0.03, HW - 0.03, DECK, TOP0, BACK, BACK + 0.040, slot="enamel", bev=0.003, seg=1))
    for i in range(7):
        y = 0.640 + i * 0.080
        p.add("body", c.box(-0.50, 0.50, y, y + 0.010, BACK + 0.040, BACK + 0.044, slot="metal", bev=0.001, seg=1))
    for s in (-1, 1):
        x0, x1 = sorted((s * (HW - 0.045), s * HW))
        p.add("body", c.box(x0, x1, DECK, TOP0, BACK, FRONT, slot="enamel", bev=0.004, seg=1))
    # the pitched glass front: frame rails only, leaning back as it rises, with a mid rail and corner posts
    tilt = math.atan2(0.20, TOP0 - (DECK + 0.30))
    for y, zc in ((DECK + 0.15, 0.285), (DECK + 0.30, 0.255)):
        rail = c.box(-HW + 0.045, HW - 0.045, y - 0.022, y + 0.022, zc - 0.014, zc + 0.014, slot="metal", bev=0.002, seg=1)
        p.add("body", rail.rot("X", -tilt, (0.0, y, zc)))
    # corner posts following the pitch, and the top front rail
    for s in (-1, 1):
        x = s * (HW - 0.055)
        post = c.box(x - 0.018, x + 0.018, DECK + 0.10, TOP0 - 0.05, 0.225, 0.255, slot="metal", bev=0.002, seg=1)
        p.add("body", post.rot("X", -tilt, (x, (DECK + 0.10 + TOP0 - 0.05) / 2, 0.240)))
    top_rail = c.box(-HW + 0.045, HW - 0.045, TOP0 - 0.045, TOP0, 0.150, 0.185, slot="metal", bev=0.002, seg=1)
    p.add("body", top_rail.rot("X", -tilt, (0.0, TOP0 - 0.022, 0.167)))
    # a thin glass edge strip along the pitch's lower rail, marking the pane
    edge = c.box(-HW + 0.06, HW - 0.06, DECK + 0.115, DECK + 0.135, 0.292, 0.298, slot="enamel", bev=0.001, seg=1)
    p.add("body", edge.rot("X", -tilt, (0.0, DECK + 0.125, 0.295)))
    # the top with its trim and the lamp strip under it
    p.add("body", c.box(-HW, HW, TOP0, H - 0.030, BACK, FRONT - 0.06, slot="enamel", bev=0.005))
    p.add("body", c.box(-HW, HW, H - 0.030, H, BACK, FRONT - 0.045, slot="metal", bev=0.002, seg=1))
    p.add("body", c.box(-0.52, 0.52, TOP0 - 0.018, TOP0, 0.020, 0.110, slot="paper", bev=0.002, seg=1))
    # two display shelves, white, on brackets
    for y in (0.86,):
        p.add("body", c.box(-HW + 0.08, HW - 0.08, y - 0.018, y, BACK + 0.040, 0.150, slot="enamel", bev=0.002, seg=1))
        p.add("body", c.box(-HW + 0.08, HW - 0.08, y, y + 0.018, 0.135, 0.155, slot="enamel", bev=0.002, seg=1))
        for x in (-0.45, 0.0, 0.45):
            p.add("body", c.box(x - 0.020, x + 0.020, y - 0.130, y - 0.018, BACK + 0.050, BACK + 0.090, slot="metal",
                                bev=0.001, seg=1))


def stock(p):
    # deck cakes: three large cakes on stands at the front, smaller ones behind
    for x, slot in ((-0.44, "fabric"), (0.0, "wood"), (0.44, "paper")):
        cake(p, x, DECK + 0.030, 0.150, 0.145, 0.090, slot)
    for x, slot in ((-0.22, "enamel"), (0.22, "fabric")):
        cake(p, x, DECK + 0.030, -0.120, 0.115, 0.080, slot)
    # shelf cakes and a row of small buns at the back of the deck
    for x, slot in ((-0.40, "paper"), (0.05, "fabric"), (0.46, "wood")):
        cake(p, x, 0.86, 0.020, 0.105, 0.070, slot)
    for i in range(7):
        x = -0.54 + 0.18 * i
        bun = c.soft_box((0.11, 0.055, 0.09), 0.028, flat=(3, 1, 2), round_=2, slot="wood" if i % 2 else "fabric")
        p.add("body", bun.rot("Y", 0.15 * (i % 3 - 1)).move(x, DECK + 0.058, -0.250))


def cake_display_case():
    p = c.Prop("cake_display_case", "cake_display_case")
    base(p)
    case(p)
    stock(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.60)
    p.anchors["interact"] = (0.0, 0.90, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"cake_display_case": cake_display_case}
