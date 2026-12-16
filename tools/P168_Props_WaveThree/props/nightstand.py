"""The nightstand (S107), lootable: `nightstand_closed` and `nightstand_open`. 0.45 x 0.55 x 0.40 m.

The sideboard's family, bedside size: turned legs on metal feet, panelled flanks, a boarded back, one drawer
(drawerkit) over an open niche, and a moulded top. Full: shut, with books in the niche. Looted: pulled out, bare."""
import common as c
import drawerkit as k
from common import kit

W, H, D = 0.45, 0.55, 0.40
HW, BACK, FRONT = W / 2, -D / 2, D / 2

SIDE_O, SIDE_I = 0.205, 0.187
FACE0, FACE1 = 0.153, 0.173
Y0, Y1 = 0.145, 0.520
OX = 0.170
NICHE0 = 0.175
DRAWER0, DRAWER1 = 0.365, 0.500


def carcass(p):
    for sx in (-1, 1):
        for z in (-0.165, 0.140):
            x = sx * 0.180
            p.add("body", kit.lathe([(0.0, 0.0135), (0.016, 0.0155), (0.018, 0.0135)], (x, 0, z), "y", 14,
                                    slot="metal", bev=0.0008))
            p.add("body", kit.lathe([(0.018, 0.0125), (0.060, 0.0195), (0.078, 0.0260), (0.088, 0.0195),
                                     (0.096, 0.0280), (0.108, 0.0280), (0.116, 0.0235), (0.140, 0.0255)],
                                    (x, 0, z), "y", 14, slot="wood", bev=0))
    p.add("body", c.plan_loft(HW - 0.006, BACK, FRONT - 0.012, [(0.012, 0.134), (0.004, 0.139), (0.003, 0.147),
                                                                (0.006, 0.152), (0.012, 0.157)], bev=0.001))
    for s in (-1, 1):
        x0, x1 = sorted((s * SIDE_I, s * SIDE_O))
        p.add("body", c.box(x0, x1, Y0, Y1, BACK, FACE0))
        k.flank(p, s * SIDE_O, s, BACK + 0.040, FACE0 - 0.030, Y0 + 0.045, Y1 - 0.040)
        x0, x1 = sorted((s * OX, s * SIDE_O))
        p.add("body", c.box(x0, x1, Y0, Y1, FACE0, FACE1))
    n = 4
    bw = 2 * SIDE_I / n
    for i in range(n):
        x = -SIDE_I + i * bw
        p.add("body", c.box(x, x + bw, Y0, Y1, BACK, BACK + 0.008, bev=0.0022, seg=1))
    for ya, yb in ((Y0, NICHE0), (DRAWER0 - 0.020, DRAWER0), (DRAWER1, Y1)):
        p.add("body", c.box(-OX, OX, ya, yb, FACE0, FACE1))
    p.add("body", c.box(-SIDE_I, SIDE_I, NICHE0 - 0.018, NICHE0, BACK + 0.008, FACE0, bev=0.001, seg=1))
    k.dust_board(p, -SIDE_I, SIDE_I, DRAWER0, BACK + 0.008, FACE0)
    p.add("body", c.plan_loft(HW, BACK, FRONT, [(0.018, Y1 - 0.001), (0.012, 0.524), (0.008, 0.529), (0.001, 0.533),
                                                (0.0, 0.538), (0.0, 0.546), (0.004, H)], bev=0.0009))


def books(p):
    y = NICHE0
    for x0, x1, h, z0, z1 in ((-0.135, 0.065, 0.034, -0.085, 0.125), (-0.122, 0.055, 0.028, -0.075, 0.118),
                              (-0.128, 0.040, 0.040, -0.070, 0.110)):
        p.add("books", c.box(x0, x1, y, y + 0.008, z0, z1, slot="plastic", bev=0.002, seg=1))
        p.add("books", c.box(x0 + 0.010, x1 - 0.006, y + 0.008, y + h - 0.008, z0 + 0.006, z1 - 0.006, slot="paper",
                             bev=0.001, seg=1))
        p.add("books", c.box(x0, x1, y + h - 0.008, y + h, z0, z1, slot="plastic", bev=0.002, seg=1))
        p.add("books", c.box(x0, x0 + 0.012, y + 0.001, y + h - 0.001, z0, z1, slot="plastic", bev=0.004, seg=2))
        y += h


def nightstand(state):
    other = {"closed": "open", "open": "closed"}[state]
    p = c.Prop(f"nightstand_{state}", "nightstand", state, f"nightstand_{other}", lootable=True)
    carcass(p)
    k.drawer(p, "drawer_1", -OX, OX, DRAWER0, DRAWER1, FACE1, 0.310, 0.215 if state == "open" else 0.0)
    # drawerkit's scribed dovetails are hairlines (its only dark pieces without a keyhole): they would shimmer
    p.parts["drawer_1"] = [q for q in p.parts["drawer_1"] if q.slot != "plastic"]
    if state == "closed":
        books(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.55)
    p.anchors["interact"] = (0.0, 0.43, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"nightstand_closed": lambda: nightstand("closed"), "nightstand_open": lambda: nightstand("open")}
