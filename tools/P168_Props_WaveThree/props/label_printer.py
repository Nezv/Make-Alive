"""The desktop label printer (S107 batch 35), not lootable: `label_printer`. 0.22 x 0.20 x 0.30 m.

Its origin is at its own bottom: it stands on the pharmacy counter. A small thermal printer with a wedge
profile, a smoked window in the lid over the paper roll, an exit slot in the front with a printed label strip
hanging out of it (label separators only, no text), a status lamp and button beside the slot, and vent slots
in its left cheek."""
import common as c
from common import kit

W, H, D = 0.22, 0.20, 0.30
HW, BACK, FRONT = W / 2, -D / 2, D / 2


def casing(p):
    for x in (-0.085, 0.085):
        for z in (-0.115, 0.115):
            p.add("body", kit.cyl(0.015, 0.0, 0.012, (x, z), "y", 12, slot="plastic", bev=0.001))
    # the wedge body: vertical front, sloped shoulder, flat lid over the back
    prof = [(-0.140, 0.010), (0.140, 0.010), (0.140, 0.135), (0.055, 0.190), (-0.140, 0.190)]
    p.add("body", kit.prism(prof, -0.100, 0.100, slot="enamel", bev=0.008, seg=2))
    # the lid seam across the shoulder and the hinge line at the lid's back edge
    seam = c.box(-0.101, 0.101, 0.168, 0.174, 0.058, 0.112, slot="plastic", bev=0.001, seg=1)
    p.add("body", seam.rot("X", 0.57, (0.0, 0.171, 0.085)))
    p.add("body", c.box(-0.100, 0.100, 0.182, 0.188, BACK + 0.006, BACK + 0.020, slot="plastic", bev=0.001, seg=1))
    # vent slots in the left cheek
    for i in range(3):
        z = -0.080 + i * 0.045
        p.add("body", c.box(-0.102, -0.098, 0.060, 0.075, z, z + 0.022, slot="plastic", bev=0.001, seg=1))
    # the front base trim the wedge stands on
    p.add("body", c.box(-0.100, 0.100, 0.010, 0.028, BACK + 0.004, FRONT - 0.004, slot="plastic", bev=0.003))


def lid_window(p):
    # the smoked window in the flat lid; the roll sits under it, its crown showing through as a pale band
    p.add("body", c.box(-0.070, 0.070, 0.189, 0.194, -0.120, 0.040, slot="plastic", bev=0.002, seg=1))
    p.add("body", kit.cyl(0.038, -0.058, 0.058, (0.162, -0.045), "x", 20, slot="paper", bev=0.001))
    # the window's frame screws
    for x in (-0.060, 0.060):
        for z in (-0.105, 0.025):
            p.add("body", kit.cyl(0.005, 0.193, 0.1955, (x, z), "y", 10, slot="metal", bev=0))


def exit_slot(p):
    # the dark exit slot high on the vertical front, and the label strip hanging out of it
    p.add("body", c.box(-0.068, 0.068, 0.108, 0.128, FRONT - 0.012, FRONT - 0.004, slot="plastic", bev=0.002, seg=1))
    p.add("body", c.box(-0.052, 0.052, 0.112, 0.124, FRONT - 0.005, FRONT - 0.003, slot="fabric", bev=0, seg=1))
    p.add("body", c.box(-0.050, 0.050, 0.030, 0.115, FRONT - 0.009, FRONT - 0.006, slot="paper", bev=0.0005, seg=1))
    for y in (0.055, 0.082):
        p.add("body", c.box(-0.050, 0.050, y, y + 0.0025, FRONT - 0.007, FRONT - 0.005, slot="fabric", bev=0, seg=1))
    # the button and status lamp beside the slot, and the cutter bar under it
    p.add("body", kit.cyl(0.011, FRONT - 0.010, FRONT - 0.004, (0.082, 0.118), "z", 12, slot="plastic", bev=0.001))
    p.add("body", kit.cyl(0.006, FRONT - 0.009, FRONT - 0.005, (0.082, 0.093), "z", 10, slot="enamel", bev=0))
    p.add("body", c.box(-0.068, 0.068, 0.098, 0.104, FRONT - 0.008, FRONT - 0.005, slot="metal", bev=0.001, seg=1))


def label_printer():
    p = c.Prop("label_printer", "label_printer")
    casing(p)
    lid_window(p)
    exit_slot(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.50)
    p.anchors["interact"] = (0.0, 0.11, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"label_printer": label_printer}
