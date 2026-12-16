"""The hazard bin (S107 batch 42), not lootable: `hazard_bin`. 0.68 x 0.82 x 0.50 m (handles and pedal set the footprint).

Free standing in the military medical bay: a sturdy rectangular steel clinical-waste bin on a recessed plinth
with corner posts, a hinged lid with a carrying grip, side handles, a foot pedal and its linkage rods at the
front, and a dark hazard band with a blank diamond placard on its front. Square and banded, unlike the round
pedal bin."""
import common as c
from common import kit

W, H, D = 0.68, 0.82, 0.50
HW, BACK, FRONT = W / 2, -D / 2, D / 2
BHW = 0.280                     # the body's half width; the side handles stand proud of it to HW
BODY_F = 0.170                     # the body's front face; the pedal reaches FRONT
BANDS = ((0.060, 0.300), (0.300, 0.460), (0.460, 0.620), (0.620, 0.700))


def body(p):
    # the recessed plinth and feet
    p.add("body", c.box(-0.230, 0.230, 0.020, 0.060, BACK + 0.030, BODY_F - 0.060, slot="plastic", bev=0.004,
                        seg=1))
    for sx in (-1, 1):
        for sz in (-1, 1):
            z = 0.110 if sz > 0 else BACK + 0.060
            p.add("body", c.box(sx * 0.220 - 0.035, sx * 0.220 + 0.035, 0.0, 0.022, z - 0.035, z + 0.035,
                                slot="plastic", bev=0.004, seg=1))
    xs = ((-0.240, -0.080), (-0.080, 0.080), (0.080, 0.240))
    # front and back panels in bands aligned on the hazard band and the label plate
    for z0, z1 in ((BODY_F - 0.022, BODY_F), (BACK, BACK + 0.022)):
        for ya, yb in BANDS:
            for xa, xb in xs:
                p.add("body", c.box(xa, xb, ya, yb, z0, z1, slot="metal", bev=0.001, seg=1))
    # side panels in the same bands
    for s in (-1, 1):
        x0, x1 = sorted((s * 0.240, s * BHW))
        for ya, yb in BANDS:
            p.add("body", c.box(x0, x1, ya, yb, BACK, BODY_F - 0.020, slot="metal", bev=0.001, seg=1))
    # corner posts up all four corners
    for sx in (-1, 1):
        for zz in (BODY_F - 0.045, BACK):
            bx0, bx1 = sorted((sx * (HW - 0.045), sx * HW))
            p.add("body", c.box(bx0, bx1, 0.060, 0.700, zz, zz + 0.045, slot="plastic", bev=0.002, seg=1))
    # the top rim frame and the dark mouth under the lid
    p.add("body", c.box(-0.240, 0.240, 0.672, 0.700, BODY_F - 0.022, BODY_F, slot="plastic", bev=0.001, seg=1))
    p.add("body", c.box(-0.240, 0.240, 0.672, 0.700, BACK, BACK + 0.022, slot="plastic", bev=0.001, seg=1))
    for s in (-1, 1):
        x0, x1 = sorted((s * 0.240, s * BHW))
        p.add("body", c.box(x0, x1, 0.672, 0.700, BACK + 0.022, BODY_F - 0.022, slot="plastic", bev=0.001, seg=1))
    p.add("body", c.box(-0.215, 0.215, 0.690, 0.702, BACK + 0.030, BODY_F - 0.030, slot="fabric", bev=0.001,
                        seg=1))


def lid(p):
    # the lid panel in tiles, its grip handle on two mounts, and the hinge barrel along its back edge
    xs = ((-0.270, -0.135), (-0.135, 0.0), (0.0, 0.135), (0.135, 0.270))
    for xa, xb in xs:
        for z0, z1 in ((BACK, -0.040), (-0.040, 0.080), (0.080, BODY_F + 0.010)):
            p.add("body", c.box(xa, xb, 0.700, 0.742, z0, z1, slot="metal", bev=0.001, seg=1))
    for x in (-0.150, 0.150):
        p.add("body", c.box(x - 0.018, x + 0.018, 0.742, 0.782, -0.055, -0.015, slot="metal", bev=0.002, seg=1))
    p.add("body", kit.cyl(0.016, -0.165, 0.165, (0.765, -0.035), "x", 12, slot="plastic", bev=0.002))
    p.add("body", kit.cyl(0.019, -0.070, 0.070, (0.765, -0.035), "x", 12, slot="fabric", bev=0.001))
    p.add("body", kit.cyl(0.013, -0.200, 0.200, (0.715, BACK + 0.012), "x", 12, slot="metal", bev=0.001))
    for x in (-0.160, 0.160):
        p.add("body", c.box(x - 0.025, x + 0.025, 0.700, 0.735, BACK, BACK + 0.030, slot="plastic", bev=0.001,
                            seg=1))


def fittings(p):
    # the hazard band around the upper front and sides (back left plain), in tiles split at the placard
    for xa, xb in ((-0.240, -0.085), (-0.085, 0.085), (0.085, 0.240)):
        p.add("body", c.box(xa, xb, 0.520, 0.620, BODY_F - 0.001, BODY_F + 0.008, slot="fabric", bev=0.001,
                            seg=1))
    for s in (-1, 1):
        x0, x1 = sorted((s * BHW - 0.001, s * BHW + 0.008)) if s > 0 else sorted((s * BHW - 0.008, s * BHW + 0.001))
        p.add("body", c.box(x0, x1, 0.520, 0.620, BACK + 0.040, BODY_F - 0.040, slot="fabric", bev=0.001, seg=1))
    # the blank diamond placard on the front, an enamel diamond on a dark one
    for size, lift, slot in ((0.150, BODY_F + 0.008, "plastic"), (0.118, BODY_F + 0.016, "enamel")):
        dia = c.box(-size / 2, size / 2, 0.570 - size / 2, 0.570 + size / 2, lift, lift + 0.006, slot=slot, bev=0.001,
                    seg=1)
        p.add("body", dia.rot("Z", 0.785398, (0.0, 0.570, lift)))
    # the label plate low on the front, two ruled lines where writing would be (none, deliberately)
    xs = ((-0.140, -0.047), (-0.047, 0.047), (0.047, 0.140))
    for xa, xb in xs:
        p.add("body", c.box(xa, xb, 0.320, 0.400, BODY_F - 0.001, BODY_F + 0.004, slot="enamel", bev=0.001, seg=1))
    for y in (0.345, 0.368):
        p.add("body", c.box(-0.105, 0.070, y, y + 0.006, BODY_F + 0.004, BODY_F + 0.006, slot="fabric", bev=0))
    # side carry handles: mounts and a bar standing off each side panel
    for s in (-1, 1):
        for z in (-0.120, 0.060):
            x0, x1 = sorted((s * BHW, s * (BHW + 0.030)))
            p.add("body", c.box(x0, x1, 0.430, 0.465, z - 0.018, z + 0.018, slot="metal", bev=0.001, seg=1))
        p.add("body", c.tube([(s * (BHW + 0.028), 0.448, -0.120), (s * (BHW + 0.045), 0.448, -0.030),
                              (s * (BHW + 0.028), 0.448, 0.060)], 0.011, 8, closed=False, slot="metal"))
    # the foot pedal at the front and its two linkage rods up the body's front corners
    p.add("body", c.box(-0.085, 0.085, 0.020, 0.045, BODY_F - 0.010, FRONT - 0.030, slot="metal", bev=0.003, seg=1))
    p.add("body", kit.plan([(-0.075, FRONT - 0.085), (0.075, FRONT - 0.085), (0.065, FRONT, 0.010),
                            (-0.065, FRONT, 0.010)], 0.045, 0.072, slot="metal", bev=0.003, seg=2))
    for i in range(3):
        z = FRONT - 0.070 + i * 0.024
        p.add("body", c.box(-0.050, 0.050, 0.072, 0.077, z, z + 0.010, slot="plastic", bev=0.001, seg=1))
    for sx in (-1, 1):
        p.add("body", c.box(sx * 0.190 - 0.009, sx * 0.190 + 0.009, 0.050, 0.670, BODY_F + 0.004, BODY_F + 0.016,
                            slot="metal", bev=0.001, seg=1))


def hazard_bin():
    p = c.Prop("hazard_bin", "hazard_bin")
    body(p)
    lid(p)
    fittings(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.50)
    p.anchors["interact"] = (0.0, 0.74, BODY_F)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"hazard_bin": hazard_bin}
