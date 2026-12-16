"""The walk-in cooler door (S107 batch 60), not lootable: `walk_in_cooler_door`. 1.10 x 2.15 x 0.20 m.

A door set in an insulated panel wall at a shop's back: two white cam-lock insulated wall panels either side and a
header, a door leaf in a steel frame with a rubber gasket line, a tall steel pull handle with a safety-release plate and
a padlock hasp, three heavy cam-rise hinges, a stainless kick plate, a small viewing window high on the leaf and a
door-closer arm over the head. Stands on the floor, flat backed."""
import common as c
from common import kit

W, H, D = 1.10, 2.15, 0.20
HW, BACK, FRONT = W / 2, -D / 2, D / 2
ZP = 0.020                  # the panels' face
LX0, LX1 = -0.280, 0.280    # the leaf (hinged on the right: x1)
LY0, LY1 = 0.030, 2.000


def walk_in_cooler_door():
    p = c.Prop("walk_in_cooler_door", "walk_in_cooler_door")
    # the wall: left panel, right panel, header, with cam-lock seams
    p.add("body", c.box(-HW, LX0 - 0.060, 0.0, H, BACK, ZP, slot="enamel", bev=0.003, seg=1))
    p.add("body", c.box(LX1 + 0.060, HW, 0.0, H, BACK, ZP, slot="enamel", bev=0.003, seg=1))
    p.add("body", c.box(LX0 - 0.060, LX1 + 0.060, 2.030, H, BACK, ZP, slot="enamel", bev=0.003, seg=1))
    p.add("body", c.box(LX0 - 0.060, LX1 + 0.060, 0.0, 0.030, BACK, ZP, slot="metal", bev=0.003, seg=1))
    for y in (0.700, 1.400):
        for xa, xb in ((-HW, LX0 - 0.060), (LX1 + 0.060, HW)):
            p.add("body", c.box(xa, xb, y - 0.002, y + 0.002, ZP, ZP + 0.0012, slot="plastic", bev=0, seg=1))
    for x in (-0.50, 0.50):
        p.add("body", kit.cyl(0.010, ZP, ZP + 0.0015, (x, 0.5), "z", 10, slot="metal", bev=0))
        p.add("body", kit.cyl(0.010, ZP, ZP + 0.0015, (x, 1.3), "z", 10, slot="metal", bev=0))
    # steel door frame round the opening
    p.add("body", c.frame_loft(LX0 - 0.060, LX1 + 0.060, 0.0, 2.030, [(0.0, ZP), (0.0, ZP + 0.014), (0.060, ZP + 0.014), (0.060, ZP)],
                               slot="metal", bev=0.001))
    p.add("body", c.frame_loft(LX0 - 0.012, LX1 + 0.012, LY0 - 0.012, LY1 + 0.012, [(0.0, ZP + 0.004), (0.0, ZP + 0.018), (0.012, ZP + 0.018),
                                                                                    (0.012, ZP + 0.004)], slot="plastic", bev=0))
    # the door leaf: a slab with a pressed panel and a window
    zb, zf = ZP + 0.004, 0.040
    p.add("door", c.box(LX0, LX1, LY0, LY1, zb, zf, slot="enamel", bev=0.004, seg=2))
    p.add("door", c.frame_loft(LX0 + 0.035, LX1 - 0.035, 0.40, 1.60, [(0.0, zf), (0.0, zf + 0.0035), (0.014, zf + 0.0035), (0.016, zf)],
                               slot="enamel", bev=0.0008))
    p.add("door", c.box(LX0 + 0.075, LX1 - 0.075, 1.660, 1.860, zf, zf + 0.012, slot="metal", bev=0.003, seg=1))
    p.add("door", c.box(LX0 + 0.100, LX1 - 0.100, 1.685, 1.835, zf + 0.012, zf + 0.0135, slot="plastic", bev=0.001, seg=1))
    # kick plate
    p.add("door", c.box(LX0 + 0.004, LX1 - 0.004, LY0, 0.280, zf, zf + 0.0035, slot="metal", bev=0.002, seg=1))
    # long pull handle and safety release plate, left side
    hx = LX0 + 0.050
    for y in (0.95, 1.40):
        p.add("door", c.box(hx - 0.012, hx + 0.012, y - 0.012, y + 0.012, zf, zf + 0.040, slot="metal", bev=0.003, seg=1))
    p.add("door", kit.cyl(0.014, 0.88, 1.47, (hx, zf + 0.040), "y", 12, slot="metal", bev=0.001))
    p.add("door", c.box(hx - 0.030, hx + 0.030, 1.030, 1.250, zf, zf + 0.0025, slot="metal", bev=0.002, seg=1))
    p.add("door", c.box(hx - 0.030, hx + 0.030, 1.000, 1.030, zf, zf + 0.012, slot="plastic", bev=0.003, seg=1))
    p.add("door", c.box(hx + 0.030, hx + 0.080, 1.100, 1.150, zf, zf + 0.020, slot="metal", bev=0.002, seg=1))
    # hasp
    p.add("door", c.box(hx + 0.080, hx + 0.100, 1.080, 1.170, zf, zf + 0.004, slot="metal", bev=0.001, seg=1))
    # three heavy hinges on the right edge (leaf side plate and frame side plate)
    for y in (0.30, 1.00, 1.70):
        p.add("body", c.box(LX1 + 0.004, LX1 + 0.050, y - 0.060, y + 0.060, zf - 0.002, zf + 0.020, slot="metal", bev=0.003, seg=1))
        p.add("body", kit.cyl(0.014, y - 0.065, y + 0.065, (LX1 + 0.025, zf + 0.020), "y", 12, slot="metal", bev=0.0008))
    # closer on the header
    p.add("body", c.box(LX0 + 0.20, LX1 - 0.10, 2.040, 2.085, ZP + 0.014, ZP + 0.045, slot="metal", bev=0.004, seg=1))
    p.add("body", kit.sweep([(ZP + 0.040, 2.060), (ZP + 0.066, 2.040), (zf + 0.012, 1.960)], 0.016, 0.012, x=LX1 - 0.06, round_=True,
                            n=6, slot="metal", bev=0))
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.8)
    p.anchors["interact"] = (-0.23, 1.15, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"walk_in_cooler_door": walk_in_cooler_door}
