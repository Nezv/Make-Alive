"""The loading-bay door (S107 batch 36), not lootable: `loading_bay_door`. 2.80 x 2.50 x 0.24 m.

Flat backed against the loading-room wall it serves, standing on the floor about its origin: a sectional
overhead door in four horizontal sections between two side tracks, each section carrying three raised
panels, hinges and a dark seam between sections, a bottom bar with a rubber seal and a pull handle and
lock in its middle, and a header panel above the tracks."""
import math

import common as c
from common import kit

W, H, D = 2.80, 2.50, 0.24
HW, BACK, FRONT = W / 2, -D / 2, D / 2
FACE = 0.045                       # the sections' front face; tracks stand proud of it to FRONT
SECTIONS = ((0.085, 0.640), (0.675, 1.205), (1.240, 1.770), (1.805, 2.335))   # undersides and tops
TRACK_X = 1.315                    # inner face of each side track


def tracks(p):
    # the side tracks: channels running the full height at both edges, with a header above the door
    for sx in (-1, 1):
        x0, x1 = sorted((sx * TRACK_X, sx * HW))
        p.add("body", c.box(x0, x1, 0.0, H, BACK, FRONT, slot="metal", bev=0.006, seg=2))
        # the track's dark inner channel, seen as a slot down its inner face
        ix0, ix1 = sorted((sx * TRACK_X, sx * (TRACK_X + 0.030)))
        p.add("body", c.box(ix0, ix1, 0.060, 2.340, 0.010, FRONT - 0.015, slot="plastic", bev=0.001, seg=1))
        # roller brackets and end stops on the track face
        for y in (0.450, 1.050, 1.650, 2.200):
            bx0, bx1 = sorted((sx * TRACK_X, sx * (TRACK_X + 0.065)))
            p.add("body", c.box(bx0, bx1, y - 0.045, y + 0.045, 0.040, 0.082, slot="metal", bev=0.003, seg=1))
            p.add("body", kit.cyl(0.026, 0.040, 0.080, (sx * (TRACK_X + 0.020), y), "z", 12, slot="plastic", bev=0.001))
    # header above the door, between the tracks, with a seam under it
    p.add("body", c.box(-TRACK_X, TRACK_X, 2.365, H, BACK, FACE + 0.010, slot="metal", bev=0.005, seg=2))
    p.add("body", c.box(-TRACK_X, TRACK_X, 2.335, 2.365, FACE - 0.005, FACE + 0.014, slot="plastic", bev=0.001, seg=1))
    # the wall-side backing board behind the sections, flat at the back
    p.add("body", c.box(-TRACK_X, TRACK_X, 0.060, 2.365, BACK, BACK + 0.020, slot="metal", bev=0.001, seg=1))
    # anchor bolts up both tracks
    for sx in (-1, 1):
        for y in (0.220, 0.850, 1.480, 2.110):
            p.add("body", kit.lathe([(FRONT - 0.009, 0.014), (FRONT - 0.004, 0.010)], (sx * 1.360, y, 0), "z", 10,
                                    slot="plastic", bev=0))


def panel_mould(p, x0, x1, y0, y1):
    # a raised panel's moulding: four thin bars standing on the section face, corners mitred by overlap
    t = 0.028
    p.add("body", c.box(x0, x1, y1 - t, y1, FACE, FACE + 0.014, slot="enamel", bev=0.002, seg=1))
    p.add("body", c.box(x0, x1, y0, y0 + t, FACE, FACE + 0.014, slot="enamel", bev=0.002, seg=1))
    p.add("body", c.box(x0, x0 + t, y0, y1, FACE, FACE + 0.014, slot="enamel", bev=0.002, seg=1))
    p.add("body", c.box(x1 - t, x1, y0, y1, FACE, FACE + 0.014, slot="enamel", bev=0.002, seg=1))


def sections(p):
    for i, (y0, y1) in enumerate(SECTIONS):
        # the section slab itself
        p.add("body", c.box(-TRACK_X, TRACK_X, y0, y1, BACK + 0.020, FACE, slot="enamel", bev=0.004, seg=2))
        # three raised panels across it
        for x0, x1 in ((-1.210, -0.470), (-0.395, 0.395), (0.470, 1.210)):
            panel_mould(p, x0, x1, y0 + 0.070, y1 - 0.070)
        # the dark seam between this section and the one below (none under the bottom section)
        if i > 0:
            p.add("body", c.box(-TRACK_X, TRACK_X, y0 - 0.035, y0, FACE - 0.004, FACE + 0.004, slot="plastic",
                                bev=0.001, seg=1))
        # hinge barrels at the section's bottom edge, on the face
        if i > 0:
            for x in (-0.860, 0.0, 0.860):
                p.add("body", kit.cyl(0.020, x - 0.070, x + 0.070, (y0 - 0.017, FACE + 0.010), "x", 12,
                                      slot="metal", bev=0.001))
    # the bottom bar: heavier, with the rubber floor seal under it
    p.add("body", c.box(-TRACK_X, TRACK_X, 0.085, 0.165, BACK + 0.018, FACE + 0.012, slot="metal", bev=0.004, seg=1))
    p.add("body", c.box(-TRACK_X, TRACK_X, 0.0, 0.085, BACK + 0.030, FACE - 0.020, slot="plastic", bev=0.004, seg=1))
    # ribs on the bottom bar and its end caps
    for x in (-1.100, -0.550, 0.550, 1.100):
        p.add("body", c.box(x - 0.040, x + 0.040, 0.095, 0.155, FACE + 0.012, FACE + 0.020, slot="metal", bev=0.002, seg=1))
    # the pull handle and lock in the middle of the bottom section
    for x in (-0.130, 0.130):
        p.add("body", kit.cyl(0.011, FACE + 0.010, FACE + 0.040, (x, 0.340), "z", 10, slot="metal", bev=0.001))
    p.add("body", kit.cyl(0.014, -0.140, 0.140, (0.340, FACE + 0.042), "x", 12, slot="metal", bev=0.001))
    p.add("body", kit.cyl(0.017, -0.085, 0.085, (0.340, FACE + 0.042), "x", 12, slot="plastic", bev=0.001))
    p.add("body", c.box(-0.045, 0.045, 0.470, 0.560, FACE, FACE + 0.010, slot="plastic", bev=0.002, seg=1))
    p.add("body", kit.lathe([(FACE + 0.008, 0.018), (FACE + 0.013, 0.013)], (0.0, 0.515, 0), "z", 14, slot="metal", bev=0))
    # warning stripes of blank plates low on the bottom section's ends (no text, no colour: grey bars)
    for sx in (-1, 1):
        for j in range(3):
            x = sx * (1.180 - j * 0.110)
            p.add("body", c.box(x - 0.035, x + 0.035, 0.150, 0.210, FACE + 0.001, FACE + 0.006, slot="plastic",
                                bev=0.001, seg=1))


def loading_bay_door():
    p = c.Prop("loading_bay_door", "loading_bay_door")
    tracks(p)
    sections(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.60)
    p.anchors["interact"] = (0.0, 0.36, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"loading_bay_door": loading_bay_door}
