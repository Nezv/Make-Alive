"""The toilet paper holder (S107 batch 49), not lootable: `toilet_paper_holder`. 0.18 x 0.16 x 0.15 m.

It hangs on a toilet wall, flat backed, so the origin is at its own bottom and the room lifts it: a steel
back plate in tiles, two side arms carrying a spindle between them, a full paper roll on the spindle and
one sheet hanging down its front. The roll on a spindle, not the `towel_dispenser` box or the soap tank."""
import common as c
from common import kit

W, H, D = 0.18, 0.16, 0.15
HW, BACK, FRONT = W / 2, -D / 2, D / 2
ROLL_Y, ROLL_Z, ROLL_R = 0.088, 0.012, 0.055


def back_plate(p):
    for i in range(3):
        x = -0.078 + i * 0.156 / 3
        p.add("body", c.box(x, x + 0.156 / 3 - 0.002, 0.018, 0.142, BACK, BACK + 0.012, slot="metal",
                            bev=0.0015, seg=1))
    for x in (-0.058, 0.058):
        for y in (0.038, 0.122):
            p.add("body", kit.cyl(0.0055, BACK + 0.010, BACK + 0.016, (x, y), "z", 10, slot="plastic", bev=0))
    # the side arms: tapered cheeks running forward from the plate to the spindle hub
    for s in (-1, 1):
        x0, x1 = sorted((s * 0.066, s * 0.078))
        prof = [(BACK + 0.010, 0.034), (0.044, 0.058), (0.044, 0.102), (BACK + 0.010, 0.120)]
        p.add("body", kit.prism(prof, x0, x1, slot="metal", bev=0.002, seg=1))
        p.add("body", kit.cyl(0.011, x0 - 0.002 if s < 0 else x1 + 0.002, x1 if s < 0 else x0,
                              (ROLL_Y, ROLL_Z), "x", 12, slot="plastic", bev=0.001))


def roll(p):
    # the spindle through the roll, with its end caps outside the cheeks
    p.add("body", kit.cyl(0.006, -0.084, 0.084, (ROLL_Y, ROLL_Z), "x", 10, slot="metal", bev=0))
    for s in (-1, 1):
        xa, xb = sorted((s * 0.078, s * 0.086))
        p.add("body", kit.cyl(0.012, xa, xb, (ROLL_Y, ROLL_Z), "x", 12, slot="metal", bev=0.001))
    # the roll itself in three bands along the spindle, its tube ends just proud of the bands
    for i in range(3):
        x = -0.052 + i * 0.104 / 3
        p.add("body", kit.cyl(ROLL_R, x, x + 0.104 / 3 - 0.0015, (ROLL_Y, ROLL_Z), "x", 24, slot="paper",
                              bev=0.001))
    for s in (-1, 1):
        xa, xb = sorted((s * 0.047, s * 0.053))
        p.add("body", kit.cyl(0.021, xa, xb, (ROLL_Y, ROLL_Z), "x", 14, slot="wood", bev=0))


def sheet(p):
    # one sheet hanging from the front of the roll: tiles two across and three down, the bottom row
    # curling a little forward
    zf = ROLL_Z + ROLL_R + 0.001
    for j, (y0, y1) in enumerate(((0.0, 0.028), (0.030, 0.060), (0.062, 0.092))):
        for i in range(2):
            x = -0.050 + i * 0.050
            tile = c.box(x, x + 0.048, y0, y1, zf - 0.002, zf, slot="paper", bev=0, seg=1)
            if j == 0:
                tile.rot("X", -0.20, (x + 0.024, y1, zf - 0.001))
            p.add("body", tile)


def toilet_paper_holder():
    p = c.Prop("toilet_paper_holder", "toilet_paper_holder")
    back_plate(p)
    roll(p)
    sheet(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.40)
    p.anchors["interact"] = (0.0, 0.08, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"toilet_paper_holder": toilet_paper_holder}
