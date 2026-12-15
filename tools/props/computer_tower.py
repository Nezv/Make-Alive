"""The computer tower (S107 batch 46), not lootable: `computer_tower`. 0.23 x 0.46 x 0.48 m.

Standing on the floor under or beside the desks in the school computer room: a narrow upright ATX case,
its front (+z) end a bezel with two drive-bay slots, a power button and LED, USB and audio ports and a low
vent grille; a seamed side panel (+x) with a vent fan grille of concentric rings low down; a plain top with
a rear vent strip and small feet. Narrow, tall and deep with a detailed front end, not a fridge or a bin."""
import math

import common as c
from common import kit

W, H, D = 0.23, 0.462, 0.477
HW, BACK, FRONT = 0.100, -0.230, 0.230     # the shell; the col (hence size_m) carries the proud details
BODY_Y0, BODY_Y1 = 0.020, 0.445


def case(p):
    # the shell in matching front/back tile strips so the big side faces shade evenly
    ys = (0.020, 0.150, 0.280, 0.400, 0.445)
    zs = (-0.230, 0.230)
    for j in range(4):
        p.add("body", c.box(-HW, HW, ys[j], ys[j + 1], zs[0], zs[1], slot="plastic", bev=0.002, seg=1))
    # top panel with its bevel (top face at 0.460, vent strips standing 2 mm proud of it, never coplanar
    # with it), and four stub feet
    p.add("body", c.box(-0.098, 0.098, BODY_Y1, 0.460, -0.215, 0.215, slot="plastic", bev=0.004, seg=1))
    for i in range(5):
        z = -0.190 + i * 0.028
        p.add("body", c.box(-0.070, 0.070, 0.458, H, z - 0.008, z + 0.008, slot="fabric",
                            bev=0, seg=1))
    for sx in (-1, 1):
        for sz in (-1, 1):
            p.add("body", c.box(sx * 0.085 - 0.012, sx * 0.085 + 0.012, 0.0, BODY_Y0,
                                sz * 0.180 - 0.020, sz * 0.180 + 0.020, slot="fabric", bev=0.002, seg=1))


def front(p):
    # the front bezel panel, standing proud of the shell's front end
    xs = (-0.092, -0.030, 0.030, 0.092)
    ys = (0.030, 0.160, 0.290, 0.435)
    for i in range(3):
        for j in range(3):
            p.add("body", c.box(xs[i], xs[i + 1], ys[j], ys[j + 1], 0.215, FRONT + 0.002, slot="enamel",
                                bev=0.001, seg=1))
    # two drive-bay slot doors near the top, with their seam lines (front faces respaced 2 mm+ apart
    # so the build's coplanar separation leaves the stack alone: tiles 0.232, seams 0.234, doors 0.236)
    for y in (0.345, 0.395):
        p.add("body", c.box(-0.068, 0.068, y, y + 0.036, 0.228, 0.236, slot="plastic", bev=0.0015, seg=1))
        p.add("body", c.box(-0.068, 0.068, y + 0.038, y + 0.041, 0.228, 0.234, slot="fabric",
                            bev=0, seg=1))
    # power button and LED, USB/audio ports in a dark strip below the bays
    p.add("body", kit.cyl(0.013, FRONT, FRONT + 0.008, (-0.048, 0.305), "z", 16, slot="plastic", bev=0.001))
    p.add("body", kit.cyl(0.004, FRONT, FRONT + 0.004, (0.055, 0.305), "z", 10, slot="enamel", bev=0))
    p.add("body", c.box(-0.070, 0.070, 0.262, 0.282, 0.228, 0.2355, slot="fabric", bev=0.001, seg=1))
    for x in (-0.045, -0.015):
        p.add("body", c.box(x - 0.009, x + 0.009, 0.267, 0.277, 0.228, 0.238, slot="plastic",
                            bev=0.0005, seg=1))
    for x in (0.030, 0.055):
        p.add("body", kit.cyl(0.006, 0.230, 0.238, (x, 0.272), "z", 10, slot="plastic", bev=0))
    # the low intake grille: vertical slots standing proud of the bezel
    for i in range(5):
        x = -0.056 + i * 0.028
        p.add("body", c.box(x - 0.007, x + 0.007, 0.050, 0.190, FRONT, FRONT + 0.004, slot="fabric",
                            bev=0.001, seg=1))


def side(p):
    # the +x side panel: a seam frame and a circular fan vent low down, rings standing proud of the face
    p.add("body", c.box(HW - 0.001, HW + 0.001, 0.045, 0.420, -0.200, 0.200, slot="plastic", bev=0, seg=1))
    # panel seam inset lines
    for z in (-0.195, 0.195):
        p.add("body", c.box(HW + 0.001, HW + 0.003, 0.055, 0.410, z - 0.002, z + 0.002, slot="fabric",
                            bev=0, seg=1))
    for y in (0.055, 0.410):
        p.add("body", c.box(HW + 0.001, HW + 0.003, y - 0.002, y + 0.002, -0.195, 0.195, slot="fabric",
                            bev=0, seg=1))
    # fan vent: dark disc, three concentric rings and spokes, on the side face
    cy, cz = 0.170, -0.020
    p.add("body", kit.cyl(0.082, HW, HW + 0.004, (cy, cz), "x", 24, slot="fabric", bev=0))
    for r in (0.070, 0.048, 0.026):
        ring = [(HW + 0.005, cy + r * math.cos(2 * math.pi * i / 20), cz + r * math.sin(2 * math.pi * i / 20))
                for i in range(20)]
        p.add("body", c.tube(ring, 0.0035, 6, closed=True, slot="plastic"))
    for a in (0.0, 1.05, 2.10):
        pts = [(HW + 0.005, cy + 0.020 * math.cos(a), cz + 0.020 * math.sin(a)),
               (HW + 0.005, cy + 0.075 * math.cos(a), cz + 0.075 * math.sin(a))]
        p.add("body", c.tube(pts, 0.003, 6, closed=False, slot="plastic"))
    # rear panel details on the back face: a vent grille of horizontal slots and a power socket block
    for i in range(6):
        y = 0.300 + i * 0.022
        p.add("body", c.box(-0.070, 0.070, y, y + 0.010, BACK - 0.002, BACK + 0.004, slot="fabric",
                            bev=0, seg=1))
    p.add("body", c.box(-0.055, 0.055, 0.055, 0.115, BACK - 0.005, BACK + 0.001, slot="plastic", bev=0.002,
                        seg=1))


def computer_tower():
    p = c.Prop("computer_tower", "computer_tower")
    case(p)
    front(p)
    side(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.45)
    p.anchors["interact"] = (HW, 0.25, 0.0)
    p.col = [(-W / 2, W / 2, 0.0, H, BACK - 0.005, FRONT + 0.012)]
    return p


BUILDERS = {"computer_tower": computer_tower}
