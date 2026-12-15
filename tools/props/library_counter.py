"""The library counter (S107 batch 47), not lootable: `library_counter`. 1.80 x 1.18 x 0.62 m.

The school library's circulation desk, public side to the front (+z): a panelled counter on a recessed kick
under a thick overhanging top, a wide book-return slot across its front frieze with a hanging flap inside it
and a metal trim round the opening, a low book-stop ledge along the back of the top with a small stack of
books on it, and on the staff side a bank of drawers, an open shelf and a cupboard. The return slot sets it
apart from the `reception_counter` (transaction window) and the belt-and-till `checkout_counter`."""
import math

import common as c
from common import kit

W, H, D = 1.80, 1.18, 0.62
HW, BACK, FRONT = W / 2, -D / 2, D / 2
TOP = 1.040                        # the top face of the worktop slab
FACE = 0.265                       # the public front face of the carcass
SLOT_Y0, SLOT_Y1 = 0.700, 0.900    # the book-return slot
SLOT_X = 0.550


def carcass(p):
    p.add("body", c.box(-0.800, 0.800, 0.0, 0.090, BACK + 0.055, FRONT - 0.125, slot="plastic", bev=0.004))
    for s in (-1, 1):
        x0, x1 = sorted((s * (HW - 0.045), s * HW))
        p.add("body", c.box(x0, x1, 0.090, 0.990, BACK, FRONT - 0.020, slot="wood", bev=0.004, seg=2))
        p.add("body", c.box(x0, x1, 0.300, 0.720, BACK + 0.100, FRONT - 0.120, slot="fabric", bev=0.002,
                            seg=1))
    # the carcass core behind the public face, and the staff-side back panel behind its fronts
    p.add("body", c.box(-HW + 0.045, HW - 0.045, 0.090, 0.990, 0.050, FACE - 0.025, slot="fabric", bev=0.001,
                        seg=1))
    # deep structural panels behind the drawer bank and the cupboard (the fronts themselves form the back
    # face there); the middle bay is left open for the staff shelf recess in staff_side()
    for xa, xb in ((-HW + 0.045, -0.300), (0.300, HW - 0.045)):
        p.add("body", c.box(xa, xb, 0.090, 0.990, BACK + 0.030, BACK + 0.050, slot="wood", bev=0.002,
                            seg=1))
    # public front below the slot, with three panel mouldings of four bars each
    p.add("body", c.box(-HW + 0.045, HW - 0.045, 0.090, SLOT_Y0, FACE - 0.025, FACE, slot="wood", bev=0.003,
                        seg=1))
    for cx in (-0.585, 0.0, 0.585):
        x0, x1, y0, y1 = cx - 0.225, cx + 0.225, 0.180, 0.600
        t = 0.028
        for a, b, ya, yb in ((x0, x1, y1 - t, y1), (x0, x1, y0, y0 + t), (x0, x0 + t, y0, y1),
                             (x1 - t, x1, y0, y1)):
            p.add("body", c.box(a, b, ya, yb, FACE - 0.001, FACE + 0.012, slot="wood", bev=0.001, seg=1))
        p.add("body", c.box(x0 + t + 0.003, x1 - t - 0.003, y0 + t + 0.003, y1 - t - 0.003, FACE - 0.001,
                            FACE + 0.005, slot="fabric", bev=0.001, seg=1))
    p.add("body", c.box(-HW + 0.045, HW - 0.045, 0.118, 0.142, FACE - 0.001, FACE + 0.006, slot="plastic",
                        bev=0.001, seg=1))
    # the frieze above the slot and the cheeks either side of it
    p.add("body", c.box(-HW + 0.045, HW - 0.045, SLOT_Y1, 0.990, FACE - 0.025, FACE, slot="wood", bev=0.002,
                        seg=1))
    for s in (-1, 1):
        x0, x1 = sorted((s * SLOT_X, s * (HW - 0.045)))
        p.add("body", c.box(x0, x1, SLOT_Y0, SLOT_Y1, FACE - 0.025, FACE, slot="wood", bev=0.002, seg=1))
        # a blank label plate on each cheek, its screws in the corners
        cx = s * (SLOT_X + 0.155)
        p.add("body", c.box(cx - 0.090, cx + 0.090, 0.765, 0.835, FACE - 0.001, FACE + 0.005, slot="enamel",
                            bev=0.001, seg=1))
        for dx in (-0.070, 0.070):
            p.add("body", kit.cyl(0.004, FACE + 0.004, FACE + 0.007, (cx + dx, 0.800), "z", 10,
                                  slot="metal", bev=0))
    # a shadow gap under the frieze and a plinth line low on the face
    p.add("body", c.box(-SLOT_X, SLOT_X, SLOT_Y1 - 0.022, SLOT_Y1, FACE - 0.001, FACE + 0.006,
                        slot="plastic", bev=0.001, seg=1))


def return_slot(p):
    # the recess: dark back plate, floor and ceiling of the slot running back from the opening
    p.add("body", c.box(-SLOT_X, SLOT_X, SLOT_Y0, SLOT_Y1, 0.060, 0.085, slot="plastic", bev=0.001, seg=1))
    p.add("body", c.box(-SLOT_X, SLOT_X, SLOT_Y0, SLOT_Y0 + 0.020, 0.085, FACE, slot="metal", bev=0.001,
                        seg=1))
    p.add("body", c.box(-SLOT_X, SLOT_X, SLOT_Y1 - 0.020, SLOT_Y1, 0.085, FACE, slot="metal", bev=0.001,
                        seg=1))
    for s in (-1, 1):
        x0, x1 = sorted((s * (SLOT_X - 0.020), s * SLOT_X))
        p.add("body", c.box(x0, x1, SLOT_Y0, SLOT_Y1, 0.085, FACE, slot="metal", bev=0.001, seg=1))
    # the flap hanging inside the slot from its top edge, swung a little inward at the foot
    flap = c.box(-0.510, 0.510, SLOT_Y1 - 0.175, SLOT_Y1 - 0.004, FACE - 0.030, FACE - 0.014, slot="fabric",
                 bev=0.003, seg=1)
    p.add("body", flap.rot("X", 0.32, (0.0, SLOT_Y1 - 0.004, FACE - 0.022)))
    # the flap's hinge barrels along the slot's top inside edge, and its pull lip along the bottom edge
    p.add("body", kit.cyl(0.010, -0.300, 0.300, (SLOT_Y1 - 0.006, FACE - 0.022), "x", 10, slot="metal",
                          bev=0.001))
    lip = c.box(-0.510, 0.510, SLOT_Y1 - 0.185, SLOT_Y1 - 0.160, FACE - 0.016, FACE - 0.002, slot="metal",
                bev=0.002, seg=1)
    p.add("body", lip.rot("X", 0.32, (0.0, SLOT_Y1 - 0.004, FACE - 0.022)))
    # the metal trim round the opening, standing proud of the public face
    for a, b, ya, yb in ((-SLOT_X - 0.022, SLOT_X + 0.022, SLOT_Y1, SLOT_Y1 + 0.024),
                         (-SLOT_X - 0.022, SLOT_X + 0.022, SLOT_Y0 - 0.024, SLOT_Y0),
                         (-SLOT_X - 0.022, -SLOT_X, SLOT_Y0, SLOT_Y1),
                         (SLOT_X, SLOT_X + 0.022, SLOT_Y0, SLOT_Y1)):
        p.add("body", c.box(a, b, ya, yb, FACE - 0.002, FACE + 0.010, slot="metal", bev=0.002, seg=1))
    # a returned book lying just inside the slot on its floor, spine out (part of the desk's dressing)
    p.add("body", c.box(-0.420, -0.240, SLOT_Y0 + 0.020, SLOT_Y0 + 0.058, 0.120, 0.225, slot="fabric",
                        bev=0.003, seg=1))
    p.add("body", c.box(-0.420, -0.240, SLOT_Y0 + 0.020, SLOT_Y0 + 0.058, 0.215, 0.227, slot="paper",
                        bev=0.001, seg=1))


def staff_side(p):
    # fronts forming the back face itself (their faces 6 mm inside the back plane, pulls proud of the faces
    # but inside the stated depth): three drawers at the left, an open shelf in the middle, a cupboard right
    fz0, fz1 = BACK + 0.006, BACK + 0.027                  # a front's face (staff side) and its back
    for y0, y1 in ((0.150, 0.380), (0.410, 0.640), (0.670, 0.900)):
        p.add("body", c.box(-0.820, -0.340, y0, y1, fz0, fz1, slot="wood", bev=0.003, seg=1))
        # the pull: a dark bar standing 4 mm proud of the face toward the staff side, on two short arms
        p.add("body", c.box(-0.700, -0.480, (y0 + y1) / 2 - 0.011, (y0 + y1) / 2 + 0.011, BACK + 0.002,
                            BACK + 0.008, slot="metal", bev=0.002, seg=1))
        for x in (-0.680, -0.500):
            p.add("body", c.box(x - 0.008, x + 0.008, (y0 + y1) / 2 - 0.008, (y0 + y1) / 2 + 0.008,
                                BACK + 0.002, fz0 + 0.002, slot="metal", bev=0.001, seg=1))
    # the open shelf: its dark back deep inside the recess, shelf boards running from the opening to that
    # back, and folders standing on the boards in front of it (toward the staff side, -z); cheeks close
    # the recess's sides up to the neighbouring fronts
    for s in (-1, 1):
        x0, x1 = sorted((s * 0.300, s * 0.340))
        p.add("body", c.box(x0, x1, 0.150, 0.900, BACK + 0.006, BACK + 0.240, slot="wood", bev=0.001, seg=1))
    p.add("body", c.box(-0.300, 0.300, 0.150, 0.900, BACK + 0.215, BACK + 0.240, slot="plastic", bev=0.001,
                        seg=1))
    p.add("body", c.box(-0.300, 0.300, 0.150, 0.170, BACK + 0.030, BACK + 0.240, slot="wood", bev=0, seg=1))
    p.add("body", c.box(-0.300, 0.300, 0.510, 0.530, BACK + 0.030, BACK + 0.240, slot="wood", bev=0, seg=1))
    for x, slot in ((-0.260, "fabric"), (-0.205, "paper"), (-0.150, "fabric"), (0.150, "paper"),
                    (0.205, "fabric")):
        p.add("body", c.box(x, x + 0.038, 0.170, 0.475, BACK + 0.060, BACK + 0.200, slot=slot, bev=0.003,
                            seg=1))
    for x, slot in ((-0.240, "enamel"), (-0.185, "fabric"), (-0.130, "paper")):
        p.add("body", c.box(x, x + 0.038, 0.530, 0.855, BACK + 0.060, BACK + 0.200, slot=slot, bev=0.003,
                            seg=1))
    # the cupboard door at the right: front, an inset field standing 2 mm proud of its face, and a knob
    p.add("body", c.box(0.340, 0.820, 0.150, 0.900, fz0, fz1, slot="wood", bev=0.003, seg=1))
    p.add("body", c.box(0.400, 0.760, 0.230, 0.820, BACK + 0.003, fz0 + 0.001, slot="fabric", bev=0.001,
                        seg=1))
    p.add("body", kit.lathe([(BACK + 0.001, 0.017), (BACK + 0.005, 0.013)], (0.390, 0.525, 0.0), "z", 14,
                            slot="metal", bev=0))


def top(p):
    # the thick top overhanging the public face and both ends, enamel skin in tiles on its top face
    p.add("body", c.box(-HW, HW, TOP - 0.055, TOP - 0.008, BACK, FRONT, slot="wood", bev=0.005, seg=2))
    xs = (-HW, -0.450, 0.0, 0.450, HW)
    zs = (BACK, 0.0, FRONT)
    for i in range(4):
        for j in range(2):
            p.add("body", c.box(xs[i], xs[i + 1], TOP - 0.008, TOP, zs[j], zs[j + 1], slot="enamel", bev=0,
                                seg=1))
    p.add("body", kit.cyl(0.014, -HW, HW, (TOP - 0.010, FRONT - 0.016), "x", 12, slot="wood", bev=0.001))
    # the book-stop ledge along the back of the top, on two end supports
    p.add("body", c.box(-0.800, 0.800, TOP + 0.055, TOP + 0.075, BACK + 0.020, BACK + 0.085, slot="wood",
                        bev=0.003, seg=1))
    for s in (-1, 1):
        x0, x1 = sorted((s * 0.740, s * 0.800))
        p.add("body", c.box(x0, x1, TOP, TOP + 0.075, BACK + 0.020, BACK + 0.085, slot="wood", bev=0.002,
                            seg=1))
    # a small stack of returned books at the top's left end, spines to the front
    y = TOP
    for w, h, d, turn, slot in ((0.210, 0.038, 0.150, 0.10, "fabric"), (0.190, 0.032, 0.140, -0.06,
                                                                     "paper"),
                                (0.170, 0.028, 0.125, 0.18, "plastic")):
        cx, cz = -0.640, 0.120
        got = [c.box(cx - w / 2, cx + w / 2, y, y + 0.004, cz - d / 2, cz + d / 2, slot=slot, bev=0.001,
                     seg=1),
               c.box(cx - w / 2, cx + w / 2, y + h - 0.004, y + h, cz - d / 2, cz + d / 2, slot=slot,
                     bev=0.001, seg=1),
               c.box(cx - w / 2, cx - w / 2 + 0.009, y, y + h, cz - d / 2, cz + d / 2, slot=slot, bev=0.003,
                     seg=1),
               c.box(cx - w / 2 + 0.008, cx + w / 2 - 0.006, y + 0.004, y + h - 0.004, cz - d / 2 + 0.006,
                     cz + d / 2 - 0.006, slot="paper", bev=0.001, seg=1)]
        for q in got:
            p.add("body", q.rot("Y", turn, (cx, y, cz)))
        y += h


def library_counter():
    p = c.Prop("library_counter", "library_counter")
    carcass(p)
    return_slot(p)
    staff_side(p)
    top(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.55)
    p.anchors["interact"] = (0.0, 0.80, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"library_counter": library_counter}
