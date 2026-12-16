"""The cash-office door (S107 batch 52), not lootable: `cash_office_door`. 1.02 x 2.10 x 0.14 m.

The steel door of the supermarket's cash office in the manager's suite, flat backed in its frame: a solid leaf
with a raised-and-fielded panel, a small wired-glass window up top with glazing bars, a kick plate, three butt
hinges on the left, a lever handle on a backplate at the right and a night latch below it. Shown shut."""
import common as c
from common import kit

W, H, D = 1.02, 2.10, 0.14
HW, BACK, FRONT = W / 2, -D / 2, D / 2
LEAF_X0, LEAF_X1 = -0.405, 0.405      # the door leaf between the frame jambs
LEAF_Y0, LEAF_Y1 = 0.018, 2.022
WIN_Y0, WIN_Y1 = 1.52, 1.92           # the wired-glass window


def cash_office_door():
    p = c.Prop("cash_office_door", "cash_office_door")
    # the frame: jambs, head and threshold, with architrave strips on the face
    for s in (-1, 1):
        x0, x1 = sorted((s * 0.405, s * HW))
        p.add("body", c.box(x0, x1, 0.0, H, BACK, FRONT - 0.010, slot="metal", bev=0.003, seg=1))
        p.add("body", c.box(x0, x1, 0.0, H, FRONT - 0.016, FRONT, slot="enamel", bev=0.002, seg=1))
    p.add("body", c.box(-HW, HW, 2.022, H, BACK, FRONT - 0.010, slot="metal", bev=0.003, seg=1))
    p.add("body", c.box(-HW, HW, 2.022, H, FRONT - 0.016, FRONT, slot="enamel", bev=0.002, seg=1))
    p.add("body", c.box(-HW, HW, 0.0, 0.018, BACK, FRONT, slot="metal", bev=0.002, seg=1))
    # the leaf: a solid slab with its face panel moulding and a field below the window
    p.add("body", c.box(LEAF_X0, LEAF_X1, LEAF_Y0, LEAF_Y1, -0.030, 0.030, slot="enamel", bev=0.004))
    p.add("body", c.frame_loft(-0.30, 0.30, 0.16, 1.38,
                               [(0.0, 0.028), (0.006, 0.036), (0.018, 0.036), (0.024, 0.028)], slot="enamel", bev=0.0008))
    p.add("body", c.box(-0.30, 0.30, 0.16, 1.38, 0.006, 0.028, slot="enamel", bev=0.001, seg=1))
    # the kick plate over the leaf's foot
    p.add("body", c.box(LEAF_X0 + 0.015, LEAF_X1 - 0.015, 0.028, 0.240, 0.028, 0.034, slot="metal", bev=0.001, seg=1))
    for x in (-0.34, 0.34):
        for y in (0.060, 0.210):
            p.add("body", kit.cyl(0.008, 0.032, 0.038, (x, y), "z", 8, slot="plastic", bev=0))
    # the window: glazing beads, pale wired glass and cross bars (no view through, as elsewhere)
    p.add("body", c.box(-0.145, 0.145, WIN_Y0, WIN_Y1, 0.010, 0.020, slot="enamel", bev=0.001, seg=1))
    for xa, xb in ((-0.165, -0.145), (0.145, 0.165)):
        p.add("body", c.box(xa, xb, WIN_Y0 - 0.018, WIN_Y1 + 0.018, 0.018, 0.038, slot="metal", bev=0.002, seg=1))
    for ya, yb in ((WIN_Y0 - 0.018, WIN_Y0), (WIN_Y1, WIN_Y1 + 0.018)):
        p.add("body", c.box(-0.165, 0.165, ya, yb, 0.018, 0.038, slot="metal", bev=0.002, seg=1))
    p.add("body", c.box(-0.008, 0.008, WIN_Y0, WIN_Y1, 0.018, 0.026, slot="metal", bev=0.001, seg=1))
    p.add("body", c.box(-0.145, 0.145, 1.708, 1.724, 0.018, 0.026, slot="metal", bev=0.001, seg=1))
    for i in range(5):                 # the wire mesh hinted at with fine proud lines
        x = -0.110 + 0.055 * i
        p.add("body", c.box(x - 0.002, x + 0.002, WIN_Y0 + 0.010, WIN_Y1 - 0.010, 0.019, 0.021, slot="metal", bev=0))
    # hinges on the left jamb: knuckles on the leaf edge and leaves on frame and door
    for y in (0.35, 1.05, 1.75):
        p.add("body", kit.lathe([(-0.055, 0.016), (0.055, 0.016)], (LEAF_X0 - 0.002, y, 0.030), "y", 12, slot="metal",
                                bev=0))
        p.add("body", c.box(LEAF_X0 - 0.055, LEAF_X0 + 0.002, y - 0.040, y + 0.040, 0.030, 0.036, slot="metal",
                            bev=0.001, seg=1))
        p.add("body", c.box(LEAF_X0 + 0.002, LEAF_X0 + 0.055, y - 0.040, y + 0.040, 0.028, 0.034, slot="metal",
                            bev=0.001, seg=1))
    # lever handle on its backplate, and the night-latch knob below it
    hx = 0.330
    p.add("body", c.box(hx - 0.028, hx + 0.028, 0.900, 1.140, 0.028, 0.036, slot="metal", bev=0.003, seg=1))
    p.add("body", kit.cyl(0.013, 0.034, 0.058, (hx, 1.020), "z", 12, slot="metal", bev=0.001))
    p.add("body", kit.cyl(0.009, hx - 0.150, hx - 0.010, (1.020, 0.062), "x", 10, slot="metal", bev=0.001))
    p.add("body", kit.lathe([(0.0, 0.016), (0.010, 0.014)], (hx + 0.0, 0.945, 0.036), "z", 12, slot="plastic", bev=0))
    p.add("body", kit.cyl(0.011, 0.036, 0.062, (hx, 0.945), "z", 10, slot="metal", bev=0.001))
    # latch bolt and striker on the right jamb
    p.add("body", c.box(LEAF_X1 - 0.004, LEAF_X1 + 0.020, 1.008, 1.032, -0.002, 0.014, slot="metal", bev=0.001, seg=1))
    p.add("body", c.box(LEAF_X1 + 0.004, LEAF_X1 + 0.030, 0.985, 1.055, 0.006, 0.020, slot="plastic", bev=0.001, seg=1))
    # a blank number plate over the window
    p.add("body", c.box(-0.085, 0.085, 1.945, 1.995, 0.026, 0.032, slot="paper", bev=0.001, seg=1))
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.60)
    p.anchors["interact"] = (hx, 1.02, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"cash_office_door": cash_office_door}
