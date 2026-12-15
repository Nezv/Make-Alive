"""The digital wall clock (S107 batch 21), not lootable: `wall_clock`. 0.45 x 0.20 x 0.06 m.

It hangs on a wall: the origin is at its own bottom, flat backed, and the room lifts it. A metal housing with a
dark glass face, four seven-segment digits (10:45) with a colon, a small side button row on top and a ventilation
slot strip along the bottom edge."""
import common as c
from common import kit

W, H, D = 0.45, 0.20, 0.06
HW, BACK, FRONT = W / 2, -D / 2, D / 2
FACE = 0.018                    # the front of the dark glass, back of the digits


def segment(p, cx, cy, h, w, horizontal, slot="enamel"):
    if horizontal:
        p.add("body", c.box(cx - h / 2, cx + h / 2, cy - w / 2, cy + w / 2, FACE, FACE + 0.0025, slot=slot, bev=0.0004, seg=1))
    else:
        p.add("body", c.box(cx - w / 2, cx + w / 2, cy - h / 2, cy + h / 2, FACE, FACE + 0.0025, slot=slot, bev=0.0004, seg=1))


# segments: a top, b top right, c bottom right, d bottom, e bottom left, f top left, g middle
DIGITS = {"0": "abcdef", "1": "bc", "4": "bcfg", "5": "acdfg"}


def digit(p, cx, cy, ch, sh=0.050, sw=0.011):
    on = DIGITS[ch]
    gap = 0.003
    L = sh - gap
    if "a" in on:
        segment(p, cx, cy + sh, L, sw, True)
    if "g" in on:
        segment(p, cx, cy, L, sw, True)
    if "d" in on:
        segment(p, cx, cy - sh, L, sw, True)
    if "b" in on:
        segment(p, cx + sh / 2, cy + sh / 2, L, sw, False)
    if "c" in on:
        segment(p, cx + sh / 2, cy - sh / 2, L, sw, False)
    if "e" in on:
        segment(p, cx - sh / 2, cy - sh / 2, L, sw, False)
    if "f" in on:
        segment(p, cx - sh / 2, cy + sh / 2, L, sw, False)


def wall_clock():
    p = c.Prop("wall_clock", "wall_clock")
    # the housing: a thin tray with a lip, open at the front
    p.add("body", c.box(-HW, HW, 0.0, H, BACK, BACK + 0.016, slot="metal", bev=0.004, seg=2))
    p.add("body", c.box(-HW, HW, H - 0.014, H, BACK + 0.016, FRONT - 0.002, slot="metal", bev=0.003, seg=1))
    p.add("body", c.box(-HW, HW, 0.0, 0.014, BACK + 0.016, FRONT - 0.002, slot="metal", bev=0.003, seg=1))
    for s in (-1, 1):
        xa, xb = sorted((s * (HW - 0.014), s * HW))
        p.add("body", c.box(xa, xb, 0.0, H, BACK + 0.016, FRONT, slot="metal", bev=0.003, seg=1))
    # the dark glass
    p.add("body", c.box(-HW + 0.014, HW - 0.014, 0.014, H - 0.014, BACK + 0.016, FACE, slot="plastic", bev=0.001, seg=1))
    # digits 1 0 : 4 5
    cy = H / 2 - 0.0
    for cx, ch in ((-0.165, "1"), (-0.088, "0"), (0.088, "4"), (0.165, "5")):
        digit(p, cx, cy, ch)
    for dy in (-0.020, 0.020):
        p.add("body", c.box(-0.006, 0.006, cy + dy - 0.006, cy + dy + 0.006, FACE, FACE + 0.0025, slot="enamel", bev=0.0004, seg=1))
    # buttons on the top edge, and a vent strip on the bottom
    for x in (-0.050, 0.0, 0.050):
        p.add("body", c.box(x - 0.014, x + 0.014, H - 0.011, H - 0.003, FRONT - 0.002, FRONT, slot="plastic", bev=0.0006, seg=1))
    for i in range(10):
        x = -0.090 + 0.020 * i
        p.add("body", c.box(x - 0.0035, x + 0.0035, 0.003, 0.0095, FRONT - 0.002, FRONT, slot="plastic", bev=0))
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.45)
    p.anchors["interact"] = (0.0, H / 2, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"wall_clock": wall_clock}
