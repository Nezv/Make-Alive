"""The morgue tray (S107 batch 36), not lootable: `morgue_tray`. 2.10 x 0.16 x 0.70 m.

The shallow stainless tray that slides into the cold-storage rack and rides on the body trolley, so the
origin is at the tray's own underside and the room sets it on the rack or trolley it belongs to (the same
stance as the wall-hung props). A dished floor with three shallow drainage channels and a grave drain in
the middle, low sloping walls, a rolled rim all round and a carrying handle at each end."""
import math

import common as c
from common import kit

W, H, D = 2.10, 0.16, 0.70
HW, BACK, FRONT = W / 2, -D / 2, D / 2
FLOOR_Y1 = 0.045                   # the tray floor slab's top
WALL_Y1 = 0.130                    # the tops of the sloping walls, under the rim


def tray(p):
    # underside stiffeners: two runners that ride in the rack's rails
    for z in (-0.240, 0.240):
        p.add("body", c.box(-0.950, 0.950, 0.0, 0.022, z - 0.035, z + 0.035, slot="metal", bev=0.003, seg=1))
    for x in (-0.700, 0.0, 0.700):
        p.add("body", c.box(x - 0.030, x + 0.030, 0.0, 0.020, -0.270, 0.270, slot="metal", bev=0.002, seg=1))
    # the floor slab, and its dished well standing a touch proud in the middle
    p.add("body", c.box(-0.985, 0.985, 0.018, FLOOR_Y1, BACK + 0.045, FRONT - 0.045, slot="metal", bev=0.008, seg=2))
    p.add("body", c.box(-0.900, 0.900, FLOOR_Y1, FLOOR_Y1 + 0.010, -0.225, 0.225, slot="enamel", bev=0.005, seg=1))
    # three shallow drainage channels running the tray's length, as raised ribs with dark grooves between
    for z in (-0.140, 0.0, 0.140):
        p.add("body", c.box(-0.860, 0.860, FLOOR_Y1 + 0.008, FLOOR_Y1 + 0.018, z - 0.028, z + 0.028, slot="enamel",
                            bev=0.003, seg=1))
    # the grave drain in the middle of the well
    p.add("body", kit.lathe([(0.0, 0.048), (0.0015, 0.048), (0.0015, 0.020), (0.004, 0.0)], (0.0, FLOOR_Y1 + 0.009, 0.0),
                            "y", 20, slot="plastic", bev=0))
    # low sloping walls: the long sides lean out, the end walls lean out the other way
    for s in (-1, 1):
        wall = c.box(-0.985, 0.985, 0.0, WALL_Y1 - FLOOR_Y1 + 0.030, 0.0, 0.018, slot="metal", bev=0.003, seg=1)
        wall.move(0.0, FLOOR_Y1 - 0.015, s * (FRONT - 0.055)).rot("X", s * 0.22, (0.0, FLOOR_Y1 - 0.015, s * (FRONT - 0.055)))
        p.add("body", wall)
        end = c.box(-0.009, 0.009, 0.0, WALL_Y1 - FLOOR_Y1 + 0.030, BACK + 0.055, FRONT - 0.055, slot="metal",
                    bev=0.003, seg=1)
        end.move(s * 0.965, FLOOR_Y1 - 0.015, 0.0).rot("Z", -s * 0.22, (s * 0.965, FLOOR_Y1 - 0.015, 0.0))
        p.add("body", end)


def rim_and_handles(p):
    # the rolled rim: a flat lip frame at wall-top height, proud of the walls all round
    y0, y1 = WALL_Y1 - 0.012, H - 0.012
    for z0, z1 in ((BACK + 0.012, BACK + 0.058), (FRONT - 0.058, FRONT - 0.012)):
        p.add("body", c.box(-1.010, 1.010, y0, y1, z0, z1, slot="metal", bev=0.006, seg=2))
    for x0, x1 in ((-1.010, -0.960), (0.960, 1.010)):
        p.add("body", c.box(x0, x1, y0, y1, BACK + 0.012, FRONT - 0.012, slot="metal", bev=0.006, seg=2))
    # a half-round bead along the rim's outer top edge, front and back
    for z in (BACK + 0.035, FRONT - 0.035):
        p.add("body", kit.cyl(0.011, -1.005, 1.005, (H - 0.013, z), "x", 10, slot="metal", bev=0))
    # carrying handles at both ends: two arms out of the end wall and a grip bar across them, standing proud of the tray
    for s in (-1, 1):
        gx = s * (HW - 0.045)
        for z in (-0.190, 0.190):
            p.add("body", kit.cyl(0.012, s * 1.000, gx, (0.085, z), "x", 10, slot="metal", bev=0.001))
        p.add("body", kit.cyl(0.015, -0.195, 0.195, (gx, 0.085), "z", 12, slot="plastic", bev=0.001))
        p.add("body", kit.cyl(0.018, -0.080, 0.080, (gx, 0.085), "z", 12, slot="fabric", bev=0.001))


def morgue_tray():
    p = c.Prop("morgue_tray", "morgue_tray")
    tray(p)
    rim_and_handles(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.50)
    p.anchors["interact"] = (HW - 0.040, 0.085, 0.0)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"morgue_tray": morgue_tray}
