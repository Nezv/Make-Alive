"""The parcel (P373 batch 62): `parcel`. 0.41 x 0.23 x 0.31 m.

A posted cardboard box: the closed top flaps with their seam, packing tape over the top and down both ends, a
crossed string with a knot and loose ends, an address label with ruled lines and a bar code, stamps with a
postmark and a dented corner sticker. No writing. Origin at its underside."""
import common as c

W, H, D = 0.40, 0.23, 0.30
TOP = 0.200


def parcel():
    p = c.Prop("parcel", "parcel")
    p.add("body", c.box(-0.198, 0.198, 0.0, TOP, -0.148, 0.148, slot="wood", bev=0.006))
    for z0, z1 in ((-0.146, -0.002), (0.002, 0.146)):
        p.add("body", c.box(-0.196, 0.196, TOP, TOP + 0.004, z0, z1, slot="wood", bev=0.0015, seg=1))
    p.add("body", c.box(-0.1995, 0.1995, TOP + 0.004, TOP + 0.0052, -0.028, 0.028, slot="plastic", bev=0))
    for s in (-1, 1):
        p.add("body", c.box(*sorted((s * 0.1975, s * 0.1995)), 0.120, TOP + 0.0052, -0.028, 0.028, slot="plastic", bev=0))
    # string round both ways, a bow on top
    y = TOP + 0.0075
    p.add("body", c.tube([(-0.090, 0.002, -0.1505), (-0.090, y, -0.149), (-0.090, y, 0.149), (-0.090, 0.002, 0.1505)],
                         0.0025, 5, closed=False, slot="paper"))
    p.add("body", c.tube([(-0.201, 0.002, 0.075), (-0.199, y, 0.075), (0.199, y, 0.075), (0.201, 0.002, 0.075)],
                         0.0025, 5, closed=False, slot="paper"))
    knot = (-0.090, y + 0.004, 0.075)
    for dx, dz in ((1, 0.5), (-1, -0.5)):
        p.add("body", c.tube([knot, (knot[0] + dx * 0.030, H - 0.006, knot[2] + dz * 0.020),
                              (knot[0] + dx * 0.045, H - 0.012, knot[2] + dz * 0.040),
                              (knot[0] + dx * 0.012, y + 0.002, knot[2] + dz * 0.038)], 0.0025, 5, slot="paper"))
    for dx, dz in ((0.045, -0.045), (-0.020, -0.060)):
        p.add("body", c.tube([knot, (knot[0] + dx, y - 0.002, knot[2] + dz)], 0.0025, 5, closed=False, slot="paper"))
    # the label on top
    p.add("body", c.box(0.010, 0.170, TOP + 0.0045, TOP + 0.0062, -0.125, -0.040, slot="paper", bev=0))
    for i, w in enumerate((0.095, 0.115, 0.075)):
        z = -0.112 + 0.016 * i
        p.add("body", c.box(0.022, 0.022 + w, TOP + 0.0062, TOP + 0.0068, z, z + 0.005, slot="plastic", bev=0))
    x = 0.080
    for i, w in enumerate((3, 1, 2, 1, 1, 3, 1, 2, 2, 1)):
        p.add("body", c.box(x, x + w * 0.0018, TOP + 0.0062, TOP + 0.0068, -0.064, -0.046, slot="plastic", bev=0))
        x += w * 0.0018 + 0.0032
    # stamps and postmark on the front face
    for x0 in (0.090, 0.130):
        p.add("body", c.box(x0, x0 + 0.034, 0.130, 0.172, 0.148, 0.149, slot="paper", bev=0))
        p.add("body", c.box(x0 + 0.005, x0 + 0.029, 0.136, 0.166, 0.149, 0.1495, slot="fabric", bev=0))
    import math
    p.add("body", c.tube([(0.128 + 0.022 * math.cos(math.tau * i / 16), 0.140 + 0.022 * math.sin(math.tau * i / 16),
                           0.1497) for i in range(16)], 0.0009, 4, slot="plastic"))
    for k in range(3):
        p.add("body", c.box(-0.130, -0.030, 0.060 + 0.022 * k, 0.066 + 0.022 * k, 0.148, 0.1488, slot="paper"
                            if k == 1 else "plastic", bev=0))
    p.anchors["front"] = (0.0, 0.0, D / 2 + 0.3)
    p.anchors["interact"] = (0.0, TOP, 0.0)
    p.col = [(-0.204, 0.204, 0.0, H, -0.154, 0.154)]
    return p


BUILDERS = {"parcel": parcel}
