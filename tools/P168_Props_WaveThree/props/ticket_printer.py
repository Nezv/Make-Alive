"""The ticket printer (S107 batch 54), not lootable: `ticket_printer`. 0.38 x 0.20 x 0.30 m.

Its origin is at its own bottom: it stands on the service counter. A wide, low desktop printer for printed
tickets: a stepped case tiled on shared columns, a roll cover hump over the back of the top, a wide dark
exit slot across the front with a broad ticket hanging out of it
down the front face (perforation line, torn lower edge), and a row of buttons along the top front edge.
Wide and low with the ticket leaving forward, it is distinct from the narrow upright `receipt_printer`."""
import common as c
from common import kit

W, H, D = 0.38, 0.20, 0.30
HW, BACK, FRONT = W / 2, -D / 2, D / 2
COLS = (-0.190, -0.063, 0.063, 0.190)    # tile columns every tier shares
FACE = FRONT - 0.008                     # the front panels' outer face


def case(p):
    for x in (-0.160, 0.160):
        for z in (-0.120, 0.120):
            p.add("body", kit.cyl(0.015, 0.0, 0.010, (x, z), "y", 12, slot="plastic", bev=0.001))
    # plinth seam round the foot, front and back strips on the tile columns
    for i in range(3):
        p.add("body", c.box(COLS[i], COLS[i + 1], 0.010, 0.024, FRONT - 0.012, FACE, slot="plastic", bev=0.001,
                            seg=1))
        p.add("body", c.box(COLS[i], COLS[i + 1], 0.010, 0.024, BACK, BACK + 0.012, slot="plastic", bev=0.001,
                            seg=1))
    # the lower case: front and back panels in two tile rows, cheeks between them
    for sz in (-1, 1):
        z0, z1 = (0.130, FACE) if sz > 0 else (BACK + 0.012, -0.130)
        for i in range(3):
            for y0, y1 in ((0.024, 0.072), (0.072, 0.118)):
                p.add("body", c.box(COLS[i], COLS[i + 1], y0, y1, z0, z1, slot="enamel", bev=0.001, seg=1))
    for s in (-1, 1):
        x0, x1 = sorted((s * 0.178, s * HW))
        p.add("body", c.box(x0, x1, 0.024, 0.118, -0.130, 0.130, slot="enamel", bev=0.002, seg=1))
    # vent slots in each cheek, standing proud of its face
    for s in (-1, 1):
        xa, xb = (HW - 0.003, HW + 0.0005) if s > 0 else (-HW - 0.0005, -HW + 0.003)
        for i in range(3):
            z = -0.060 + i * 0.045
            p.add("body", c.box(xa, xb, 0.055, 0.075, z, z + 0.020, slot="plastic", bev=0, seg=1))
    # the seam between lower case and lid, split on the tile columns
    for i in range(3):
        p.add("body", c.box(COLS[i], COLS[i + 1], 0.114, 0.120, FACE - 0.004, FACE, slot="plastic", bev=0,
                            seg=1))


def lid(p):
    # the upper case stepping back from the front, tiled like the lower case, with the exit slot high on it
    zf = 0.118
    for i in range(3):
        for y0, y1, zb in ((0.120, 0.145, zf), (0.145, 0.168, zf - 0.018)):
            p.add("body", c.box(COLS[i], COLS[i + 1], y0, y1, -0.130, zb, slot="enamel", bev=0.001, seg=1))
    for s in (-1, 1):
        x0, x1 = sorted((s * 0.178, s * HW))
        p.add("body", c.box(x0, x1, 0.120, 0.168, -0.130, zf - 0.018, slot="enamel", bev=0.002, seg=1))
    # the dark exit slot across the front of the upper case, cutter bar under it
    p.add("body", c.box(-0.130, 0.130, 0.124, 0.142, zf - 0.014, zf, slot="plastic", bev=0.001, seg=1))
    p.add("body", c.box(-0.130, 0.130, 0.120, 0.126, zf - 0.012, zf + 0.002, slot="metal", bev=0.0008, seg=1))
    # buttons and a status lamp along the top front edge of the lid
    for i, x in enumerate((-0.130, -0.105, -0.080)):
        p.add("body", kit.cyl(0.009, 0.166, 0.172, (x, 0.082), "y", 12, slot="plastic", bev=0.001))
    p.add("body", kit.cyl(0.005, 0.166, 0.171, (0.120, 0.082), "y", 10, slot="enamel", bev=0))
    p.add("body", kit.cyl(0.005, 0.166, 0.171, (0.145, 0.082), "y", 10, slot="fabric", bev=0))


def roll_cover(p):
    # the roll cover hump over the back of the top, on the shared columns, hinge line at its back
    for i in range(3):
        for z0, z1 in ((-0.130, -0.055), (-0.055, 0.020)):
            p.add("body", c.box(COLS[i], COLS[i + 1], 0.168, 0.196, z0, z1, slot="plastic", bev=0.002, seg=1))
    p.add("body", c.box(-HW + 0.010, HW - 0.010, 0.172, 0.180, BACK + 0.014, BACK + 0.024, slot="fabric",
                        bev=0.001, seg=1))


def ticket(p):
    # the printed ticket hanging from the slot down the front: tiles across, a perforation line of dashes,
    # and a torn bottom edge (the middle tile ends higher than its neighbours)
    cols = (-0.110, -0.037, 0.037, 0.110)
    z0, z1 = FACE, FACE + 0.003
    # the bridge of paper coming out of the slot to the hanging ticket's top edge
    for i in range(3):
        p.add("body", c.box(cols[i], cols[i + 1], 0.130, 0.140, 0.112, z1, slot="paper", bev=0.0008, seg=1))
    for i in range(3):
        p.add("body", c.box(cols[i], cols[i + 1], 0.082, 0.138, z0, z1, slot="paper", bev=0.0008, seg=1))
        yb = 0.052 if i != 1 else 0.068
        p.add("body", c.box(cols[i], cols[i + 1], yb, 0.082, z0, z1, slot="paper", bev=0.0008, seg=1))
    # perforation dashes across the ticket at its tear line, split on the ticket's tile edges
    for i in range(3):
        for k in range(3):
            a = cols[i] + 0.008 + k * 0.022
            p.add("body", c.box(a, a + 0.012, 0.079, 0.085, z1, z1 + 0.0015, slot="fabric", bev=0, seg=1))
    # faint print bars above the perforation, a short one and a longer one (no text)
    for a, b, y0 in ((-0.090, -0.010, 0.118), (-0.090, 0.030, 0.104), (-0.090, -0.040, 0.090)):
        edges = [a] + [e for e in cols[1:3] if a < e < b] + [b]
        for aa, bb in zip(edges, edges[1:]):
            p.add("body", c.box(aa, bb, y0, y0 + 0.007, z1, z1 + 0.0015, slot="fabric", bev=0, seg=1))


def ticket_printer():
    p = c.Prop("ticket_printer", "ticket_printer")
    case(p)
    lid(p)
    roll_cover(p)
    ticket(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.45)
    p.anchors["interact"] = (0.0, 0.12, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"ticket_printer": ticket_printer}
