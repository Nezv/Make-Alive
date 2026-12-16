"""The lectern (S107 batch 51), not lootable: `lectern`. 0.64 x 1.32 x 0.52 m.

Free standing in a police briefing room, the speaker behind it facing +z: four splayed legs with foot pads,
a low book shelf and a narrow spine between them, cheek gussets under a steeply sloped reading top with a
raised lip along its front edge and wing lips at the sides, a sheet of paper on the slope and a closed book
on the shelf below. The open legs and steeper top set it apart from the solid tapered `podium`."""
import math

import common as c
from common import kit

W, H, D = 0.64, 1.32, 0.52
HW, BACK, FRONT = W / 2, -D / 2, D / 2
SLOPE = math.radians(38)
CY, CZ = 1.140, -0.010                       # the reading top's centre


def legs(p):
    front = [(0.210, 0.020), (0.245, 0.020), (0.105, 1.020), (0.065, 1.020)]
    back = [(-0.245, 0.020), (-0.210, 0.020), (-0.065, 1.020), (-0.105, 1.020)]
    for sx in (-1, 1):
        x0, x1 = sorted((sx * 0.230, sx * 0.270))
        p.add("body", kit.prism(front, x0, x1, slot="wood", bev=0.003, seg=1))
        p.add("body", kit.prism(back, x0, x1, slot="wood", bev=0.003, seg=1))
        for z0, z1 in ((0.165, 0.255), (-0.255, -0.165)):
            p.add("body", c.box(x0 - 0.004, x1 + 0.004, 0.0, 0.022, z0, z1, slot="plastic", bev=0.003, seg=1))
    # side stretchers at shelf height and the narrow spine up the middle
    for sx in (-1, 1):
        x0, x1 = sorted((sx * 0.245, sx * 0.270))
        p.add("body", c.box(x0, x1, 0.315, 0.350, -0.190, 0.190, slot="wood", bev=0.002, seg=1))
    p.add("body", c.box(-0.055, 0.055, 0.330, 1.030, -0.075, 0.035, slot="wood", bev=0.003, seg=1))
    # the book shelf on the stretchers
    p.add("body", c.box(-0.265, 0.265, 0.350, 0.368, -0.185, 0.185, slot="wood", bev=0.003, seg=1))


def shelf_book(p):
    y = 0.368
    p.add("body", c.box(-0.150, 0.010, y, y + 0.038, -0.075, 0.115, slot="fabric", bev=0.002, seg=1))
    p.add("body", c.box(-0.142, 0.002, y + 0.004, y + 0.034, -0.067, 0.107, slot="paper", bev=0.001, seg=1))
    p.add("body", c.box(-0.150, -0.138, y, y + 0.038, -0.075, 0.115, slot="plastic", bev=0.001, seg=1))
    # a second, smaller book beside it
    p.add("body", c.box(0.070, 0.190, y, y + 0.028, -0.060, 0.090, slot="plastic", bev=0.002, seg=1))
    p.add("body", c.box(0.078, 0.182, y + 0.003, y + 0.025, -0.052, 0.082, slot="paper", bev=0.001, seg=1))


def reading_top(p):
    # cheek gussets under the slope at both sides of the spine
    prof = [(0.170, 0.960), (-0.210, 1.260), (-0.210, 0.920), (0.090, 0.920)]
    for sx in (-1, 1):
        x0, x1 = sorted((sx * 0.200, sx * 0.240))
        p.add("body", kit.prism(prof, x0, x1, slot="wood", bev=0.002, seg=1))
    for i in range(3):
        x = -HW + i * (W / 3)
        slab = c.box(x, x + W / 3 - 0.003, CY - 0.016, CY + 0.016, CZ - 0.230, CZ + 0.230, slot="wood",
                     bev=0.002, seg=1)
        p.add("body", slab.rot("X", SLOPE, (0.0, CY, CZ)))
    field = c.box(-0.270, 0.270, CY + 0.014, CY + 0.020, CZ - 0.185, CZ + 0.165, slot="enamel", bev=0.001, seg=1)
    p.add("body", field.rot("X", SLOPE, (0.0, CY, CZ)))
    # the raised lip along the lower front edge, and the wing lips up both sides
    lip = c.box(-HW, HW, CY + 0.006, CY + 0.048, CZ + 0.205, CZ + 0.235, slot="wood", bev=0.002, seg=1)
    p.add("body", lip.rot("X", SLOPE, (0.0, CY, CZ)))
    for sx in (-1, 1):
        x0, x1 = sorted((sx * 0.288, sx * HW))
        wing = c.box(x0, x1, CY - 0.010, CY + 0.046, CZ - 0.225, CZ + 0.205, slot="wood", bev=0.002, seg=1)
        p.add("body", wing.rot("X", SLOPE, (0.0, CY, CZ)))
    # the sheet left on the slope, ruled lines showing
    sheet = c.box(-0.140, 0.140, CY + 0.020, CY + 0.023, CZ - 0.110, CZ + 0.140, slot="paper", bev=0.0005, seg=1)
    p.add("body", sheet.rot("X", SLOPE, (0.0, CY, CZ)))
    for i in range(5):
        z = CZ - 0.070 + i * 0.042
        line = c.box(-0.100, 0.070 - 0.012 * i, CY + 0.023, CY + 0.025, z, z + 0.007, slot="fabric", bev=0, seg=1)
        p.add("body", line.rot("X", SLOPE, (0.0, CY, CZ)))


def lectern():
    p = c.Prop("lectern", "lectern")
    legs(p)
    shelf_book(p)
    reading_top(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.45)
    p.anchors["interact"] = (0.0, 1.05, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"lectern": lectern}
