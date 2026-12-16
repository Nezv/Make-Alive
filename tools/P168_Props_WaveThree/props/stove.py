"""The enamel cooker (S107), lootable: `stove_closed` and `stove_open`. 0.60 x 0.90 x 0.60 m.

Four burners under cast pan supports, a splash strip, a knob panel, an oven door with a window and a rail that folds
down onto a dark cavity with two racks, and a bottom drawer front. Full: pots and a pan as `clutter`."""
import math

import common as c
from common import kit

W, H, D = 0.60, 0.90, 0.60
HW, BACK, FRONT = W / 2, -D / 2, D / 2
SHELL_F = 0.232
DOOR0, DOOR1 = 0.236, 0.268
HOB = 0.862                      # the top of the hob plate
GRATE = 0.890                    # where a pot stands
DOOR_Y0, DOOR_Y1 = 0.205, 0.718
BURNERS = ((-0.145, 0.095, 0.055), (0.145, 0.095, 0.045), (-0.145, -0.145, 0.045), (0.145, -0.145, 0.055))
RACKS = (0.360, 0.520)


def body(p):
    shell = c.box(-HW + 0.004, HW - 0.004, 0.045, 0.842, BACK, SHELL_F, slot="enamel", bev=0.004)
    shell.cut(c.box(-0.235, 0.235, 0.245, 0.690, -0.240, 0.40))
    p.add("body", shell)
    for x in (-0.255, 0.255):
        for z in (-0.255, 0.190):
            p.add("body", kit.lathe([(0.0, 0.022), (0.014, 0.024), (0.020, 0.016), (0.047, 0.016)], (x, 0, z), "y", 10,
                                    slot="plastic", bev=0))
    # the dark lining of the oven, the guides and the racks
    p.add("body", c.box(-0.235, 0.235, 0.245, 0.690, -0.240, -0.232, slot="plastic", bev=0))
    p.add("body", c.box(-0.235, 0.235, 0.245, 0.253, -0.232, SHELL_F - 0.004, slot="plastic", bev=0))
    p.add("body", c.box(-0.235, 0.235, 0.682, 0.690, -0.232, SHELL_F - 0.004, slot="plastic", bev=0))
    for s in (-1, 1):
        x0, x1 = sorted((s * 0.227, s * 0.235))
        p.add("body", c.box(x0, x1, 0.253, 0.682, -0.232, SHELL_F - 0.004, slot="plastic", bev=0))
        for y in RACKS:
            x0, x1 = sorted((s * 0.212, s * 0.228))
            p.add("body", c.box(x0, x1, y - 0.016, y - 0.008, -0.220, 0.200, slot="metal", bev=0.001, seg=1))
    for y in RACKS:
        for z in (-0.215, 0.200):
            p.add("body", kit.cyl(0.0045, -0.224, 0.224, (y - 0.004, z), "x", 6, slot="metal", bev=0))
        for i in range(7):
            p.add("body", kit.cyl(0.004, -0.215, 0.200, (-0.195 + 0.065 * i, y - 0.004), "z", 6, slot="metal", bev=0))
    # the hob: a rimmed enamel plate, the splash strip behind
    top = c.box(-HW, HW, 0.842, HOB + 0.008, BACK, FRONT - 0.022, slot="enamel", bev=0.006)
    top.cut(c.box(-0.278, 0.278, HOB, 0.95, -0.262, FRONT - 0.044))
    p.add("body", top)
    p.add("body", c.box(-HW, HW, HOB, H, BACK, -0.264, slot="enamel", bev=0.006))
    for x, z, r in BURNERS:
        p.add("body", kit.lathe([(HOB - 0.002, r + 0.030), (HOB + 0.004, r + 0.026), (HOB + 0.004, r + 0.012),
                                 (HOB + 0.001, r + 0.004)], (x, 0, z), "y", 20, slot="metal", bev=0))
        p.add("body", kit.lathe([(HOB - 0.001, r * 0.80), (HOB + 0.012, r * 0.72), (HOB + 0.012, r * 0.60),
                                 (HOB + 0.017, r * 0.55), (HOB + 0.017, 0.0)], (x, 0, z), "y", 20,
                                slot="plastic", bev=0))
    # two pan supports, one each side: a square frame on feet with four fingers over each burner
    for s in (-1, 1):
        cx = s * 0.145
        x0, x1, z0, z1 = cx - 0.124, cx + 0.124, -0.255, 0.205
        for x in (x0, x1 - 0.012):
            p.add("body", c.box(x, x + 0.012, GRATE - 0.014, GRATE, z0, z1, slot="plastic", bev=0.002, seg=1))
        for z in (z0, -0.031, z1 - 0.012):
            p.add("body", c.box(x0 + 0.010, x1 - 0.010, GRATE - 0.014, GRATE, z, z + 0.012, slot="plastic",
                                bev=0.002, seg=1))
        for x in (x0, x1 - 0.012):
            for z in (z0, z1 - 0.012):
                p.add("body", c.box(x, x + 0.012, HOB - 0.001, GRATE - 0.012, z, z + 0.012, slot="plastic", bev=0))
        for z in (0.095, -0.145):
            for a, b in ((x0 + 0.010, cx - 0.020), (cx + 0.020, x1 - 0.010)):
                p.add("body", c.box(a, b, GRATE - 0.012, GRATE, z - 0.005, z + 0.005, slot="plastic", bev=0.002, seg=1))
            for a, b in ((z - 0.100, z - 0.020), (z + 0.020, z + 0.100)):
                p.add("body", c.box(cx - 0.005, cx + 0.005, GRATE - 0.012, GRATE, a, b, slot="plastic", bev=0.002,
                                    seg=1))
    # the knob panel
    p.add("body", kit.prism([(SHELL_F - 0.004, 0.726), (0.262, 0.726, 0.006), (0.280, 0.842), (SHELL_F - 0.004, 0.842)],
                            -HW + 0.002, HW - 0.002, slot="enamel", bev=0.003, seg=2))
    tilt = -math.atan2(0.018, 0.116)
    for x in (-0.215, -0.120, -0.025, 0.070, 0.215):
        knob = kit.lathe([(-0.004, 0.026), (0.004, 0.025), (0.006, 0.020), (0.022, 0.017), (0.025, 0.0)], (0, 0, 0),
                         "z", 14, slot="plastic", bev=0)
        grip = c.box(-0.005, 0.005, -0.019, 0.019, 0.018, 0.031, slot="plastic", bev=0.002, seg=1)
        for q in (knob, grip):
            p.add("body", q.rot("X", tilt).move(x, 0.782, 0.265))
    # the drawer front under the oven, with a recessed grip
    front = c.box(-HW + 0.006, HW - 0.006, 0.055, 0.195, SHELL_F - 0.002, DOOR1, slot="enamel", bev=0.005)
    front.cut(c.box(-0.110, 0.110, 0.148, 0.175, 0.245, 0.40))
    p.add("body", front)
    p.add("body", c.box(-0.110, 0.110, 0.148, 0.175, 0.243, 0.248, slot="plastic", bev=0))
    # the hinge arms' slots
    for s in (-1, 1):
        x0, x1 = sorted((s * 0.248, s * 0.262))
        p.add("body", c.box(x0, x1, 0.215, 0.300, SHELL_F - 0.002, SHELL_F + 0.003, slot="plastic", bev=0))


def door(p):
    slab = c.box(-HW + 0.006, HW - 0.006, DOOR_Y0, DOOR_Y1, DOOR0, DOOR1, slot="enamel", bev=0.007)
    slab.cut(c.box(-0.185, 0.185, 0.320, 0.590, DOOR1 - 0.008, 0.40))
    p.add("door_oven", slab)
    p.add("door_oven", c.box(-0.185, 0.185, 0.320, 0.590, DOOR1 - 0.010, DOOR1 - 0.005, slot="plastic", bev=0))
    p.add("door_oven", c.frame_loft(-0.197, 0.197, 0.308, 0.602,
                                    [(0.0, DOOR1 - 0.001), (0.004, DOOR1 + 0.004), (0.012, DOOR1 + 0.003),
                                     (0.016, DOOR1 - 0.004)], slot="metal"))
    # the inner liner and seal
    p.add("door_oven", c.box(-0.222, 0.222, 0.255, 0.680, DOOR0 - 0.006, DOOR0 + 0.002, slot="plastic", bev=0.002, seg=1))
    for x in (-0.225, 0.225):
        p.add("door_oven", c.box(x - 0.012, x + 0.012, 0.650, 0.690, DOOR1 - 0.002, 0.290, slot="metal", bev=0.003))
    p.add("door_oven", kit.cyl(0.012, -0.255, 0.255, (0.670, FRONT - 0.012), "x", 12, slot="metal", bev=0.003))


def pot(x, y, z, r, h, lid=True):
    out = [kit.lathe([(0.0, r - 0.006), (0.008, r), (h, r), (h + 0.005, r + 0.005), (h + 0.005, r - 0.008),
                      (0.012, r - 0.008), (0.012, 0.0)], (x, y, z), "y", 20, slot="metal", bev=0)]
    out.append(kit.lathe([(0.0, 0.0), (0.0, r - 0.006)], (x, y, z), "y", 20, slot="metal", bev=0))
    if lid:
        out.append(kit.lathe([(h + 0.004, r + 0.003), (h + 0.012, r - 0.004), (h + 0.024, r * 0.55), (h + 0.028, 0.0)],
                             (x, y, z), "y", 20, slot="metal", bev=0))
        out.append(kit.lathe([(h + 0.024, 0.009), (h + 0.036, 0.016), (h + 0.044, 0.012), (h + 0.046, 0.0)],
                             (x, y, z), "y", 12, slot="plastic", bev=0))
    for s in (-1, 1):
        a, b = sorted((s * (r - 0.002), s * (r + 0.030)))
        out.append(c.box(x + a, x + b, y + h - 0.025, y + h - 0.011, z - 0.028, z + 0.028, slot="plastic", bev=0.005))
    return out


def pan(x, y, z, r, turn):
    out = [kit.lathe([(0.0, 0.0), (0.0, r - 0.012), (0.004, r - 0.006), (0.040, r), (0.044, r - 0.003),
                      (0.040, r - 0.007), (0.010, r - 0.014), (0.010, 0.0)], (0, 0, 0), "y", 20, slot="plastic", bev=0),
           c.box(-0.013, 0.013, 0.025, 0.040, r - 0.006, r + 0.150, slot="plastic", bev=0.006)]
    return [q.rot("Y", turn).move(x, y, z) for q in out]


def pots(p):
    # on the hob
    p.add("clutter", *pot(-0.145, GRATE, 0.095, 0.100, 0.115))
    p.add("clutter", *pan(0.145, GRATE, -0.130, 0.105, math.radians(-25)))
    # in the oven
    p.add("clutter", *pot(-0.090, RACKS[0], -0.050, 0.105, 0.075))
    p.add("clutter", c.box(0.035, 0.205, RACKS[1], RACKS[1] + 0.045, -0.180, 0.120, slot="metal", bev=0.012))
    p.add("clutter", *pot(-0.105, RACKS[1], -0.060, 0.080, 0.070, lid=False))


def stove(state):
    other = {"closed": "open", "open": "closed"}[state]
    p = c.Prop(f"stove_{state}", "stove", state, f"stove_{other}", lootable=True)
    body(p)
    door(p)
    p.hinge("door_oven", (0.0, DOOR_Y0, DOOR1), math.radians(90) if state == "open" else 0.0, axis="x")
    if state == "closed":
        pots(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.65)
    p.anchors["interact"] = (0.0, 0.67, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"stove_closed": lambda: stove("closed"), "stove_open": lambda: stove("open")}
