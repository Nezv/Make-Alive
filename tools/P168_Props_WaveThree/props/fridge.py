"""The old two-door fridge (S107), lootable: `fridge_closed` and `fridge_open`. 0.60 x 1.70 x 0.65 m.

A rounded enamel shell with two real cavities, a freezer door over a fridge door (both hinged on the left), rubber
seals, door bins, shelves, a crisper bin, bar handles, a vent grille. Full: food, jars and bottles as `clutter`."""
import math

import common as c
from common import kit

W, H, D = 0.60, 1.70, 0.65
HW, BACK, FRONT = W / 2, -D / 2, D / 2
SHELL_F = 0.255                 # the shell's front
DOOR0, DOOR1 = 0.260, 0.310     # the doors' slabs
IX = 0.255                      # half the inside width
SHELVES = (0.320, 0.550, 0.800, 1.000)
SHELF_T = 0.010


def body(p):
    shell = kit.section([(-HW + 0.004, 0.065), (HW - 0.004, 0.065), (HW - 0.004, H - 0.004, 0.040),
                         (-HW + 0.004, H - 0.004, 0.040)], BACK, SHELL_F, slot="enamel", bev=0.004, seg=2)
    shell.cut(c.box(-IX, IX, 0.115, 1.185, -0.270, 0.40), c.box(-IX, IX, 1.250, 1.645, -0.270, 0.40))
    p.add("body", shell)
    # the vent grille and the feet
    p.add("body", c.box(-0.280, 0.280, 0.012, 0.068, 0.215, 0.235, slot="plastic", bev=0.002, seg=1))
    for y in (0.026, 0.046):
        p.add("body", c.box(-0.250, 0.250, y, y + 0.009, 0.235, 0.243, slot="metal", bev=0.001, seg=1))
    for x in (-0.255, 0.255):
        for z in (-0.285, 0.200):
            p.add("body", kit.lathe([(0.0, 0.020), (0.012, 0.022), (0.016, 0.012), (0.068, 0.012)], (x, 0, z), "y", 10,
                                    slot="plastic", bev=0))
    # shelves: a thin plate with a round front rail, on two runners
    for y in SHELVES:
        p.add("body", c.box(-IX, IX, y - SHELF_T, y, -0.270, 0.140, slot="enamel", bev=0.001, seg=1))
        p.add("body", kit.cyl(0.008, -IX, IX, (y - 0.004, 0.142), "x", 8, slot="metal", bev=0))
        for s in (-1, 1):
            x0, x1 = sorted((s * (IX - 0.012), s * IX))
            p.add("body", c.box(x0, x1, y - 0.024, y - SHELF_T, -0.250, 0.120, slot="enamel", bev=0.002, seg=1))
    # the crisper bin under the lowest shelf
    crisp = c.box(-0.240, 0.240, 0.125, 0.285, -0.250, 0.140, slot="enamel", bev=0.010, seg=2)
    crisp.cut(c.box(-0.228, 0.228, 0.137, 0.330, -0.238, 0.128))
    p.add("body", crisp)
    p.add("body", c.box(-0.100, 0.100, 0.248, 0.268, 0.140, 0.156, slot="plastic", bev=0.004, seg=1))
    # the freezer's ice tray ledge, the lamp, the thermostat
    p.add("body", c.box(-IX, IX, 1.495, 1.505, -0.270, 0.150, slot="metal", bev=0.001, seg=1))
    p.add("body", c.box(0.140, 0.235, 1.110, 1.170, -0.270, -0.235, slot="plastic", bev=0.008))
    p.add("body", kit.cyl(0.020, -0.236, -0.222, (0.190, 1.140), "z", 12, slot="enamel", bev=0.002))
    # the middle hinge bracket
    p.add("body", c.box(-0.290, -0.240, 1.2065, 1.2135, SHELL_F - 0.002, DOOR1 - 0.008, slot="metal", bev=0.001, seg=1))


def door(p, name, y0, y1, top_r, hy0, hy1):
    pts = [(-HW, y0, 0.008), (HW, y0, 0.008), (HW, y1, top_r), (-HW, y1, top_r)]
    p.add(name, kit.section(pts, DOOR0, DOOR1, slot="enamel", bev=0.010, seg=3))
    # the seal on its back
    p.add(name, c.frame_loft(-0.282, 0.282, y0 + 0.018, y1 - 0.018,
                             [(0.0, DOOR0 + 0.002), (0.0, SHELL_F), (0.018, SHELL_F), (0.018, DOOR0 + 0.002)],
                             slot="plastic"))
    # the handle: a chrome bar on two posts, on the side away from the hinges
    x = 0.245
    for y in (hy0 + 0.025, hy1 - 0.025):
        p.add(name, c.box(x - 0.012, x + 0.012, y - 0.018, y + 0.018, DOOR1 - 0.002, DOOR1 + 0.008, slot="metal",
                          bev=0.003))
    p.add(name, c.box(x - 0.013, x + 0.013, hy0, hy1, DOOR1 + 0.004, FRONT, slot="metal", bev=0.005, seg=2))


def bin_(p, y, height=0.060):
    """A shelf inside the lower door: floor, two ends and a lip."""
    p.add("door_main", c.box(-0.210, 0.225, y - 0.012, y, 0.165, SHELL_F + 0.004, slot="enamel", bev=0.003, seg=1))
    for x in (-0.210, 0.213):
        p.add("door_main", c.box(x, x + 0.012, y, y + height, 0.165, SHELL_F + 0.004, slot="enamel", bev=0.003, seg=1))
    p.add("door_main", c.box(-0.210, 0.225, y + height - 0.022, y + height, 0.165, 0.176, slot="enamel", bev=0.003,
                             seg=1))


def bottle(x, y, z, h=0.26, r=0.036, slot="plastic"):
    return [kit.lathe([(0.0, r * 0.85), (0.008, r), (h * 0.60, r), (h * 0.76, r * 0.42), (h * 0.93, r * 0.38),
                       (h * 0.93, 0.0)], (x, y, z), "y", 10, slot=slot, bev=0),
            kit.lathe([(h * 0.91, r * 0.48), (h, r * 0.48)], (x, y, z), "y", 10, slot="metal", bev=0)]


def jar(x, y, z, h=0.12, r=0.042, slot="paper"):
    return [kit.lathe([(0.0, r * 0.9), (0.008, r), (h * 0.78, r), (h * 0.86, r * 0.82)], (x, y, z), "y", 12,
                      slot=slot, bev=0),
            kit.lathe([(h * 0.85, r * 0.9), (h, r * 0.9)], (x, y, z), "y", 10, slot="metal", bev=0)]


def carton(x, y, z, w=0.075, h=0.20, turn=0.0):
    a = w / 2
    body_ = c.box(-a, a, 0.0, h, -a, a, slot="paper", bev=0.003, seg=1)
    roof = kit.prism([(-a, h - 0.001), (a, h - 0.001), (0.006, h + 0.030), (-0.006, h + 0.030)], -a, a,
                     slot="paper", bev=0.002, seg=1)
    return [q.rot("Y", turn).move(x, y, z) for q in (body_, roof)]


def tin(x, y, z, h=0.085, r=0.038):
    return [kit.lathe([(0.0, r - 0.003), (0.004, r), (0.012, r - 0.003), (h - 0.012, r - 0.003), (h - 0.004, r),
                       (h, r - 0.003)], (x, y, z), "y", 10, slot="metal", bev=0),
            kit.lathe([(0.016, r - 0.0015), (h - 0.016, r - 0.0015)], (x, y, z), "y", 10, slot="paper", bev=0)]


def lump(x, y, z, size, slot="fabric"):
    return c.soft_box(size, min(size) * 0.46, flat=(1, 1, 1), round_=2, slot=slot).move(x, y + size[1] / 2, z)


def food(p):
    a = p.add
    y = SHELVES[0]
    a("clutter", kit.lathe([(0.0, 0.070), (0.010, 0.095), (0.085, 0.105), (0.095, 0.108), (0.100, 0.100)],
                           (-0.110, y, -0.070), "y", 18, slot="enamel", bev=0.002))
    a("clutter", kit.lathe([(0.100, 0.098), (0.118, 0.070), (0.126, 0.0)], (-0.110, y, -0.070), "y", 18,
                           slot="enamel", bev=0))
    a("clutter", *carton(0.075, y, -0.030, turn=0.3), *carton(0.170, y, -0.100, turn=-0.15))
    y = SHELVES[1]
    for x, z, h, r in ((-0.180, 0.020, 0.14, 0.045), (-0.075, -0.090, 0.17, 0.048), (0.180, -0.030, 0.11, 0.040)):
        a("clutter", *jar(x, y, z, h, r))
    a("clutter", c.box(0.000, 0.120, y, y + 0.045, -0.020, 0.095, slot="paper", bev=0.006, seg=1))
    a("clutter", c.box(-0.005, 0.125, y + 0.045, y + 0.058, -0.025, 0.100, slot="plastic", bev=0.004, seg=1))
    y = SHELVES[2]
    a("clutter", *bottle(-0.185, y, -0.050, 0.17), *bottle(-0.105, y, -0.120, 0.17))
    a("clutter", kit.lathe([(0.0, 0.080), (0.010, 0.115), (0.016, 0.118)], (0.095, y, -0.020), "y", 18,
                           slot="enamel", bev=0.001))
    a("clutter", lump(0.060, y + 0.012, -0.030, (0.110, 0.060, 0.080)), lump(0.145, y + 0.012, 0.010,
                                                                             (0.070, 0.065, 0.070)))
    y = SHELVES[3]
    for x, z in ((-0.185, 0.040), (-0.095, 0.050), (-0.140, -0.060)):
        a("clutter", *tin(x, y, z))
    a("clutter", *jar(0.045, y, -0.040, 0.10, 0.055), *carton(0.170, y, -0.010, w=0.070, h=0.110, turn=0.2))
    # the crisper
    for x, z, s in ((-0.150, -0.050, 0.085), (-0.055, 0.040, 0.075), (0.040, -0.080, 0.095)):
        a("clutter", lump(x, 0.137, z, (s, s * 0.9, s)))
    a("clutter", lump(0.150, 0.137, 0.000, (0.065, 0.055, 0.180)))
    # the freezer
    for x0, x1, y0, h, z0, z1 in ((-0.230, -0.030, 1.250, 0.060, -0.200, 0.080), (-0.215, -0.045, 1.310, 0.045, -0.170, 0.060),
                                  (0.020, 0.220, 1.250, 0.110, -0.220, -0.020), (-0.180, 0.100, 1.505, 0.055, -0.190, 0.090)):
        a("clutter", c.box(x0, x1, y0, y0 + h, z0, z1, slot="paper", bev=0.008, seg=1))
    a("clutter", lump(0.100, 1.250, 0.060, (0.150, 0.080, 0.100), slot="plastic"))
    # in the door
    for x, h, r in ((-0.165, 0.27, 0.036), (-0.080, 0.24, 0.036), (0.010, 0.28, 0.040)):
        a("clutter", *bottle(x, 0.300, 0.210, h, r, slot="plastic" if x < 0 else "paper"))
    for x in (-0.150, -0.070, 0.020, 0.130):
        a("clutter", *jar(x, 0.700, 0.212, 0.10, 0.032))


def fridge(state):
    other = {"closed": "open", "open": "closed"}[state]
    p = c.Prop(f"fridge_{state}", "fridge", state, f"fridge_{other}", lootable=True)
    body(p)
    door(p, "door_main", 0.075, 1.205, 0.008, 0.740, 1.120)
    door(p, "door_freezer", 1.215, H, 0.044, 1.250, 1.470)
    bin_(p, 0.300)
    bin_(p, 0.700)
    p.add("door_main", c.box(-0.200, 0.180, 0.960, 1.100, 0.215, SHELL_F + 0.004, slot="enamel", bev=0.016, seg=2))
    for name, swing in (("door_main", 108), ("door_freezer", 96)):
        p.hinge(name, (-HW, 0.0, DOOR1), -math.radians(swing) if state == "open" else 0.0)
    if state == "closed":
        food(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.65)
    p.anchors["interact"] = (0.245, 0.95, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"fridge_closed": lambda: fridge("closed"), "fridge_open": lambda: fridge("open")}
