"""The paper shredder (S107 batch 51), not lootable: `paper_shredder`. 0.41 x 0.42 x 0.30 m.

Its origin is at its own bottom: the room lifts it onto a desk or counter in a police office or a supermarket
back office. A low waste bin with a pull handle and a level window, a wide dark shredder head overhanging it
with the sheet slot across its top, a sheet feeding up out of the slot with ruled lines showing, a control
button on the head's top front edge and carry recesses in its flanks. Desk sized and low; not the wheeled-bin
`document_shredder` or the floor cabinet `shredder`."""
import common as c
from common import kit

W, H, D = 0.41, 0.42, 0.30
HW, BACK, FRONT = W / 2, -D / 2, D / 2
HEAD_Y = 0.210                                 # the top face of the head


def bin(p):
    for sx in (-1, 1):
        for sz in (-1, 1):
            p.add("body", kit.cyl(0.014, 0.0, 0.014, (sx * 0.145, sz * 0.095), "y", 10, slot="plastic", bev=0))
    p.add("body", c.box(-0.170, 0.170, 0.012, 0.145, -0.125, 0.125, slot="enamel", bev=0.010, seg=2))
    # the pull-out bin door on the front, its recessed pull and the level window low on it
    p.add("body", c.box(-0.150, 0.150, 0.030, 0.130, 0.125, 0.132, slot="enamel", bev=0.002, seg=1))
    p.add("body", c.box(-0.082, 0.082, 0.103, 0.126, 0.132, 0.138, slot="plastic", bev=0.002, seg=1))
    p.add("body", c.box(-0.068, 0.068, 0.111, 0.119, 0.138, 0.141, slot="metal", bev=0.001, seg=1))
    p.add("body", c.box(-0.132, -0.028, 0.038, 0.078, 0.132, 0.136, slot="plastic", bev=0.002, seg=1))
    p.add("body", c.box(-0.122, -0.038, 0.038, 0.056, 0.136, 0.139, slot="paper", bev=0.001, seg=1))


def head(p):
    p.add("body", c.box(-0.195, 0.195, 0.145, HEAD_Y, -0.145, 0.145, slot="plastic", bev=0.010, seg=2))
    # the sheet slot across the top face, with a metal lip along each edge of it
    p.add("body", c.box(-0.140, 0.140, HEAD_Y - 0.002, HEAD_Y + 0.006, -0.042, -0.004, slot="fabric",
                        bev=0.001, seg=1))
    for z0, z1 in ((-0.048, -0.042), (-0.004, 0.002)):
        p.add("body", c.box(-0.140, 0.140, HEAD_Y + 0.004, HEAD_Y + 0.009, z0, z1, slot="metal", bev=0.0008,
                            seg=1))
    # vent slots across the front face of the head, left of the controls
    for i in range(3):
        y = 0.158 + i * 0.018
        p.add("body", c.box(-0.160, -0.020, y, y + 0.008, 0.145, 0.150, slot="fabric", bev=0, seg=1))
    # the control button and its lamp on the top front edge
    p.add("body", kit.cyl(0.015, HEAD_Y, HEAD_Y + 0.013, (0.155, 0.088), "y", 16, slot="enamel", bev=0.001))
    p.add("body", kit.cyl(0.007, HEAD_Y, HEAD_Y + 0.009, (-0.155, 0.088), "y", 12, slot="metal", bev=0.001))
    # carry recesses in both flanks of the head
    for sx in (-1, 1):
        x0, x1 = sorted((sx * 0.194, sx * 0.203))
        p.add("body", c.box(x0, x1, 0.162, 0.192, -0.052, 0.052, slot="fabric", bev=0.002, seg=1))


def sheet(p):
    pivot = (0.0, HEAD_Y - 0.010, -0.023)
    got = [c.box(-0.105, 0.105, HEAD_Y - 0.012, 0.395, -0.028, -0.022, slot="paper", bev=0.0005, seg=1)]
    for i in range(6):
        y = 0.250 + i * 0.024
        got.append(c.box(-0.080, 0.055 - 0.010 * (i % 3), y, y + 0.006, -0.022, -0.0205, slot="fabric",
                         bev=0, seg=1))
    for q in got:
        p.add("body", q.rot("X", -0.20, pivot))


def paper_shredder():
    p = c.Prop("paper_shredder", "paper_shredder")
    bin(p)
    head(p)
    sheet(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.45)
    p.anchors["interact"] = (0.0, 0.10, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"paper_shredder": paper_shredder}
