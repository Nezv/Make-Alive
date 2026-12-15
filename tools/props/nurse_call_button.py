"""The nurse call button panel (S107 batch 36), not lootable: `nurse_call_button`. 0.24 x 0.30 x 0.08 m.

Wall-hung beside the bed head in the ward, recovery and single rooms, flat backed so the origin is at the
cord loop's lowest point and the room lifts it to hand height. An enamel wall plate carrying a large round
call button with a bezel ring, a smaller cancel button, a blank instruction plate above the call button
(no text), an indicator lamp dome and speaker slots, with a short cord dropping from its base to a wall clip."""
import math

import common as c
from common import kit

W, H, D = 0.24, 0.30, 0.08
HW, BACK, FRONT = W / 2, -D / 2, D / 2
PLATE_Y0 = 0.075                   # the plate's underside; the cord loop hangs below it to the origin


def plate(p):
    # the wall plate itself, flat backed, and a smaller face plate standing proud of it
    p.add("body", c.box(-HW, HW, PLATE_Y0, H, BACK, BACK + 0.022, slot="enamel", bev=0.006, seg=2))
    p.add("body", c.box(-0.100, 0.100, PLATE_Y0 + 0.018, H - 0.018, BACK + 0.022, 0.018, slot="enamel", bev=0.005, seg=2))
    # corner screws in the face plate
    for x in (-0.088, 0.088):
        for y in (PLATE_Y0 + 0.032, H - 0.032):
            p.add("body", kit.lathe([(0.018, 0.0075), (0.021, 0.0055)], (x, y, 0), "z", 10, slot="metal", bev=0))
    # the instruction plate above the call button: a blank enamel card in a metal frame (no text)
    p.add("body", c.box(-0.070, 0.070, 0.238, 0.272, 0.018, 0.027, slot="metal", bev=0.002, seg=1))
    p.add("body", c.box(-0.064, 0.064, 0.243, 0.267, 0.027, 0.030, slot="paper", bev=0.001, seg=1))


def controls(p):
    # the big call button, left of centre: bezel ring, dark button face and a pale centre dot
    cx, cy = -0.038, 0.172
    p.add("body", kit.lathe([(0.016, 0.046), (0.024, 0.044), (0.028, 0.038)], (cx, cy, 0), "z", 24, slot="metal", bev=0))
    p.add("body", kit.cyl(0.036, 0.024, 0.034, (cx, cy), "z", 24, slot="plastic", bev=0.001))
    p.add("body", kit.cyl(0.012, 0.034, 0.037, (cx, cy), "z", 16, slot="enamel", bev=0.001))
    # the smaller cancel button to its right and below, with its own bezel
    bx, by = 0.062, 0.138
    p.add("body", kit.lathe([(0.016, 0.026), (0.022, 0.024)], (bx, by, 0), "z", 20, slot="metal", bev=0))
    p.add("body", kit.cyl(0.019, 0.022, 0.028, (bx, by), "z", 20, slot="fabric", bev=0.001))
    # the indicator lamp at the top right: a bezel and a small dome
    lx, ly = 0.082, 0.255
    p.add("body", kit.lathe([(0.016, 0.020), (0.021, 0.018)], (lx, ly, 0), "z", 16, slot="metal", bev=0))
    p.add("body", kit.cyl(0.013, 0.020, 0.027, (lx, ly), "z", 16, slot="enamel", bev=0.001))
    # speaker slots low on the right, and a small slider switch under the call button
    for i in range(4):
        y = 0.108 + i * 0.014
        p.add("body", c.box(0.038, 0.092, y, y + 0.006, 0.018, 0.021, slot="plastic", bev=0.0005, seg=1))
    p.add("body", c.box(-0.062, -0.014, 0.098, 0.112, 0.018, 0.024, slot="plastic", bev=0.002, seg=1))
    p.add("body", c.box(-0.050, -0.038, 0.100, 0.110, 0.024, 0.030, slot="enamel", bev=0.001, seg=1))


def cord(p):
    # the cord leaving the plate's base, drooping in a loop to a wall clip at its right
    p.add("body", kit.cyl(0.011, PLATE_Y0 - 0.018, PLATE_Y0 + 0.004, (-0.045, 0.010), "y", 10, slot="plastic", bev=0.001))
    loop = c.tube([(-0.045, PLATE_Y0 - 0.010, 0.010), (-0.045, 0.030, 0.012), (0.010, 0.0055, 0.010),
                   (0.065, 0.030, 0.008), (0.075, PLATE_Y0 - 0.005, 0.006)], 0.0045, 6, closed=False, slot="plastic")
    p.add("body", loop)
    # the clip the cord hangs on, screwed to the plate's foot
    p.add("body", c.box(0.062, 0.088, PLATE_Y0 - 0.002, PLATE_Y0 + 0.030, 0.0, 0.020, slot="metal", bev=0.002, seg=1))
    p.add("body", kit.lathe([(0.018, 0.006), (0.021, 0.004)], (0.075, PLATE_Y0 + 0.014, 0.0), "z", 10, slot="plastic", bev=0))


def nurse_call_button():
    p = c.Prop("nurse_call_button", "nurse_call_button")
    plate(p)
    controls(p)
    cord(p)
    p.anchors["front"] = (0.0, H / 2, FRONT + 0.35)
    p.anchors["interact"] = (-0.038, 0.172, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"nurse_call_button": nurse_call_button}
