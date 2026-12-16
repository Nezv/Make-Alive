"""The reception counter (S107 batch 38), not lootable: `reception_counter`. 2.40 x 1.135 x 0.75 m.

Free standing serving counter for hospital, police and school receptions,
public side to the front (+z): a panelled cabinet on a recessed kick under a
thick overhanging top, a long transaction window with two sliding panes and a
pass ledge across its front frieze, and on the staff side drawers, a cupboard
and an open knee recess. Distinct from `nurse_counter` (tiered top) and
`pharmacy_counter` (screen on posts above the worktop)."""
import math

import common as c
from common import kit

W, H, D = 2.40, 1.135, 0.75
HW, BACK, FRONT = W / 2, -D / 2, D / 2
TOP = 1.075                     # the top face of the worktop slab
CAR0, CAR1 = 0.085, 1.020       # the carcass between kick and top
FRONT_FACE = 0.300              # the public face of the carcass


def carcass(p):
    # recessed kick, then end panels full depth so the ends read solid
    p.add("body", c.box(-1.130, 1.130, 0.0, CAR0, BACK + 0.055, FRONT - 0.120, slot="plastic", bev=0.004))
    for s in (-1, 1):
        x0, x1 = sorted((s * (HW - 0.045), s * HW))
        p.add("body", c.box(x0, x1, CAR0, CAR1, BACK, FRONT - 0.020, slot="wood", bev=0.005, seg=2))
        p.add("body", c.box(x0, x1, 0.240, 0.780, BACK + 0.090, FRONT - 0.110, slot="fabric", bev=0.002, seg=1))
    # vertical dividers between the staff bays, and the front panel behind the trim
    for x in (-0.400, 0.400):
        p.add("body", c.box(x - 0.012, x + 0.012, CAR0, CAR1, BACK + 0.065, FRONT_FACE, slot="wood", bev=0.001,
                            seg=1))
    p.add("body", c.box(-HW + 0.045, HW - 0.045, CAR0, CAR1, 0.245, FRONT_FACE, slot="wood", bev=0.003, seg=1))
    # top and bottom boards tying the bays together
    p.add("body", c.box(-HW + 0.045, HW - 0.045, CAR1 - 0.022, CAR1, BACK + 0.065, FRONT_FACE, slot="wood",
                        bev=0.001, seg=1))
    p.add("body", c.box(-HW + 0.045, HW - 0.045, CAR0, CAR0 + 0.022, BACK + 0.065, FRONT_FACE, slot="wood",
                        bev=0.001, seg=1))


def public_front(p):
    # three panelled rectangles low on the public face, mouldings of four bars
    zf = FRONT_FACE
    for cx in (-0.780, 0.0, 0.780):
        x0, x1, y0, y1 = cx - 0.300, cx + 0.300, 0.190, 0.600
        t = 0.030
        for a, b, ya, yb in ((x0, x1, y1 - t, y1), (x0, x1, y0, y0 + t), (x0, x0 + t, y0, y1),
                             (x1 - t, x1, y0, y1)):
            p.add("body", c.box(a, b, ya, yb, zf, zf + 0.014, slot="wood", bev=0.002, seg=1))
        p.add("body", c.box(x0 + t + 0.004, x1 - t - 0.004, y0 + t + 0.004, y1 - t - 0.004, zf + 0.001,
                            zf + 0.006, slot="fabric", bev=0.001, seg=1))
    # a skirting groove low on the front and a shadow gap under the pass ledge
    p.add("body", c.box(-HW + 0.045, HW - 0.045, 0.120, 0.145, zf, zf + 0.008, slot="plastic", bev=0.001, seg=1))
    p.add("body", c.box(-HW + 0.045, HW - 0.045, 0.645, 0.675, zf, zf + 0.010, slot="plastic", bev=0.001, seg=1))


def transaction_window(p):
    # the sliding-pane window across the front frieze: two dark panes offset in z
    y0, y1 = 0.810, 0.985
    # frame posts and rails standing proud of the carcass face
    for x0, x1 in ((-HW + 0.045, -HW + 0.110), (HW - 0.110, HW - 0.045)):
        p.add("body", c.box(x0, x1, y0 - 0.020, y1 + 0.020, FRONT_FACE, FRONT_FACE + 0.022, slot="metal",
                            bev=0.002, seg=1))
    p.add("body", c.box(-HW + 0.045, HW - 0.045, y1, y1 + 0.020, FRONT_FACE, FRONT_FACE + 0.022, slot="metal",
                        bev=0.002, seg=1))
    p.add("body", c.box(-HW + 0.045, HW - 0.045, y0 - 0.018, y0 + 0.012, FRONT_FACE, FRONT_FACE + 0.030,
                        slot="metal", bev=0.003, seg=1))
    # panes in three tiles each, the right pane standing proud of the left
    for (x0, x1, z0) in ((-1.090, -0.015, FRONT_FACE + 0.006), (0.015, 1.090, FRONT_FACE + 0.020)):
        step = (x1 - x0) / 3
        for i in range(3):
            p.add("body", c.box(x0 + i * step, x0 + (i + 1) * step, y0 + 0.012, y1, z0, z0 + 0.010, slot="plastic",
                                bev=0.0008, seg=1))
    # the meeting stile where the panes overlap, and their pull handles
    p.add("body", c.box(-0.030, 0.030, y0 + 0.012, y1, FRONT_FACE + 0.020, FRONT_FACE + 0.036, slot="metal",
                        bev=0.002, seg=1))
    for x, z in ((-0.080, FRONT_FACE + 0.016), (0.080, FRONT_FACE + 0.030)):
        p.add("body", kit.cyl(0.008, z, z + 0.022, (x, 0.900), "z", 10, slot="metal", bev=0.001))
        p.add("body", kit.cyl(0.010, 0.850, 0.950, (x, z + 0.024), "y", 10, slot="metal", bev=0.001))
    # the pass ledge under the window, a shallow enamel shelf for forms
    p.add("body", c.box(-0.900, 0.900, 0.768, 0.792, FRONT_FACE - 0.010, FRONT, slot="enamel",
                        bev=0.004, seg=2))
    # a few forms left on the pass ledge at its left end
    for i, turn in enumerate((0.08, -0.04)):
        sheet = c.box(-0.830, -0.530, 0.792 + i * 0.0025, 0.7945 + i * 0.0025, FRONT_FACE + 0.010, 0.355,
                      slot="paper", bev=0.0005, seg=1)
        p.add("body", sheet.rot("Y", turn, (-0.680, 0.792, 0.330)))


def staff_side(p):
    zb = BACK + 0.065          # the staff face of the carcass boards
    # three chart drawers in the left bay
    for y0, y1 in ((0.150, 0.390), (0.420, 0.660), (0.690, 0.930)):
        p.add("body", c.box(-1.135, -0.425, y0, y1, zb - 0.040, zb, slot="wood", bev=0.004, seg=1))
        hy = y1 - 0.055
        for x in (-0.980, -0.580):
            p.add("body", kit.cyl(0.009, zb - 0.052, zb - 0.040, (x, hy), "z", 10, slot="metal", bev=0.001))
        p.add("body", kit.cyl(0.011, -1.115, -0.445, (hy, zb - 0.052), "x", 12, slot="metal", bev=0.001))
        p.add("body", c.box(-0.850, -0.710, y1 - 0.130, y1 - 0.098, zb - 0.046, zb - 0.040, slot="metal",
                            bev=0.001, seg=1))
    # a cupboard door in the right bay, knob at its opening edge
    p.add("body", c.box(0.425, 1.135, 0.150, 0.930, zb - 0.040, zb, slot="wood", bev=0.004, seg=1))
    p.add("body", c.box(0.475, 1.085, 0.210, 0.870, zb - 0.046, zb - 0.040, slot="fabric", bev=0.001, seg=1))
    p.add("body", kit.lathe([(zb - 0.040, 0.019), (zb - 0.058, 0.013)], (0.500, 0.540, 0), "z", 14, slot="metal",
                            bev=0))
    p.add("body", kit.lathe([(zb - 0.058, 0.013), (zb - 0.062, 0.0)], (0.500, 0.540, 0), "z", 14, slot="plastic",
                            bev=0))
    # the centre bay is an open knee recess: a modesty strip at its top and a footrest bar
    p.add("body", c.box(-0.388, 0.388, 0.760, CAR1, zb, zb + 0.018, slot="wood", bev=0.002, seg=1))
    p.add("body", kit.cyl(0.014, -0.340, 0.340, (0.180, zb - 0.030), "x", 12, slot="metal", bev=0.001))
    for x in (-0.340, 0.340):
        p.add("body", kit.cyl(0.009, zb - 0.030, zb + 0.010, (x, 0.180), "z", 10, slot="metal", bev=0.001))


def top(p):
    # the thick worktop overhanging the public face and both ends; TOP is its top face
    p.add("body", c.box(-HW, HW, CAR1, TOP - 0.010, BACK, FRONT, slot="wood", bev=0.006, seg=2))
    # the enamel skin on top of it in tiles, so no wide face spans the worktop
    xs = (-HW, -0.600, 0.0, 0.600, HW)
    zs = (BACK, 0.0, FRONT)
    for i in range(4):
        for j in range(2):
            p.add("body", c.box(xs[i], xs[i + 1], TOP - 0.010, TOP, zs[j], zs[j + 1], slot="enamel", bev=0, seg=1))
    # there is no raised tier: the worktop's front edge carries a rounded nose strip
    p.add("body", kit.cyl(0.016, -HW, HW, (TOP - 0.012, FRONT - 0.018), "x", 12, slot="wood", bev=0.001))
    # a document tray and a blank pad on the staff side of the top, rising to the stated height
    p.add("body", c.box(-1.050, -0.780, TOP, TOP + 0.017, BACK + 0.040, -0.120, slot="plastic",
                        bev=0.002, seg=1))
    for sx in (-1, 1):
        x0, x1 = sorted((-0.915 - sx * 0.120, -0.915 - sx * 0.135))
        p.add("body", c.box(x0, x1, TOP, TOP + 0.060, BACK + 0.040, -0.120, slot="plastic",
                            bev=0.002, seg=1))
    for i in range(3):
        p.add("body", c.box(-1.020, -0.810, TOP + 0.017 + i * 0.003, TOP + 0.020 + i * 0.003, BACK + 0.070,
                            -0.150, slot="paper", bev=0.0005, seg=1))
    p.add("body", c.box(0.620, 0.910, TOP, TOP + 0.006, -0.260, -0.040, slot="paper", bev=0.001, seg=1))


def reception_counter():
    p = c.Prop("reception_counter", "reception_counter")
    carcass(p)
    public_front(p)
    transaction_window(p)
    staff_side(p)
    top(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.60)
    p.anchors["interact"] = (0.0, 0.90, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"reception_counter": reception_counter}
