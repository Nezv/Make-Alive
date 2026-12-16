"""The table microphone (S107 batch 51), not lootable: `table_microphone`. 0.20 x 0.26 x 0.22 m.

Its origin is at its own bottom: the room lifts it onto the interview table. A low rectangular base on a
thin plinth with a mute button and indicator strip on top, a short straight stem rising from a socket at
its back, and a large capsule head tilted up towards the speaker in front (+z), ribbed at its grille, its
cable trailing off the back of the base. Low and blocky; not the tall round-based `desk_microphone`."""
import common as c
from common import kit

W, H, D = 0.20, 0.26, 0.22
HW, BACK, FRONT = W / 2, -D / 2, D / 2
PIVOT = (0.0, 0.185, 0.015)                    # where the capsule meets the stem


def base(p):
    p.add("body", c.box(-0.090, 0.090, 0.0, 0.012, -0.060, 0.070, slot="fabric", bev=0.003, seg=1))
    p.add("body", c.box(-0.085, 0.085, 0.012, 0.045, -0.055, 0.065, slot="plastic", bev=0.008, seg=1))
    p.add("body", c.box(-0.070, 0.070, 0.045, 0.052, -0.045, 0.055, slot="enamel", bev=0.002, seg=1))
    # the mute button and its indicator strip on the front of the base top
    p.add("body", kit.cyl(0.014, 0.052, 0.063, (0.045, 0.030), "y", 16, slot="plastic", bev=0.001))
    p.add("body", c.box(-0.052, 0.018, 0.052, 0.056, 0.038, 0.052, slot="metal", bev=0.001, seg=1))
    # the stem's socket at the back of the base, and the cable out of its back
    p.add("body", kit.cyl(0.019, 0.045, 0.078, (0.0, -0.030), "y", 16, slot="metal", bev=0.001))
    cable = [(0.0, 0.026, -0.052), (0.032, 0.013, -0.084), (0.072, 0.008, -0.100)]
    p.add("body", c.tube(cable, 0.004, 6, closed=False, slot="plastic"))


def head(p):
    stem = [(0.0, 0.062, -0.030), (0.0, 0.130, -0.014), (0.0, 0.185, 0.015)]
    p.add("body", c.tube(stem, 0.011, 10, closed=False, slot="plastic"))
    # the capsule along +z from the pivot, tilted up, with grille ribs round it
    pieces = [kit.lathe([(0.0, 0.0), (0.010, 0.020), (0.068, 0.024), (0.084, 0.018), (0.090, 0.0)], PIVOT, "z", 20,
                        slot="plastic", bev=0)]
    for t in (0.034, 0.056):
        pieces.append(kit.cyl(0.0255, PIVOT[2] + t - 0.002, PIVOT[2] + t + 0.002, (0.0, PIVOT[1]), "z", 20,
                              slot="metal", bev=0))
    pieces.append(kit.cyl(0.014, PIVOT[2] - 0.016, PIVOT[2], (0.0, PIVOT[1]), "z", 14, slot="metal", bev=0.001))
    for q in pieces:
        p.add("body", q.rot("X", -0.50, PIVOT))


def table_microphone():
    p = c.Prop("table_microphone", "table_microphone")
    base(p)
    head(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.40)
    p.anchors["interact"] = (0.0, 0.20, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"table_microphone": table_microphone}
