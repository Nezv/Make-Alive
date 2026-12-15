"""The bar stool (S107 batch 24), not lootable: `bar_stool`. 0.40 x 0.75 x 0.40 m.

A tall square frame: four square steel legs leaning in a little, a rectangular footrest rail round them at knee
height, a cross brace under the seat, a wooden seat board and a thin round-cornered padded cushion with a seam,
plastic glides on the feet."""
import common as c
from common import kit

W, H, D = 0.40, 0.75, 0.40
HW = W / 2
TOP = 0.696                     # underside of the seat board
LEG = 0.0125                    # half the leg section


def bar_stool():
    p = c.Prop("bar_stool", "bar_stool")
    top_c, bot_c = 0.150, 0.178   # leg centres at the seat and at the floor
    for sx in (-1, 1):
        for sz in (-1, 1):
            rings = []
            for y, cc, h in ((0.014, bot_c, LEG), (TOP, top_c, LEG)):
                cx, cz = sx * cc, sz * cc
                rings.append([(cx - h, y, cz - h), (cx + h, y, cz - h), (cx + h, y, cz + h), (cx - h, y, cz + h)])
            p.add("body", c.loft(rings, "metal", 0.0015, 1))
            p.add("body", c.box(sx * bot_c - 0.0155, sx * bot_c + 0.0155, 0.0, 0.016, sz * bot_c - 0.0155,
                                sz * bot_c + 0.0155, slot="plastic", bev=0.002, seg=1))
    # footrest: a rectangular rail round the legs at 0.27 (on the legs' faces), plus a lower cross brace
    def lc(y):
        return bot_c - (bot_c - top_c) * (y - 0.014) / (TOP - 0.014)

    y = 0.270
    r = lc(y)
    for s in (-1, 1):
        p.add("body", c.box(-r - 0.014, r + 0.014, y - 0.011, y + 0.011, s * r - 0.011, s * r + 0.011, slot="metal",
                            bev=0.002, seg=1))
        p.add("body", c.box(s * r - 0.011, s * r + 0.011, y - 0.011, y + 0.011, -r - 0.014, r + 0.014, slot="metal",
                            bev=0.002, seg=1))
    # seat frame: a rail under the board and cross stays
    r = lc(TOP - 0.030)
    for s in (-1, 1):
        p.add("body", c.box(-r - 0.0125, r + 0.0125, TOP - 0.052, TOP - 0.010, s * r - 0.010, s * r + 0.010,
                            slot="metal", bev=0.0015, seg=1))
        p.add("body", c.box(s * r - 0.010, s * r + 0.010, TOP - 0.052, TOP - 0.010, -r - 0.0125, r + 0.0125,
                            slot="metal", bev=0.0015, seg=1))
    # the seat board and the cushion
    p.add("body", c.box(-0.195, 0.195, TOP, TOP + 0.020, -0.195, 0.195, slot="wood", bev=0.004, seg=2))
    size = (0.400, 0.030, 0.400)
    p.add("body", c.soft_box(size, 0.012, lambda q: q + c.Vector((0.0, TOP + 0.020 + 0.015, 0.0)), flat=(8, 1, 8),
                             round_=2))
    # a welt seam round the cushion
    seam = [(x, TOP + 0.020 + 0.015, z) for x, z in ((-0.1955, -0.1955), (0.1955, -0.1955), (0.1955, 0.1955), (-0.1955, 0.1955))]
    p.add("body", c.tube(seam, 0.0035, 5, slot="fabric"))
    p.anchors["front"] = (0.0, 0.0, HW + 0.45)
    p.anchors["interact"] = (0.0, H, 0.0)
    p.col = [(-HW, HW, 0.0, H, -HW, HW)]
    return p


BUILDERS = {"bar_stool": bar_stool}
