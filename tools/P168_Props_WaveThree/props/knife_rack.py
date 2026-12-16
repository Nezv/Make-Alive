"""The wall knife rack (S107 batch 58), not lootable: `knife_rack`. 0.66 x 0.36 x 0.05 m.

Over the prep table in the burger bar's kitchen: the origin is at its own bottom, flat backed, the room lifts it. A
hardwood strip with a steel magnet face and two mounting screws, and five knives hanging handle-down against it (a
long chef's knife, a slicer, a cleaver, a utility knife and a paring knife), their blades flat to the strip."""
import common as c
from common import kit

W, H, D = 0.66, 0.36, 0.05
HW, BACK, FRONT = W / 2, -D / 2, D / 2
STRIP0, STRIP1 = 0.255, 0.335          # the strip's y range
FACE = BACK + 0.020                    # the strip's face (z)


def knife(p, x, blade_len, blade_w, handle_len, top, tip="point"):
    """A knife hanging handle-down with its blade top at `top`; the blade is a flat plate laid on the strip's face."""
    y_tip = top
    y_heel = top - blade_len
    # blade profile in (x, y); the edge is the lower-front of a chef's knife, the spine runs up the side
    w = blade_w
    if tip == "cleaver":
        pts = [(x - w / 2, y_heel), (x + w / 2, y_heel), (x + w / 2, y_tip), (x - w / 2, y_tip)]
    else:
        pts = [(x - w / 2, y_heel), (x + w / 2, y_heel), (x + w / 2, y_tip - blade_len * 0.28),
               (x + w * 0.1, y_tip), (x - w / 2, y_tip - blade_len * 0.10)]
    p.add("body", kit.section(pts, FACE, FACE + 0.004, slot="metal", bev=0.0006, seg=1))
    # the bolster and the handle
    p.add("body", c.box(x - w / 2 + 0.002, x + w / 2 - 0.002, y_heel - 0.016, y_heel, FACE, FACE + 0.012, slot="metal",
                        bev=0.002, seg=1))
    p.add("body", c.box(x - 0.0135, x + 0.0135, y_heel - 0.016 - handle_len, y_heel - 0.016, FACE, FACE + 0.025,
                        slot="plastic", bev=0.006))
    # the rivet band across the handle
    p.add("body", c.box(x - 0.0135, x + 0.0135, y_heel - 0.016 - handle_len * 0.62, y_heel - 0.016 - handle_len * 0.58,
                        FACE + 0.0245, FACE + 0.0255, slot="metal", bev=0, seg=1))


def knife_rack():
    p = c.Prop("knife_rack", "knife_rack")
    p.add("body", c.box(-HW, HW, STRIP0, STRIP1, BACK, FACE, slot="wood", bev=0.004))
    p.add("body", c.box(-HW + 0.012, HW - 0.012, STRIP0 + 0.012, STRIP1 - 0.012, FACE, FACE + 0.003, slot="metal",
                        bev=0.001, seg=1))
    for x in (-HW + 0.03, HW - 0.03):
        p.add("body", kit.cyl(0.0075, FACE + 0.003, FACE + 0.006, (x, (STRIP0 + STRIP1) / 2), "z", 8, slot="metal", bev=0))
    top = STRIP1 - 0.025
    # x, blade length, blade width, handle length
    for x, bl, bw, hl, kind in ((-0.25, 0.190, 0.040, 0.104, "point"), (-0.14, 0.200, 0.026, 0.094, "point"),
                                (-0.03, 0.150, 0.075, 0.095, "cleaver"), (0.08, 0.120, 0.022, 0.090, "point"),
                                (0.19, 0.082, 0.018, 0.085, "point")):
        knife(p, x, bl, bw, hl, top, kind)
    # a sharpening steel hung at the far right by its loop
    p.add("body", kit.cyl(0.006, 0.085, 0.300, (0.285, FACE + 0.007), "y", 8, slot="metal", bev=0))
    p.add("body", c.box(0.271, 0.299, 0.020, 0.088, FACE, FACE + 0.026, slot="plastic", bev=0.005))
    p.anchors["front"] = (0.0, 0.0, FRONT + 1.0)
    p.anchors["interact"] = (0.0, 0.2, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"knife_rack": knife_rack}
