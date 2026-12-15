"""The vault door (S107 batch 45), not lootable: `vault_door`. 1.70 x 2.15 x 0.58 m.

Against the wall of the military weapons vault, flat backed: a massive
rectangular steel frame on a dark kick threshold carrying a thick round door
disc on three external hinge barrels at its right edge, concentric trim
rings on its face, a combination dial high on the disc and a five-spoke
spanning wheel on its hub. The round disc and wheel keep it apart from the
rectangular doors of the `safe` and `gun_safe`."""
import math

import common as c
from common import kit

W, H, D = 1.70, 2.15, 0.58
HW, BACK, FRONT = W / 2, -D / 2, D / 2
CY = 1.130                        # the disc's centre height
R = 0.800
FRAME_F = 0.120                   # the frame border's front face
DISC_F = 0.190                    # the disc's front face


def frame(p):
    # the back slab in vertical steel plates, seams at the plate edges
    for i in range(4):
        x = -HW + i * (W / 4)
        p.add("body", c.box(x, x + W / 4, 0.0, H, BACK, -0.080, slot="metal", bev=0.002, seg=1))
    # the raised border round the disc: stiles and rails standing proud of the slab
    for s in (-1, 1):
        x0, x1 = sorted((s * 0.680, s * HW))
        p.add("body", c.box(x0, x1, 0.0, H, -0.080, FRAME_F, slot="metal", bev=0.004, seg=1))
    for ya, yb in ((0.0, 0.330), (1.930, H)):
        p.add("body", c.box(-0.680, 0.680, ya, yb, -0.080, FRAME_F, slot="metal", bev=0.004, seg=1))
    # bolt heads round the border's face
    for x in (-0.760, -0.380, 0.0, 0.380, 0.760):
        for y in (0.120, H - 0.120):
            p.add("body", kit.cyl(0.020, FRAME_F, FRAME_F + 0.018, (x, y), "z", 12, slot="plastic", bev=0.001))
    for y in (0.420, 0.840, 1.260, 1.680):
        for sx in (-1, 1):
            p.add("body", kit.cyl(0.020, FRAME_F, FRAME_F + 0.018, (sx * 0.765, y), "z", 12, slot="plastic",
                                  bev=0.001))
    # a blank maker's plate at the top centre of the border
    p.add("body", c.box(-0.180, 0.180, H - 0.165, H - 0.060, FRAME_F, FRAME_F + 0.006, slot="enamel",
                        bev=0.001, seg=1))
    # the dark kick threshold along the foot
    p.add("body", c.box(-HW, HW, 0.0, 0.085, BACK + 0.020, 0.180, slot="plastic", bev=0.004, seg=1))
    # massive hinge blocks on the frame's right face, each with its barrel on the disc's edge line
    for y in (0.550, CY, 1.710):
        p.add("body", c.box(0.680, HW, y - 0.100, y + 0.100, -0.020, FRAME_F, slot="metal", bev=0.004, seg=1))
        p.add("body", kit.cyl(0.055, y - 0.110, y + 0.110, (0.790, 0.150), "y", 16, slot="plastic", bev=0.002))
        p.add("body", kit.cyl(0.022, y - 0.125, y + 0.125, (0.790, 0.150), "y", 12, slot="metal", bev=0.001))


def disc(p):
    # the thick round door: a lathe from its back centre out to the rim and across the flat face
    prof = [( -0.060, 0.0), (-0.060, 0.600), (-0.020, 0.740), (0.055, R), (0.135, R),
            (0.175, 0.760), (DISC_F, 0.650), (DISC_F, 0.0)]
    p.add("body", kit.lathe(prof, (0.0, CY, 0.0), "z", 36, slot="metal", bev=0))
    # concentric trim rings standing on the face, and bolt heads on the outer ring
    for r, tube_r, slot in ((0.580, 0.013, "plastic"), (0.300, 0.011, "plastic")):
        pts = [(r * math.cos(2 * math.pi * i / 28), CY + r * math.sin(2 * math.pi * i / 28), DISC_F + 0.004)
               for i in range(28)]
        p.add("body", c.tube(pts, tube_r, 8, closed=True, slot=slot))
    for i in range(12):
        a = 2 * math.pi * i / 12 + 0.13
        x, y = 0.690 * math.cos(a), CY + 0.690 * math.sin(a)
        p.add("body", kit.cyl(0.021, DISC_F - 0.004, DISC_F + 0.016, (x, y), "z", 10, slot="plastic",
                              bev=0.001))
    # hinge arms from the barrels to the disc's right edge, bolts standing out of the disc's back
    for y in (0.550, CY, 1.710):
        p.add("body", c.box(0.600, 0.820, y - 0.045, y + 0.045, 0.120, 0.165, slot="metal", bev=0.003, seg=1))
    for y in (0.480, CY, 1.780):
        p.add("body", kit.cyl(0.016, -0.050, -0.020, (-0.680, y), "z", 10, slot="metal", bev=0.001))


def wheel_and_dial(p):
    # the combination dial, high right on the disc, with tick marks round its face
    dx, dy = 0.430, CY + 0.420
    p.add("body", kit.cyl(0.075, DISC_F - 0.004, DISC_F + 0.035, (dx, dy), "z", 20, slot="plastic", bev=0.002))
    p.add("body", kit.cyl(0.055, DISC_F + 0.033, DISC_F + 0.043, (dx, dy), "z", 20, slot="metal", bev=0.001))
    p.add("body", kit.cyl(0.016, DISC_F + 0.041, DISC_F + 0.053, (dx, dy), "z", 12, slot="enamel", bev=0.001))
    for a in (0.0, math.radians(120), math.radians(240)):
        tick = c.box(dx - 0.004, dx + 0.004, dy + 0.038, dy + 0.052, DISC_F + 0.043, DISC_F + 0.046,
                     slot="plastic", bev=0)
        p.add("body", tick.rot("Z", a, (dx, dy, DISC_F + 0.044)))
    # the hub and spanning wheel on the disc's centre
    p.add("body", kit.cyl(0.110, DISC_F - 0.004, 0.235, (0.0, CY), "z", 20, slot="plastic", bev=0.003))
    wz = 0.265
    rim = [(0.340 * math.cos(2 * math.pi * i / 24), CY + 0.340 * math.sin(2 * math.pi * i / 24), wz)
           for i in range(24)]
    p.add("body", c.tube(rim, 0.019, 10, closed=True, slot="metal"))
    for a in (0.0, math.radians(72), math.radians(144), math.radians(216), math.radians(288)):
        spoke = kit.cyl(0.014, CY, CY + 0.340, (0.0, wz), "y", 8, slot="metal", bev=0)
        p.add("body", spoke.rot("Z", a, (0.0, CY, wz)))
    p.add("body", kit.cyl(0.045, 0.230, 0.285, (0.0, CY), "z", 16, slot="metal", bev=0.002))
    # grip knobs at four points of the rim
    for a in (math.radians(45), math.radians(135), math.radians(225), math.radians(315)):
        x, y = 0.340 * math.cos(a), CY + 0.340 * math.sin(a)
        p.add("body", kit.lathe([(wz - 0.016, 0.0), (wz - 0.010, 0.017), (wz + 0.010, 0.017), (wz + 0.016, 0.0)],
                                (x, y, 0), "z", 12, slot="plastic", bev=0))


def vault_door():
    p = c.Prop("vault_door", "vault_door")
    frame(p)
    disc(p)
    wheel_and_dial(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.55)
    p.anchors["interact"] = (0.0, CY, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"vault_door": vault_door}
