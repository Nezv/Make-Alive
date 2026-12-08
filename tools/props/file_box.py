"""The file box on a desk (S107), lootable: `file_box_closed` (full) and `file_box_open` (bare). 0.40 x 0.30 x 0.30 m.

The box of the reference's desk: thin wooden walls with a rolled rim, a hand slot and a card holder in front, ring
binders and hanging folders standing in it well above the rim. It has no lid, so searched it is simply empty.
Its origin is at its own bottom: the room lifts it onto the desk."""
import math

import common as c
from common import kit

W, H, D = 0.40, 0.30, 0.30
HW, BACK, FRONT = W / 2, -D / 2, D / 2 - 0.004     # the card holder takes the last 4 mm
T = 0.012             # wall
RIM = 0.170           # top of the walls
FLOOR = 0.016


def stadium(cx, cy, w, h):
    return kit.rrect(w, h, h / 2 - 0.0005, cx, cy)


def box_body(p):
    p.add("body", c.box(-HW + T, HW - T, 0.004, FLOOR, BACK + T, FRONT - T))
    for z0, z1 in ((FRONT - T, FRONT), (BACK, BACK + T)):
        wall = c.box(-HW, HW, 0.0, RIM, z0, z1)
        wall.cut(kit.section(stadium(0.0, 0.130, 0.110, 0.030), z0 - 0.01, z1 + 0.01, slot="wood", bev=0))
        p.add("body", wall)
    for s in (-1, 1):
        x0, x1 = sorted((s * (HW - T), s * HW))
        p.add("body", c.box(x0, x1, 0.0, RIM, BACK + T, FRONT - T))
        x0, x1 = sorted((s * (HW - T - 0.001), s * HW))
        p.add("body", c.box(x0, x1, RIM, RIM + 0.010, BACK, FRONT, bev=0.004))
    for z0, z1 in ((FRONT - T - 0.001, FRONT), (BACK, BACK + T + 0.001)):
        p.add("body", c.box(-HW + T, HW - T, RIM, RIM + 0.010, z0, z1, bev=0.004))
    # the card in its metal holder
    p.add("body", c.frame_loft(-0.065, 0.065, 0.040, 0.095, [(0.0, FRONT - 0.001), (0.001, FRONT + 0.004),
                                                             (0.009, FRONT + 0.004), (0.010, FRONT - 0.001)],
                               slot="metal"))
    p.add("body", c.box(-0.057, 0.057, 0.048, 0.087, FRONT - 0.001, FRONT + 0.0015, slot="paper", bev=0))


def binder(p, x, w, h, slot, lean=0.0):
    """A ring binder standing spine forward, with a label and a finger ring."""
    z0, z1 = -0.128, 0.122
    parts = [c.box(x, x + 0.005, FLOOR, h, z0, z1, slot=slot, bev=0.0015, seg=1),
             c.box(x + w - 0.005, x + w, FLOOR, h, z0, z1, slot=slot, bev=0.0015, seg=1),
             c.box(x + 0.004, x + w - 0.004, FLOOR, h, z1 - 0.008, z1, slot=slot, bev=0.0015, seg=1),
             c.box(x + 0.005, x + w - 0.005, FLOOR + 0.004, h - 0.012, z0 + 0.006, z1 - 0.008, slot="paper", bev=0.001,
                   seg=1),
             c.box(x + 0.008, x + w - 0.008, h - 0.075, h - 0.020, z1 - 0.001, z1 + 0.0015, slot="paper", bev=0),
             kit.lathe([(0.0, 0.007), (0.003, 0.0115), (0.003, 0.0)], (x + w / 2, h - 0.100, z1 - 0.001), "z", 10,
                       slot="metal", bev=0)]
    for q in parts:
        if lean:
            q.rot("Z", lean, (x + w, FLOOR, 0.0))
        p.add("binders", q)


def folder(p, x, h, tab):
    """A card folder with its papers, and an index tab at `tab` (z)."""
    p.add("binders", c.box(x, x + 0.009, FLOOR, h, -0.130, 0.126, slot="paper", bev=0.002, seg=1))
    p.add("binders", c.box(x + 0.001, x + 0.009, h - 0.004, h + 0.022, tab - 0.032, tab + 0.032, slot="fabric",
                           bev=0.003, seg=1))


def file_box(state):
    other = {"closed": "open", "open": "closed"}[state]
    p = c.Prop(f"file_box_{state}", "file_box", state, f"file_box_{other}", lootable=True)
    box_body(p)
    if state == "closed":
        binder(p, -0.184, 0.046, 0.292, "plastic")
        binder(p, -0.136, 0.046, 0.284, "fabric")
        folder(p, -0.086, 0.245, -0.070)
        folder(p, -0.074, 0.252, 0.005)
        folder(p, -0.062, 0.240, 0.075)
        binder(p, -0.049, 0.052, 0.298, "enamel")
        binder(p, 0.006, 0.038, 0.268, "plastic")
        folder(p, 0.048, 0.250, -0.045)
        folder(p, 0.060, 0.243, 0.045)
        binder(p, 0.073, 0.046, 0.280, "fabric")
        binder(p, 0.137, 0.044, 0.262, "plastic", lean=math.radians(5.5))
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.65)
    p.anchors["interact"] = (0.0, 0.14, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, D / 2)]
    return p


BUILDERS = {"file_box_closed": lambda: file_box("closed"), "file_box_open": lambda: file_box("open")}
