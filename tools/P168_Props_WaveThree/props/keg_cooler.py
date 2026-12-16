"""The keg cooler (S107 batch 58), not lootable: `keg_cooler`. 0.62 x 1.25 x 0.72 m.

A draft-beer kegerator for the burger bar's cold room, against the wall: a stainless cabinet on four feet with a
solid front door (a tall bar handle, a gasket seam), vent slots at the foot, a top with the tower column carrying two
brass-grey taps with tall tap handles, and a drip tray with a grate in front of the tower."""
import common as c
from common import kit

W, H, D = 0.62, 1.25, 0.72
HW, BACK, FRONT = W / 2, -D / 2, D / 2
TOPY = 0.90


def cabinet(p):
    for x in (-0.25, 0.25):
        for z in (-0.28, 0.28):
            p.add("body", kit.cyl(0.026, 0.0, 0.08, (x, z), "y", 10, slot="plastic", bev=0))
    p.add("body", c.box(-HW, HW, 0.08, TOPY, BACK, FRONT - 0.030, slot="metal", bev=0.006))
    # the door, with its seam round it and a tall bar handle on stand-offs
    p.add("body", c.box(-HW + 0.02, HW - 0.02, 0.20, TOPY - 0.04, FRONT - 0.030, FRONT - 0.008, slot="metal", bev=0.006))
    for xa, xb, ya, yb in ((-HW + 0.016, -HW + 0.024, 0.196, TOPY - 0.036), (HW - 0.024, HW - 0.016, 0.196, TOPY - 0.036),
                           (-HW + 0.024, HW - 0.024, 0.196, 0.204), (-HW + 0.024, HW - 0.024, TOPY - 0.044, TOPY - 0.036)):
        p.add("body", c.box(xa, xb, ya, yb, FRONT - 0.031, FRONT - 0.020, slot="plastic", bev=0, seg=1))
    p.add("body", kit.cyl(0.011, 0.38, 0.80, (HW - 0.065, FRONT - 0.012), "y", 8, slot="metal", bev=0))
    for y in (0.40, 0.78):
        p.add("body", c.box(HW - 0.071, HW - 0.059, y - 0.006, y + 0.006, FRONT - 0.008, FRONT - 0.004, slot="metal",
                            bev=0, seg=1))
    # the vent slots in the kick panel
    for i in range(8):
        x = -0.20 + i * 0.057
        p.add("body", c.box(x - 0.012, x + 0.012, 0.115, 0.165, FRONT - 0.031, FRONT - 0.028, slot="plastic", bev=0,
                            seg=1))


def tower(p):
    p.add("body", c.box(-HW, HW, TOPY, TOPY + 0.025, BACK, FRONT - 0.030, slot="metal", bev=0.004))
    tx, tz = 0.0, -0.05
    # the tower: a flat-faced column that flares to the foot
    p.add("body", kit.lathe([(TOPY + 0.025, 0.075), (TOPY + 0.045, 0.062), (TOPY + 0.22, 0.045), (TOPY + 0.255, 0.050),
                             (TOPY + 0.275, 0.040), (TOPY + 0.285, 0.0)], (tx, 0.0, tz), "y", 18, slot="metal", bev=0))
    # two taps pointing forward and down, each with a handle standing on top
    for x, hslot in ((-0.045, "plastic"), (0.045, "enamel")):
        p.add("body", kit.cyl(0.011, tz + 0.03, tz + 0.115, (x, TOPY + 0.17), "z", 8, slot="metal", bev=0))
        p.add("body", kit.cyl(0.0085, tz + 0.115, tz + 0.150, (x, TOPY + 0.163), "z", 8, slot="metal", bev=0))
        p.add("body", kit.lathe([(TOPY + 0.205, 0.010), (TOPY + 0.215, 0.012), (TOPY + 0.265, 0.020),
                                 (TOPY + 0.330, 0.017), (TOPY + 0.345, 0.0)], (x, 0.0, tz + 0.02), "y", 8, slot=hslot,
                                bev=0))
    # the drip tray with a grate in front of the tower
    p.add("body", c.box(-0.12, 0.12, TOPY + 0.025, TOPY + 0.045, 0.08, 0.28, slot="metal", bev=0.003))
    p.add("body", c.box(-0.10, 0.10, TOPY + 0.045, TOPY + 0.050, 0.10, 0.26, slot="plastic", bev=0.001, seg=1))
    for i in range(7):
        z = 0.115 + i * 0.022
        p.add("body", c.box(-0.10, 0.10, TOPY + 0.050, TOPY + 0.056, z - 0.004, z + 0.004, slot="metal", bev=0, seg=1))


def keg_cooler():
    p = c.Prop("keg_cooler", "keg_cooler")
    cabinet(p)
    tower(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.7)
    p.anchors["interact"] = (0.0, 1.0, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"keg_cooler": keg_cooler}
