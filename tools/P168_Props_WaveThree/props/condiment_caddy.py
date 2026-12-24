"""The table's condiment caddy (P373 batch 64): `condiment_caddy`. 0.27 x 0.29 x 0.18 m.

It stands on a table, origin at its own bottom: a wire basket with a looped carry handle holding two squeeze
bottles, salt and pepper shakers, a cheese shaker and a stack of paper packets."""
import common as c
from common import kit

W, H, D = 0.27, 0.29, 0.18
HW, BACK, FRONT = W / 2, -D / 2, D / 2


def wire(p, pts, r=0.0032, closed=False, n=5):
    p.add("body", c.tube(pts, r, n, closed=closed, slot="metal"))


def condiment_caddy():
    p = c.Prop("condiment_caddy", "condiment_caddy")
    p.add("body", c.box(-0.128, 0.128, 0.0, 0.008, -0.083, 0.083, slot="wood", bev=0.002, seg=1))
    hx, hz = 0.130, 0.085
    for y in (0.010, 0.072):
        wire(p, [(-hx, y, -hz), (hx, y, -hz), (hx, y, hz), (-hx, y, hz)], closed=True)
    for x in (-hx, -0.045, 0.045, hx):
        for z in (-hz, hz):
            wire(p, [(x, 0.006, z), (x, 0.072, z)])
    wire(p, [(-hx, 0.072, 0.0), (-0.008, 0.100, 0.0), (-0.008, 0.255, 0.0), (-0.030, 0.270, 0.0), (-0.022, 0.285, 0.0),
             (0.022, 0.285, 0.0), (0.030, 0.270, 0.0), (0.008, 0.255, 0.0), (0.008, 0.100, 0.0), (hx, 0.072, 0.0)], 0.004)
    # two squeeze bottles at the back
    for x, slot in ((-0.075, "fabric"), (0.075, "paper")):
        at = (x, 0.008, -0.038)
        p.add("body", kit.lathe([(0.0, 0.028), (0.006, 0.033), (0.135, 0.033), (0.160, 0.016), (0.172, 0.016)], at, "y", 12,
                                slot=slot, bev=0))
        p.add("body", kit.lathe([(0.170, 0.019), (0.188, 0.018), (0.190, 0.008), (0.220, 0.0025)], at, "y", 10,
                                slot="plastic", bev=0))
        p.add("body", kit.lathe([(0.045, 0.034), (0.105, 0.034)], at, "y", 12, slot="enamel", bev=0))
    # shakers in front: salt, pepper, cheese
    for x, fill, r, h in ((-0.092, "paper", 0.019, 0.075), (-0.048, "plastic", 0.019, 0.075), (0.082, "wood", 0.029, 0.095)):
        at = (x, 0.008, 0.042)
        p.add("body", kit.lathe([(0.0, r * 0.85), (0.005, r), (h, r * 0.86)], at, "y", 8, slot=fill, bev=0))
        p.add("body", kit.lathe([(h, r * 0.92), (h + 0.014, r * 0.90), (h + 0.022, r * 0.55)], at, "y", 10,
                                slot="metal", bev=0))
    # paper packets standing in the middle
    for i in range(5):
        x = -0.014 + 0.013 * i
        h = 0.082 + 0.006 * ((i * 3) % 4)
        p.add("body", c.box(x, x + 0.009, 0.008, h, 0.012, 0.070, slot="paper" if i % 2 else "enamel", bev=0.001, seg=1))
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.35)
    p.anchors["interact"] = (0.0, 0.12, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"condiment_caddy": condiment_caddy}
