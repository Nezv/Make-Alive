"""The hand-held shopping basket (S107 batch 16), lootable: `shopping_basket_closed` (full) and
`shopping_basket_open` (bare). 0.45 x 0.30 x 0.30 m. A tapered plastic basket with open slots, a thick rim and one
metal bail handle with a grip, standing up."""
import common as c
import grocery_bag as g
from common import kit

W, H, D = 0.45, 0.30, 0.30
TOP, BOT = (0.212, 0.138), (0.175, 0.108)    # half width, half depth
Y0, Y1 = 0.010, 0.180


def half(y):
    t = (y - Y0) / (Y1 - Y0)
    return BOT[0] + (TOP[0] - BOT[0]) * t, BOT[1] + (TOP[1] - BOT[1]) * t


def loop(y, grow=0.0, r=0.035):
    hx, hz = half(y)
    pts = kit.fillet(kit.rrect(2 * (hx + grow), 2 * (hz + grow), r), 0.0, quarter=3)
    return [(q.x, y, q.y) for q in pts]


def shell(p):
    p.add("body", kit.plan(kit.rrect(2 * BOT[0] + 0.012, 2 * BOT[1] + 0.012, 0.035), 0.0, 0.022, slot="plastic",
                           bev=0.003, seg=1))
    p.add("body", c.tube(loop(Y1, 0.002), 0.009, 8, slot="plastic"))
    p.add("body", c.tube(loop(0.140), 0.0055, 6, slot="plastic"))
    p.add("body", c.tube(loop(0.060), 0.0055, 6, slot="plastic"))
    lo, hi = half(0.018), half(Y1)
    for s in (-1, 1):
        for i in range(10):
            u = -0.82 + 1.64 * i / 9
            p.add("body", c.tube([(u * lo[0], 0.018, s * lo[1]), (u * hi[0], Y1, s * hi[1])], 0.0058, 6, False,
                                 "plastic"))
        for i in range(6):
            u = -0.70 + 1.40 * i / 5
            p.add("body", c.tube([(s * lo[0], 0.018, u * lo[1]), (s * hi[0], Y1, u * hi[1])], 0.0058, 6, False,
                                 "plastic"))
        for sz in (-1, 1):     # the solid corners
            p.add("body", c.tube([(s * (lo[0] - 0.012), 0.018, sz * (lo[1] - 0.012)),
                                  (s * (hi[0] - 0.012), Y1, sz * (hi[1] - 0.012))], 0.012, 8, False, "plastic"))
        # the handle's pivot
        x0, x1 = sorted((s * 0.205, s * 0.224))
        p.add("body", c.box(x0, x1, 0.150, 0.182, -0.022, 0.022, slot="plastic", bev=0.004, seg=1))
    p.add("body", c.tube([(-0.204, 0.168, 0.0), (-0.185, 0.235, 0.0), (-0.130, 0.290, 0.0), (0.130, 0.290, 0.0),
                          (0.185, 0.235, 0.0), (0.204, 0.168, 0.0)], 0.0065, 8, False, "metal"))
    p.add("body", kit.cyl(0.0095, -0.085, 0.085, (0.290, 0.0), "x", 10, slot="plastic", bev=0.002))


def goods(p):
    y = 0.022
    p.add("clutter", *g.loaf(-0.055, y, -0.045, length=0.30, r=0.032, lean=-0.75))
    p.add("clutter", *g.carton(-0.115, y, 0.045, w=0.07, h=0.215, d=0.07))
    p.add("clutter", *g.bottle(-0.030, y, 0.055, r=0.033, h=0.245))
    p.add("clutter", *g.packet(0.055, y, 0.050, 0.080, 0.205, 0.055, turn=-0.15))
    p.add("clutter", *g.packet(0.118, y, -0.040, 0.075, 0.150, 0.095, slot="enamel", turn=0.2))
    p.add("clutter", *g.can(0.134, y, 0.052))
    p.add("clutter", *g.can(0.134, y + 0.097, 0.052))
    p.add("clutter", *g.packet(0.030, y, -0.045, 0.080, 0.130, 0.085, slot="fabric"))
    p.add("clutter", *g.greens(0.040, 0.185, -0.040, r=0.045))
    p.add("clutter", *g.can(-0.130, y, -0.050))
    p.add("clutter", *g.greens(-0.100, 0.130, -0.045, r=0.036))


def shopping_basket(state):
    other = {"closed": "open", "open": "closed"}[state]
    p = c.Prop(f"shopping_basket_{state}", "shopping_basket", state, f"shopping_basket_{other}", lootable=True)
    shell(p)
    if state == "closed":
        goods(p)
    p.anchors["front"] = (0.0, 0.0, D / 2 + 0.45)
    p.anchors["interact"] = (0.0, 0.18, D / 2)
    p.col = [(-W / 2, W / 2, 0.0, 0.19, -D / 2, D / 2), (-0.21, 0.21, 0.19, H, -0.012, 0.012)]
    return p


BUILDERS = {"shopping_basket_closed": lambda: shopping_basket("closed"),
            "shopping_basket_open": lambda: shopping_basket("open")}
