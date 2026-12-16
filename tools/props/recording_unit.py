"""The interview recording unit (S107 batch 51), not lootable: `recording_unit`. 0.38 x 0.21 x 0.30 m.

Its origin is at its own bottom: the room lifts it onto the interview table. A wedge-bodied cassette deck
with a carry handle across its back top: the cassette window on the sloped face shows a tape cassette with
two toothed reels and the tape strip between them, a counter window on the flat at the back, transport
buttons in a row on the front face with the microphone and headphone sockets beside them, and level knobs
on the back top."""
import math

import common as c
from common import kit

W, H, D = 0.38, 0.21, 0.30
HW, BACK, FRONT = W / 2, -D / 2, D / 2
SLOPE = math.atan2(0.090, 0.225)               # the deck face: rises 0.09 over 0.225 going back
PC = (0.0, 0.130, 0.017)                       # the slope face's centre, parts on it turn about this


def body(p):
    for sx in (-1, 1):
        for sz in (-1, 1):
            p.add("body", kit.cyl(0.013, 0.0, 0.014, (sx * 0.150, sz * 0.105), "y", 10, slot="plastic", bev=0))
    prof = [(0.130, 0.012), (0.130, 0.085), (-0.095, 0.175), (-0.130, 0.175), (-0.130, 0.012)]
    p.add("body", kit.prism(prof, -0.170, 0.170, slot="plastic", bev=0.006, seg=2))
    # a seam strip low on each flank where the case splits
    for sx in (-1, 1):
        x0, x1 = sorted((sx * 0.168, sx * 0.173))
        p.add("body", c.box(x0, x1, 0.055, 0.068, -0.110, 0.110, slot="fabric", bev=0.001, seg=1))
    # the carry handle across the flat back top
    handle = [(-0.125, 0.175, -0.112), (-0.060, 0.197, -0.112), (0.0, 0.200, -0.112), (0.060, 0.197, -0.112),
              (0.125, 0.175, -0.112)]
    p.add("body", c.tube(handle, 0.008, 8, closed=False, slot="plastic"))


def on_slope(p, *pieces):
    for q in pieces:
        p.add("body", q.rot("X", SLOPE, PC))


def cassette(p):
    # the window frame and the cassette seen through it, on the slope
    on_slope(p, c.box(-0.128, 0.128, PC[1] - 0.006, PC[1] + 0.006, PC[2] - 0.078, PC[2] + 0.078,
                     slot="metal", bev=0.002, seg=1))
    on_slope(p, c.box(-0.112, 0.112, PC[1] + 0.004, PC[1] + 0.009, PC[2] - 0.064, PC[2] + 0.064,
                     slot="fabric", bev=0.001, seg=1))
    # the two reels: pale hubs with three dark teeth each, and the tape strip between them
    for sx in (-1, 1):
        cx = sx * 0.057
        on_slope(p, kit.cyl(0.029, PC[1] + 0.009, PC[1] + 0.015, (cx, PC[2]), "y", 20, slot="paper", bev=0.001))
        on_slope(p, kit.cyl(0.009, PC[1] + 0.015, PC[1] + 0.018, (cx, PC[2]), "y", 12, slot="plastic", bev=0))
        for k in range(3):
            a = 2 * math.pi * k / 3 + 0.5
            dx, dz = 0.019 * math.cos(a), 0.019 * math.sin(a)
            on_slope(p, kit.cyl(0.0065, PC[1] + 0.014, PC[1] + 0.017, (cx + dx, PC[2] + dz), "y", 8,
                                slot="plastic", bev=0))
    on_slope(p, c.box(-0.057, 0.057, PC[1] + 0.010, PC[1] + 0.013, PC[2] - 0.012, PC[2] + 0.012,
                      slot="plastic", bev=0.0008, seg=1))
    # the counter window above the cassette, on the slope's upper end
    on_slope(p, c.box(-0.055, 0.055, PC[1] + 0.004, PC[1] + 0.010, PC[2] - 0.100, PC[2] - 0.084,
                      slot="enamel", bev=0.001, seg=1))
    on_slope(p, c.box(0.018, 0.034, PC[1] + 0.010, PC[1] + 0.0115, PC[2] - 0.096, PC[2] - 0.088,
                      slot="plastic", bev=0, seg=1))


def controls(p):
    # transport buttons in a row on the front face
    for i in range(5):
        x = -0.120 + i * 0.048
        p.add("body", c.box(x - 0.016, x + 0.016, 0.038, 0.072, 0.130, 0.142, slot="enamel" if i == 2 else "plastic",
                            bev=0.002, seg=1))
    # microphone and headphone sockets at the right of the front face
    for x in (0.128, 0.155):
        p.add("body", kit.cyl(0.008, 0.130, 0.140, (x, 0.055), "z", 12, slot="metal", bev=0.001))
    # level knobs on the flat back top, either side of the handle's feet
    for sx in (-1, 1):
        p.add("body", kit.cyl(0.017, 0.175, 0.193, (sx * 0.150, -0.112), "y", 16, slot="plastic", bev=0.001))
        p.add("body", kit.cyl(0.007, 0.145, 0.160, (sx * 0.092, -0.112), "y", 12, slot="metal", bev=0.001))


def recording_unit():
    p = c.Prop("recording_unit", "recording_unit")
    body(p)
    cassette(p)
    controls(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.50)
    p.anchors["interact"] = (0.0, 0.055, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"recording_unit": recording_unit}
