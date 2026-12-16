"""The shop's narrow display stand (S107), lootable: `endcap_stand_closed` (full) and `endcap_stand_open` (stripped).
0.60 x 1.40 x 0.45 m: two waisted side panels with a dark edge band, a boarded back, a deck and three bow-fronted
shelves that follow the sides, and a header with a raised round badge. The goods are the wall unit's (shop_shelf.row)."""
import common as c
import shop_shelf as s
from common import kit

W, H, D = 0.60, 1.40, 0.45
HW, BACK, FRONT = W / 2, -D / 2, D / 2
SIDE = 0.025
DECK = 0.160
LEVELS = (0.480, 0.770, 1.040)
# the sides' front edge, (y, z): out at the foot, drawn in at the waist, full again by the header
EDGE = ((0.0, 0.225), (0.13, 0.225), (0.24, 0.200), (0.40, 0.130), (0.56, 0.095), (0.72, 0.095), (0.88, 0.120),
        (1.04, 0.155), (1.18, 0.165), (1.28, 0.145), (1.36, 0.095), (1.40, 0.030))


def edge(y):
    for (y0, z0), (y1, z1) in zip(EDGE, EDGE[1:]):
        if y <= y1:
            return z0 + (z1 - z0) * (y - y0) / (y1 - y0)
    return EDGE[-1][1]


def carcass(p):
    inner = HW - SIDE
    for sx in (-1, 1):
        x0, x1 = sorted((sx * inner, sx * HW))
        prof = [(BACK, 0.0)] + [(z, y) for y, z in EDGE] + [(BACK, H)]
        p.add("body", kit.prism(prof, x0, x1, slot="enamel", bev=0.004, seg=2))
        line = [(z - 0.009, min(y, H - 0.009)) for y, z in EDGE[1:]]
        p.add("body", kit.sweep(line, SIDE + 0.004, 0.016, x=sx * (HW - SIDE / 2 - 0.002), slot="plastic", bev=0.002,
                                seg=1))
    p.add("body", c.box(-inner, inner, 0.0, 0.115, BACK + 0.02, 0.185, slot="plastic", bev=0.003))
    p.add("body", c.box(-inner, inner, 0.112, DECK, BACK + 0.012, 0.205, slot="enamel", bev=0.003))
    s.rail(p, -inner, inner, DECK, 0.205, 51)
    n = 3
    bw = 2 * inner / n
    for i in range(n):
        x = -inner + i * bw
        p.add("body", c.box(x, x + bw, DECK, H - 0.02, BACK, BACK + 0.014, slot="enamel", bev=0.003, seg=1))
    for k, y in enumerate(LEVELS):
        z = edge(y) - 0.012
        outline = [(-inner, BACK + 0.012), (inner, BACK + 0.012)]
        outline += [(inner * (1 - i / 6), z + 0.040 * (1 - (1 - i / 6) ** 2)) for i in range(13)]
        p.add("body", kit.plan(outline, y - 0.022, y, slot="enamel", bev=0.003, seg=2))
        lip = [(x, y - 0.010, zz + 0.002) for x, zz in outline[2:]]
        p.add("body", c.tube(lip, 0.013, n=6, closed=False, slot="plastic"))
        p.add("body", c.box(-0.045, 0.045, y - 0.026, y + 0.006, z + 0.045, z + 0.056, slot="paper", bev=0.001, seg=1))
    # the header and its badge
    p.add("body", c.box(-inner, inner, 1.290, H - 0.008, BACK + 0.012, BACK + 0.045, slot="plastic", bev=0.006))
    p.add("body", kit.lathe([(BACK + 0.044, 0.048), (BACK + 0.054, 0.048), (BACK + 0.058, 0.040)], (0.0, 1.340, 0.0),
                            "z", 20, slot="paper", bev=0))
    p.add("body", c.box(-0.19, -0.075, 1.328, 1.352, BACK + 0.043, BACK + 0.050, slot="enamel", bev=0.002))
    p.add("body", c.box(0.075, 0.19, 1.328, 1.352, BACK + 0.043, BACK + 0.050, slot="enamel", bev=0.002))


def goods(p):
    x0, x1 = -HW + SIDE + 0.010, HW - SIDE - 0.010
    back = BACK + 0.020
    s.row(p, x0, x1, DECK, 0.195, back + 0.10, ("bag", "bottle"), 61, 0.27)
    s.row(p, x0, x1, LEVELS[0], edge(LEVELS[0]) + 0.004, back, ("small_bottle", "jar", "can"), 65, 0.23)
    s.row(p, x0, x1, LEVELS[1], edge(LEVELS[1]) + 0.004, back, ("packet", "can", "jar"), 69, 0.22)
    s.row(p, x0, x1, LEVELS[2], edge(LEVELS[2]) + 0.004, back, ("cereal", "tin", "small_bottle"), 72, 0.23)


def endcap_stand(state):
    other = {"closed": "open", "open": "closed"}[state]
    p = c.Prop(f"endcap_stand_{state}", "endcap_stand", state, f"endcap_stand_{other}", lootable=True)
    carcass(p)
    if state == "closed":
        goods(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.65)
    p.anchors["interact"] = (0.0, 0.80, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"endcap_stand_closed": lambda: endcap_stand("closed"), "endcap_stand_open": lambda: endcap_stand("open")}
