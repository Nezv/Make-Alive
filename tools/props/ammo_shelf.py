"""The ammunition shelf cabinet (S107 batch 40), lootable: `ammo_shelf_closed` and `ammo_shelf_open`.
1.60 x 1.20 x 0.46 m.

Against a wall in the military ammo store, flat backed: an open steel frame of corner posts with a boarded back,
two shelves behind a pair of doors (the top shelf left open under the frame's top board), and rows of ammunition
tins on the open shelf in both states. Shut, more tins fill the shelves behind the doors (`clutter`); open, the
doors are back and those shelves bare. Wider and lower than the ammo cabinet, with its frame showing, so the two
store different things in different rooms."""
import math

import common as c
from common import kit

W, H, D = 1.60, 1.20, 0.45
HW, BACK, FRONT = W / 2, -D / 2, D / 2
PX, PZ = 0.760, 0.185             # the posts' centres
DOOR_Y0, DOOR_Y1 = 0.120, 0.845   # the doors' opening
HINGE_X, HINGE_Z = 0.735, 0.200
OPEN = math.radians(105)
SHELVES = (0.480, 0.815)          # shelf tops behind the doors; the open shelf's top is OPEN_Y
OPEN_Y = 1.045


def frame(p):
    for sx in (-1, 1):
        for sz in (-1, 1):
            x, z = sx * PX, sz * PZ
            p.add("body", c.box(x - 0.022, x + 0.022, 0.0, H, z - 0.022, z + 0.022, slot="metal", bev=0.003, seg=1))
            p.add("body", c.box(x - 0.032, x + 0.032, 0.0, 0.012, z - 0.032, z + 0.032, slot="plastic", bev=0.002, seg=1))
    # the boarded back: vertical boards with dark grooves between them
    for i in range(8):
        x = -0.740 + i * 0.185
        p.add("body", c.box(x, x + 0.178, 0.060, H - 0.060, BACK, BACK + 0.014, slot="metal", bev=0.001, seg=1))
    # top board standing a touch proud, a plinth, and the rail under the open shelf
    p.add("body", c.box(-HW, HW, H - 0.035, H, BACK, FRONT, slot="metal", bev=0.004, seg=1))
    p.add("body", c.box(-0.740, 0.740, 0.0, 0.060, BACK, FRONT - 0.030, slot="plastic", bev=0.003, seg=1))
    p.add("body", c.box(-PX, PX, OPEN_Y - 0.030, OPEN_Y, BACK + 0.020, FRONT - 0.020, slot="metal", bev=0.003, seg=1))
    p.add("body", c.box(-PX, PX, DOOR_Y1, DOOR_Y1 + 0.030, BACK + 0.020, FRONT - 0.015, slot="metal", bev=0.002, seg=1))
    for y in SHELVES:
        p.add("body", c.box(-0.735, 0.735, y - 0.020, y, BACK + 0.020, FRONT - 0.030, slot="metal", bev=0.002, seg=1))
    p.add("body", c.box(-0.735, 0.735, 0.060, 0.085, BACK + 0.020, FRONT - 0.030, slot="metal", bev=0.002, seg=1))
    # side rails between the posts, and hinge knuckles on the doors' axes
    for s in (-1, 1):
        x0, x1 = sorted((s * PX - 0.022, s * PX + 0.022))
        for y0, y1 in ((0.120, 0.150), (0.815, 0.845), (1.015, 1.045)):
            p.add("body", c.box(x0, x1, y0, y1, -PZ, PZ, slot="metal", bev=0.001, seg=1))
        for y in (0.280, 0.680):
            p.add("body", kit.lathe([(-0.045, 0.014), (0.045, 0.014)], (s * HINGE_X, y, HINGE_Z), "y", 10,
                                    slot="plastic", bev=0))


def door(p, name, s):
    inner, outer = 0.004, 0.728
    x0, x1 = sorted((s * inner, s * outer))
    zb, zf = 0.165, 0.205
    p.add(name, c.box(x0, x1, DOOR_Y0, DOOR_Y1, zb, zf, slot="metal", bev=0.004, seg=1))
    # a pressed frame near the edge and three vent slots low down
    for a, b, ya, yb in ((x0 + 0.045, x0 + 0.062, DOOR_Y0 + 0.040, DOOR_Y1 - 0.040),
                         (x1 - 0.062, x1 - 0.045, DOOR_Y0 + 0.040, DOOR_Y1 - 0.040),
                         (x0 + 0.045, x1 - 0.045, DOOR_Y0 + 0.040, DOOR_Y0 + 0.057),
                         (x0 + 0.045, x1 - 0.045, DOOR_Y1 - 0.057, DOOR_Y1 - 0.040)):
        p.add(name, c.box(a, b, ya, yb, zf, zf + 0.004, slot="plastic", bev=0.001, seg=1))
    for i in range(3):
        p.add(name, c.box(x0 + 0.120, x0 + 0.300, 0.190 + i * 0.055, 0.210 + i * 0.055, zf, zf + 0.003,
                          slot="plastic", bev=0.001, seg=1))
    # a long vertical pull by the meeting edge, on two bosses
    hx = s * 0.055
    for y in (0.430, 0.540):
        p.add(name, kit.lathe([(zf, 0.010), (zf + 0.004, 0.009), (zf + 0.008, 0.0055)], (hx, y, 0), "z", 10,
                              slot="metal", bev=0))
    p.add(name, kit.cyl(0.0085, 0.430, 0.540, (hx, zf + 0.018), "y", 10, slot="metal", bev=0.001))
    # hinge leaves on the back of the hanging stile
    for y in (0.280, 0.680):
        a, b = sorted((s * (outer - 0.030), s * (outer - 0.002)))
        p.add(name, c.box(a, b, y - 0.038, y + 0.038, zb - 0.002, zb + 0.002, slot="metal", bev=0.001, seg=1))


def tin(p, part, x, y, z0, w=0.230, h=0.140, dep=0.160, slot="metal"):
    p.add(part, c.box(x - w / 2, x + w / 2, y, y + h, z0, z0 + dep, slot=slot, bev=0.004, seg=1))
    p.add(part, c.box(x - w / 2 - 0.005, x + w / 2 + 0.005, y + h, y + h + 0.018, z0 - 0.005, z0 + dep + 0.005,
                      slot="plastic", bev=0.002, seg=1))
    p.add(part, c.tube([(x - 0.060, y + h + 0.014, z0 + dep / 2), (x, y + h + 0.034, z0 + dep / 2),
                        (x + 0.060, y + h + 0.014, z0 + dep / 2)], 0.0045, 6, closed=False, slot="metal"))


def ammo_shelf(state):
    other = {"closed": "open", "open": "closed"}[state]
    p = c.Prop(f"ammo_shelf_{state}", "ammo_shelf", state, f"ammo_shelf_{other}", lootable=True)
    frame(p)
    door(p, "door_l", -1)
    door(p, "door_r", 1)
    p.hinge("door_l", (-HINGE_X, 0.0, HINGE_Z), -OPEN if state == "open" else 0.0)
    p.hinge("door_r", (HINGE_X, 0.0, HINGE_Z), OPEN if state == "open" else 0.0)
    # tins on the open top shelf, there in both states
    for i, x in enumerate((-0.520, -0.170, 0.180, 0.530)):
        tin(p, "body", x, OPEN_Y, -0.120, h=0.085, slot="fabric" if i % 2 else "metal")
    if state == "closed":
        for li, y in enumerate((0.085, *SHELVES)):
            for i, x in enumerate((-0.540, -0.180, 0.180, 0.540)):
                tin(p, "clutter", x, y, -0.150, slot="metal" if (i + li) % 2 else "fabric")
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.60)
    p.anchors["interact"] = (0.0, 0.48, FRONT)
    p.col = [(-HW, HW, 0.0, H, -0.232, 0.232)]
    return p


BUILDERS = {"ammo_shelf_closed": lambda: ammo_shelf("closed"),
            "ammo_shelf_open": lambda: ammo_shelf("open")}
