"""The steel filing cabinet (S107), lootable: `filing_cabinet_closed` and `filing_cabinet_open`. 0.45 x 1.05 x 0.60 m.

A folded-steel carcass on a dark plinth, a lock in the top rail, three drawers each with a label holder and a bar pull,
their sides cut low with a rail for hanging files. Full: files in the drawers and a few folders left on top, as
`clutter`; open, the drawers are pulled out by different amounts and empty."""
import math

import common as c
from common import kit

W, H, D = 0.45, 1.05, 0.60
HW, BACK, FRONT = W / 2, -D / 2, D / 2
FACE = 0.250                          # the carcass front
SIDE = HW - 0.018
PLINTH, TOP = 0.055, 1.000
# part -> (opening y0, y1, pulled out when open), bottom to top
DRAWERS = {"drawer_1": (0.070, 0.370, 0.130), "drawer_2": (0.382, 0.682, 0.360), "drawer_3": (0.694, 0.994, 0.235)}
DEPTH = 0.490


def carcass(p):
    p.add("body", c.box(-HW + 0.012, HW - 0.012, 0.0, PLINTH, BACK + 0.010, FACE - 0.015, slot="plastic", bev=0.003))
    for s in (-1, 1):
        x0, x1 = sorted((s * SIDE, s * HW))
        p.add("body", c.box(x0, x1, PLINTH - 0.005, TOP, BACK, FACE, slot="metal", bev=0.004))
    p.add("body", c.box(-SIDE, SIDE, PLINTH - 0.005, TOP, BACK, BACK + 0.010, slot="metal", bev=0.001, seg=1))
    for y0, y1 in ((PLINTH - 0.005, 0.070), (0.370, 0.382), (0.682, 0.694), (0.994, TOP)):
        p.add("body", c.box(-SIDE - 0.001, SIDE + 0.001, y0, y1, FACE - 0.025, FACE, slot="metal", bev=0.0015, seg=1))
    p.add("body", c.box(-HW, HW, TOP, H, BACK, FACE + 0.022, slot="metal", bev=0.006))
    for s in (-1, 1):                 # the runners
        x0, x1 = sorted((s * (SIDE - 0.008), s * SIDE))
        for y0, _, _ in DRAWERS.values():
            p.add("body", c.box(x0, x1, y0 + 0.070, y0 + 0.092, BACK + 0.010, FACE - 0.025, slot="metal", bev=0.001,
                                seg=1))
    p.add("body", kit.lathe([(FACE + 0.020, 0.011), (FACE + 0.027, 0.010), (FACE + 0.028, 0.0)],
                            (0.160, (TOP + H) / 2, 0.0), "z", 14, slot="plastic", bev=0))


def drawer(p, name, y0, y1, pull):
    a, b0, b1 = SIDE - 0.003, y0 + 0.003, y1 - 0.003
    zf = FACE + 0.020
    zb = FACE - 0.002
    back = zb - DEPTH
    p.add(name, c.box(-a, a, b0, b1, zb, zf, slot="metal", bev=0.005))
    s = a - 0.012
    low = b0 + 0.190
    for x0, x1 in ((-s, -s + 0.010), (s - 0.010, s)):
        p.add(name, c.box(x0, x1, b0 + 0.008, low, back, zb + 0.002, slot="metal", bev=0.002, seg=1))
        p.add(name, c.box(x0, x1, low + 0.034, low + 0.048, back, zb + 0.002, slot="metal", bev=0.002, seg=1))
        for z in (back, zb - 0.150, zb - 0.012):
            p.add(name, c.box(x0, x1, low - 0.002, low + 0.036, z, z + 0.012, slot="metal", bev=0.001, seg=1))
    p.add(name, c.box(-s + 0.008, s - 0.008, b0 + 0.008, low, back, back + 0.010, slot="metal", bev=0.001, seg=1))
    p.add(name, c.box(-s + 0.008, s - 0.008, b0 + 0.008, b0 + 0.018, back + 0.008, zb + 0.002, slot="metal", bev=0))
    # the label holder: a frame open at the top, and its card
    ly = b1 - 0.090
    p.add(name, c.box(-0.050, 0.050, ly, ly + 0.046, zf - 0.001, zf + 0.002, slot="paper", bev=0))
    for x0, x1, ya, yb in ((-0.060, -0.048, ly - 0.008, ly + 0.050), (0.048, 0.060, ly - 0.008, ly + 0.050),
                           (-0.049, 0.049, ly - 0.008, ly + 0.004)):
        p.add(name, c.box(x0, x1, ya, yb, zf - 0.001, zf + 0.007, slot="metal", bev=0.002, seg=1))
    # the bar pull
    hy = ly - 0.050
    for x in (-0.070, 0.070):
        p.add(name, c.box(x - 0.009, x + 0.009, hy - 0.009, hy + 0.009, zf - 0.001, zf + 0.020, slot="metal",
                          bev=0.003))
    p.add(name, kit.cyl(0.008, -0.088, 0.088, (hy, zf + 0.020), "x", 12, slot="metal", bev=0.002))
    p.slide(name, (0.0, y0, FACE), pull)


def files(p, y0, seed):
    """Hanging folders leaning on one another, with their tabs."""
    b = y0 + 0.021
    z = -0.205
    for i in range(11):
        h = 0.200 + 0.018 * math.sin(2.3 * i + seed)
        lean = math.radians(6.0 * math.sin(1.1 * i + 2 * seed))
        slot = ("paper", "fabric", "paper", "wood")[(i + int(seed)) % 4]
        thick = 0.012 + 0.008 * ((i * 7 + int(seed)) % 3)
        folder = c.box(-0.170, 0.170, b, b + h, z, z + thick, slot=slot, bev=0.002, seg=1)
        tx = -0.150 + 0.095 * ((i + int(seed)) % 3)
        tab = c.box(tx, tx + 0.075, b + h - 0.002, b + h + 0.022, z + 0.001, z + 0.010, slot="paper", bev=0.002, seg=1)
        for piece in (folder, tab):
            piece.rot_x(lean, (0.0, b, z))
        p.add("clutter", folder, tab)
        z += thick + 0.022


def on_top(p):
    y = H
    for i, (w, d, h, turn, slot) in enumerate(((0.320, 0.240, 0.022, 7, "wood"), (0.310, 0.230, 0.016, -5, "paper"),
                                               (0.300, 0.220, 0.020, 14, "fabric"))):
        folder = c.box(-w / 2, w / 2, y, y + h, -d / 2, d / 2, slot=slot, bev=0.003)
        folder.rot("Y", math.radians(turn))
        p.add("clutter", folder.move(-0.015 + 0.010 * i, 0.0, -0.040))
        y += h


def filing_cabinet(state):
    other = {"closed": "open", "open": "closed"}[state]
    p = c.Prop(f"filing_cabinet_{state}", "filing_cabinet", state, f"filing_cabinet_{other}", lootable=True)
    carcass(p)
    for i, (name, (y0, y1, pull)) in enumerate(DRAWERS.items()):
        drawer(p, name, y0, y1, pull if state == "open" else 0.0)
        if state == "closed":
            files(p, y0, 1.0 + i)
    if state == "closed":
        on_top(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.65)
    p.anchors["interact"] = (0.0, 0.70, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"filing_cabinet_closed": lambda: filing_cabinet("closed"),
            "filing_cabinet_open": lambda: filing_cabinet("open")}
