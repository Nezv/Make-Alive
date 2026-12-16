"""The shower stall (S107 batch 38), not lootable: `shower_stall`. 0.95 x 2.00 x 0.95 m.

An open-front institutional shower bay for hospital, military and police rooms,
against the wall at its back (-z): enamel partitions raised clear of the floor on
metal pilasters at the front, a shallow metal tray with a drain grate, and at the
back a shower pipe with a gooseneck arm and head over the bay, a control valve
and a hose loop on the side partition. No door and no glass, unlike the
`shower` cubicle and the doored `toilet_stall`."""
import math

import common as c
from common import kit

W, H, D = 0.95, 2.00, 0.95
HW, BACK, FRONT = W / 2, -D / 2, D / 2
PANEL0, PANEL1 = 0.180, 1.920


def tray(p):
    # the shallow wet tray the whole bay stands in, with a drain grate in its floor
    p.add("body", c.box(-0.465, 0.465, 0.0, 0.045, BACK + 0.010, FRONT - 0.010, slot="metal", bev=0.006, seg=2))
    p.add("body", c.box(-0.475, 0.475, 0.045, 0.075, BACK, FRONT, slot="metal", bev=0.005, seg=1))
    # tray floor inset, its top a shade below the rim
    p.add("body", c.box(-0.435, 0.435, 0.075, 0.082, BACK + 0.035, FRONT - 0.035, slot="enamel", bev=0.001, seg=1))
    # the drain: a dark disc with pale slots, centre of the tray
    p.add("body", kit.lathe([(0.080, 0.055), (0.083, 0.053), (0.084, 0.030)], (0.0, 0, 0.0), "y", 20,
                            slot="plastic", bev=0))
    for i in range(3):
        p.add("body", c.box(-0.038 + i * 0.030 - 0.004, -0.038 + i * 0.030 + 0.004, 0.084, 0.086, -0.030, 0.030,
                            slot="metal", bev=0, seg=1))
    # a low threshold lip across the open front of the tray
    p.add("body", c.box(-0.475, 0.475, 0.075, 0.100, FRONT - 0.030, FRONT, slot="metal", bev=0.004, seg=1))


def partitions(p):
    # the back panel, flat on the wall, in tiles so no wide face spans it
    xs = (-0.460, -0.153, 0.153, 0.460)
    ys = (PANEL0, (PANEL0 + PANEL1) / 2, PANEL1)
    for i in range(3):
        for j in range(2):
            p.add("body", c.box(xs[i], xs[i + 1], ys[j], ys[j + 1], BACK, BACK + 0.022, slot="enamel", bev=0, seg=1))
    for s in (-1, 1):
        # side partitions running out from the back, stopping short of the front
        x0, x1 = sorted((s * 0.438, s * 0.462))
        zs = (BACK, -0.120, 0.090, 0.300)
        for j in range(3):
            p.add("body", c.box(x0, x1, PANEL0, PANEL1, zs[j], zs[j + 1], slot="enamel", bev=0, seg=1))
        # a stiffening rail along the top inside edge of each partition
        xi0, xi1 = sorted((s * 0.418, s * 0.462))
        p.add("body", c.box(xi0, xi1, 1.760, 1.815, BACK + 0.022, 0.285, slot="metal", bev=0.002, seg=1))
        # the front edge strip of each partition, a rounded metal nosing
        p.add("body", kit.cyl(0.014, PANEL0, PANEL1, (s * 0.450, 0.300), "y", 12, slot="metal", bev=0.001))
        # the front pilaster, full height to the floor, with its shoe and foot disc
        xa, xb = sorted((s * 0.415, s * HW))
        p.add("body", c.box(xa, xb, 0.0, H, 0.300, 0.375, slot="metal", bev=0.004, seg=2))
        p.add("body", c.box(min(xa, xb - 0.004), max(xb, xa + 0.004), 0.0, 0.035, 0.288, 0.390,
                            slot="plastic", bev=0.003, seg=1))
        p.add("body", kit.cyl(0.028, 0.0, 0.016, (s * 0.445, 0.338), "y", 12, slot="plastic", bev=0.001))
        # a short leg at the back corner, under the partition's underside
        p.add("body", c.box(s * 0.440 - 0.015, s * 0.440 + 0.015, 0.0, PANEL0, BACK + 0.005, BACK + 0.060,
                            slot="metal", bev=0.003, seg=1))
        # bolts on the pilaster face at partition height
        for yy in (0.500, 1.200, PANEL1 - 0.080):
            p.add("body", kit.cyl(0.010, 0.375, 0.382, (s * 0.445, yy), "z", 12, slot="plastic", bev=0.001))


def shower_fittings(p):
    # the shower pipe up the back panel's centre, gooseneck arm forward, head down
    z = BACK + 0.070
    p.add("body", kit.cyl(0.016, 0.950, 1.940, (0.0, z), "y", 14, slot="metal", bev=0.001))
    p.add("body", c.tube([(0.0, 1.900, z), (0.0, 1.960, z + 0.030), (0.0, 1.970, z + 0.140), (0.0, 1.930,
                          z + 0.220), (0.0, 1.880, z + 0.245)], 0.014, 10, closed=False, slot="metal"))
    # the head: a bell pointing down at the tray, its face a dark disc
    p.add("body", kit.lathe([(1.820, 0.020), (1.855, 0.030), (1.880, 0.085), (1.888, 0.095)],
                            (0.0, 0, z + 0.245), "y", 24, slot="metal", bev=0))
    p.add("body", kit.cyl(0.088, 1.812, 1.822, (0.0, z + 0.245), "y", 24, slot="plastic", bev=0.001))
    for yy in (1.000, 1.620, 1.900):
        p.add("body", kit.cyl(0.011, BACK + 0.022, z, (0.0, yy), "z", 10, slot="metal", bev=0.001))
    p.add("body", c.box(-0.030, 0.030, 0.960, 1.010, BACK + 0.012, BACK + 0.026, slot="metal", bev=0.002, seg=1))
    # the control valve on the back panel: body, cross handle and a lever
    p.add("body", c.box(-0.065, 0.065, 0.990, 1.130, BACK + 0.022, BACK + 0.070, slot="metal", bev=0.004, seg=1))
    p.add("body", kit.cyl(0.030, BACK + 0.070, BACK + 0.105, (0.0, 1.060), "z", 16, slot="plastic", bev=0.001))
    p.add("body", kit.cyl(0.006, -0.055, 0.055, (1.100, BACK + 0.100), "x", 8, slot="metal", bev=0.001))
    p.add("body", kit.cyl(0.006, 0.950, 1.170, (0.0, BACK + 0.100), "y", 8, slot="metal", bev=0.001))
    lever = c.box(-0.010, 0.010, 1.060, 1.320, BACK + 0.095, BACK + 0.115, slot="metal", bev=0.003, seg=1)
    p.add("body", lever.rot("Z", 0.30, (0.0, 1.060, BACK + 0.105)))
    # a hose loop hanging on hooks inside the right partition, nozzle at its end
    x = 0.430
    p.add("body", c.tube([(x, 1.450, -0.250), (x - 0.010, 1.200, -0.230), (x, 0.980, -0.200), (x - 0.030, 0.860,
                          -0.170)], 0.009, 8, closed=False, slot="metal"))
    p.add("body", kit.cyl(0.012, 0.800, 0.880, (x - 0.032, -0.170), "y", 12, slot="plastic", bev=0.001))
    p.add("body", kit.lathe([(0.760, 0.026), (0.800, 0.018)], (x - 0.032, 0, -0.170), "y", 16, slot="enamel", bev=0))
    # a grab rail across the back panel at waist height and a hook above it
    p.add("body", kit.cyl(0.012, -0.320, 0.320, (0.850, BACK + 0.075), "x", 12, slot="metal", bev=0.001))
    for sx in (-1, 1):
        p.add("body", kit.cyl(0.008, BACK + 0.022, BACK + 0.075, (sx * 0.320, 0.850), "z", 10, slot="metal",
                              bev=0.001))
    p.add("body", c.tube([(0.300, 1.500, BACK + 0.045), (0.300, 1.500, BACK + 0.085), (0.300, 1.460,
                          BACK + 0.095)], 0.007, 8, closed=False, slot="metal"))


def shower_stall():
    p = c.Prop("shower_stall", "shower_stall")
    tray(p)
    partitions(p)
    shower_fittings(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.55)
    p.anchors["interact"] = (0.0, 1.06, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"shower_stall": shower_stall}
