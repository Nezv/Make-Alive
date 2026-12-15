"""The steel toolbox (S107 batch 39), lootable: `toolbox_closed` and `toolbox_open`. 0.56 x 0.30 x 0.30 m.

A painted steel box with reinforced corners and a removable tray inside, its
trapezoidal lid hinged at the back with two latch clasps on the front and a
carry handle on top. Shut, hammer, screwdriver, wrench and pliers lie in the
tray (`clutter`); open, the lid is thrown back and the tray is bare."""
import math

import common as c
from common import kit

W, H, D = 0.56, 0.30, 0.30
HW, BACK, FRONT = W / 2, -D / 2, D / 2
RIM = 0.170
OPEN = -1.85


def base_box(p):
    p.add("body", c.box(-0.260, 0.260, 0.0, 0.020, -0.120, 0.120, slot="plastic", bev=0.003, seg=1))
    p.add("body", c.box(-0.270, 0.270, 0.018, 0.038, -0.130, 0.130, slot="enamel", bev=0.004, seg=1))
    p.add("body", c.box(-0.255, 0.255, 0.030, 0.050, -0.118, 0.118, slot="enamel", bev=0.002, seg=1))
    # walls: front and back in one band, sides between them, corner posts outside
    p.add("body", c.box(-0.270, 0.270, 0.038, RIM, 0.116, 0.132, slot="enamel", bev=0.003, seg=1))
    p.add("body", c.box(-0.270, 0.270, 0.038, RIM, -0.132, -0.116, slot="enamel", bev=0.003, seg=1))
    for s in (-1, 1):
        x0, x1 = sorted((s * 0.254, s * 0.270))
        p.add("body", c.box(x0, x1, 0.038, RIM, -0.116, 0.116, slot="enamel", bev=0.003, seg=1))
        for sz in (-1, 1):
            p.add("body", c.box(s * 0.270 - 0.010, s * 0.270 + 0.010,
                                0.020, RIM, sz * 0.130 - 0.010, sz * 0.130 + 0.010, slot="metal", bev=0.002,
                                seg=1))
    # the removable tray inside: a floor plate with dividers making four wells
    p.add("body", c.box(-0.240, 0.240, 0.098, 0.112, -0.104, 0.104, slot="plastic", bev=0.002, seg=1))
    p.add("body", c.box(-0.006, 0.006, 0.112, 0.142, -0.104, 0.104, slot="plastic", bev=0.001, seg=1))
    p.add("body", c.box(-0.240, 0.240, 0.112, 0.142, -0.006, 0.006, slot="plastic", bev=0.001, seg=1))
    # latch bases on the front wall and the lid's hinge knuckles on the back rim
    for x in (-0.160, 0.160):
        p.add("body", c.box(x - 0.026, x + 0.026, 0.105, RIM, 0.132, 0.142, slot="metal", bev=0.002, seg=1))
    for x in (-0.170, 0.170):
        p.add("body", kit.cyl(0.011, x - 0.028, x + 0.028, (RIM, -0.134), "x", 12, slot="metal", bev=0.001))


def lid(p):
    # the trapezoidal lid: a flat-topped shell from the rim up to the top panel
    prof = [(-0.130, RIM), (0.130, RIM), (0.102, 0.228), (-0.102, 0.228)]
    p.add("lid", kit.prism(prof, -0.270, 0.270, slot="enamel", bev=0.004, seg=2))
    # a metal rim band round the lid's lower edge, standing just proud of it
    p.add("lid", c.box(-0.276, 0.276, RIM, RIM + 0.018, 0.124, 0.138, slot="metal", bev=0.002, seg=1))
    p.add("lid", c.box(-0.276, 0.276, RIM, RIM + 0.018, -0.138, -0.124, slot="metal", bev=0.002, seg=1))
    for s in (-1, 1):
        x0, x1 = sorted((s * 0.262, s * 0.276))
        p.add("lid", c.box(x0, x1, RIM, RIM + 0.018, -0.124, 0.124, slot="metal", bev=0.002, seg=1))
    # latch clasps bridging the rim on the front
    for x in (-0.160, 0.160):
        p.add("lid", c.box(x - 0.024, x + 0.024, RIM + 0.004, 0.210, 0.132, 0.144, slot="metal", bev=0.002, seg=1))
        p.add("lid", c.box(x - 0.014, x + 0.014, RIM + 0.038, RIM + 0.052, 0.144, 0.148, slot="plastic", bev=0.001,
                           seg=1))
    # the carry handle: two posts on the top panel and a grip along x between them
    for x in (-0.090, 0.090):
        p.add("lid", c.box(x - 0.013, x + 0.013, 0.228, 0.258, -0.020, 0.020, slot="metal", bev=0.003, seg=1))
    p.add("lid", kit.cyl(0.013, -0.090, 0.090, (0.262, 0.0), "x", 12, slot="plastic", bev=0.001))


def contents(p):
    # a hammer along the front-left well, head at its right end
    p.add("clutter", kit.cyl(0.011, -0.205, 0.065, (0.125, 0.055), "x", 10, slot="wood", bev=0.001))
    p.add("clutter", c.box(0.065, 0.135, 0.114, 0.142, 0.036, 0.074, slot="metal", bev=0.003, seg=1))
    # a screwdriver in the back-left well: plastic handle, steel shaft
    p.add("clutter", kit.cyl(0.016, -0.210, -0.120, (0.128, -0.055), "x", 12, slot="plastic", bev=0.002))
    p.add("clutter", kit.cyl(0.005, -0.120, 0.020, (0.128, -0.055), "x", 8, slot="metal", bev=0))
    # a flat wrench in the front-right well, ring end at the left
    p.add("clutter", c.box(-0.010, 0.200, 0.116, 0.124, 0.040, 0.066, slot="metal", bev=0.001, seg=1))
    p.add("clutter", kit.cyl(0.023, 0.114, 0.126, (0.005, 0.053), "y", 14, slot="metal", bev=0.001))
    p.add("clutter", kit.cyl(0.011, 0.126, 0.128, (0.005, 0.053), "y", 12, slot="plastic", bev=0))
    # pliers in the back-right well: two crossed arms with jaw tips
    for turn in (0.22, -0.22):
        arm = c.box(-0.085, 0.085, 0.118, 0.130, -0.058, -0.042, slot="metal", bev=0.002, seg=1)
        p.add("clutter", arm.rot("Y", turn, (0.125, 0.124, -0.050)))
    p.add("clutter", c.box(0.030, 0.200, 0.120, 0.138, -0.062, -0.038, slot="plastic", bev=0.003, seg=1))


def toolbox(state):
    other = {"closed": "open", "open": "closed"}[state]
    p = c.Prop(f"toolbox_{state}", "toolbox", state, f"toolbox_{other}", lootable=True)
    base_box(p)
    lid(p)
    p.hinge("lid", (0.0, RIM, -0.134), OPEN if state == "open" else 0.0, axis="x")
    if state == "closed":
        contents(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.45)
    p.anchors["interact"] = (0.0, RIM, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"toolbox_closed": lambda: toolbox("closed"), "toolbox_open": lambda: toolbox("open")}
