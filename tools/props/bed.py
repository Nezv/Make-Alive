"""The double bed (S107), not lootable: `bed`. 1.60 x 1.00 x 2.05 m.

The cabinet's family: square posts with turned finials on metal feet, a headboard with an arched top rail over raised
panels, a lower footboard, moulded side rails; a piped mattress, two slept-on pillows and a blanket thrown back,
rumpled, hanging over both sides."""
import math

import bmesh
import common as c
from common import kit

W, H, D = 1.60, 1.00, 2.05
HW, BACK, FRONT = W / 2, -D / 2, D / 2

POST = 0.075
PX = HW - POST / 2 - 0.002
V = c.Vector


def post(p, x, z, top):
    h = POST / 2
    p.add("body", c.box(x - h + 0.008, x + h - 0.008, 0.0, 0.022, z - h + 0.008, z + h - 0.008, slot="metal",
                        bev=0.003, seg=1))
    p.add("body", c.loft([[(x - a, y, z - a), (x + a, y, z - a), (x + a, y, z + a), (x - a, y, z + a)]
                          for y, a in ((0.020, h - 0.012), (0.17, h))], "wood", bev=0.003, seg=1))
    p.add("body", c.box(x - h, x + h, 0.17, top - 0.055, z - h, z + h, bev=0.004, seg=1))
    t = top - 0.055
    p.add("body", kit.lathe([(t, 0.030), (t + 0.008, 0.034), (t + 0.014, 0.018), (t + 0.022, 0.016),
                             (t + 0.034, 0.028), (t + 0.045, 0.024), (t + 0.053, 0.012), (t + 0.055, 0.0)],
                            (x, 0, z), "y", 14, slot="wood", bev=0))


def end_board(p, z, post_top, low, top, arch, panels):
    """A head or foot board between its two posts: two rails and stiles, with raised panels looking both ways."""
    for s in (-1, 1):
        post(p, s * PX, z, post_top)
    a = PX - POST / 2 + 0.002
    outline = [(-a, top - 0.085), (a, top - 0.085), (a, top - arch), (0.42, top - arch * 0.7, 0.12), (0.0, top, 0.5),
               (-0.42, top - arch * 0.7, 0.12), (-a, top - arch)]
    p.add("body", kit.section(outline, z - 0.020, z + 0.020, slot="wood", bev=0.004, seg=2))
    p.add("body", c.box(-a, a, low, low + 0.085, z - 0.018, z + 0.018, bev=0.003, seg=1))
    ya, yb = low + 0.085, top - 0.085
    w = (2 * a - 0.07 * (panels + 1)) / panels
    for i in range(panels + 1):
        x = -a + i * (w + 0.07)
        p.add("body", c.box(x, x + 0.07, ya - 0.002, yb + 0.002, z - 0.017, z + 0.017, bev=0.002, seg=1))
    p.add("body", c.box(-a, a, ya - 0.002, yb + 0.002, z - 0.006, z + 0.006, bev=0))
    for i in range(panels):
        x = -a + 0.07 + i * (w + 0.07)
        for s in (-1, 1):
            p.add("body", c.frame_loft(x + 0.022, x + w - 0.022, ya + 0.022, yb - 0.022,
                                       [(0.0, z + s * 0.005), (0.022, z + s * 0.014), (0.024, z + s * 0.014)],
                                       cap=True, bev=0.001))


def frame(p):
    zh, zf = BACK + POST / 2, FRONT - POST / 2
    end_board(p, zh, 1.00, 0.34, 0.945, 0.075, 3)
    end_board(p, zf, 0.64, 0.22, 0.575, 0.045, 3)
    for s in (-1, 1):
        x0, x1 = sorted((s * 0.724, s * 0.758))
        p.add("body", c.box(x0, x1, 0.215, 0.355, zh, zf, bev=0.005, seg=2))
        x0, x1 = sorted((s * 0.755, s * 0.766))
        p.add("body", c.box(x0, x1, 0.235, 0.252, zh + 0.03, zf - 0.03, bev=0.004, seg=1))
    p.add("body", c.box(-0.73, 0.73, 0.285, 0.330, zh + 0.02, zf - 0.02, bev=0))


def mattress(p):
    size = (1.464, 0.190, 1.890)
    mid = V((0.0, 0.423, 0.0))

    def shape(q):
        u, w = 2 * q.x / size[0], 2 * q.z / size[2]
        q = q.copy()
        if q.y > 0:
            q.y -= 0.012 * math.exp(-((abs(u) - 0.45) ** 2 / 0.07 + (w + 0.2) ** 2 / 0.35))
        return q + mid

    p.add("mattress", c.soft_box(size, 0.035, shape, flat=(8, 1, 10), round_=2))
    p.add("mattress", c.tube(c.top_edge_loop(size, 0.035, 0.001, 1, shape, along=9, corner=3), 0.0055, 5))


def pillow(p, x, z, turn, seed):
    size = (0.62, 0.150, 0.40)

    def shape(q):
        u, v, w = (max(-1.0, min(1.0, 2 * q[i] / size[i])) for i in range(3))
        q = q.copy()
        full = max(0.0, 1 - abs(u) ** 2.6) * max(0.0, 1 - abs(w) ** 2.6)
        q.y *= 0.22 + 0.78 * full ** 0.55
        if v > 0:
            q.y -= 0.034 * math.exp(-((u + 0.1) ** 2 / 0.16 + w * w / 0.22))
            q.y += 0.006 * math.sin(7 * u + 4 * w + seed) * (1 - full * 0.6)
        q.x *= 1 - 0.05 * (1 - w * w)
        q.z *= 1 - 0.07 * (1 - u * u)
        return q

    got = [c.soft_box(size, 0.045, shape, flat=(10, 1, 7), round_=2),
           c.tube(c.top_edge_loop(size, 0.045, 0.0, 1, lambda q: shape(V((q.x, 0.0, q.z))), along=9, corner=2),
                  0.0050, 5)]
    for q in got:
        q.rot("Y", turn)
        q.move(x, 0.566, z)
    p.add("pillows", *got)


def blanket(p):
    """A thick sheet: a cross-section over the mattress and down both sides, run along z and creased."""
    top, side, r, thick = 0.545, 0.778, 0.045, 0.016
    section = []     # (x, y, normal x, normal y, how far down the hanging side: 0 on top, 1 at the hem)
    for i in range(7):
        t = 1 - i / 6
        section.append((-side, top - r - 0.200 * t, -1.0, 0.0, t))
    for i in range(1, 6):
        a = math.radians(180 - 90 * i / 5)
        section.append((-side + r + r * math.cos(a), top - r + r * math.sin(a), math.cos(a), math.sin(a), 0.0))
    for i in range(1, 18):
        section.append((-side + r + 2 * (side - r) * i / 18, top, 0.0, 1.0, 0.0))
    right = [(-x, y, -nx, ny, t) for x, y, nx, ny, t in reversed(section[:12])]
    section += right
    rows = 28
    z0, z1 = -0.400, 0.915

    def at(i, j, inner):
        x, y, nx, ny, hang = section[i]
        v = j / rows
        # the edge by the pillows runs aslant: more of the bed is bare on one side
        start = z0 + 0.13 * (x / side) + 0.025 * math.sin(7 * x)
        z = start + (z1 - start) * v
        ridge = 0.0
        for cx, cz, ang, length, width, amp in ((-0.25, 0.05, 0.6, 0.46, 0.065, 0.085),
                                                (0.30, 0.38, -0.5, 0.40, 0.070, 0.075),
                                                (-0.05, 0.62, 1.35, 0.46, 0.060, 0.060),
                                                (0.46, -0.08, 0.9, 0.30, 0.055, 0.065),
                                                (-0.50, 0.45, -1.0, 0.30, 0.060, 0.058)):
            dx, dz = x - cx, z - cz
            along = dx * math.cos(ang) + dz * math.sin(ang)
            across = -dx * math.sin(ang) + dz * math.cos(ang)
            ridge += amp * math.exp(-(across / width) ** 2 - (along / length) ** 2)
        ridge += 0.010 * (1 + math.sin(11 * x + 6 * z) * math.sin(9 * z - 4 * x))
        flap = 0.013 * hang * (1 + math.sin(15 * z + (1.7 if x > 0 else 0.0)))
        out = ridge * ny + flap * abs(nx)
        px = x + nx * out
        py = y + ny * out - hang * (0.030 * math.sin(5.3 * z + 2 * x) + 0.012 * math.sin(13 * z))
        if inner:
            px -= nx * thick
            py -= ny * thick
        return (max(-HW + 0.002, min(HW - 0.002, px)), py, z)

    bm = bmesh.new()
    n = len(section)
    layer = [[[bm.verts.new(at(i, j, inner)) for i in range(n)] for j in range(rows + 1)] for inner in (False, True)]
    for k in (0, 1):
        for j in range(rows):
            for i in range(n - 1):
                bm.faces.new((layer[k][j][i], layer[k][j][i + 1], layer[k][j + 1][i + 1], layer[k][j + 1][i]))
    rim = [(0, i) for i in range(n)] + [(j, n - 1) for j in range(1, rows + 1)]
    rim += [(rows, i) for i in range(n - 2, -1, -1)] + [(j, 0) for j in range(rows - 1, 0, -1)]
    for (ja, ia), (jb, ib) in zip(rim, rim[1:] + rim[:1]):
        bm.faces.new((layer[0][ja][ia], layer[1][ja][ia], layer[1][jb][ib], layer[0][jb][ib]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    p.add("blanket", c.piece(bm, "fabric"))
    # the turned-back fold along the head edge
    edge = [at(i, 1, False) for i in range(n)]
    p.add("blanket", c.tube([(max(-HW + 0.020, min(HW - 0.020, x)), y + (0.006 if 8 < i < n - 9 else 0.0), z) for i, (x, y, z) in enumerate(edge)],
                            0.018, 6, closed=False))


def bed():
    p = c.Prop("bed", "bed")
    frame(p)
    mattress(p)
    pillow(p, -0.365, -0.705, 0.07, 0.0)
    pillow(p, 0.355, -0.680, -0.13, 2.4)
    blanket(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.55)
    p.anchors["interact"] = (0.0, 0.55, FRONT)
    p.col = [(-HW, HW, 0.0, 0.58, BACK, FRONT), (-HW, HW, 0.58, H, BACK, BACK + POST)]
    return p


BUILDERS = {"bed": bed}
