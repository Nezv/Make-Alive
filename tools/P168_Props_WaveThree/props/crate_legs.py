"""The painted bin on wooden legs (S107, batch 17), lootable: `crate_legs_closed` and `crate_legs_open`.
0.60 x 0.55 x 0.40 m.

A light painted box on four tapered legs, as in the reference, with a label holder in front. No lid: closed is heaped
with folded cloth, tins and books above the rim, open is bare."""
import common as c
import crate_wheels as cw
from common import kit

W, H, D = 0.60, 0.55, 0.40
HW, BACK, FRONT = W / 2, -D / 2, D / 2
Y0, RIM = 0.160, 0.450
T = 0.016
FZ = FRONT - 0.004     # the front face, so the label holder stays inside the size


def legs(p):
    for sx in (-1, 1):
        for sz in (-1, 1):
            x, z = sx * (HW - 0.032), sz * (FRONT - 0.032)
            rings = [[(x - a, y, z - a), (x - a, y, z + a), (x + a, y, z + a), (x + a, y, z - a)]
                     for y, a in ((0.0, 0.017), (Y0 + 0.012, 0.027))]
            p.add("body", c.loft(rings, "wood", bev=0.003, seg=2))


def bin_(p):
    legs(p)
    for z0, z1 in ((BACK, BACK + T), (FZ - T, FZ)):
        p.add("body", c.box(-HW, HW, Y0, RIM, z0, z1, slot="enamel", bev=0.004))
    for x0, x1 in ((-HW, -HW + T), (HW - T, HW)):
        p.add("body", c.box(x0, x1, Y0, RIM, BACK + T, FZ - T, slot="enamel", bev=0.004))
    p.add("body", c.box(-HW + T, HW - T, Y0 + 0.008, Y0 + 0.026, BACK + T, FZ - T, bev=0.001, seg=1))
    # the label holder: its frame stands just proud of the face, the card inside
    f = FZ - 0.003
    p.add("body", c.frame_loft(-0.065, 0.065, 0.300, 0.365,
                               [(0.0, f), (0.0, FRONT), (0.010, FRONT), (0.010, f)], slot="metal"))
    p.add("body", c.box(-0.056, 0.056, 0.309, 0.356, f, FZ + 0.0012, slot="paper", bev=0))
    for x in (-0.265, 0.265):
        for y in (0.185, 0.425):
            p.add("body", c.disc((x, y, FZ + 0.0004), "+z", 0.006, n=8))


def goods(p):
    floor = Y0 + 0.026
    cw.bundle(p, 0.0, floor, 0.0, (0.545, 0.190, 0.340), 0.040)
    y = floor + 0.180
    # folded cloths, stacked
    for i, (w, d, x) in enumerate(((0.215, 0.250, -0.150), (0.200, 0.235, -0.143), (0.180, 0.215, -0.155))):
        cw.bundle(p, x, y + 0.038 * i, -0.020, (w, 0.040, d), 0.017)
    for i, (w, h, d, turn, slot) in enumerate(((0.170, 0.036, 0.125, 0.12, "plastic"),
                                               (0.155, 0.030, 0.115, -0.20, "paper"),
                                               (0.140, 0.026, 0.100, 0.30, "wood"))):
        cw.packet(p, 0.150, y + (0.0, 0.036, 0.066)[i], -0.070, w, h, d, turn, slot=slot, part="books")
    cw.jar(p, 0.020, y, -0.085)
    cw.jar(p, 0.030, y, 0.015, r=0.036, h=0.100)
    cw.can(p, 0.105, y, 0.085)
    cw.can(p, 0.185, y, 0.070, h=0.130)
    cw.can(p, 0.020, y, 0.115, r=0.032, h=0.085)
    cw.bottle(p, 0.238, y - 0.020, 0.005, r=0.028, h=0.165)
    cw.packet(p, -0.140, y, 0.130, 0.190, 0.070, 0.065, 0.08)


def crate_legs(state):
    other = {"closed": "open", "open": "closed"}[state]
    p = c.Prop(f"crate_legs_{state}", "crate_legs", state, f"crate_legs_{other}", lootable=True)
    bin_(p)
    if state == "closed":
        goods(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.65)
    p.anchors["interact"] = (0.0, RIM, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"crate_legs_closed": lambda: crate_legs("closed"), "crate_legs_open": lambda: crate_legs("open")}
