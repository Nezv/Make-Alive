"""The student desk (S107 batch 48), not lootable: `student_desk`. 0.65 x 0.756 x 0.48 m (0.736 to the top face, the book on it).

Free standing in classroom rows, facing +z: a small boarded top with a plastic front edge, an open book box
under the back of the top holding exercise books, and a tubular steel frame with side stretchers, cross stretchers
and plastic foot caps. An exercise book and pencil lie on the top. Smaller and lighter than the pedestal `desk`."""
import common as c
from common import kit

W, H, D = 0.65, 0.756, 0.48
HW, BACK, FRONT = W / 2, -D / 2, D / 2
TOP0 = 0.715                      # underside of the top
TOP = 0.736                       # the top's face; H leaves room for the book and pencil on it
LX, LZ = 0.270, 0.165             # leg centres at the floor
TX, TZ = 0.255, 0.145             # leg centres under the top


def top(p):
    n = 3
    bw = D / n
    for i in range(n):
        z = BACK + i * bw
        p.add("body", c.box(-HW, HW, TOP0, TOP, z, z + bw - (0.002 if i < n - 1 else 0.0),
                            slot="wood", bev=0.003, seg=1))
    # plastic front edge, in four tiles standing 2 mm proud of the boards behind it
    for i in range(4):
        x = -HW + i * W / 4
        p.add("body", c.box(x, x + W / 4 - 0.002, TOP0 + 0.004, TOP, FRONT - 0.010, FRONT,
                            slot="plastic", bev=0.002, seg=1))
    # an exercise book open on the top, its pages ruled, a pencil across it
    cx, cz, turn = -0.060, 0.010, 0.14
    bits = []
    for s in (-1, 1):
        x0, x1 = sorted((cx + s * 0.004, cx + s * 0.150))
        bits.append(c.box(x0, x1, TOP, TOP + 0.0035, cz - 0.105, cz + 0.105, slot="paper", bev=0.0006, seg=1))
        for i in range(4):
            z = cz - 0.070 + i * 0.045
            bits.append(c.box(x0 + 0.012, x1 - 0.012 - 0.010 * (i % 2), TOP + 0.0035, TOP + 0.0048, z, z + 0.005,
                              slot="fabric", bev=0, seg=1))
    bits.append(c.box(cx - 0.005, cx + 0.005, TOP, TOP + 0.0045, cz - 0.105, cz + 0.105, slot="fabric",
                      bev=0.0005, seg=1))
    pen = kit.cyl(0.0045, cx - 0.085, cx + 0.085, (TOP + 0.009, cz + 0.055), "x", 6, slot="wood", bev=0)
    bits.append(pen)
    for q in bits:
        p.add("body", q.rot("Y", turn, (cx, TOP, cz)))


def book_box(p):
    # the under-top tray: tiled bottom, side cheeks, a back board and a low front lip, open above the lip
    for i in range(3):
        x = -0.260 + i * 0.520 / 3
        p.add("body", c.box(x, x + 0.520 / 3 - 0.002, 0.580, 0.594, -0.190, 0.115, slot="plastic", bev=0.002,
                            seg=1))
    for s in (-1, 1):
        x0, x1 = sorted((s * 0.248, s * 0.260))
        p.add("body", c.box(x0, x1, 0.580, 0.660, -0.190, 0.115, slot="plastic", bev=0.002, seg=1))
    p.add("body", c.box(-0.260, 0.260, 0.580, 0.680, -0.190, -0.176, slot="plastic", bev=0.002, seg=1))
    for i in range(4):
        x = -0.260 + i * 0.520 / 4
        p.add("body", c.box(x, x + 0.520 / 4 - 0.002, 0.580, 0.642, 0.103, 0.115, slot="plastic", bev=0.002,
                            seg=1))
    # exercise books lying in the tray, their page blocks showing above the lip
    for x, slot in ((-0.185, "fabric"), (-0.055, "paper"), (0.080, "fabric")):
        p.add("body", c.box(x, x + 0.115, 0.594, 0.664, -0.160, 0.085, slot=slot, bev=0.002, seg=1))
        p.add("body", c.box(x + 0.006, x + 0.109, 0.600, 0.652, -0.152, 0.081, slot="paper", bev=0.001, seg=1))


def frame(p):
    for s in (-1, 1):
        x = s * LX
        # one bent tube per side: front foot, up to the top, back along the underside, down to the back foot
        path = [(x, 0.022, s * 0 + LZ), (x, 0.300, TZ + 0.008), (x, TOP0 - 0.018, TZ),
                (x, TOP0 - 0.018, -TZ), (x, 0.300, -(TZ + 0.008)), (x, 0.022, -LZ)]
        p.add("body", c.tube(path, 0.0135, 10, closed=False, slot="metal"))
        for z in (LZ, -LZ):
            p.add("body", kit.cyl(0.019, 0.0, 0.026, (x, z), "y", 12, slot="plastic", bev=0.001))
            p.add("body", kit.cyl(0.008, TOP0 - 0.030, TOP0, (s * (LX - 0.012), z * 0.85), "y", 8, slot="metal",
                                  bev=0))
    # cross stretchers between the side frames, front and back
    for z in (LZ - 0.012, -(LZ - 0.012)):
        p.add("body", kit.cyl(0.011, -LX, LX, (0.180, z), "x", 10, slot="metal", bev=0.001))
    # mounting plates under the top corners
    for sx in (-1, 1):
        for sz in (-1, 1):
            p.add("body", c.box(sx * TX - 0.035, sx * TX + 0.035, TOP0 - 0.020, TOP0 - 0.004,
                                sz * TZ - 0.035, sz * TZ + 0.035, slot="metal", bev=0.002, seg=1))


def student_desk():
    p = c.Prop("student_desk", "student_desk")
    top(p)
    book_box(p)
    frame(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.55)
    p.anchors["interact"] = (0.0, 0.66, FRONT)
    # H (0.756) is the book-and-pencil height; the desk top itself is at TOP (0.736)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"student_desk": student_desk}
