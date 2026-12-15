"""The plant-room electrical panel (S107 batch 34), not lootable: `electrical_panel`. 1.20 x 1.85 x 0.24 m.

Wall hung in the plant room, flat backed, so the origin is at its own bottom and the room lifts it: a tall steel
switchboard cabinet with two fixed doors, louvred vents low in each door, quarter-turn latches, a gland plate in
its top face, and a blank hazard plate on the left door."""

import common as c
from common import kit

W, H, D = 1.20, 1.85, 0.24
HW, BACK, FRONT = W / 2, -D / 2, D / 2
FACE = 0.085                        # the carcass front; the doors lie on it
DOOR_F = 0.112                      # the doors' front face; their fittings stand proud of it to FRONT


def carcass(p):
    # the cabinet shell: sides, top and bottom, a back at the wall, and the centre mullion the doors close against
    p.add("body", c.box(-HW, HW, 0.0, H, BACK, BACK + 0.014, slot="metal", bev=0.002, seg=1))
    for s in (-1, 1):
        x0, x1 = sorted((s * (HW - 0.028), s * HW))
        p.add("body", c.box(x0, x1, 0.0, H, BACK, FACE, slot="metal", bev=0.004))
    p.add("body", c.box(-HW, HW, H - 0.028, H, BACK, FACE, slot="metal", bev=0.004))
    p.add("body", c.box(-HW, HW, 0.0, 0.028, BACK, FACE, slot="metal", bev=0.003, seg=1))
    p.add("body", c.box(-0.016, 0.016, 0.028, H - 0.028, BACK + 0.014, FACE, slot="metal", bev=0.002, seg=1))
    # the face frame round the doors
    p.add("body", c.box(-HW, HW, H - 0.055, H, FACE, FACE + 0.012, slot="metal", bev=0.002, seg=1))
    p.add("body", c.box(-HW, HW, 0.0, 0.055, FACE, FACE + 0.012, slot="metal", bev=0.002, seg=1))
    for s in (-1, 1):
        x0, x1 = sorted((s * (HW - 0.045), s * HW))
        p.add("body", c.box(x0, x1, 0.0, H, FACE, FACE + 0.012, slot="metal", bev=0.002, seg=1))
    # hinges on the outer edges and the cable trunk up from the top with its gland plate
    for s in (-1, 1):
        for y in (0.350, 0.950, 1.550):
            p.add("body", kit.lathe([(-0.050, 0.017), (0.050, 0.017)], (s * 0.565, y, FACE + 0.012), "y", 12,
                                    slot="plastic", bev=0))
    p.add("body", c.box(-0.210, 0.210, H - 0.060, H, -0.060, 0.060, slot="plastic", bev=0.003, seg=1))
    for x in (-0.150, -0.050, 0.050, 0.150):
        p.add("body", kit.cyl(0.024, H - 0.006, H, (x, 0.0), "y", 14, slot="fabric", bev=0.001))


def door(p, s):
    x0, x1 = sorted((s * 0.006, s * 0.560))
    y0, y1 = 0.055, H - 0.055
    p.add("body", c.box(x0, x1, y0, y1, FACE, DOOR_F, slot="enamel", bev=0.006, seg=2))
    p.add("body", c.frame_loft(x0 + 0.040, x1 - 0.040, y0 + 0.040, y1 - 0.040,
                               [(0.0, DOOR_F - 0.002), (0.004, DOOR_F + 0.001), (0.009, DOOR_F + 0.001),
                                (0.011, DOOR_F - 0.002)], slot="metal"))
    # louvred vent low in the door: dark slots under a pressed hood strip
    for i in range(5):
        y = y0 + 0.085 + i * 0.034
        p.add("body", c.box(x0 + 0.070, x1 - 0.070, y, y + 0.016, DOOR_F - 0.004, DOOR_F + 0.002, slot="plastic",
                            bev=0.001, seg=1))
    p.add("body", c.box(x0 + 0.055, x1 - 0.055, y0 + 0.265, y0 + 0.285, DOOR_F - 0.004, DOOR_F + 0.004, slot="metal",
                        bev=0.002, seg=1))
    # the quarter-turn latch by the meeting edge, its slot across the face
    lx = s * 0.055
    p.add("body", kit.cyl(0.020, DOOR_F - 0.004, DOOR_F + 0.005, (lx, 0.950), "z", 14, slot="plastic", bev=0.001))
    p.add("body", c.box(lx - 0.013, lx + 0.013, 0.950 - 0.004, 0.950 + 0.004, DOOR_F + 0.004, DOOR_F + 0.007,
                        slot="enamel", bev=0))
    p.add("body", kit.cyl(0.011, DOOR_F - 0.002, DOOR_F + 0.006, (s * 0.200, 1.050), "z", 10, slot="metal",
                          bev=0.001))


def electrical_panel():
    p = c.Prop("electrical_panel", "electrical_panel")
    carcass(p)
    for s in (-1, 1):
        door(p, s)
    # the blank hazard plate on the left door, high up
    p.add("body", c.box(-0.430, -0.180, 1.480, 1.620, DOOR_F, DOOR_F + 0.003, slot="paper", bev=0.001, seg=1))
    p.add("body", c.frame_loft(-0.430, -0.180, 1.480, 1.620,
                               [(0.0, DOOR_F + 0.002), (0.004, DOOR_F + 0.004), (0.010, DOOR_F + 0.004),
                                (0.012, DOOR_F + 0.002)], slot="plastic"))
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.55)
    p.anchors["interact"] = (0.0, 0.95, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"electrical_panel": electrical_panel}
