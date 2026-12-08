"""The shop's island shelving (S107), lootable: `gondola_closed` (full) and `gondola_open` (stripped).
1.20 x 1.60 x 0.90 m, the same both sides: a dark kick, a deep deck, a boarded spine between two end posts, three
shelves a side on brackets with price rails. The goods are the wall unit's (shop_shelf.row)."""
import math

import common as c
import shop_shelf as s
from common import kit

W, H, D = 1.20, 1.60, 0.90
HW, HD = W / 2, D / 2
POST = 0.030
DECK = 0.160
LEVELS = (0.530, 0.870, 1.185)
SHELF_F = 0.340
SPINE = 0.016


def side(p):
    """The side that looks +z, bare."""
    inner = HW - POST
    p.add("body", c.box(-inner, inner, 0.0, 0.115, 0.0, HD - 0.045, slot="plastic", bev=0.003))
    p.add("body", c.box(-inner, inner, 0.112, DECK, 0.0, HD - 0.012, slot="enamel", bev=0.003))
    s.rail(p, -inner, inner, DECK, HD - 0.012, 23)
    n = 4
    bw = 2 * inner / n
    for i in range(n):
        x = -inner + i * bw
        p.add("body", c.box(x, x + bw, DECK, H - 0.05, 0.0, SPINE, slot="enamel", bev=0.003, seg=1))
    for k, y in enumerate(LEVELS):
        p.add("body", c.box(-inner, inner, y - 0.022, y, SPINE - 0.002, SHELF_F, slot="enamel", bev=0.003))
        s.rail(p, -inner, inner, y, SHELF_F, 31 + k)
        for x in (-inner + 0.010, 0.0, inner - 0.010):
            s.bracket(p, x, y, SPINE, SHELF_F - 0.06)


def goods(p, seed):
    x0, x1 = -HW + POST + 0.012, HW - POST - 0.012
    back = SPINE + 0.006
    s.row(p, x0, x1, DECK, HD - 0.020, back + 0.17, ("bag", "bottle", "packet"), seed, 0.29)
    s.row(p, x0, x1, LEVELS[0], SHELF_F - 0.006, back + 0.07, ("jar", "bottle", "cereal"), seed + 3, 0.27)
    s.row(p, x0, x1, LEVELS[1], SHELF_F - 0.006, back + 0.07, ("can", "packet", "small_bottle"), seed + 7, 0.25)
    s.row(p, x0, x1, LEVELS[2], SHELF_F - 0.006, back + 0.07, ("cereal", "tin", "jar"), seed + 10, 0.27)


def gondola(state):
    other = {"closed": "open", "open": "closed"}[state]
    p = c.Prop(f"gondola_{state}", "gondola", state, f"gondola_{other}", lootable=True)
    half = c.Prop("half", "half")
    side(half)
    if state == "closed":
        goods(half, 2)
    for part, pieces in half.parts.items():
        p.add(part, *pieces)
    back = c.Prop("half", "half")
    side(back)
    if state == "closed":
        goods(back, 41)
    turn = kit.Matrix.Rotation(math.pi, 4, "Y")
    for part, pieces in back.parts.items():
        p.add(part, *[q.transform(turn) for q in pieces])
    # the end posts, their feet, and the cap along the spine
    for sx in (-1, 1):
        x0, x1 = sorted((sx * (HW - POST), sx * HW))
        prof = [(-HD, 0.0), (HD, 0.0), (HD, 0.200, 0.03), (0.075, 0.360, 0.08), (0.045, H, 0.02),
                (-0.045, H, 0.02), (-0.075, 0.360, 0.08), (-HD, 0.200, 0.03)]
        p.add("body", kit.prism(prof, x0, x1, slot="enamel", bev=0.004, seg=2))
        x0, x1 = sorted((sx * (HW - 0.006), sx * HW))
        p.add("body", c.box(x0, x1, 0.035, 0.100, -HD + 0.05, HD - 0.05, slot="plastic", bev=0.002, seg=1))
    p.add("body", c.box(-HW + POST, HW - POST, H - 0.060, H - 0.010, -0.032, 0.032, slot="plastic", bev=0.008))
    p.anchors["front"] = (0.0, 0.0, HD + 0.65)
    p.anchors["interact"] = (0.0, 0.90, HD)
    p.col = [(-HW, HW, 0.0, H, -HD, HD)]
    return p


BUILDERS = {"gondola_closed": lambda: gondola("closed"), "gondola_open": lambda: gondola("open")}
