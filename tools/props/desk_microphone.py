"""The desk microphone (S107 batch 41), not lootable: `desk_microphone`. 0.18 x 0.44 x 0.28 m.

Its origin is at its own bottom: the room lifts it onto a desk in the radio room. A weighted round base with a
push switch and tally lamp on top, a flexible gooseneck curving up and forward, and a ribbed capsule head
tilted up towards the speaker, its cable trailing off the back of the base."""
import math

import common as c
from common import kit

W, H, D = 0.18, 0.44, 0.28
HW = W / 2
BACK, FRONT = -0.12, 0.16


def base(p):
    prof = [(0.0, 0.0), (0.0, 0.072), (0.010, 0.082), (0.026, 0.078), (0.038, 0.054), (0.042, 0.0)]
    p.add("body", kit.lathe(prof, (0.0, 0.0, 0.0), "y", 28, slot="plastic", bev=0))
    p.add("body", kit.cyl(0.050, 0.040, 0.048, (0.0, 0.0), "y", 24, slot="metal", bev=0.001))
    # the push-to-talk switch and its lamp, on the front of the base top
    p.add("body", c.box(-0.021, 0.021, 0.044, 0.054, 0.042, 0.074, slot="enamel", bev=0.003, seg=1))
    p.add("body", kit.cyl(0.006, 0.052, 0.059, (0.0, 0.078), "y", 12, slot="plastic", bev=0))
    # the cable out of the back of the base, lying along the desk
    cable = [(0.0, 0.028, -0.068), (0.028, 0.014, -0.100), (0.064, 0.006, -0.114)]
    p.add("body", c.tube(cable, 0.004, 6, closed=False, slot="plastic"))


def head(p):
    neck = [(0.0, 0.045, -0.010), (0.0, 0.140, -0.015), (0.0, 0.240, -0.005), (0.0, 0.310, 0.025),
            (0.0, 0.345, 0.052)]
    p.add("body", c.tube(neck, 0.008, 10, closed=False, slot="plastic"))
    pivot = (0.0, 0.345, 0.052)
    prof = [(0.0, 0.0), (0.008, 0.016), (0.022, 0.0215), (0.084, 0.0215), (0.100, 0.016), (0.108, 0.0)]
    pieces = [kit.lathe(prof, pivot, "z", 20, slot="plastic", bev=0)]
    for t in (0.032, 0.056, 0.080):     # the capsule's grille ribs
        pieces.append(kit.cyl(0.0230, pivot[2] + t - 0.002, pivot[2] + t + 0.002, (0.0, pivot[1]), "z", 20,
                              slot="metal", bev=0))
    pieces.append(kit.cyl(0.013, pivot[2] - 0.014, pivot[2], (0.0, pivot[1]), "z", 14, slot="metal", bev=0.001))
    tilt = -0.85
    for q in pieces:
        p.add("body", q.rot("X", tilt, pivot))


def desk_microphone():
    p = c.Prop("desk_microphone", "desk_microphone")
    base(p)
    head(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.45)
    p.anchors["interact"] = (0.0, 0.30, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"desk_microphone": desk_microphone}
