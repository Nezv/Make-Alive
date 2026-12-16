"""The library reading table (S107 batch 48), not lootable: `reading_table`. 2.40 x 1.14 x 1.20 m (lamps included).

Free standing in the school library rows: a long boarded table top with breadboard ends over aprons on four chunky
legs with long stretchers, two reading lamps down its centre line, and closed books stacked at the ends. The lamps
and the 1.20 m depth set it apart from the `dining_table`."""
import common as c
from common import kit

W, H, D = 2.40, 1.14, 1.20
HW, BACK, FRONT = W / 2, -D / 2, D / 2
TOP0 = 0.726                      # underside of the top
TOP = 0.760
LX, LZ = 1.020, 0.440             # leg centres
LAMPS = (-0.600, 0.600)


def top(p):
    n = 5
    bw = D / n
    for i in range(n):
        z = BACK + i * bw
        p.add("body", c.box(-1.110, 1.110, TOP0, TOP - (0.0008 if i % 2 else 0.0), z,
                            z + bw - (0.002 if i < n - 1 else 0.0), slot="wood", bev=0.003, seg=1))
    for s in (-1, 1):
        x0, x1 = sorted((s * 1.110, s * HW))
        p.add("body", c.box(x0, x1, TOP0, TOP, BACK, FRONT, slot="wood", bev=0.004, seg=1))


def under(p):
    # aprons in tiles under the long edges and the ends, set in from the leg faces
    for s in (-1, 1):
        z0, z1 = sorted((s * 0.430, s * 0.462))
        for i in range(4):
            x = -1.020 + i * 2.040 / 4
            p.add("body", c.box(x, x + 2.040 / 4 - 0.003, 0.615, TOP0, z0, z1, slot="wood", bev=0.003, seg=1))
        x0, x1 = sorted((s * 0.990, s * 1.022))
        p.add("body", c.box(x0, x1, 0.615, TOP0, -LZ + 0.050, LZ - 0.050, slot="wood", bev=0.003, seg=1))
    # chunky legs with head blocks and wide feet
    for sx in (-1, 1):
        for sz in (-1, 1):
            x, z = sx * LX, sz * LZ
            p.add("body", c.box(x - 0.055, x + 0.055, 0.560, TOP0, z - 0.055, z + 0.055, slot="wood", bev=0.004))
            p.add("body", c.box(x - 0.046, x + 0.046, 0.045, 0.565, z - 0.046, z + 0.046, slot="wood", bev=0.003))
            p.add("body", c.box(x - 0.065, x + 0.065, 0.0, 0.048, z - 0.065, z + 0.065, slot="wood", bev=0.004))
    # long stretchers between the legs, low, front and back, and end stretchers between each pair
    for s in (-1, 1):
        z0, z1 = sorted((s * (LZ + 0.030), s * (LZ + 0.062)))
        for i in range(4):
            x = -LX + i * 2 * LX / 4
            p.add("body", c.box(x, x + 2 * LX / 4 - 0.003, 0.170, 0.250, z0, z1, slot="wood", bev=0.003, seg=1))
        x0, x1 = sorted((s * (LX - 0.031), s * (LX + 0.031)))
        p.add("body", c.box(x0, x1, 0.170, 0.250, -LZ, LZ, slot="wood", bev=0.003, seg=1))


def book(p, cx, cz, y, w, d, t, turn, slot):
    bits = [c.box(cx - w / 2, cx + w / 2, y, y + t, cz - d / 2, cz + d / 2, slot=slot, bev=0.002, seg=1),
            c.box(cx - w / 2 + 0.008, cx + w / 2 - 0.006, y + 0.004, y + t - 0.004, cz - d / 2 + 0.006,
                  cz + d / 2 - 0.006, slot="paper", bev=0.001, seg=1),
            c.box(cx - w / 2, cx - w / 2 + 0.010, y, y + t, cz - d / 2, cz + d / 2, slot=slot, bev=0.002, seg=1)]
    for q in bits:
        p.add("body", q.rot("Y", turn, (cx, y, cz)))


def books_and_lamps(p):
    y = TOP
    for cx, cz in ((-0.920, 0.260), (0.920, -0.260)):
        h = y
        for w, d, t, turn, slot in ((0.240, 0.310, 0.045, 0.10, "fabric"), (0.210, 0.285, 0.038, -0.14, "plastic"),
                                    (0.180, 0.255, 0.032, 0.22, "fabric")):
            book(p, cx, cz, h, w, d, t, turn, slot)
            h += t
    # an open book in front of the right lamp
    cx, cz = 0.600, 0.330
    for s in (-1, 1):
        x0, x1 = sorted((cx + s * 0.006, cx + s * 0.165))
        page = c.box(x0, x1, TOP, TOP + 0.004, cz - 0.115, cz + 0.115, slot="paper", bev=0.0008, seg=1)
        p.add("body", page.rot("Y", -0.08, (cx, TOP, cz)))
    # the centre-line reading lamps: disc base, stem, hollow cone shade wide at the bottom, bulb under it
    for x in LAMPS:
        p.add("body", kit.lathe([(TOP, 0.0), (TOP, 0.085), (TOP + 0.008, 0.090), (TOP + 0.020, 0.060),
                                 (TOP + 0.028, 0.030)], (x, 0, 0.0), "y", 20, slot="metal", bev=0))
        p.add("body", kit.cyl(0.011, TOP + 0.020, 1.120, (x, 0.0), "y", 10, slot="metal", bev=0.001))
        p.add("body", kit.lathe([(0.990, 0.135), (1.135, 0.045), (1.135, 0.040), (0.990, 0.130)], (x, 0, 0.0),
                                "y", 28, closed=True, slot="fabric", bev=0))
        p.add("body", kit.lathe([(0.985, 0.0), (0.990, 0.028), (1.000, 0.030), (1.008, 0.012)], (x, 0, 0.0), "y",
                                14, slot="enamel", bev=0))


def reading_table():
    p = c.Prop("reading_table", "reading_table")
    top(p)
    under(p)
    books_and_lamps(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.65)
    p.anchors["interact"] = (0.0, TOP, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"reading_table": reading_table}
