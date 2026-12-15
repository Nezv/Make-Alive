"""The hospital bedside cabinet (S107 batch 33), lootable: `bedside_cabinet_closed` and `bedside_cabinet_open`.
0.48 x 0.80 x 0.44 m.

Beside a hospital bed, on small castors: an enamel carcass with a top work plate and a raised lip at its back,
one drawer at the top over an open niche. Full: the drawer shut with things in it (`clutter`), books, a water
jug and a cup in the niche. Searched: the drawer pulled out and empty, the niche bare."""
import common as c
from common import kit

W, H, D = 0.48, 0.80, 0.44
HW, BACK, FRONT = W / 2, -D / 2, D / 2
FACE = 0.170                       # the carcass front; the drawer lies on it
NICHE1 = 0.575                     # the niche's top, the drawer's underside


def carcass(p):
    for sx in (-1, 1):
        for sz in (-1, 1):
            x, z = sx * 0.190, sz * 0.160
            p.add("body", kit.cyl(0.032, x - 0.012, x + 0.012, (0.032, z), "x", 14, slot="plastic", bev=0.001))
            p.add("body", kit.cyl(0.010, 0.055, 0.085, (x, z), "y", 8, slot="metal", bev=0.0005))
    for s in (-1, 1):
        x0, x1 = sorted((s * 0.215, s * HW))
        p.add("body", c.box(x0, x1, 0.075, 0.740, BACK, FACE, slot="enamel", bev=0.004))
        # the face frame: stiles beside the drawer and the niche
        x0, x1 = sorted((s * 0.205, s * HW))
        p.add("body", c.box(x0, x1, 0.075, 0.740, FACE, FACE + 0.018, slot="enamel", bev=0.002, seg=1))
    p.add("body", c.box(-0.215, 0.215, 0.075, 0.740, BACK, BACK + 0.015, slot="enamel", bev=0.002, seg=1))
    p.add("body", c.box(-0.215, 0.215, 0.075, 0.095, BACK, FACE, slot="enamel", bev=0.002, seg=1))
    # the niche floor and the board the drawer rides on
    p.add("body", c.box(-0.205, 0.205, 0.095, 0.115, BACK + 0.015, FACE, slot="enamel", bev=0.001, seg=1))
    p.add("body", c.box(-0.205, 0.205, NICHE1 - 0.018, NICHE1, BACK + 0.015, FACE, slot="enamel", bev=0.001,
                        seg=1))
    # the top work plate in tiles on the lips' footprints, a raised lip at its back and short lips
    # at its sides (one wide top face paints across the lips standing on it)
    for x0, x1 in ((-HW, -0.215), (-0.215, 0.215), (0.215, HW)):
        for z0, z1 in ((BACK, BACK + 0.030), (BACK + 0.030, 0.060), (0.060, 0.195)):
            p.add("body", c.box(x0, x1, 0.740, 0.770, z0, z1, slot="enamel", bev=0.002, seg=1))
    p.add("body", c.box(-HW, HW, 0.770, H, BACK, BACK + 0.030, slot="enamel", bev=0.003, seg=1))
    for s in (-1, 1):
        x0, x1 = sorted((s * 0.215, s * HW))
        p.add("body", c.box(x0, x1, 0.770, 0.790, BACK, 0.060, slot="enamel", bev=0.002, seg=1))


def drawer(p, state):
    d = "drawer"
    zf = FACE + 0.025
    p.add(d, c.box(-0.205, 0.205, NICHE1 + 0.010, 0.730, FACE + 0.003, zf, slot="enamel", bev=0.004, seg=2))
    p.add(d, c.frame_loft(-0.175, 0.175, NICHE1 + 0.035, 0.705,
                          [(0.0, zf - 0.001), (0.004, zf + 0.003), (0.010, zf + 0.003), (0.012, zf - 0.001)],
                          slot="metal"))
    # the pull: a bar on two standoffs, and the lock beside it
    for hx in (-0.070, 0.070):
        p.add(d, kit.cyl(0.007, zf, zf + 0.012, (hx, 0.660), "z", 10, slot="metal", bev=0.0005))
    p.add(d, kit.cyl(0.009, -0.085, 0.085, (0.660, zf + 0.012), "x", 12, slot="metal", bev=0.001))
    p.add(d, kit.cyl(0.011, zf, zf + 0.005, (0.160, 0.640), "z", 12, slot="plastic", bev=0.0005))
    # the empty tray behind the front
    y0 = NICHE1 + 0.020
    p.add(d, c.box(-0.190, 0.190, y0, y0 + 0.012, BACK + 0.040, FACE + 0.002, slot="plastic", bev=0.001, seg=1))
    for sx in (-1, 1):
        x0, x1 = sorted((sx * 0.178, sx * 0.190))
        p.add(d, c.box(x0, x1, y0, 0.712, BACK + 0.040, FACE + 0.002, slot="plastic", bev=0.001, seg=1))
    p.add(d, c.box(-0.190, 0.190, y0, 0.712, BACK + 0.040, BACK + 0.052, slot="plastic", bev=0.001, seg=1))
    p.slide(d, (0.0, y0, FACE), 0.240 if state == "open" else 0.0)


def contents(p):
    # things in the shut drawer
    y = NICHE1 + 0.032
    p.add("clutter", c.box(-0.150, 0.020, y, y + 0.035, -0.120, 0.060, slot="paper", bev=0.002, seg=1))
    p.add("clutter", kit.cyl(0.028, y, y + 0.075, (0.095, -0.040), "y", 12, slot="enamel", bev=0.001))
    p.add("clutter", c.box(0.055, 0.145, y, y + 0.040, 0.020, 0.120, slot="fabric", bev=0.003, seg=1))
    # books stacked in the niche
    by = 0.115
    for w, tw, slot in ((0.190, 0.034, "fabric"), (0.170, 0.028, "plastic"), (0.175, 0.032, "paper")):
        p.add("books", c.box(-0.185, -0.185 + w, by, by + tw, -0.130, 0.060, slot=slot, bev=0.003, seg=1))
        by += tw
    # the water jug and a cup beside them
    prof = [(0.115, 0.0), (0.115, 0.042), (0.125, 0.050), (0.250, 0.046), (0.285, 0.032), (0.300, 0.034)]
    p.add("clutter", kit.lathe(prof, (0.115, 0, -0.030), "y", 16, slot="enamel", bev=0))
    p.add("clutter", kit.cyl(0.034, 0.115, 0.195, (0.175, 0.075), "y", 14, slot="paper", bev=0.002))


def bedside_cabinet(state):
    other = {"closed": "open", "open": "closed"}[state]
    p = c.Prop(f"bedside_cabinet_{state}", "bedside_cabinet", state, f"bedside_cabinet_{other}",
               lootable=True)
    carcass(p)
    drawer(p, state)
    if state == "closed":
        contents(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.50)
    p.anchors["interact"] = (0.0, 0.660, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"bedside_cabinet_closed": lambda: bedside_cabinet("closed"),
            "bedside_cabinet_open": lambda: bedside_cabinet("open")}
