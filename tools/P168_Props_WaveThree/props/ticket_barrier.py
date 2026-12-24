"""The car park's ticket barrier (P373 batch 65), not lootable: `ticket_barrier`. 3.36 x 1.34 x 0.46 m.

On the left a cabinet on a bolted plinth with its rain hood, screen, ticket slot, printed ticket, push button and
intercom; from it the long striped boom arm, lowered, resting in a forked post on the right."""
import common as c
from common import kit

CX = -1.480          # the cabinet's middle
ARM_Y = 0.920
TIP = 1.640


def cabinet(p):
    p.add("body", c.box(CX - 0.200, CX + 0.200, 0.0, 0.060, -0.200, 0.200, slot="metal", bev=0.008))
    for sx in (-1, 1):
        for sz in (-1, 1):
            p.add("body", kit.cyl(0.014, 0.060, 0.074, (CX + sx * 0.175, sz * 0.175), "y", 6, slot="metal", bev=0.001))
    p.add("body", c.box(CX - 0.165, CX + 0.165, 0.060, 1.200, -0.150, 0.150, slot="enamel", bev=0.022, seg=3))
    p.add("body", c.box(CX - 0.185, CX + 0.185, 1.200, 1.255, -0.175, 0.215, slot="plastic", bev=0.018))
    # service door seam and lock
    p.add("body", c.frame_loft(CX - 0.130, CX + 0.130, 0.120, 0.560, [(0.0, 0.149), (0.0, 0.152), (0.008, 0.152),
                                                                         (0.008, 0.149)], slot="metal"))
    p.add("body", kit.cyl(0.014, 0.150, 0.158, (CX + 0.095, 0.340), "z", 12, slot="metal", bev=0.001))
    # the face: screen, ticket slot with a ticket, button, intercom slits
    p.add("body", c.box(CX - 0.125, CX + 0.125, 0.640, 1.170, 0.148, 0.162, slot="plastic", bev=0.006))
    p.add("body", c.box(CX - 0.090, CX + 0.090, 1.040, 1.140, 0.160, 0.166, slot="metal", bev=0.002, seg=1))
    p.add("body", c.box(CX - 0.072, CX + 0.072, 0.945, 0.975, 0.160, 0.176, slot="metal", bev=0.004))
    p.add("body", c.box(CX - 0.050, CX + 0.050, 0.957, 0.963, 0.174, 0.178, slot="plastic", bev=0))
    p.add("body", c.box(CX - 0.036, CX + 0.036, 0.885, 0.961, 0.176, 0.178, slot="paper", bev=0))
    p.add("body", kit.lathe([(0.160, 0.040), (0.172, 0.040), (0.174, 0.030)], (CX, 0.820, 0), "z", 18, slot="metal",
                            bev=0))
    p.add("body", kit.lathe([(0.172, 0.027), (0.186, 0.024), (0.190, 0.012)], (CX, 0.820, 0), "z", 18, slot="enamel",
                            bev=0))
    for i in range(5):
        y = 0.680 + 0.020 * i
        p.add("body", c.box(CX - 0.050, CX + 0.050, y, y + 0.008, 0.161, 0.164, slot="metal", bev=0))
    # the warning lamp on the hood
    p.add("body", kit.lathe([(1.255, 0.045), (1.270, 0.045), (1.272, 0.032), (1.310, 0.030), (1.330, 0.018),
                             (1.335, 0.0)], (CX, 0, 0), "y", 16, slot="wood", bev=0))


def arm(p):
    x0 = CX + 0.165
    p.add("body", kit.cyl(0.075, x0, x0 + 0.050, (ARM_Y, 0.0), "x", 20, slot="metal", bev=0.006))
    p.add("body", c.box(x0 + 0.040, x0 + 0.240, ARM_Y - 0.060, ARM_Y + 0.060, -0.040, 0.040, slot="metal", bev=0.012))
    for dx in (0.090, 0.180):
        p.add("body", kit.cyl(0.014, 0.038, 0.050, (x0 + dx, ARM_Y), "z", 8, slot="metal", bev=0.001))
    a, b = x0 + 0.240, TIP
    n = 10
    for i in range(n):
        s0, s1 = a + (b - a) * i / n, a + (b - a) * (i + 1) / n
        p.add("body", c.box(s0, s1, ARM_Y - 0.040, ARM_Y + 0.040, -0.022, 0.022, slot="plastic" if i % 2 else "paper",
                            bev=0.008, seg=2))
    p.add("body", c.box(b, b + 0.030, ARM_Y - 0.045, ARM_Y + 0.045, -0.027, 0.027, slot="plastic", bev=0.008))
    # the forked rest post
    px = 1.520
    p.add("body", c.box(px - 0.100, px + 0.100, 0.0, 0.016, -0.100, 0.100, slot="metal", bev=0.004))
    p.add("body", c.box(px - 0.030, px + 0.030, 0.016, ARM_Y - 0.060, -0.030, 0.030, slot="metal", bev=0.008))
    p.add("body", c.box(px - 0.040, px + 0.040, ARM_Y - 0.064, ARM_Y - 0.040, -0.045, 0.045, slot="metal",
                        bev=0.003, seg=1))
    for s in (-1, 1):
        z0, z1 = sorted((s * 0.030, s * 0.045))
        p.add("body", c.box(px - 0.040, px + 0.040, ARM_Y - 0.040, ARM_Y + 0.020, z0, z1, slot="metal", bev=0.003,
                            seg=1))


def ticket_barrier():
    p = c.Prop("ticket_barrier", "ticket_barrier")
    cabinet(p)
    arm(p)
    p.anchors["front"] = (CX, 0.0, 0.230 + 0.55)
    p.anchors["interact"] = (CX, 0.90, 0.215)
    p.col = [(CX - 0.200, CX + 0.200, 0.0, 1.336, -0.215, 0.218), (CX + 0.165, TIP + 0.040, 0.850, 0.990, -0.052, 0.052),
             (1.420, 1.680, 0.0, 0.945, -0.102, 0.102)]
    return p


BUILDERS = {"ticket_barrier": ticket_barrier}
