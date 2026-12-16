"""The anaesthesia machine (S107 batch 33), not lootable: `anesthesia_machine`. 1.00 x 1.30 x 0.66 m.

Free standing at the head of the operating table on castors: an enamel cabinet with a drawer and a door, a
worktop, and at the back a rising panel carrying the flowmeter tubes and two round gauges. On the worktop, two
vaporizers with dial tops, the bellows ventilator in its ribbed box and the absorber canister; down the left
side the breathing circuit loops to the reservoir bag hanging under it."""

import math

import common as c
from common import kit

W, H, D = 1.00, 1.30, 0.66
HW, BACK, FRONT = W / 2, -D / 2, D / 2
TOP = 0.755                        # the worktop's upper face


def castors(p):
    for sx in (-1, 1):
        for sz in (-1, 1):
            x, z = sx * 0.340, sz * 0.240
            p.add("body", kit.cyl(0.055, x - 0.018, x + 0.018, (0.055, z), "x", 16, slot="plastic", bev=0.001))
            p.add("body", kit.cyl(0.016, 0.095, 0.160, (x, z), "y", 10, slot="metal", bev=0.0005))
            p.add("body", c.box(x - 0.030, x + 0.030, 0.105, 0.145, z - 0.045, z + 0.045, slot="metal",
                                bev=0.002, seg=1))


def cabinet(p):
    p.add("body", c.box(-0.400, 0.400, 0.140, 0.720, BACK + 0.060, 0.260, slot="enamel", bev=0.008, seg=2))
    # the drawer front high on the cabinet front, and the door below it
    p.add("body", c.frame_loft(-0.330, 0.330, 0.520, 0.675,
                               [(0.0, 0.258), (0.004, 0.263), (0.012, 0.263), (0.014, 0.258)], slot="metal"))
    p.add("body", c.box(-0.360, 0.360, 0.195, 0.470, 0.256, 0.268, slot="enamel", bev=0.004, seg=1))
    for hx in (-0.100, 0.100):
        p.add("body", kit.cyl(0.007, 0.268, 0.282, (hx, 0.600), "z", 10, slot="metal", bev=0.0005))
    p.add("body", kit.cyl(0.009, -0.115, 0.115, (0.600, 0.282), "x", 12, slot="metal", bev=0.001))
    p.add("body", kit.lathe([(0.260, 0.013), (0.266, 0.011), (0.272, 0.006)], (0.310, 0.440, 0), "z", 12,
                            slot="plastic", bev=0))
    # the kick plate at the foot of the front
    p.add("body", c.box(-0.360, 0.360, 0.145, 0.190, 0.235, 0.262, slot="plastic", bev=0.002, seg=1))
    # the worktop, overhanging the cabinet
    p.add("body", c.box(-0.420, 0.420, 0.720, TOP, BACK + 0.020, 0.300, slot="metal", bev=0.005, seg=2))


def back_panel(p):
    z0, z1 = BACK + 0.020, BACK + 0.100
    # the panel in tiles on the flowmeter plate's and gauges' footprints, the plate and the shelf rail
    # segmented on the same columns: single wide faces there paint across the plate and gauges
    xs = (-0.400, -0.290, -0.1825, -0.0975, -0.0125, 0.010, 0.109, 0.201, 0.249, 0.341, 0.400)
    for i in range(len(xs) - 1):
        for ya, yb in ((TOP, 0.900), (0.900, 0.930), (0.930, 0.950), (0.950, 1.205), (1.205, 1.220)):
            p.add("body", c.box(xs[i], xs[i + 1], ya, yb, z0, z1, slot="enamel", bev=0.002, seg=1))
    p.add("body", c.box(-0.400, 0.400, 1.220, H, z0, z1 - 0.015, slot="metal", bev=0.003, seg=1))
    # the flowmeter bank: a plate in tiles on the tube columns, three glass tubes with their floats,
    # a knob under each
    for x0, x1 in ((-0.290, -0.1825), (-0.1825, -0.0975), (-0.0975, -0.0125), (-0.0125, 0.010)):
        p.add("body", c.box(x0, x1, 0.950, 1.205, z1, z1 + 0.035, slot="metal", bev=0.002, seg=1))
    for i, x in enumerate((-0.225, -0.140, -0.055)):
        p.add("body", kit.cyl(0.011, 0.995, 1.175, (x, z1 + 0.055), "y", 12, slot="enamel", bev=0.0005))
        fy = 1.030 + 0.045 * i
        p.add("body", kit.cyl(0.0125, fy, fy + 0.018, (x, z1 + 0.055), "y", 12, slot="plastic", bev=0))
        p.add("body", kit.cyl(0.016, z1 + 0.030, z1 + 0.060, (x, 0.965), "z", 12, slot="plastic", bev=0.001))
    # two round gauges at the top right of the panel
    for x in (0.155, 0.295):
        p.add("body", kit.cyl(0.046, z1, z1 + 0.042, (x, 1.130), "z", 20, slot="metal", bev=0.002))
        p.add("body", kit.cyl(0.037, z1 + 0.042, z1 + 0.046, (x, 1.130), "z", 20, slot="enamel", bev=0.0005))
        needle = c.box(x - 0.002, x + 0.002, 1.130, 1.158, z1 + 0.046, z1 + 0.048, slot="plastic", bev=0)
        p.add("body", needle.rot("Z", 0.6 - 0.5 * x, (x, 1.130, z1 + 0.046)))
        p.add("body", kit.cyl(0.006, z1 + 0.046, z1 + 0.050, (x, 1.130), "z", 8, slot="plastic", bev=0))
    # a shelf rail under the panel, carrying the vaporizers' manifold, segmented on the panel columns
    for x0, x1 in ((-0.360, -0.290), (-0.290, -0.1825), (-0.1825, -0.0975), (-0.0975, -0.0125),
                   (-0.0125, 0.010), (0.010, 0.109), (0.109, 0.201), (0.201, 0.249), (0.249, 0.341),
                   (0.341, 0.360)):
        p.add("body", c.box(x0, x1, 0.900, 0.930, z1, z1 + 0.025, slot="metal", bev=0.002, seg=1))


def vaporizer(p, x):
    p.add("body", kit.cyl(0.075, TOP, 0.975, (x, -0.050), "y", 20, slot="metal", bev=0.002))
    p.add("body", kit.cyl(0.086, 0.975, 1.005, (x, -0.050), "y", 20, slot="plastic", bev=0.002))
    p.add("body", kit.cyl(0.032, 1.005, 1.040, (x, -0.050), "y", 14, slot="enamel", bev=0.001))
    p.add("body", c.box(x - 0.004, x + 0.004, 1.008, 1.038, -0.050, -0.018, slot="plastic", bev=0))
    # the label plate on the front of the can
    p.add("body", c.box(x - 0.042, x + 0.042, 0.825, 0.905, 0.016, 0.028, slot="enamel", bev=0.001, seg=1))


def worktop(p):
    vaporizer(p, -0.250)
    vaporizer(p, -0.060)
    # the absorber canister between the vaporizers and the ventilator
    p.add("body", kit.cyl(0.065, TOP, 0.965, (0.120, 0.140), "y", 20, slot="enamel", bev=0.002))
    p.add("body", kit.cyl(0.070, 0.965, 0.995, (0.120, 0.140), "y", 20, slot="plastic", bev=0.002))
    p.add("body", kit.cyl(0.068, 0.800, 0.822, (0.120, 0.140), "y", 20, slot="metal", bev=0.001))
    # the bellows ventilator: a ribbed box on the right of the worktop
    p.add("body", c.box(0.215, 0.395, TOP, 0.955, -0.120, 0.120, slot="enamel", bev=0.006, seg=2))
    for y in (0.800, 0.855, 0.910):
        p.add("body", c.box(0.208, 0.402, y, y + 0.020, -0.127, 0.127, slot="plastic", bev=0.002, seg=1))
    p.add("body", c.box(0.230, 0.380, 0.955, 0.980, -0.105, 0.105, slot="metal", bev=0.003, seg=1))


def circuit(p):
    # the breathing circuit looping down the left side, outside the cabinet, to the reservoir bag
    # hanging clear of the cabinet's left flank below the worktop's edge
    pts = [(-0.300, 0.960, -0.050), (-0.430, 0.930, 0.050), (-0.460, 0.840, 0.120), (-0.445, 0.780, 0.160)]
    p.add("body", c.tube(pts, 0.026, 10, closed=False, slot="fabric"))
    prof = [(0.0, 0.0), (0.020, 0.038), (0.080, 0.052), (0.180, 0.047), (0.260, 0.026), (0.300, 0.013)]
    p.add("body", kit.lathe(prof, (-0.445, 0.460, 0.160), "y", 18, slot="fabric", bev=0))
    # a second limb from the absorber along the worktop's front edge to the bag's neck
    pts2 = [(0.120, 0.990, 0.140), (0.020, 0.920, 0.260), (-0.220, 0.860, 0.280), (-0.400, 0.800, 0.200),
            (-0.445, 0.780, 0.160)]
    p.add("body", c.tube(pts2, 0.022, 10, closed=False, slot="fabric"))


def anesthesia_machine():
    p = c.Prop("anesthesia_machine", "anesthesia_machine")
    castors(p)
    cabinet(p)
    back_panel(p)
    worktop(p)
    circuit(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.55)
    p.anchors["interact"] = (0.0, 0.85, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"anesthesia_machine": anesthesia_machine}
