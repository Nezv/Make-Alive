"""The supermarket deli counter (S107 batch 53), not lootable: `deli_counter`. 1.80 x 1.20 x 0.95 m.

Against the deli wall, flat backed, customer side to the front: a vented kick and a three-door base, then the
refrigerated display - a deck with two rows of meat and cheese trays under a curved glass front (frame and
mullions only, as on `cake_display_case`, so the trays show), a rear shelf of cheese blocks, a lamp strip
under the top rail and little price cards along the deck edge. Behind the glass a flat stainless worktop with
back upstand takes the `meat_slicer` and scales. Long and low with tray rows, not the upright showcase."""
import common as c
from common import kit

W, H, D = 1.80, 1.20, 0.95
HW, BACK, FRONT = W / 2, -D / 2, D / 2
DECK = 0.560
TOP0 = 1.060                       # underside of the worktop
CURVE = ((0.405, DECK + 0.020), (0.448, 0.750), (0.455, 0.880), (0.392, 1.000), (0.320, TOP0))
# CURVE points are (z, y) along the glass front from deck to top rail


def base(p):
    # vented kick, then the base cabinet with three doors across the front
    p.add("body", c.box(-HW + 0.03, HW - 0.03, 0.0, 0.100, BACK + 0.04, FRONT - 0.06, slot="plastic",
                        bev=0.003, seg=1))
    for i in range(9):
        x = -0.720 + i * 0.180
        p.add("body", c.box(x - 0.055, x + 0.055, 0.030, 0.045, FRONT - 0.062, FRONT - 0.058, slot="metal",
                            bev=0.0008, seg=1))
    p.add("body", c.box(-HW, HW, 0.100, DECK - 0.030, BACK, FRONT - 0.050, slot="enamel", bev=0.004, seg=1))
    for i in range(3):
        x0 = -HW + 0.040 + i * (W - 0.080) / 3
        x1 = x0 + (W - 0.080) / 3 - 0.008
        p.add("body", c.box(x0, x1, 0.145, DECK - 0.080, FRONT - 0.050, FRONT - 0.028, slot="enamel",
                            bev=0.003, seg=1))
        p.add("body", c.frame_loft(x0 + 0.055, x1 - 0.055, 0.205, DECK - 0.150,
                                   [(0.0, FRONT - 0.048), (0.005, FRONT - 0.032), (0.004, FRONT - 0.028)],
                                   slot="enamel", bev=0.0008))
        cx = (x0 + x1) / 2
        p.add("body", kit.cyl(0.011, FRONT - 0.045, FRONT - 0.020, (cx, DECK - 0.120), "z", 10,
                              slot="metal", bev=0.001))
        p.add("body", kit.cyl(0.010, cx - 0.070, cx + 0.070, (DECK - 0.120, FRONT - 0.022), "x", 10,
                              slot="metal", bev=0.001))
    # the deck the trays stand on, with its front lip
    p.add("body", c.box(-HW, HW, DECK - 0.025, DECK, BACK, FRONT - 0.030, slot="metal", bev=0.002, seg=1))


def tray(p, x, z, slot, h=0.055):
    """One display tray: dark shallow tray, a slab on it (tiled in two along x) and two slices leaning at its back."""
    p.add("body", c.box(x - 0.185, x + 0.185, DECK, DECK + 0.018, z - 0.115, z + 0.115, slot="plastic",
                        bev=0.002, seg=1))
    for i in range(2):
        x0 = x - 0.170 + i * 0.172
        p.add("body", c.box(x0, x0 + 0.166, DECK + 0.018, DECK + 0.018 + h, z - 0.095, z + 0.060,
                            slot=slot, bev=0.006, seg=1))
    for dx in (-0.070, 0.010, 0.090):
        sl = c.box(x + dx - 0.032, x + dx + 0.032, DECK + 0.018, DECK + 0.115, z + 0.062, z + 0.072,
                   slot="paper", bev=0.001, seg=1)
        p.add("body", sl.rot("X", -0.30, (x + dx, DECK + 0.018, z + 0.067)))


def display(p):
    # boarded back in vertical tiles, with vent slots in a grille low behind the trays
    for i in range(6):
        x0 = -HW + 0.030 + i * (W - 0.060) / 6
        p.add("body", c.box(x0, x0 + (W - 0.060) / 6 - 0.005, DECK, TOP0, BACK, BACK + 0.045,
                            slot="enamel", bev=0.001, seg=1))
    for i in range(5):
        y = DECK + 0.035 + i * 0.022
        p.add("body", c.box(-0.620, 0.620, y, y + 0.009, BACK + 0.045, BACK + 0.049, slot="plastic",
                            bev=0.0005, seg=1))
    # solid end cheeks between deck and worktop
    for s in (-1, 1):
        x0, x1 = sorted((s * (HW - 0.040), s * HW))
        p.add("body", c.box(x0, x1, DECK, TOP0, BACK, FRONT - 0.055, slot="enamel", bev=0.003, seg=1))
    # the curved glass front: mullions following the curve, bottom and top rails, and pane edge strips
    for x in (-HW + 0.055, -0.300, 0.300, HW - 0.055):
        pts = [(x, y, z) for z, y in CURVE]
        p.add("body", c.tube(pts, 0.015, 10, closed=False, slot="metal"))
    p.add("body", c.box(-HW + 0.040, HW - 0.040, DECK + 0.005, DECK + 0.045, 0.400, 0.445, slot="metal",
                        bev=0.003, seg=1))
    top_rail = c.box(-HW + 0.040, HW - 0.040, TOP0 - 0.040, TOP0, 0.300, 0.348, slot="metal", bev=0.003,
                     seg=1)
    p.add("body", top_rail)
    for zc, y in CURVE[1:-1]:
        edge = c.box(-HW + 0.070, HW - 0.070, y - 0.012, y + 0.012, zc - 0.004, zc + 0.003, slot="enamel",
                     bev=0.0008, seg=1)
        p.add("body", edge)
    # lamp strip under the top rail, over the trays
    p.add("body", c.box(-0.650, 0.650, TOP0 - 0.030, TOP0 - 0.008, 0.060, 0.150, slot="paper", bev=0.002,
                        seg=1))
    # rear shelf with cheese blocks standing on it, behind the back tray row
    p.add("body", c.box(-HW + 0.070, HW - 0.070, 0.905, 0.925, BACK + 0.045, -0.140, slot="enamel",
                        bev=0.002, seg=1))
    for i, x in enumerate((-0.620, -0.220, 0.180, 0.580)):
        p.add("body", c.box(x - 0.130, x + 0.130, 0.925, 1.020, -0.320, -0.165,
                            slot=("paper", "wood", "fabric", "paper")[i], bev=0.008, seg=1))
    # the trays: two rows on the deck, price cards along its front edge
    slots = ("fabric", "wood", "fabric", "wood")
    for i, x in enumerate((-0.600, -0.200, 0.200, 0.600)):
        tray(p, x, 0.230, slots[i], 0.050 + 0.008 * (i % 2))
        tray(p, x, -0.055, slots[(i + 2) % 4], 0.065 - 0.008 * (i % 2))
    for x in (-0.600, -0.200, 0.200, 0.600):
        card = c.box(x - 0.055, x + 0.055, DECK + 0.010, DECK + 0.085, 0.385, 0.390, slot="paper",
                     bev=0.001, seg=1)
        p.add("body", card.rot("X", 0.45, (x, DECK + 0.010, 0.388)))


def top(p):
    # the stainless worktop behind the glass, in three lengths, with a back upstand and front edge trim
    for i in range(3):
        x0 = -HW + i * W / 3
        p.add("body", c.box(x0, x0 + W / 3 - 0.004, TOP0, TOP0 + 0.045, BACK, 0.330, slot="metal",
                            bev=0.003, seg=1))
    p.add("body", c.box(-HW, HW, TOP0 + 0.045, H - 0.030, BACK, BACK + 0.045, slot="metal", bev=0.002,
                        seg=1))
    p.add("body", c.box(-HW, HW, H - 0.030, H, BACK, BACK + 0.055, slot="plastic", bev=0.001, seg=1))
    p.add("body", c.box(-HW, HW, TOP0 + 0.005, TOP0 + 0.045, 0.320, 0.360, slot="plastic", bev=0.002, seg=1))


def deli_counter():
    p = c.Prop("deli_counter", "deli_counter")
    base(p)
    display(p)
    top(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.60)
    p.anchors["interact"] = (0.0, 0.85, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"deli_counter": deli_counter}
