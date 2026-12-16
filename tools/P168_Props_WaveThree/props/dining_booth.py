"""The dining booth (S107 batch 58), not lootable: `dining_booth`. 1.62 x 1.24 x 1.44 m.

A fixed booth for the burger bar, head end to the wall (flat backed): a wooden end panel, and either side a plinth,
a seat cushion and a channelled back cushion (three padded panels) facing each other across a rectangular table on a
single steel pedestal with a base plate. A napkin holder, a sauce caddy and a salt shaker stand on the table."""
import common as c
from common import kit

W, H, D = 1.62, 1.24, 1.44
HW, BACK, FRONT = W / 2, -D / 2, D / 2
SEAT = 0.46
TX = 0.37                        # half the table's width
TOPY = 0.74


def booth(p):
    # the head panel against the wall
    p.add("body", c.box(-HW, HW, 0.0, H, BACK, BACK + 0.040, slot="wood", bev=0.004))
    for s in (-1, 1):
        ia, ib = sorted((s * 0.34, s * (HW - 0.012)))
        p.add("body", c.box(ia, ib, 0.0, 0.20, BACK + 0.040, FRONT, slot="wood", bev=0.004))      # plinth
        ca, cb = sorted((s * 0.36, s * (HW - 0.10)))
        ba, bb = sorted((s * (HW - 0.10), s * (HW - 0.012)))
        for k in range(3):
            za = BACK + 0.050 + k * (D - 0.07) / 3 + 0.004
            zb = BACK + 0.050 + (k + 1) * (D - 0.07) / 3 - 0.004
            p.add("body", c.box(ca, cb, 0.20, SEAT, za, zb, slot="fabric", bev=0.022, seg=3))       # seat
            p.add("body", c.box(ba, bb, SEAT + 0.04, 1.04, za, zb, slot="fabric", bev=0.022, seg=3))  # back
        # the wooden back behind the cushions
        p.add("body", c.box(*sorted((s * (HW - 0.012), s * HW)), 0.20, 1.12, BACK + 0.040, FRONT, slot="wood", bev=0.004))
        # piping between the back panels
        for k in (1, 2):
            z = BACK + 0.050 + k * (D - 0.07) / 3
            p.add("body", c.box(*sorted((s * (HW - 0.10), s * (HW - 0.014))), SEAT + 0.06, 1.02, z - 0.005, z + 0.005,
                                slot="plastic", bev=0.002, seg=1))


def table(p):
    zc = 0.02
    p.add("body", c.box(-TX, TX, TOPY, TOPY + 0.032, zc - 0.50, zc + 0.50, slot="wood", bev=0.010))
    p.add("body", c.box(-TX - 0.004, TX + 0.004, TOPY - 0.012, TOPY + 0.0, zc - 0.504, zc + 0.504, slot="metal",
                        bev=0.002, seg=1))
    p.add("body", kit.cyl(0.040, 0.02, TOPY - 0.012, (0.0, zc), "y", 12, slot="metal", bev=0.001))
    p.add("body", kit.lathe([(0.0, 0.0), (0.0, 0.20), (0.016, 0.22), (0.026, 0.16), (0.04, 0.05)], (0.0, 0.0, zc), "y",
                            16, slot="metal", bev=0))
    p.add("body", c.box(-0.12, 0.12, TOPY - 0.030, TOPY - 0.012, zc - 0.12, zc + 0.12, slot="metal", bev=0.002, seg=1))
    y = TOPY + 0.032
    p.add("body", c.box(-0.06, 0.06, y, y + 0.14, zc - 0.18, zc - 0.12, slot="metal", bev=0.003))
    p.add("body", c.box(-0.05, 0.05, y + 0.12, y + 0.16, zc - 0.17, zc - 0.13, slot="paper", bev=0.002, seg=1))
    p.add("body", c.box(-0.075, 0.075, y, y + 0.05, zc + 0.05, zc + 0.15, slot="plastic", bev=0.003))
    p.add("body", kit.lathe([(y, 0.012), (y + 0.06, 0.014), (y + 0.07, 0.008)], (0.0, 0.0, zc + 0.30), "y", 8,
                            slot="enamel", bev=0))
    p.add("body", kit.lathe([(y, 0.012), (y + 0.06, 0.014), (y + 0.07, 0.008)], (0.05, 0.0, zc + 0.30), "y", 8,
                            slot="plastic", bev=0))


def dining_booth():
    p = c.Prop("dining_booth", "dining_booth")
    booth(p)
    table(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.7)
    p.anchors["interact"] = (0.0, 0.8, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"dining_booth": dining_booth}
