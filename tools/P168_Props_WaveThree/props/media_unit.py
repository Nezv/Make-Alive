"""The low TV stand (S107 batch 11), lootable: `media_unit_closed` and `media_unit_open`. 1.20 x 0.50 x 0.45 m.

Splayed legs, a carcass in three bays with a boarded back, an open middle with one shelf and an inset panel door each
side. Full: a video recorder, tapes and a games box in the open middle. Looted: both doors swung out, the middle bare."""
import common as c
from common import kit

W, H, D = 1.20, 0.50, 0.45
HW, BACK, FRONT = W / 2, -D / 2, D / 2
Y0, Y1 = 0.115, 0.470                 # the carcass
IY0, IY1 = 0.137, 0.448               # inside it
SIDE_O, SIDE_I, DIV_O, DIV_I = 0.580, 0.558, 0.212, 0.190
FACE = 0.208
SWING = 1.75


def carcass(p):
    for sx in (-1, 1):
        for z in (-0.165, 0.160):
            x = sx * 0.530
            p.add("body", kit.lathe([(0.0, 0.0135), (0.014, 0.0150)], (x, 0, z), "y", 12, slot="metal", bev=0.001))
            p.add("body", kit.lathe([(0.014, 0.0140), (0.095, 0.0270), (0.100, 0.0270)], (x, 0, z), "y", 12,
                                    slot="wood", bev=0.001))
    p.add("body", c.plan_loft(HW - 0.008, BACK, FRONT - 0.008, [(0.014, 0.098), (0.004, 0.104), (0.004, 0.112),
                                                                (0.012, Y0 + 0.001)]))
    for s in (-1, 1):
        for a, b in ((SIDE_I, SIDE_O), (DIV_I, DIV_O)):
            x0, x1 = sorted((s * a, s * b))
            p.add("body", c.box(x0, x1, Y0, Y1, BACK, FACE))
    p.add("body", c.box(-SIDE_I, SIDE_I, Y0, IY0, BACK + 0.008, FACE - 0.001))
    p.add("body", c.box(-SIDE_I, SIDE_I, IY1, Y1, BACK + 0.008, FACE - 0.001))
    bw = 2 * SIDE_I / 9
    for i in range(9):
        x = -SIDE_I + i * bw
        p.add("body", c.box(x, x + bw, Y0, Y1, BACK, BACK + 0.008, bev=0.002, seg=1))
    p.add("body", c.plan_loft(HW, BACK, FRONT, [(0.012, Y1 - 0.001), (0.002, 0.476), (0.0, 0.482), (0.0, 0.496),
                                                (0.004, H)]))
    p.add("body", c.box(-DIV_I, DIV_I, 0.288, 0.306, BACK + 0.008, 0.196, bev=0.003))


def door(p, name, s):
    x0, x1 = sorted((s * (DIV_O + 0.002), s * (SIDE_I - 0.002)))
    y0, y1 = IY0 + 0.002, IY1 - 0.002
    p.add(name, c.box(x0, x1, y0, y1, FACE - 0.022, FACE - 0.004, bev=0.002))
    p.add(name, c.frame_loft(x0, x1, y0, y1, [(0.0, FACE - 0.005), (0.002, FACE), (0.040, FACE), (0.048, FACE - 0.005)]))
    p.add(name, c.frame_loft(x0 + 0.058, x1 - 0.058, y0 + 0.058, y1 - 0.058,
                             [(0.0, FACE - 0.005), (0.014, FACE + 0.001)], cap=True))
    knob = s * (DIV_O + 0.030)
    p.add(name, kit.lathe([(0.0, 0.007), (0.008, 0.006), (0.012, 0.013), (0.017, 0.011), (0.018, 0.004)],
                          (knob, 0.300, FACE - 0.001), "z", 12, slot="metal", bev=0))


def goods(p):
    # the video recorder on the shelf: its face with the tape mouth, a clock window and keys
    p.add("clutter", c.box(-0.165, 0.165, 0.314, 0.390, -0.090, 0.180, slot="metal", bev=0.006))
    for x in (-0.135, 0.135):
        p.add("clutter", c.box(x - 0.015, x + 0.015, 0.306, 0.315, 0.130, 0.165, slot="plastic"))
    p.add("clutter", c.box(-0.140, 0.030, 0.352, 0.372, 0.178, 0.183, slot="plastic", bev=0.001))
    p.add("clutter", c.box(0.060, 0.145, 0.345, 0.374, 0.178, 0.183, slot="plastic", bev=0.001))
    for i in range(4):
        x = -0.140 + i * 0.034
        p.add("clutter", c.box(x, x + 0.022, 0.324, 0.336, 0.178, 0.186, slot="paper", bev=0.001, seg=1))
    # tapes in their sleeves below, the last one fallen against the rest
    x = -0.180
    for i, (t, h) in enumerate(((0.030, 0.128), (0.028, 0.128), (0.030, 0.120), (0.027, 0.128), (0.030, 0.134),
                                (0.028, 0.128))):
        z = 0.168 - (i * 7 % 3) * 0.012
        slot = "paper" if i % 3 else "plastic"
        p.add("clutter", c.box(x, x + t, IY0, IY0 + h, z - 0.105, z, slot=slot, bev=0.002))
        p.add("clutter", c.box(x + 0.005, x + t - 0.005, IY0 + 0.022, IY0 + h - 0.022, z - 0.001, z + 0.002,
                               slot="plastic" if slot == "paper" else "paper", bev=0))
        x += t + 0.002
    lean = c.box(0.0, 0.028, 0.0, 0.128, 0.050, 0.155, slot="paper", bev=0.002)
    lean.transform(kit.Matrix.Rotation(0.36, 4, "Z"))
    lean.move(x + 0.044, IY0, 0.0)
    p.add("clutter", lean)
    # a games box lying on the right
    p.add("boxes", c.box(0.055, 0.178, IY0, IY0 + 0.052, -0.020, 0.180, slot="fabric", bev=0.003))
    p.add("boxes", c.box(0.070, 0.165, IY0 + 0.052, IY0 + 0.084, 0.000, 0.165, slot="paper", bev=0.003))


def media_unit(state):
    other = {"closed": "open", "open": "closed"}[state]
    p = c.Prop(f"media_unit_{state}", "media_unit", state, f"media_unit_{other}", lootable=True)
    carcass(p)
    for name, s in (("door_l", -1), ("door_r", 1)):
        door(p, name, s)
        p.hinge(name, (s * (SIDE_I - 0.002), 0.0, FACE), s * SWING if state == "open" else 0.0)
    if state == "closed":
        goods(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.65)
    p.anchors["interact"] = (0.0, 0.30, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"media_unit_closed": lambda: media_unit("closed"), "media_unit_open": lambda: media_unit("open")}
