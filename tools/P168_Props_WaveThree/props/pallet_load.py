"""A pallet of cartons (S107, batch 17), lootable: `pallet_load_closed` and `pallet_load_open`. 1.20 x 1.00 x 0.80 m.

Closed: three layers of six taped cartons, strapped to the pallet. Open: the straps cut, the cartons gone but for two
torn empty ones and a flattened one."""
import math

import common as c
import pallet as pal
from common import kit

HW, BACK, FRONT, Y0 = pal.HW, pal.BACK, pal.FRONT, pal.H
H = 1.00
BW, BH, BD = 0.388, 0.278, 0.386
COLS = (-0.390, 0.0, 0.390)
ROWS = (-0.1945, 0.1945)
STRAP_X = (-0.390, 0.390)


def turned(piece, angle, axis, x, y, z):
    piece.transform(kit.Matrix.Rotation(angle, 4, axis))
    piece.move(x, y, z)
    return piece


def carton(p, x, y, z, i, front):
    """One shut carton, its tape over the top and down the face that shows."""
    dx = 0.002 * ((i * 7) % 3 - 1)
    x += dx
    p.add("boxes", c.box(x - BW / 2, x + BW / 2, y, y + BH - 0.002, z - BD / 2, z + BD / 2, slot="paper",
                         bev=0.006, seg=2))
    top = y + BH - 0.002
    p.add("boxes", c.box(x - 0.032, x + 0.032, top - 0.001, top + 0.0015, z - BD / 2 + 0.005, z + BD / 2 - 0.005,
                         slot="fabric", bev=0))
    if front:
        f = z + BD / 2
        p.add("boxes", c.box(x - 0.032, x + 0.032, top - 0.075, top - 0.004, f - 0.001, f + 0.0015,
                             slot="fabric", bev=0))
        if i % 3 != 1:
            for k in range(3):
                u = x + 0.055 + 0.040 * k
                p.add("boxes", c.frame_loft(u, u + 0.034, y + 0.040, y + 0.082,
                                            [(0.0, f - 0.001), (0.0, f + 0.0015), (0.006, f + 0.0015),
                                             (0.006, f - 0.001)], slot="plastic"))


def strapped(p):
    i = 0
    for layer in range(3):
        for z in ROWS:
            for x in COLS:
                carton(p, x, Y0 + layer * BH, z, i, z > 0)
                i += 1
    top = Y0 + 3 * BH - 0.002
    for x in STRAP_X:
        # over the stack and down under the lip of the deck boards
        p.add("boxes", c.box(x - 0.014, x + 0.014, top, top + 0.008, BACK + 0.001, FRONT - 0.001,
                             slot="plastic", bev=0.002, seg=1))
        for z0, z1 in ((BACK, BACK + 0.009), (FRONT - 0.009, FRONT - 0.001)):
            p.add("boxes", c.box(x - 0.014, x + 0.014, Y0 - 0.018, top + 0.008, z0, z1, slot="plastic",
                                 bev=0.002, seg=1))
        p.add("boxes", c.box(x - 0.022, x + 0.022, 0.52, 0.575, FRONT - 0.003, FRONT, slot="metal",
                             bev=0.001, seg=1))
    y = Y0 + 1.5 * BH
    for z0, z1 in ((BACK, BACK + 0.009), (FRONT - 0.009, FRONT - 0.001)):
        p.add("boxes", c.box(-0.594, 0.594, y - 0.014, y + 0.014, z0, z1, slot="plastic", bev=0.002, seg=1))
    for s in (-1, 1):
        x0, x1 = sorted((s * 0.585, s * 0.594))
        p.add("boxes", c.box(x0, x1, y - 0.014, y + 0.014, BACK + 0.002, FRONT - 0.002, slot="plastic",
                             bev=0.002, seg=1))


def empty_carton(p, x, z, h, flaps, torn=False):
    """An opened carton: floor, four walls and its flaps (back, front, left, right: lean outward in radians, or None
    where one was torn off)."""
    t = 0.008
    x0, x1, z0, z1, top = x - BW / 2, x + BW / 2, z - BD / 2, z + BD / 2, Y0 + h
    p.add("clutter", c.box(x0, x1, Y0, Y0 + t, z0, z1, slot="paper", bev=0.001, seg=1))
    p.add("clutter", c.box(x0, x1, Y0, top, z0, z0 + t, slot="paper", bev=0.0015, seg=1))
    for a, b in ((x0, x0 + t), (x1 - t, x1)):
        p.add("clutter", c.box(a, b, Y0, top, z0 + t, z1 - t, slot="paper", bev=0.0015, seg=1))
    if torn:
        jag = [(x0, Y0), (x1, Y0), (x1, top), (x1 - 0.07, top - 0.03), (x1 - 0.12, top - 0.15),
               (x1 - 0.18, top - 0.10), (x1 - 0.24, top - 0.19), (x0 + 0.08, top - 0.07), (x0, top - 0.02)]
        p.add("clutter", kit.section(jag, z1 - t, z1, slot="paper", bev=0.001, seg=1))
    else:
        p.add("clutter", c.box(x0, x1, Y0, top, z1 - t, z1, slot="paper", bev=0.0015, seg=1))
    back, front, left, right = flaps
    half = BD / 2 - 0.006
    for lean, edge, sign in ((back, z0 + t / 2, -1), (front, z1 - t / 2, 1)):
        if lean is not None:
            flap = c.box(-BW / 2 + 0.004, BW / 2 - 0.004, 0.0, half, -0.004, 0.004, slot="paper", bev=0.001, seg=1)
            p.add("clutter", turned(flap, sign * lean, "X", x, top - 0.003, edge))
    for lean, edge, sign in ((left, x0 + t / 2, 1), (right, x1 - t / 2, -1)):
        if lean is not None:
            flap = c.box(-0.004, 0.004, 0.0, half, -BD / 2 + 0.006, BD / 2 - 0.006, slot="paper", bev=0.001, seg=1)
            p.add("clutter", turned(flap, sign * lean, "Z", edge, top - 0.003, z))


def looted(p):
    empty_carton(p, -0.385, -0.190, BH, (-0.05, 2.70, 0.06, 1.20))
    empty_carton(p, 0.030, -0.190, BH, (0.04, None, None, 0.50), torn=True)
    # a flattened carton and a torn-off flap on the bare boards
    for w, d, x, z, a, y in ((0.40, 0.30, 0.31, 0.10, 0.22, 0.0), (0.22, 0.17, -0.27, 0.17, -0.45, 0.0)):
        sheet = c.box(-w / 2, w / 2, 0.0, 0.010, -d / 2, d / 2, slot="paper", bev=0.002, seg=1)
        p.add("clutter", turned(sheet, a, "Y", x, Y0 + y, z))
    tape = c.box(-0.19, 0.19, 0.0, 0.002, -0.030, 0.030, slot="fabric", bev=0)
    p.add("clutter", turned(tape, 0.22, "Y", 0.31, Y0 + 0.010, 0.10))
    # the cut straps: tails hanging over the front edge, lengths of them left on the deck
    for x, low in ((STRAP_X[0], 0.012), (STRAP_X[1], 0.045)):
        p.add("clutter", c.box(x - 0.014, x + 0.014, low, Y0 + 0.008, FRONT - 0.008, FRONT, slot="plastic",
                            bev=0.002, seg=1))
        p.add("clutter", c.box(x - 0.014, x + 0.014, Y0, Y0 + 0.008, FRONT - 0.130, FRONT - 0.002, slot="plastic",
                            bev=0.002, seg=1))
    for length, x, z, a in ((0.42, 0.28, 0.27, -0.35), (0.30, -0.08, 0.24, 0.80), (0.26, 0.42, -0.20, 1.25)):
        strip = c.box(-length / 2, length / 2, 0.0, 0.008, -0.012, 0.012, slot="plastic", bev=0.002, seg=1)
        p.add("clutter", turned(strip, a, "Y", x, Y0 + 0.010, z))


def load(state):
    other = {"closed": "open", "open": "closed"}[state]
    p = c.Prop(f"pallet_load_{state}", "pallet_load", state, f"pallet_load_{other}", lootable=True)
    pal.deck(p)
    if state == "closed":
        strapped(p)
    else:
        looted(p)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]      # the pair shares it
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.65)
    p.anchors["interact"] = (0.0, 0.50, FRONT)
    return p


BUILDERS = {"pallet_load_closed": lambda: load("closed"), "pallet_load_open": lambda: load("open")}
