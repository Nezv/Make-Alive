"""The conference phone (S107 batch 32), not lootable: `conference_phone`. 0.30 x 0.07 x 0.24 m.

Its origin is at its own bottom: the room lifts it onto a conference table. A low triangular speakerphone, wide at
the back and pointed at the front: a speaker grille in the middle, a small display and soft keys behind it, button
clusters either side and the cable socket in the back edge."""
import math

import common as c
from common import kit

W, H, D = 0.30, 0.07, 0.24
HW, BACK, FRONT = W / 2, -D / 2, D / 2


def phone(p):
    tri = [(-0.135, -0.095), (0.135, -0.095), (0.0, 0.105)]       # (x, z), point to the front
    p.add("body", kit.plan(tri, 0.0, 0.014, r=0.018, slot="plastic", bev=0.002, seg=1))
    body = kit.plan(tri, 0.012, 0.052, r=0.020, slot="plastic", bev=0.004, seg=2)
    p.add("body", body)
    p.add("body", kit.plan([(-0.112, -0.075), (0.112, -0.075), (0.0, 0.082)], 0.052, 0.060, r=0.018,
                           slot="fabric", bev=0.002, seg=1))
    # the speaker grille: slots across the front half of the top panel, narrowing towards its point.
    # The panel is itself a triangle (apex z 0.082, back corners x +-0.112 at z -0.075), so every
    # control sits well inside it, on the panel's top face at y 0.060.
    for z, half in ((-0.008, 0.055), (0.005, 0.045), (0.018, 0.034), (0.031, 0.024)):
        p.add("body", c.box(-half, half, 0.059, 0.0625, z, z + 0.006, slot="plastic", bev=0.001, seg=1))
    p.add("body", kit.cyl(0.010, 0.059, 0.064, (0.0, 0.048), "y", 14, slot="enamel", bev=0.001))
    # the display and the soft keys behind the grille
    p.add("body", c.box(-0.042, 0.042, 0.060, 0.064, -0.072, -0.038, slot="metal", bev=0.001, seg=1))
    for x in (-0.028, 0.0, 0.028):
        p.add("body", kit.cyl(0.009, 0.059, 0.064, (x, -0.024), "y", 12, slot="enamel", bev=0.001))
    # button clusters left and right of the display, mirrored, and a microphone hole at each back corner
    for s in (-1, 1):
        for ax, az in ((0.052, -0.030), (0.076, -0.044), (0.052, -0.056), (0.076, -0.068)):
            p.add("body", kit.cyl(0.0085, 0.059, 0.0635, (s * ax, az), "y", 12, slot="enamel", bev=0.001))
        p.add("body", kit.cyl(0.006, 0.059, 0.062, (s * 0.088, -0.060), "y", 10, slot="plastic", bev=0))
    # the cable socket in the middle of the back edge
    p.add("body", c.box(-0.022, 0.022, 0.022, 0.040, -0.112, BACK + 0.002, slot="plastic", bev=0.002, seg=1))


def conference_phone():
    p = c.Prop("conference_phone", "conference_phone")
    phone(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.60)
    p.anchors["interact"] = (0.0, 0.06, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"conference_phone": conference_phone}
