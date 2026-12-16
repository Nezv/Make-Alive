"""The coffee maker (S107 batch 50), not lootable: `coffee_maker`. 0.34 x 0.40 x 0.38 m.

A countertop drip coffee maker for the police break room, origin at its own
bottom where it stands on the counter: a dark plastic body with a water
reservoir lid on top at the back, a swing filter basket jutting out at the
front above a glass carafe with a handle standing on the warming plate, a
row of buttons and a brew light on the front face, and a power cord loop
behind. The carafe under the basket sets it apart from the espresso
`coffee_machine`."""
import math

import common as c
from common import kit
from toilet import rounded

W, H, D = 0.34, 0.40, 0.38
HW, BACK, FRONT = W / 2, -D / 2, D / 2


def body(p):
    # main housing in two height bands, split at the control row
    for ya, yb in ((0.020, 0.250), (0.250, 0.370)):
        p.add("body", c.box(-0.140, 0.140, ya, yb, BACK + 0.020, 0.085, slot="plastic",
                            bev=0.006, seg=2))
    # feet and the base plinth the carafe stands on
    for sx in (-1, 1):
        for sz in (-1, 1):
            p.add("body", c.box(sx * 0.110 - 0.018, sx * 0.110 + 0.018, 0.0, 0.022,
                                sz * 0.120 - 0.018, sz * 0.120 + 0.018, slot="plastic", bev=0.002, seg=1))
    p.add("body", c.box(-0.150, 0.150, 0.018, 0.055, -0.115, FRONT, slot="plastic", bev=0.005, seg=1))
    # the warming plate under the carafe, proud of the plinth top
    p.add("body", c.box(-0.105, 0.105, 0.055, 0.066, 0.030, 0.175, slot="metal", bev=0.002, seg=1))
    # the top: a reservoir lid with a raised handle grip at the back half
    p.add("body", c.box(-0.145, 0.145, 0.370, 0.392, BACK + 0.015, 0.070, slot="fabric",
                        bev=0.006, seg=2))
    p.add("body", c.box(-0.080, 0.080, 0.392, 0.400, -0.150, -0.090, slot="plastic", bev=0.002, seg=1))
    # front control strip in tiles, carried on the basket hood's face below
    xs = (-0.140, -0.070, 0.0, 0.070, 0.140)
    for i in range(4):
        p.add("body", c.box(xs[i] + 0.002, xs[i + 1] - 0.002, 0.318, 0.358, 0.140, 0.147,
                            slot="fabric", bev=0.001, seg=1))
    for x in (-0.105, -0.035, 0.035):
        p.add("body", c.box(x - 0.022, x + 0.022, 0.328, 0.348, 0.147, 0.155, slot="plastic",
                            bev=0.002, seg=1))
    p.add("body", kit.cyl(0.008, 0.146, 0.153, (0.105, 0.338), "z", 12, slot="enamel", bev=0.001))
    # side vents low on both flanks, proud strips on their own planes
    for s in (-1, 1):
        x0, x1 = sorted((s * 0.140, s * 0.146))
        for yy in (0.100, 0.128, 0.156):
            p.add("body", c.box(x0, x1, yy, yy + 0.012, -0.120, 0.020, slot="fabric",
                                bev=0.001, seg=1))
    # the power cord leaving the back and looping down to the counter line, inside the depth
    p.add("body", c.tube([(0.070, 0.090, BACK + 0.022), (0.070, 0.060, BACK + 0.008),
                          (0.120, 0.020, BACK + 0.006), (0.040, 0.008, BACK + 0.006)],
                         0.005, 8, closed=False, slot="plastic"))


def basket(p):
    # the filter basket jutting from the front at brew height: a hood housing, basket drum and handle
    p.add("body", c.box(-0.125, 0.125, 0.295, 0.370, 0.070, 0.140, slot="plastic", bev=0.006, seg=2))
    # the basket drum hangs below the hood front, its front inside the maker's depth
    rings = [rounded(y, w, d, 0.030, 0.095) for y, w, d in (
        (0.245, 0.190, 0.135), (0.255, 0.205, 0.150), (0.300, 0.215, 0.160))]
    p.add("body", c.loft(rings, "plastic", bev=0.002, seg=1))
    p.add("body", c.box(-0.045, 0.045, 0.245, 0.258, 0.150, 0.175, slot="fabric", bev=0.002, seg=1))
    # the spout nozzle under the basket over the carafe mouth
    p.add("body", kit.cyl(0.014, 0.225, 0.250, (0.0, 0.105), "y", 12, slot="plastic", bev=0.001))


def carafe(p):
    # a glass carafe (mid-grey plastic) on the plate: shouldered body, neck, lid ear and side handle
    rings = [rounded(y, w, d, 0.035, 0.105) for y, w, d in (
        (0.066, 0.165, 0.135), (0.080, 0.180, 0.150), (0.150, 0.185, 0.155),
        (0.190, 0.150, 0.125), (0.205, 0.110, 0.095), (0.215, 0.115, 0.100))]
    p.add("body", c.loft(rings, "fabric", bev=0.002, seg=1))
    # coffee inside, a dark fill rising through the lower body as a proud band
    band = [rounded(y, w, d, 0.035, 0.105) for y, w, d in (
        (0.068, 0.184, 0.154), (0.085, 0.190, 0.160), (0.160, 0.190, 0.160))]
    p.add("body", c.loft(band, "plastic"))
    # neck collar and lid
    p.add("body", kit.lathe([(0.205, 0.045), (0.215, 0.048), (0.222, 0.040)], (0.0, 0, 0.105), "y", 16,
                            slot="plastic", bev=0))
    # the handle: an ear loop on the right side, bosses top and bottom
    hx = 0.098
    for yy in (0.115, 0.180):
        p.add("body", kit.cyl(0.011, hx - 0.008, hx + 0.020, (yy, 0.105), "x", 10, slot="plastic", bev=0.001))
    pts = [(hx + 0.018, 0.115, 0.105), (hx + 0.045, 0.135, 0.105), (hx + 0.045, 0.165, 0.105),
           (hx + 0.018, 0.182, 0.105)]
    p.add("body", c.tube(pts, 0.008, 8, closed=False, slot="plastic"))


def coffee_maker():
    p = c.Prop("coffee_maker", "coffee_maker")
    body(p)
    basket(p)
    carafe(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.35)
    p.anchors["interact"] = (0.0, 0.15, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"coffee_maker": coffee_maker}
