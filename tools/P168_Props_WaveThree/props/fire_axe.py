"""The fire axe on its wall board (P373 batch 64): `fire_axe`. 0.36 x 1.02 x 0.085 m.

Hung on the wall, origin at its own bottom: a framed board, a pick-head axe upright on it (broad blade to the left,
spike to the right), a curved wooden handle with a black grip, held by two spring clips."""
import common as c
from common import kit

W, H, D = 0.36, 1.02, 0.085
HW, BACK, FRONT = W / 2, -D / 2, D / 2
Z = 0.008                       # the axe's middle
HY = 0.855                      # the head's middle


def fire_axe():
    p = c.Prop("fire_axe", "fire_axe")
    p.add("body", c.box(-HW + 0.012, HW - 0.012, 0.012, H - 0.012, BACK, BACK + 0.014, slot="enamel", bev=0.001, seg=1))
    p.add("body", c.frame_loft(-HW, HW, 0.0, H, [(0.0, BACK), (0.0, BACK + 0.022), (0.006, BACK + 0.028),
                                                     (0.022, BACK + 0.028), (0.028, BACK + 0.014)], slot="metal", closed=False))
    for sx in (-1, 1):
        for y in (0.050, H - 0.050):
            p.add("body", kit.cyl(0.009, BACK + 0.014, BACK + 0.022, (sx * 0.12, y), "z", 10, slot="metal", bev=0.001))
    # the handle: waisted, swelling to the grip
    rows = [(0.070, 0.0, 0.026, 0.019), (0.095, 0.0, 0.028, 0.021), (0.130, 0.0, 0.019, 0.015), (0.300, 0.004, 0.018, 0.015),
            (0.500, 0.009, 0.020, 0.016), (0.700, 0.004, 0.018, 0.015), (0.800, 0.0, 0.022, 0.017), (0.905, 0.0, 0.024, 0.018)]

    def ring(y, x, rx, rz):
        k = 0.70
        return [(x + rx, y, Z + rz * k), (x + rx * k, y, Z + rz), (x - rx * k, y, Z + rz), (x - rx, y, Z + rz * k),
                (x - rx, y, Z - rz * k), (x - rx * k, y, Z - rz), (x + rx * k, y, Z - rz), (x + rx, y, Z - rz * k)]

    p.add("body", c.loft([ring(*r) for r in rows], "wood", 0.002, 1))
    p.add("body", c.loft([ring(y, 0.0, rx + 0.0025, rz + 0.0025) for y, rx, rz in
                          ((0.100, 0.027, 0.020), (0.130, 0.020, 0.016), (0.300, 0.019, 0.016))], "plastic", 0.001, 1))
    # the head: eye, blade and spike
    p.add("body", c.box(-0.032, 0.032, HY - 0.042, HY + 0.042, Z - 0.022, Z + 0.022, slot="metal", bev=0.006))
    blade = [(-0.030, HY - 0.036), (-0.072, HY - 0.034), (-0.130, HY - 0.085), (-0.145, HY - 0.040, 0.03),
             (-0.150, HY + 0.010, 0.03), (-0.138, HY + 0.062), (-0.072, HY + 0.038), (-0.030, HY + 0.036)]
    p.add("body", kit.section(blade, Z - 0.010, Z + 0.010, slot="enamel", bev=0.006, seg=2))
    edge = [(-0.128, HY - 0.084), (-0.146, HY - 0.040), (-0.152, HY + 0.010), (-0.138, HY + 0.063), (-0.124, HY + 0.050),
            (-0.133, HY + 0.008), (-0.128, HY - 0.038), (-0.112, HY - 0.068)]
    p.add("body", kit.section(edge, Z - 0.0115, Z + 0.0115, slot="metal", bev=0.004, seg=1))
    spike = [(0.030, HY - 0.032), (0.072, HY - 0.022, 0.02), (0.160, HY - 0.048), (0.090, HY + 0.014, 0.02), (0.030, HY + 0.030)]
    p.add("body", kit.section(spike, Z - 0.009, Z + 0.009, slot="metal", bev=0.004, seg=1))
    p.add("body", c.box(-0.012, 0.012, 0.905, 0.915, Z - 0.006, Z + 0.006, slot="metal", bev=0.001, seg=1))
    # two spring clips and the hanging peg under the head
    for y, x in ((0.230, 0.002), (0.640, 0.006)):
        p.add("body", c.box(x - 0.040, x + 0.040, y - 0.020, y + 0.020, BACK + 0.014, Z - 0.017, slot="metal", bev=0.002, seg=1))
        for s in (-1, 1):
            p.add("body", c.tube([(x + s * 0.024, y, Z - 0.020), (x + s * 0.027, y, Z + 0.010), (x + s * 0.012, y, Z + 0.024)],
                                 0.006, 8, closed=False, slot="metal"))
    for sx in (-1, 1):
        p.add("body", kit.cyl(0.010, BACK + 0.014, Z + 0.010, (sx * 0.048, HY - 0.055), "z", 10, slot="metal", bev=0.002))
    p.anchors["front"] = (0.0, 0.51, FRONT + 0.50)
    p.anchors["interact"] = (0.0, 0.51, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"fire_axe": fire_axe}
