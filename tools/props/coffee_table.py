"""The coffee table (S107), not lootable: `coffee_table`. 1.10 x 0.45 x 0.60 m.

A top of five boards inside a mitred, moulded frame, a pegged apron with a shaped lower edge, turned legs on metal feet
(the armchair's family) and a slatted shelf let into rails between them."""
import common as c
from common import kit

W, H, D = 1.10, 0.45, 0.60
HW, HD = W / 2, D / 2

TOP0 = 0.418                    # underside of the top
BAND = 0.078                    # width of the frame round the top
LX, LZ, HALF = 0.490, 0.240, 0.029   # the legs' middles, and half their square blocks
SHELF0, SHELF1 = 0.112, 0.168   # the lower blocks the shelf rails join
APRON0 = 0.348


def ring(u, y):
    return [(-HW + u, y, -HD + u), (HW - u, y, -HD + u), (HW - u, y, HD - u), (-HW + u, y, HD - u)]


def top(p):
    # the frame: moulded outer edge, a small chamfer on the inner one
    prof = [(0.016, TOP0), (0.007, TOP0 + 0.004), (0.006, TOP0 + 0.010), (0.0, TOP0 + 0.016), (0.0, H - 0.006),
            (0.002, H - 0.002), (0.006, H), (BAND - 0.002, H), (BAND, H - 0.002), (BAND, TOP0)]
    rings = [ring(u, y) for u, y in prof]
    p.add("body", c.loft(rings + [rings[0]], "wood", cap0=False, cap1=False))
    # the mitres
    for sx in (-1, 1):
        for sz in (-1, 1):
            p.add("body", c.tube([(sx * (HW - u), H - 0.0002, sz * (HD - u)) for u in (0.007, BAND - 0.002)], 0.0007, 4,
                                 closed=False, slot="plastic"))
    # five boards, chamfered into V grooves
    n, deep = 5, D - 2 * BAND
    for i in range(n):
        z = -HD + BAND + deep * i / n
        p.add("body", c.box(-HW + BAND, HW - BAND, TOP0 + 0.006, H - 0.0012, z, z + deep / n, bev=0.0022, seg=1))


def legs(p):
    for sx in (-1, 1):
        for sz in (-1, 1):
            x, z = sx * LX, sz * LZ
            p.add("legs", kit.lathe([(0.0, 0.0145), (0.018, 0.0165), (0.020, 0.0145)], (x, 0, z), "y", 16,
                                    slot="metal", bev=0.0008))
            p.add("legs", kit.lathe([(0.020, 0.0135), (0.060, 0.0200), (0.078, 0.0265), (0.086, 0.0205),
                                     (0.094, 0.0285), (0.104, 0.0285), (SHELF0, 0.0235)], (x, 0, z), "y", 16,
                                    slot="wood", bev=0))
            p.add("legs", c.box(x - HALF, x + HALF, SHELF0, SHELF1, z - HALF, z + HALF, bev=0.004))
            p.add("legs", kit.lathe([(SHELF1, 0.0245), (0.180, 0.0270), (0.186, 0.0180), (0.205, 0.0245),
                                     (0.232, 0.0270), (0.290, 0.0170), (0.318, 0.0160), (0.326, 0.0260),
                                     (0.336, 0.0260), (APRON0 - 0.004, 0.0220)], (x, 0, z), "y", 16,
                                    slot="wood", bev=0))
            p.add("legs", c.box(x - HALF, x + HALF, APRON0 - 0.004, TOP0, z - HALF, z + HALF, bev=0.004))
            # the pegs through the joints, on the two outer faces
            for y in (0.368, 0.396, (SHELF0 + SHELF1) / 2):
                p.add("legs", c.disc((x, y, z + sz * (HALF + 0.0003)), "+z" if sz > 0 else "-z", 0.0048, 10, "plastic"))
                p.add("legs", c.disc((x + sx * (HALF + 0.0003), y, z), "+x" if sx > 0 else "-x", 0.0048, 10, "plastic"))


def apron(p):
    def rail(half):
        """(along, y): a shallow flat arch between two small shoulders."""
        return [(-half, TOP0), (-half, APRON0), (-half + 0.050, APRON0, 0.006), (-half + 0.090, APRON0 + 0.016, 0.03),
                (half - 0.090, APRON0 + 0.016, 0.03), (half - 0.050, APRON0, 0.006), (half, APRON0), (half, TOP0)]

    for s in (-1, 1):
        z0, z1 = sorted((s * (LZ - 0.004), s * (LZ + 0.018)))
        p.add("body", kit.section(rail(LX - HALF), z0, z1, slot="wood", bev=0.0018, seg=2))
        x0, x1 = sorted((s * (LX - 0.004), s * (LX + 0.018)))
        p.add("body", kit.prism(rail(LZ - HALF), x0, x1, slot="wood", bev=0.0018, seg=2))
        # a bead along the top of each rail, under the overhang
        p.add("body", c.tube([(-LX + HALF, 0.406, s * (LZ + 0.018)), (LX - HALF, 0.406, s * (LZ + 0.018))], 0.0040, 8,
                             closed=False, slot="wood"))
        p.add("body", c.tube([(s * (LX + 0.018), 0.406, -LZ + HALF), (s * (LX + 0.018), 0.406, LZ - HALF)], 0.0040, 8,
                             closed=False, slot="wood"))


def shelf(p):
    y0, y1 = 0.122, 0.158
    for s in (-1, 1):
        z0, z1 = sorted((s * (LZ - 0.014), s * (LZ + 0.014)))
        p.add("shelf_1", c.box(-LX + HALF - 0.002, LX - HALF + 0.002, y0, y1, z0, z1, bev=0.004))
        x0, x1 = sorted((s * (LX - 0.016), s * (LX + 0.016)))
        p.add("shelf_1", c.box(x0, x1, y0, y1, -LZ + HALF - 0.002, LZ - HALF + 0.002, bev=0.004))
    n, gap = 6, 0.012
    inner = LZ - 0.014
    wide = (2 * inner - (n + 1) * gap) / n
    for i in range(n):
        z = -inner + gap + i * (wide + gap)
        p.add("shelf_1", c.box(-LX + 0.012, LX - 0.012, 0.138, 0.153, z, z + wide, bev=0.0035))


def coffee_table():
    p = c.Prop("coffee_table", "coffee_table")
    top(p)
    apron(p)
    shelf(p)
    legs(p)
    p.anchors["front"] = (0.0, 0.0, HD + 0.50)
    p.anchors["interact"] = (0.0, H, 0.15)
    p.col = [(-HW, HW, 0.0, H, -HD, HD)]
    return p


BUILDERS = {"coffee_table": coffee_table}
