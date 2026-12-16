"""The cell door grille (S107 batch 50), not lootable: `cell_door_grille`. 1.00 x 2.05 x 0.14 m.

A police custody cell door standing in its doorway, flat in its opening so the
back is flat at z = -depth/2: a heavy steel frame with round vertical bars
welded between tie bars, a solid kick plate tiled low on the front, three
barrel hinges down the left stile and a lock box with its pull and sliding
bolt at waist height on the right. Full door height with hinges and lock,
set apart from the bolted-over-opening `security_grille` and from the mesh
`security_cage` door."""
import common as c
from common import kit

W, H, D = 1.00, 2.05, 0.14
HW, BACK, FRONT = W / 2, -D / 2, D / 2
IX, IY0, IY1 = 0.425, 0.380, 1.940        # the barred opening inside the frame
BAR_Z = -0.010
KICK_TOP = 0.340


def grille(p):
    # frame: stiles full height (tiled beside the lock box), rails top and over the kick plate
    for s in (-1, 1):
        x0, x1 = sorted((s * IX, s * HW))
        for ya, yb in ((0.0, 0.850), (0.850, 1.180), (1.180, H)):
            p.add("body", c.box(x0, x1, ya, yb, BACK, 0.000, slot="metal", bev=0.002, seg=1))
    for ya, yb in ((IY1, H), (KICK_TOP, IY0)):
        p.add("body", c.box(-HW, HW, ya, yb, BACK, 0.000, slot="metal", bev=0.002, seg=1))
    # an inner lip round the opening, proud of the bars at the front
    for s in (-1, 1):
        x0, x1 = sorted((s * (IX - 0.020), s * IX))
        p.add("body", c.box(x0, x1, IY0, IY1, BAR_Z - 0.008, 0.004, slot="metal", bev=0.001, seg=1))
    for ya, yb in ((IY0, IY0 + 0.020), (IY1 - 0.020, IY1)):
        p.add("body", c.box(-IX, IX, ya, yb, BAR_Z - 0.008, 0.004, slot="metal", bev=0.001, seg=1))
    # round vertical bars from the kick rail to the head rail
    n = 9
    for i in range(n):
        x = -IX + 2 * IX * i / (n - 1)
        p.add("body", kit.cyl(0.013, IY0 - 0.020, IY1 + 0.020, (x, BAR_Z), "y", 10,
                              slot="metal", bev=0.0005))
    # horizontal tie bars on their own plane in front of the verticals
    for y in (0.750, 1.300, 1.720):
        for a, b in ((-IX, -0.300), (-0.300, 0.300), (0.300, IX)):
            p.add("body", c.box(a, b, y - 0.018, y + 0.018, BAR_Z + 0.010, BAR_Z + 0.024,
                                slot="metal", bev=0.001, seg=1))
    # the solid kick plate, tiled, in front of the bars' feet, with a cuff-slot frame low centre
    xs = (-IX, -0.190, 0.190, IX)
    for i in range(3):
        p.add("body", c.box(xs[i] + 0.002, xs[i + 1] - 0.002, 0.020, KICK_TOP,
                            BAR_Z - 0.006, 0.002, slot="fabric", bev=0.001, seg=1))
    p.add("body", c.box(-0.170, 0.170, 0.090, 0.240, 0.002, 0.010, slot="metal", bev=0.001, seg=1))
    p.add("body", c.box(-0.140, 0.140, 0.120, 0.210, 0.010, 0.014, slot="plastic", bev=0.001, seg=1))
    # hinge knuckles on the front-left corner, barrels on the stile's edge line and leaves onto its face
    for y in (0.420, 1.050, 1.680):
        p.add("body", kit.cyl(0.021, y - 0.085, y + 0.085, (-HW + 0.021, 0.004), "y", 12,
                              slot="metal", bev=0.001))
        p.add("body", c.box(-HW, -IX - 0.010, y - 0.050, y + 0.050, -0.002, 0.008,
                            slot="metal", bev=0.001, seg=1))
    # the lock box proud of the front at the right, its pull lever and key cylinder
    p.add("body", c.box(0.205, 0.425, 0.880, 1.180, 0.000, 0.042, slot="plastic", bev=0.003, seg=1))
    for ya, yb in ((0.900, 0.990), (1.090, 1.160)):
        p.add("body", c.box(0.225, 0.405, ya, yb, 0.040, 0.044, slot="metal", bev=0.001, seg=1))
    hx, hy = 0.315, 1.030
    p.add("body", kit.cyl(0.034, 0.040, 0.054, (hx, hy), "z", 14, slot="metal", bev=0.001))
    lever = c.box(hx - 0.016, hx + 0.016, hy - 0.135, hy + 0.020, 0.050, 0.068, slot="metal",
                  bev=0.002, seg=1)
    p.add("body", lever.rot("Z", -0.42, (hx, hy, 0.059)))
    p.add("body", kit.cyl(0.011, 0.042, 0.052, (hx + 0.055, hy - 0.105), "z", 10,
                          slot="plastic", bev=0))
    # the sliding bolt shooting from the lock box into the right stile, on its own plane
    p.add("body", c.box(0.395, 0.475, 0.965, 1.015, -0.004, 0.012, slot="metal", bev=0.001, seg=1))
    p.add("body", c.box(0.245, 0.285, 0.955, 0.995, 0.042, 0.056, slot="plastic", bev=0.002, seg=1))


def cell_door_grille():
    p = c.Prop("cell_door_grille", "cell_door_grille")
    grille(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.55)
    p.anchors["interact"] = (0.315, 1.030, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"cell_door_grille": cell_door_grille}
