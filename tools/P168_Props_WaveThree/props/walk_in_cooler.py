"""The walk-in cooler (S107 batch 45), not lootable: `walk_in_cooler`. 2.20 x 2.30 x 1.76 m.

Against the wall in the burger and supermarket cold storage rooms and the
military kitchen, flat backed: a wide insulated panel box whose front is
tiled in enamel panels over a dark core so the cam-lock seams read, a heavy
inset door with external hinges, a grab-bar latch, a small window and a
door closer, louvred vents low on the right panel and a condensing unit
with two fan grilles sitting on its roof. Wider and panel-built, with no
glass shelves, unlike the `display_fridge` and `drink_cooler`."""
import math

import common as c
from common import kit

W, H, D = 2.20, 2.30, 1.76
HW, BACK, FRONT = W / 2, -D / 2, D / 2
BODY_H = 1.950
FACE = 0.800                      # the front panels' face; the door stands proud of it
DOOR_X0, DOOR_X1 = -0.950, -0.100
DOOR_Y0, DOOR_Y1 = 0.120, 1.880


def carcass(p):
    # dark core behind the panel seams, then the enamel tiles over it
    p.add("body", c.box(-HW, HW, 0.060, BODY_H, BACK, FACE - 0.030, slot="plastic", bev=0.003, seg=1))
    p.add("body", c.box(-HW + 0.020, HW - 0.020, 0.0, 0.060, BACK + 0.030, FACE - 0.060, slot="plastic",
                        bev=0.003, seg=1))
    cols = (-HW, -0.550, 0.0, 0.550, HW)
    rows = (0.060, 1.020, BODY_H)
    for i in range(4):
        for j in range(2):
            x0, x1 = cols[i] + 0.006, cols[i + 1] - 0.006
            y0, y1 = rows[j] + 0.006, rows[j + 1] - 0.006
            p.add("body", c.box(x0, x1, y0, y1, FACE - 0.030, FACE, slot="enamel", bev=0.002, seg=1))
    # panel seams down both flanks, and cam-lock buttons at the front panel corners
    for s in (-1, 1):
        x0, x1 = sorted((s * (HW - 0.004), s * HW))
        for z in (-0.550, 0.0, 0.550):
            p.add("body", c.box(x0, x1, 0.060, BODY_H, z - 0.006, z + 0.006, slot="plastic", bev=0, seg=1))
        p.add("body", c.box(x0, x1, 1.020, 1.032, BACK + 0.010, FACE - 0.030, slot="plastic", bev=0, seg=1))
    for x in (-0.990, -0.440, 0.110, 0.660):
        for y in (0.150, 1.860):
            p.add("body", kit.cyl(0.021, FACE - 0.002, FACE + 0.014, (x, y), "z", 12, slot="metal", bev=0.001))
    # the roof trim and the louvred vent low on the right-hand front panel
    p.add("body", c.box(-HW, HW, BODY_H, BODY_H + 0.050, BACK, FACE, slot="metal", bev=0.003, seg=1))
    for i in range(5):
        y = 0.300 + 0.055 * i
        p.add("body", c.box(0.620, 0.980, y, y + 0.022, FACE, FACE + 0.010, slot="plastic", bev=0.001, seg=1))


def door(p):
    # the door slab, inset in the left of the front, with a raised border and kick plate
    p.add("body", c.box(DOOR_X0, DOOR_X1, DOOR_Y0, DOOR_Y1, FACE - 0.025, FRONT - 0.055, slot="metal",
                        bev=0.005, seg=1))
    for a, b, ya, yb in ((DOOR_X0 + 0.055, DOOR_X0 + 0.090, DOOR_Y0 + 0.055, DOOR_Y1 - 0.055),
                         (DOOR_X1 - 0.090, DOOR_X1 - 0.055, DOOR_Y0 + 0.055, DOOR_Y1 - 0.055),
                         (DOOR_X0 + 0.055, DOOR_X1 - 0.055, DOOR_Y0 + 0.055, DOOR_Y0 + 0.090),
                         (DOOR_X0 + 0.055, DOOR_X1 - 0.055, DOOR_Y1 - 0.090, DOOR_Y1 - 0.055)):
        p.add("body", c.box(a, b, ya, yb, FRONT - 0.055, FRONT - 0.040, slot="plastic", bev=0.002, seg=1))
    p.add("body", c.box(DOOR_X0 + 0.030, DOOR_X1 - 0.030, DOOR_Y0 + 0.015, DOOR_Y0 + 0.075,
                        FRONT - 0.055, FRONT - 0.038, slot="plastic", bev=0.002, seg=1))
    # a small dark window high on the door, in a metal frame
    p.add("body", c.box(-0.680, -0.370, 1.480, 1.680, FRONT - 0.055, FRONT - 0.042, slot="metal",
                        bev=0.002, seg=1))
    p.add("body", c.box(-0.650, -0.400, 1.508, 1.652, FRONT - 0.043, FRONT - 0.034, slot="plastic",
                        bev=0.001, seg=1))
    # three external hinges down the door's left edge
    for y in (0.450, 1.000, 1.550):
        p.add("body", c.box(DOOR_X0 - 0.045, DOOR_X0 + 0.030, y - 0.060, y + 0.060, FACE, FRONT - 0.030,
                            slot="metal", bev=0.002, seg=1))
        p.add("body", kit.cyl(0.026, y - 0.085, y + 0.085, (DOOR_X0 - 0.030, FRONT - 0.048), "y", 14,
                              slot="plastic", bev=0.001))
    # the grab-bar latch at the door's right edge: two mounts, a vertical bar and its latch box
    hx = DOOR_X1 - 0.085
    for y in (0.780, 1.380):
        p.add("body", kit.cyl(0.017, FRONT - 0.055, FRONT - 0.012, (hx, y), "z", 12, slot="metal", bev=0.001))
    p.add("body", kit.cyl(0.016, 0.770, 1.390, (hx, FRONT - 0.020), "y", 12, slot="metal", bev=0.001))
    p.add("body", c.box(hx - 0.045, hx + 0.045, 1.020, 1.145, FRONT - 0.055, FRONT - 0.028, slot="plastic",
                        bev=0.003, seg=1))
    # the door closer: a body on the door's top rail and an arm reaching back to the frame
    p.add("body", c.box(DOOR_X0 + 0.120, DOOR_X0 + 0.420, DOOR_Y1 - 0.010, DOOR_Y1 + 0.045,
                        FRONT - 0.070, FRONT - 0.045, slot="metal", bev=0.002, seg=1))
    p.add("body", c.box(DOOR_X0 + 0.180, DOOR_X0 + 0.205, DOOR_Y1 - 0.010, DOOR_Y1 + 0.040,
                        FACE - 0.010, FRONT - 0.050, slot="metal", bev=0.001, seg=1))
    # the threshold ramp at the door's foot
    p.add("body", c.box(DOOR_X0 - 0.020, DOOR_X1 + 0.020, 0.0, 0.045, FACE - 0.020, FRONT,
                        slot="metal", bev=0.002, seg=1))


def roof_unit(p):
    # the condensing unit on the roof: a cased box on four feet with two fan grilles on its face
    ux0, ux1, uz0, uz1 = -0.350, 0.850, -0.750, 0.150
    for x in (ux0 + 0.080, ux1 - 0.080):
        for z in (uz0 + 0.080, uz1 - 0.080):
            p.add("body", c.box(x - 0.035, x + 0.035, BODY_H + 0.050, BODY_H + 0.110, z - 0.035, z + 0.035,
                                slot="plastic", bev=0.002, seg=1))
    p.add("body", c.box(ux0, ux1, BODY_H + 0.110, H - 0.025, uz0, uz1, slot="metal", bev=0.006, seg=1))
    p.add("body", c.box(ux0 - 0.020, ux1 + 0.020, H - 0.025, H, uz0 - 0.020, uz1 + 0.020, slot="metal",
                        bev=0.003, seg=1))
    for cx in (0.050, 0.550):
        cy = (BODY_H + 0.110 + H - 0.025) / 2
        p.add("body", kit.cyl(0.115, uz1 - 0.002, uz1 + 0.006, (cx, cy), "z", 20, slot="plastic", bev=0))
        ring_pts = [(cx + 0.125 * math.cos(2 * math.pi * i / 20), cy + 0.125 * math.sin(2 * math.pi * i / 20),
                     uz1 + 0.008) for i in range(20)]
        p.add("body", c.tube(ring_pts, 0.008, 8, closed=True, slot="metal"))
        p.add("body", kit.cyl(0.028, uz1 + 0.004, uz1 + 0.014, (cx, cy), "z", 12, slot="metal", bev=0.001))
        for a in (0.0, math.radians(60), math.radians(120)):
            bar = c.box(cx - 0.004, cx + 0.004, cy - 0.115, cy + 0.115, uz1 + 0.006, uz1 + 0.012,
                        slot="metal", bev=0, seg=1)
            p.add("body", bar.rot("Z", a, (cx, cy, uz1 + 0.009)))
def walk_in_cooler():
    p = c.Prop("walk_in_cooler", "walk_in_cooler")
    carcass(p)
    door(p)
    roof_unit(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.60)
    p.anchors["interact"] = (DOOR_X1 - 0.085, 1.08, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"walk_in_cooler": walk_in_cooler}
