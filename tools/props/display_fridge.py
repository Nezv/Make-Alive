"""The shop's open-front chilled shelves (S107), lootable: `display_fridge_closed` (full) and `display_fridge_open`
(bare). 1.30 x 1.80 x 0.80 m.

A deep base with a rounded bumper and a deck, a boarded back with air slots, a canopy with its lamp, three shelves that
step back as they rise, and end cheeks whose front opening (glass in the reference) is only its rail."""
import math

import common as c
from common import kit
from drink_cooler import bottle, can, grille

W, H, D = 1.30, 1.80, 0.80
HW, BACK, FRONT = W / 2, -D / 2, D / 2
EO, EI = 0.643, 0.600                                  # the end cheeks
DECK = 0.420
SHELVES = ((0.740, 0.170), (1.040, 0.125), (1.330, 0.085))   # top face, front edge


def bar(p, x0, x1, a, b, t, slot):
    """A bar from side point a (z, y) to b, t thick, x0..x1 wide."""
    p.add("body", kit.prism(kit.band([a, b], t / 2), x0, x1, slot=slot, bev=0.002, seg=1))


def carcass(p):
    p.add("body", c.box(-0.625, 0.625, 0.0, 0.085, BACK + 0.02, 0.310, slot="plastic", bev=0.003))
    base = [(BACK, 0.080), (0.330, 0.080), (0.385, 0.230, 0.02), (0.385, 0.400, 0.02), (0.355, DECK), (BACK, DECK)]
    p.add("body", kit.prism(base, -EI, EI, slot="enamel", bev=0.003, seg=1))
    p.add("body", c.box(-EI, EI, 0.400, 0.475, 0.350, 0.378, slot="enamel", bev=0.008))      # the deck's lip
    p.add("body", kit.cyl(0.016, -EI, EI, (0.320, 0.384), "x", 12, slot="plastic", bev=0))   # the bumper
    lean = math.atan2(0.055, 0.150)
    for i in range(4):
        y = 0.105 + 0.028 * i
        z = 0.330 + 0.055 * (y - 0.080) / 0.150
        slat = c.box(-0.560, 0.560, y, y + 0.012, z - 0.006, z + 0.006, slot="plastic", bev=0.001, seg=1)
        p.add("body", slat.rot_x(lean, (0, y, z)))
    p.add("body", c.box(-EI, EI, DECK, 1.680, BACK, BACK + 0.050, slot="enamel", bev=0))
    for i in range(12):
        y = 0.480 + 0.100 * i
        for x in (-0.300, 0.300):
            p.add("body", c.box(x - 0.250, x + 0.250, y, y + 0.012, BACK + 0.050, BACK + 0.054, slot="plastic", bev=0))
    head = [(BACK, 1.660), (0.170, 1.660), (0.230, 1.700, 0.012), (0.230, 1.788, 0.012), (BACK, 1.788)]
    p.add("body", kit.prism(head, -EI, EI, slot="enamel", bev=0.003, seg=1))
    p.add("body", c.box(-EI, EI, 1.715, 1.775, 0.228, 0.236, slot="plastic", bev=0.002, seg=1))
    p.add("body", c.box(-0.560, 0.560, 1.635, 1.662, 0.080, 0.150, slot="paper", bev=0.004))  # the lamp
    for y, front in SHELVES:
        p.add("body", c.box(-EI, EI, y - 0.020, y, BACK + 0.050, front, slot="metal", bev=0.002, seg=1))
        p.add("body", c.box(-EI, EI, y - 0.040, y + 0.008, front, front + 0.010, slot="plastic", bev=0.002, seg=1))
        for i in range(6):
            x = -0.500 + 0.200 * i
            p.add("body", c.box(x - 0.040, x + 0.040, y - 0.031, y - 0.004, front + 0.010, front + 0.012,
                                slot="paper", bev=0))
        for x in (-0.592, 0.0, 0.592):
            bar(p, x - 0.006, x + 0.006, (BACK + 0.050, y - 0.130), (front - 0.060, y - 0.026), 0.018, "metal")
    cheek = [(BACK, 0.070), (0.340, 0.070), (0.398, 0.230, 0.02), (0.398, 0.540, 0.03), (-0.080, 0.720, 0.04),
             (-0.040, 1.520, 0.05), (0.230, 1.670), (0.230, H, 0.015), (BACK, H, 0.015)]
    for s in (-1, 1):
        x0, x1 = sorted((s * EI, s * EO))
        p.add("body", kit.prism(cheek, x0, x1, slot="enamel", bev=0.004, seg=2))
        a, b = sorted((s * (EI + 0.008), s * (EO - 0.008)))
        bar(p, a, b, (0.378, 0.530), (0.214, 1.680), 0.026, "metal")
        for y in (0.900, 1.200):
            z = 0.378 - 0.164 * (y - 0.530) / 1.150
            bar(p, a + 0.008, b - 0.008, (-0.070, y), (z, y), 0.012, "metal")
        grille(p, s * EO, 0.260, 0.100, 0.100, s)


def stock(p):
    # the deck: two rows of flat packs, the front one in stacks
    for i in range(6):
        x = -0.485 + 0.194 * i
        for row, z in enumerate((0.230, 0.020, -0.200)):
            for k in range(1 + (i + row) % 2 + row // 2):
                y = DECK + 0.047 * k
                p.add("boxes", c.box(x - 0.082, x + 0.082, y, y + 0.045, z - 0.090, z + 0.090,
                                     slot=("wood", "paper", "fabric")[(i // 2 + row) % 3], bev=0.006, seg=1))
                p.add("boxes", c.box(x - 0.050, x + 0.050, y + 0.045, y + 0.047, z - 0.045, z + 0.045,
                                     slot=("paper", "plastic", "enamel")[(i // 2 + row) % 3], bev=0))
    # cartons with gable tops
    y, front = SHELVES[0]
    for i in range(14):
        x = -0.546 + 0.084 * i
        slot = ("fabric", "plastic", "paper", "wood")[(i // 3) % 4]
        for z in (front - 0.045, front - 0.130):
            carton = [(x - 0.035, y), (x + 0.035, y), (x + 0.035, y + 0.165), (x + 0.004, y + 0.205),
                      (x - 0.004, y + 0.205), (x - 0.035, y + 0.165)]
            p.add("boxes", kit.section(carton, z - 0.035, z + 0.035, slot=slot, bev=0.003, seg=1))
        p.add("boxes", c.box(x - 0.026, x + 0.026, y + 0.045, y + 0.110, front - 0.010, front - 0.008,
                             slot="enamel" if slot != "paper" else "plastic", bev=0))
    # bottles
    y, front = SHELVES[1]
    for i in range(14):
        x = -0.546 + 0.084 * i
        slot, label = (("plastic", "paper"), ("wood", "enamel"), ("metal", "plastic"))[(i // 4) % 3]
        p.add("clutter", *bottle(x, y, front - 0.045, slot, label))
        p.add("clutter", *bottle(x, y, front - 0.125, slot, label))
    # cans, two high
    y, front = SHELVES[2]
    for i in range(15):
        x = -0.546 + 0.078 * i
        slot = ("fabric", "plastic", "wood")[(i // 3) % 3]
        p.add("clutter", *can(x, y, front - 0.045, slot))
        p.add("clutter", *can(x, y + 0.119, front - 0.045, slot))


def display_fridge(state):
    other = {"closed": "open", "open": "closed"}[state]
    p = c.Prop(f"display_fridge_{state}", "display_fridge", state, f"display_fridge_{other}", lootable=True)
    carcass(p)
    if state == "closed":
        stock(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.65)
    p.anchors["interact"] = (0.0, 0.95, FRONT)
    p.col = [(-HW, HW, 0.0, 0.56, BACK, FRONT), (-HW, HW, 0.56, H, BACK, 0.24)]
    return p


BUILDERS = {"display_fridge_closed": lambda: display_fridge("closed"),
            "display_fridge_open": lambda: display_fridge("open")}
