"""The wall fire hose reel (P373 batch 64): `fire_hose_reel`. 0.76 x 0.925 x 0.30 m.

Hung on the wall, origin at its own bottom, flat backed: a back plate, a spoked drum wound with three layers of hose,
the supply pipe with its hand-wheel valve on the right, and the hose end hanging with a brass-style branch nozzle."""
import math

import common as c
from common import kit

W, H, D = 0.76, 0.925, 0.30
HW, BACK, FRONT = W / 2, -D / 2, D / 2
CY = 0.56                       # the axle's height


def torus(p, r, z, t, slot, n=32, m=8, x=0.0, y=CY):
    prof = [(z + t * math.sin(2 * math.pi * k / m), r + t * math.cos(2 * math.pi * k / m)) for k in range(m)]
    p.add("body", kit.lathe(prof, (x, y, 0), "z", n, closed=True, slot=slot, bev=0))


def flange(p, z, spokes):
    torus(p, 0.330, z, 0.012, "metal", 36)
    torus(p, 0.120, z, 0.009, "metal", 24, 6)
    for k in range(spokes):
        bar = c.box(0.050, 0.330, CY - 0.017, CY + 0.017, z - 0.004, z + 0.004, slot="metal", bev=0.001, seg=1)
        p.add("body", bar.rot("Z", 2 * math.pi * k / spokes + 0.5, (0.0, CY, z)))


def fire_hose_reel():
    p = c.Prop("fire_hose_reel", "fire_hose_reel")
    # back plate with its bolts
    p.add("body", c.box(-0.13, 0.13, CY - 0.17, CY + 0.17, BACK, BACK + 0.014, slot="metal", bev=0.004))
    for sx in (-1, 1):
        for sy in (-1, 1):
            p.add("body", kit.cyl(0.013, BACK + 0.014, BACK + 0.024, (sx * 0.10, CY + sy * 0.14), "z", 8, slot="plastic", bev=0.001))
    p.add("body", kit.cyl(0.050, BACK + 0.014, -0.080, (0.0, CY), "z", 16, slot="metal", bev=0.003))
    flange(p, -0.080, 6)
    p.add("body", kit.cyl(0.175, -0.080, 0.085, (0.0, CY), "z", 28, slot="metal", bev=0.003))
    # the wound hose
    for j, z in enumerate((-0.050, 0.002, 0.054)):
        for i, r in enumerate((0.200, 0.247, 0.294)):
            if not (i == 2 and j == 2):
                torus(p, r, z + 0.006 * (i % 2), 0.0255, "fabric")
    flange(p, 0.096, 6)
    p.add("body", kit.cyl(0.062, 0.085, 0.118, (0.0, CY), "z", 20, slot="enamel", bev=0.005))
    p.add("body", kit.cyl(0.024, 0.118, 0.134, (0.0, CY), "z", 6, slot="metal", bev=0.002))
    # supply pipe from the wall to the hub, valve with a hand wheel
    x = 0.335
    p.add("body", c.tube([(x, 0.90, BACK + 0.01), (x, 0.89, -0.09), (x, 0.82, -0.075), (x, 0.60, -0.075),
                          (0.30, CY - 0.01, -0.115), (0.05, CY, -0.120)], 0.022, 10, closed=False, slot="metal"))
    p.add("body", kit.cyl(0.045, BACK, BACK + 0.016, (x, 0.875), "z", 14, slot="metal", bev=0.002))
    p.add("body", c.box(x - 0.038, x + 0.038, 0.68, 0.76, -0.115, -0.035, slot="metal", bev=0.012))
    p.add("body", kit.cyl(0.010, -0.040, 0.050, (x, 0.72), "z", 8, slot="metal", bev=0))
    torus(p, 0.038, 0.050, 0.007, "enamel", 18, 6, x=x, y=0.72)
    for k in range(3):
        bar = c.box(x - 0.038, x + 0.038, 0.7155, 0.7245, 0.046, 0.054, slot="enamel", bev=0)
        p.add("body", bar.rot("Z", math.pi * k / 3, (x, 0.72, 0.05)))
    # the free end: off the drum's left and down to the nozzle
    p.add("body", c.tube([(-0.15, CY + 0.25, 0.060), (-0.27, CY + 0.12, 0.085), (-0.335, CY - 0.05, 0.095),
                          (-0.335, 0.30, 0.095), (-0.325, 0.215, 0.095)], 0.026, 10, closed=False, slot="fabric"))
    nx, nz = -0.325, 0.095
    p.add("body", kit.lathe([(0.0, 0.014), (0.004, 0.019), (0.030, 0.017), (0.150, 0.032), (0.165, 0.036),
                             (0.190, 0.036), (0.195, 0.030)], (nx, 0.030, nz), "y", 16, slot="metal", bev=0))
    for y in (0.150, 0.175):
        torus_prof = [(y - 0.006, 0.030), (y - 0.006, 0.038), (y + 0.006, 0.038), (y + 0.006, 0.030)]
        p.add("body", kit.lathe(torus_prof, (nx, 0, nz), "y", 14, closed=True, slot="plastic", bev=0))
    p.add("body", c.box(nx - 0.006, nx + 0.006, 0.09, 0.16, nz + 0.028, nz + 0.050, slot="enamel", bev=0.002, seg=1))
    # its foot touches the model's bottom
    p.add("body", kit.cyl(0.010, 0.0, 0.032, (nx, nz), "y", 10, slot="metal", bev=0))
    # the instruction plate on the wall above
    p.add("body", c.box(-0.12, 0.12, 0.905, H, BACK, BACK + 0.008, slot="paper", bev=0.001, seg=1))
    p.anchors["front"] = (0.0, CY, FRONT + 0.55)
    p.anchors["interact"] = (0.0, CY, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"fire_hose_reel": fire_hose_reel}
