"""The triple glove-box dispenser (S107 batch 35), not lootable: `glove_box_dispenser`. 0.80 x 0.26 x 0.13 m.

It hangs on a scrub-room wall, flat backed, so the origin is at its own bottom and the room lifts it. A steel
back plate carries three glove boxes side by side in a wire rack, each box with a top flap seam, a plain band
where a label would go (no text), and the dark oval dispensing hole with a glove's cuff hanging out of it."""
import common as c
from common import kit

W, H, D = 0.80, 0.26, 0.13
HW, BACK, FRONT = W / 2, -D / 2, D / 2
CENTRES = (-0.260, 0.0, 0.260)


def rack(p):
    p.add("body", c.box(-0.390, 0.390, 0.0, H, BACK, BACK + 0.012, slot="metal", bev=0.002, seg=1))
    # the rack: a ledge under the boxes and a retaining bar across their fronts near the top
    p.add("body", c.box(-0.390, 0.390, 0.018, 0.040, BACK + 0.010, FRONT - 0.030, slot="metal", bev=0.002))
    p.add("body", kit.cyl(0.007, -0.385, 0.385, (0.235, 0.058), "x", 10, slot="metal", bev=0))
    for s in (-1, 1):
        # side cheeks of the rack, and the screws in the exposed strips of the back plate
        x0, x1 = sorted((s * 0.378, s * HW))
        p.add("body", c.box(x0, x1, 0.0, H, BACK, FRONT - 0.045, slot="metal", bev=0.002, seg=1))
        for y in (0.012, 0.248):
            p.add("body", kit.lathe([(0.0, 0.007), (0.002, 0.006), (0.0035, 0.0)], (s * 0.389, y, 0), "z", 10,
                                    slot="plastic", bev=0))


def glove_box(p, cx):
    # the cardboard box itself, lighter than the rack, with its top flap seam
    p.add("body", c.box(cx - 0.118, cx + 0.118, 0.040, 0.235, BACK + 0.014, 0.050, slot="paper", bev=0.004))
    p.add("body", c.box(cx - 0.118, cx + 0.118, 0.205, 0.212, 0.050, 0.053, slot="fabric", bev=0, seg=1))
    # the plain label band (no text) across the upper front
    p.add("body", c.box(cx - 0.090, cx + 0.090, 0.170, 0.198, 0.050, 0.054, slot="enamel", bev=0.001, seg=1))
    # the dark oval dispensing hole, and a glove's cuff hanging out of its lower half
    oval = kit.section(kit.ellipse(0.070, 0.042, 18, cx, 0.118), 0.050, 0.055, slot="plastic", bev=0)
    p.add("body", oval)
    flap = c.box(cx - 0.030, cx + 0.030, 0.068, 0.118, 0.054, 0.059, slot="enamel", bev=0.002, seg=1)
    p.add("body", flap.rot("X", 0.15, (cx, 0.118, 0.056)))
    # the wire front strap that holds the box in the rack
    p.add("body", c.box(cx + 0.105, cx + 0.113, 0.040, 0.235, 0.052, 0.060, slot="metal", bev=0.001, seg=1))


def glove_box_dispenser():
    p = c.Prop("glove_box_dispenser", "glove_box_dispenser")
    rack(p)
    for cx in CENTRES:
        glove_box(p, cx)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.45)
    p.anchors["interact"] = (0.0, 0.13, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"glove_box_dispenser": glove_box_dispenser}
