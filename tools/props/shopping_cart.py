"""The wire shopping cart (S107 batch 16), lootable: `shopping_cart_closed` (full) and `shopping_cart_open` (bare).
0.60 x 1.05 x 0.95 m. The nose is at the back (-z), the handle towards whoever stands in front: a tapered wire basket
on a bent tube chassis with four castors and a rack underneath."""
import common as c
import grocery_bag as g
from common import kit

W, H, D = 0.60, 1.05, 0.95

# the basket's corners: (half width, y, z) at the nose and at the handle end
TN, TH = (0.235, 0.870, -0.455), (0.280, 0.920, 0.300)
BN, BH = (0.180, 0.580, -0.340), (0.235, 0.520, 0.265)


def lerp(a, b, t):
    return tuple(a[i] + (b[i] - a[i]) * t for i in range(3))


def pt(corner, s):
    return (s * corner[0], corner[1], corner[2])


def wire(p, points, r=0.0048, slot="metal"):
    p.add("body", c.tube(points, r, 6, False, slot))


def rim(p, n, h, r, round_=8):
    p.add("body", c.tube([pt(n, -1), pt(n, 1), pt(h, 1), pt(h, -1)], r, round_, True, "metal"))


def basket(p):
    rim(p, TN, TH, 0.013)
    rim(p, BN, BH, 0.009)
    rim(p, lerp(BN, TN, 0.52), lerp(BH, TH, 0.52), 0.0055, 6)
    # the sides and the floor: one bent wire each station along the length
    for i in range(1, 11):
        top, bot = lerp(TN, TH, i / 11), lerp(BN, BH, i / 11)
        wire(p, [pt(top, -1), pt(bot, -1), pt(bot, 1), pt(top, 1)])
    for i in range(7):      # the ends and the floor's length
        u = -1 + 2 * i / 6
        wire(p, [pt(TN, u), pt(BN, u), pt(BH, u), pt(TH, u)])
    for s in (-1, 1):       # heavier corners
        wire(p, [pt(TN, s), pt(BN, s)], 0.009)
        wire(p, [pt(TH, s), pt(BH, s)], 0.009)
    # the plastic flap of the child seat, inside the handle end
    y0, z0 = 0.690, 0.272
    p.add("body", c.box(-0.215, 0.215, y0, y0 + 0.165, z0 - 0.002, z0 + 0.010, slot="plastic", bev=0.004, seg=1)
          .rot("X", 0.087, (0.0, y0, z0)))


def castor(p, x, z, r=0.055):
    p.add("body", kit.lathe([(-0.017, r * 0.82), (-0.011, r), (0.011, r), (0.017, r * 0.82)], (x, r, z), "x", 16,
                            slot="plastic", bev=0))
    p.add("body", kit.cyl(r * 0.40, x - 0.021, x + 0.021, (r, z), "x", 10, slot="metal", bev=0.001))
    for s in (-1, 1):
        x0, x1 = sorted((x + s * 0.019, x + s * 0.027))
        p.add("body", c.box(x0, x1, r - 0.012, 0.128, z - 0.016, z + 0.016, slot="metal", bev=0.002, seg=1))
    p.add("body", c.box(x - 0.028, x + 0.028, 0.120, 0.134, z - 0.024, z + 0.024, slot="metal", bev=0.003, seg=1))
    p.add("body", kit.cyl(0.013, 0.134, 0.165, (x, z), "y", 10, slot="metal", bev=0.001))


def chassis(p):
    for s in (-1, 1):
        castor(p, s * 0.245, 0.330)
        castor(p, s * 0.185, -0.350)
        # the low rail, nose to tail, then up past the basket to the handle
        p.add("body", c.tube([(s * 0.185, 0.175, -0.375), (s * 0.245, 0.175, 0.335), (s * 0.270, 0.520, 0.285),
                              (s * 0.285, 0.920, 0.310), (s * 0.275, 1.025, 0.440)], 0.0145, 8, False, "metal"))
        p.add("body", c.tube([(s * 0.190, 0.175, -0.300), (s * 0.182, 0.575, -0.300)], 0.012, 8, False, "metal"))
        p.add("body", c.tube([(s * 0.272, 0.530, 0.280), (s * 0.235, 0.520, 0.200)], 0.010, 8, False, "metal"))
    for x, z in ((0.185, -0.375), (0.243, 0.315)):
        p.add("body", c.tube([(-x, 0.175, z), (x, 0.175, z)], 0.012, 8, False, "metal"))
    for i in range(1, 6):   # the rack underneath
        z = -0.375 + 0.69 * i / 6
        x = 0.185 + 0.06 * i / 6
        wire(p, [(-x, 0.178, z), (x, 0.178, z)], 0.0055)
    p.add("body", kit.cyl(0.019, -0.268, 0.268, (1.025, 0.442), "x", 12, slot="plastic", bev=0.003))
    for s in (-1, 1):
        p.add("body", kit.cyl(0.023, s * 0.275 - 0.016, s * 0.275 + 0.016, (1.025, 0.440), "x", 12, slot="plastic",
                              bev=0.004))


def goods(p):
    def floor(z):
        return 0.585 - 0.065 * (z - BN[2]) / (BH[2] - BN[2]) + 0.004

    def put(shape, x, z, *a, lift=0.0, **kw):
        p.add("clutter", *shape(x, floor(z) + lift, z, *a, **kw))

    put(g.packet, -0.095, 0.170, 0.180, 0.260, 0.100)
    put(g.packet, 0.095, 0.180, 0.150, 0.215, 0.085, slot="enamel", turn=0.12)
    put(g.carton, -0.130, 0.055, w=0.085, h=0.255, d=0.085)
    put(g.carton, -0.035, 0.060, w=0.085, h=0.255, d=0.085, slot="paper")
    put(g.bottle, 0.055, 0.065, r=0.044, h=0.320)
    put(g.bottle, 0.145, 0.070, r=0.044, h=0.320)
    put(g.packet, -0.070, -0.075, 0.200, 0.120, 0.140, slot="fabric", turn=-0.1)
    put(g.packet, -0.075, -0.072, 0.170, 0.100, 0.120, lift=0.121, turn=0.2)
    for x, z in ((0.075, -0.045), (0.145, -0.050), (0.080, -0.120), (0.148, -0.122)):
        put(g.can, x, z)
    put(g.can, 0.110, -0.082, lift=0.097)
    put(g.packet, -0.060, -0.225, 0.190, 0.200, 0.110, slot="enamel", turn=0.08)
    put(g.greens, 0.085, -0.220, r=0.065, lift=0.065)
    put(g.loaf, 0.130, -0.010, length=0.34, r=0.037, lift=0.12, tip=-1.25)
    # heaped above the rim, so a full cart reads from across the shop
    put(g.packet, -0.080, 0.150, 0.210, 0.110, 0.150, lift=0.262, slot="fabric", turn=0.3)
    put(g.packet, -0.070, -0.070, 0.160, 0.150, 0.100, lift=0.222, slot="enamel", turn=-0.25)
    put(g.packet, -0.050, -0.220, 0.160, 0.130, 0.100, lift=0.201, turn=0.2)
    put(g.loaf, -0.140, 0.100, length=0.42, r=0.040, lift=0.340, tip=-1.45)
    put(g.greens, 0.090, 0.180, r=0.060, lift=0.270)


def shopping_cart(state):
    other = {"closed": "open", "open": "closed"}[state]
    p = c.Prop(f"shopping_cart_{state}", "shopping_cart", state, f"shopping_cart_{other}", lootable=True)
    chassis(p)
    basket(p)
    if state == "closed":
        goods(p)
    p.anchors["front"] = (0.0, 0.0, D / 2 + 0.55)
    p.anchors["interact"] = (0.0, 0.92, 0.31)
    p.col = [(-W / 2, W / 2, 0.0, 0.93, -D / 2, 0.35), (-W / 2, W / 2, 0.93, H, 0.35, D / 2)]
    return p


BUILDERS = {"shopping_cart_closed": lambda: shopping_cart("closed"),
            "shopping_cart_open": lambda: shopping_cart("open")}
