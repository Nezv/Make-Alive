"""The side table on castors (S107), `cart_table`. 0.60 x 0.50 x 0.60 m.

The reference's low cart: a box open in front, two sides, a lower shelf and a back panel, a framed top with a pale
inset (the reference's glass: there is no glass slot, so it is a glossy panel), on four swivel castors."""
import math

import common as c
from common import kit

W, H, D = 0.60, 0.50, 0.60
HW, BACK, FRONT = W / 2, -D / 2, D / 2
Y0 = 0.100            # under the carcass, on the castors
TOP0 = 0.462
SIDE = 0.026


def castor(p, x, z, swing):
    """Wheel, fork and swivel plate; `swing` turns it about its stem."""
    r, trail = 0.037, 0.014
    wz = z - trail
    parts = [kit.lathe([(-0.013, 0.0), (-0.013, 0.027), (-0.008, r), (0.008, r), (0.013, 0.027), (0.013, 0.0)],
                       (x, r, wz), "x", 18, slot="plastic", bev=0.001),
             kit.cyl(0.009, x - 0.025, x + 0.025, (r, wz), "x", 10, slot="metal", bev=0.001),
             c.box(x - 0.023, x + 0.023, 0.077, 0.087, wz - 0.022, z + 0.018, slot="metal", bev=0.003)]
    for s in (-1, 1):
        x0, x1 = sorted((x + s * 0.015, x + s * 0.023))
        parts.append(kit.prism([(wz - 0.014, r - 0.008, 0.008), (wz + 0.014, r - 0.008, 0.008), (z + 0.018, 0.080),
                                (wz - 0.018, 0.080)], x0, x1, slot="metal", bev=0.001, seg=1))
    for q in parts:
        q.rot("Y", swing, (x, 0.0, z))
        p.add("body", q)
    p.add("body", kit.cyl(0.016, 0.085, 0.093, (x, z), "y", 12, slot="metal", bev=0.001))
    p.add("body", c.box(x - 0.032, x + 0.032, 0.092, Y0, z - 0.032, z + 0.032, slot="metal", bev=0.002))


def cart_table():
    p = c.Prop("cart_table", "cart_table")
    for x, z, a in ((-0.235, -0.225, 0.5), (0.235, -0.225, -0.35), (-0.235, 0.230, -0.6), (0.235, 0.230, 0.25)):
        castor(p, x, z, a)
    for s in (-1, 1):
        x0, x1 = sorted((s * (HW - SIDE), s * (HW - 0.004)))
        p.add("body", c.box(x0, x1, Y0, TOP0, BACK + 0.002, FRONT - 0.004, bev=0.003))
        for z in (-0.240, 0.235):                          # screw caps
            cap = [(0.0, 0.008), (0.002, 0.007), (0.003, 0.0)] if s > 0 else [(-0.003, 0.0), (-0.002, 0.007), (0.0, 0.008)]
            for y in (Y0 + 0.020, TOP0 - 0.030):
                p.add("body", kit.lathe(cap, (s * (HW - 0.004), y, z), "x", 10, slot="metal", bev=0))
    inner = HW - SIDE
    p.add("body", c.box(-inner, inner, Y0, Y0 + 0.032, BACK + 0.012, FRONT - 0.006, bev=0.003))
    p.add("body", c.box(-inner, inner, Y0 + 0.032, TOP0, BACK, BACK + 0.012, bev=0.0015))
    p.add("body", c.box(-inner, inner, TOP0 - 0.030, TOP0, FRONT - 0.040, FRONT - 0.012, bev=0.002))
    # the top: a mitred frame (built facing +z, then laid flat) round the pale panel
    frame = c.frame_loft(-HW, HW, -D / 2, D / 2, [(0.004, TOP0), (0.0, TOP0 + 0.006), (0.0, H - 0.005), (0.005, H),
                                                  (0.052, H), (0.056, H - 0.006), (0.056, TOP0)], bev=0.0006)
    frame.rot("X", -math.pi / 2)
    p.add("body", frame)
    p.add("body", c.box(-HW + 0.055, HW - 0.055, TOP0 + 0.004, H - 0.005, BACK + 0.055, FRONT - 0.055, slot="enamel",
                        bev=0.001))
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.65)
    p.anchors["interact"] = (0.0, 0.30, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"cart_table": cart_table}
