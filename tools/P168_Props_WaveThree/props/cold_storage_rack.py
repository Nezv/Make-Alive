"""The morgue cold-storage rack (S107 batch 34), lootable: `cold_storage_rack_closed` and
`cold_storage_rack_open`. 2.20 x 1.90 x 0.82 m.

Against the wall, flat backed: a stainless insulated cabinet on feet with a vented kick, two thick doors hinged at
the outer edges, and inside three levels of roller rails for the body trays. Closed, a tray with a sheet-covered
form rests on every level (`clutter`); open, the doors are back and the rack stands empty."""
import math

import common as c
from common import kit

W, H, D = 2.20, 1.90, 0.82
HW, BACK, FRONT = W / 2, -D / 2, D / 2
FACE = 0.300                        # the carcass front; the doors lie on it
DOOR_F = 0.375                      # the doors' front face; handles stand proud of it to FRONT
HINGE_X, HINGE_Z = 1.045, 0.335
OPEN = math.radians(102)
LEVELS = (0.380, 0.900, 1.420)      # the tray surfaces, bottom to top
INNER_X = 1.020


def carcass(p):
    for sx in (-1, 1):
        for sz in (-1, 1):
            x, z = sx * 0.950, sz * 0.300
            p.add("body", kit.cyl(0.040, 0.0, 0.075, (x, z), "y", 14, slot="plastic", bev=0.002))
    # the kick, vented, recessed behind the doors' front
    p.add("body", c.box(-1.010, 1.010, 0.015, 0.130, BACK + 0.040, 0.240, slot="plastic", bev=0.004))
    for i in range(7):
        y = 0.038 + i * 0.013
        p.add("body", c.box(-0.850, 0.850, y, y + 0.006, 0.240, 0.244, slot="metal", bev=0.001, seg=1))
    # sides, top and back, then the face frame round the opening
    for s in (-1, 1):
        x0, x1 = sorted((s * INNER_X, s * HW))
        p.add("body", c.box(x0, x1, 0.075, 1.860, BACK, FACE, slot="metal", bev=0.004))
        fx0, fx1 = sorted((s * (INNER_X - 0.020), s * HW))
        p.add("body", c.box(fx0, fx1, 0.075, 1.860, FACE, FACE + 0.022, slot="metal", bev=0.002, seg=1))
    p.add("body", c.box(-INNER_X, INNER_X, 0.075, 0.155, BACK, FACE, slot="metal", bev=0.003))
    p.add("body", c.box(-INNER_X, INNER_X, 1.780, 1.860, BACK, FACE, slot="metal", bev=0.003))
    p.add("body", c.box(-INNER_X, INNER_X, 0.075, 1.780, BACK, BACK + 0.030, slot="metal", bev=0.002, seg=1))
    p.add("body", c.box(-HW, HW, 1.860, 1.885, BACK, 0.330, slot="metal", bev=0.005, seg=2))
    # the compressor housing panel on the top face towards the back
    p.add("body", c.box(-0.700, 0.700, 1.885, H, -0.330, -0.120, slot="plastic", bev=0.002, seg=1))
    # inner liner shelves between levels: the rails the trays ride on, with rollers between them
    for y in LEVELS:
        for sx in (-1, 1):
            x0, x1 = sorted((sx * (INNER_X - 0.055), sx * (INNER_X - 0.008)))
            p.add("body", c.box(x0, x1, y - 0.016, y, BACK + 0.035, FACE - 0.020, slot="metal", bev=0.002, seg=1))
            p.add("body", c.box(x0, x1, y + 0.038, y + 0.052, BACK + 0.035, FACE - 0.020, slot="metal",
                                bev=0.002, seg=1))
        for i in range(6):
            z = -0.230 + 0.105 * i
            p.add("body", kit.cyl(0.013, -INNER_X + 0.060, INNER_X - 0.060, (y - 0.008, z), "x", 10,
                                  slot="plastic", bev=0.001))
    # hinge knuckles on the outer edges, on the doors' own axes, and the latch striker at the centre
    for s in (-1, 1):
        for y in (0.380, 1.020, 1.620):
            p.add("body", kit.lathe([(-0.055, 0.019), (0.055, 0.019)], (s * HINGE_X, y, HINGE_Z), "y", 12,
                                    slot="metal", bev=0))
    p.add("body", c.box(-0.030, 0.030, 1.020, 1.060, FACE, FACE + 0.020, slot="plastic", bev=0.003))
    # the temperature display on the face frame above the left door
    p.add("body", c.box(-0.980, -0.800, 1.790, 1.845, FACE + 0.020, FACE + 0.026, slot="plastic", bev=0.002, seg=1))
    for dx in (-0.940, -0.895, -0.850):
        p.add("body", c.box(dx - 0.014, dx + 0.014, 1.808, 1.828, FACE + 0.026, FACE + 0.028, slot="enamel", bev=0))


def door(p, name, s):
    x0, x1 = sorted((s * 0.012, s * (HW - 0.006)))
    y0, y1 = 0.150, 1.785
    p.add(name, c.box(x0, x1, y0, y1, FACE, DOOR_F, slot="enamel", bev=0.008, seg=2))
    # a gasket seam near the door's edge and the inner face's liner panel
    p.add(name, c.frame_loft(x0 + 0.050, x1 - 0.050, y0 + 0.050, y1 - 0.050,
                             [(0.0, DOOR_F - 0.002), (0.004, DOOR_F + 0.001), (0.010, DOOR_F + 0.001),
                              (0.012, DOOR_F - 0.002)], slot="plastic"))
    p.add(name, c.box(x0 + 0.030, x1 - 0.030, y0 + 0.030, y1 - 0.030, FACE - 0.002, FACE + 0.012, slot="metal",
                      bev=0.002, seg=1))
    # hinge leaves on the back of the hanging edge
    for y in (0.380, 1.020, 1.620):
        a, b = sorted((s * (HW - 0.055), s * (HW - 0.008)))
        p.add(name, c.box(a, b, y - 0.045, y + 0.045, FACE - 0.004, FACE + 0.004, slot="metal", bev=0.001, seg=1))
    # the long vertical pull handle near the meeting edge, on two bosses
    hx = s * 0.110
    for y in (0.810, 1.260):
        p.add(name, kit.cyl(0.013, DOOR_F - 0.004, DOOR_F + 0.022, (hx, y), "z", 10, slot="metal", bev=0.001))
    p.add(name, kit.cyl(0.012, 0.810, 1.260, (hx, DOOR_F + 0.022), "y", 12, slot="metal", bev=0.001))
    # the label plate blank on the upper door
    p.add(name, c.box(s * 0.300 - 0.075, s * 0.300 + 0.075, 1.560, 1.640, DOOR_F, DOOR_F + 0.004, slot="paper",
                      bev=0.001, seg=1))


def contents(p):
    # a tray on every level, each with its sheet-covered form under the enamel sheet
    for y in LEVELS:
        p.add("clutter", c.box(-0.970, 0.970, y, y + 0.018, -0.300, 0.260, slot="metal", bev=0.004))
        for z0, z1 in ((-0.300, -0.282), (0.242, 0.260)):
            p.add("clutter", c.box(-0.970, 0.970, y + 0.018, y + 0.062, z0, z1, slot="metal", bev=0.003, seg=1))
        for x0, x1 in ((-0.970, -0.952), (0.952, 0.970)):
            p.add("clutter", c.box(x0, x1, y + 0.018, y + 0.062, -0.300, 0.260, slot="metal", bev=0.003, seg=1))
        form = c.soft_box((1.790, 0.200, 0.500), 0.085, flat=(10, 1, 3), round_=2, slot="enamel")
        p.add("clutter", form.move(0.0, y + 0.018 + 0.100, -0.020))
        head = c.soft_box((0.300, 0.140, 0.340), 0.060, flat=(4, 1, 3), round_=2, slot="enamel")
        p.add("clutter", head.move(-0.730, y + 0.018 + 0.180, -0.020))


def cold_storage_rack(state):
    other = {"closed": "open", "open": "closed"}[state]
    p = c.Prop(f"cold_storage_rack_{state}", "cold_storage_rack", state, f"cold_storage_rack_{other}", lootable=True)
    carcass(p)
    for name, s, swing in (("door_l", -1, -OPEN), ("door_r", 1, OPEN)):
        door(p, name, s)
        p.hinge(name, (s * HINGE_X, 0.0, HINGE_Z), swing if state == "open" else 0.0)
    if state == "closed":
        contents(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.65)
    p.anchors["interact"] = (0.0, 1.10, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"cold_storage_rack_closed": lambda: cold_storage_rack("closed"),
            "cold_storage_rack_open": lambda: cold_storage_rack("open")}
