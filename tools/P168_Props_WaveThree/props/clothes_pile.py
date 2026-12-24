"""A heap of dropped washing (P373), not lootable: `clothes_pile`. 1.00 x 0.30 x 0.90 m.

Lies on the floor anywhere: crumpled trousers, shirts with sleeves, a towel, a sweater and odd socks heaped over one
another, each a creased slab of cloth with its own outline, hems, waistband and buttons."""
import math

import bmesh
import common as c
from common import kit

W, H, D = 1.00, 0.30, 0.90


def mound(x, z):
    r = (x / 0.36) ** 2 + (z / 0.29) ** 2
    lumps = 0.022 * math.sin(x * 19 + 1.0) * math.sin(z * 23 + 0.4)
    k = max(0.0, 1.0 - r)
    return 0.105 * k ** 0.8 + lumps * min(1.0, k * 3)


def lay(cx, cz, turn, lift, phase, amp=0.022):
    """From a garment's flat (u, v) to its place on the heap: its outline drawn awry, long bunched folds across it."""
    ca, sa = math.cos(turn), math.sin(turn)

    def at(u, v, up=0.0):
        du = u + 0.022 * math.sin(v * 21 + phase) + 0.010 * math.sin(v * 47 + phase * 2)
        dv = v + 0.024 * math.sin(u * 18 + phase * 1.3) + 0.010 * math.sin(u * 41)
        x, z = cx + du * ca - dv * sa, cz + du * sa + dv * ca
        # one field of folds for the whole heap, so that no layer cuts through another
        ridge = (1.0 - abs(math.sin(x * 12 + z * 8 + 1.3 * math.sin(z * 10)))) ** 2
        cross = (1.0 - abs(math.sin(z * 15 - x * 7 + 2.0))) ** 3
        fold = amp * (ridge + 0.6 * cross)
        return c.Vector((x, max(0.001, mound(x, z) + lift + fold) + up, z))

    return at


def cloth(p, at, rows, slot, thick=0.014, n=10):
    """rows [(v, u_left, u_right)]: a slab through them, subdivided across and between."""
    grid = []
    for (v0, a0, b0), (v1, a1, b1) in zip(rows, rows[1:]):
        steps = max(1, round(abs(v1 - v0) / 0.025))
        for s in range(steps):
            t = s / steps
            grid.append((v0 + (v1 - v0) * t, a0 + (a1 - a0) * t, b0 + (b1 - b0) * t))
    grid.append(rows[-1])
    bm = bmesh.new()
    top = [[bm.verts.new(at(a + (b - a) * i / n, v, thick)) for i in range(n + 1)] for v, a, b in grid]
    bot = [[bm.verts.new(at(a + (b - a) * i / n, v)) for i in range(n + 1)] for v, a, b in grid]
    m = len(grid)
    for j in range(m - 1):
        for i in range(n):
            bm.faces.new((top[j][i], top[j][i + 1], top[j + 1][i + 1], top[j + 1][i]))
            bm.faces.new((bot[j][i], bot[j + 1][i], bot[j + 1][i + 1], bot[j][i + 1]))
        for i in (0, n):
            bm.faces.new((top[j][i], top[j + 1][i], bot[j + 1][i], bot[j][i]))
    for j in (0, m - 1):
        for i in range(n):
            bm.faces.new((top[j][i], bot[j][i], bot[j][i + 1], top[j][i + 1]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    p.add("body", c.piece(bm, slot, 0.004, 1))


def seam(p, at, pts, slot, r=0.005, up=0.013):
    fine = []
    for (u0, v0), (u1, v1) in zip(pts, pts[1:]):
        for s in range(5):
            fine.append((u0 + (u1 - u0) * s / 5, v0 + (v1 - v0) * s / 5))
    fine.append(pts[-1])
    p.add("body", c.tube([at(u, v, up) for u, v in fine], r, 5, closed=False, slot=slot))


def shirt(p, at, slot, trim, buttons=False):
    cloth(p, at, [(-0.230, -0.150, 0.150), (0.050, -0.140, 0.140), (0.160, -0.170, 0.170), (0.215, -0.120, 0.120)], slot)
    for s in (-1, 1):       # sleeves, flung out
        def arm(u, v, up=0.0, s=s):
            return at(s * (0.140 + u), 0.150 - v - u * 0.35, up + 0.004)
        cloth(p, arm, [(0.000, 0.0, 0.190), (0.050, 0.0, 0.200), (0.090, 0.030, 0.190)], slot, 0.010, 5)
        seam(p, arm, [(0.188, 0.0), (0.196, 0.090)], trim, 0.007, 0.010)
    neck = [(0.055 * math.cos(a), 0.215 - 0.045 * math.sin(a)) for a in [math.pi * i / 6 for i in range(7)]]
    seam(p, at, neck, trim, 0.009)
    seam(p, at, [(-0.150, -0.222), (0.150, -0.222)], trim, 0.006)
    if buttons:
        seam(p, at, [(0.0, 0.170), (0.0, -0.215)], trim, 0.004)
        for k in range(5):
            q = at(0.012, 0.130 - 0.075 * k, 0.016)
            p.add("body", kit.cyl(0.008, q.y - 0.003, q.y + 0.003, (q.x, q.z), "y", 8, slot="plastic", bev=0))


def trousers(p, at, slot, trim):
    cloth(p, at, [(0.150, -0.130, 0.130), (0.000, -0.150, 0.150)], slot, 0.018)
    for s in (-1, 1):
        def leg(u, v, up=0.0, s=s):
            return at(s * (u + 0.010 + max(0.0, -v) * 0.22), v, up)
        cloth(p, leg, [(0.005, 0.0, 0.140), (-0.180, 0.005, 0.120), (-0.380, 0.010, 0.095)], slot, 0.015, 4)
        seam(p, leg, [(0.012, -0.368), (0.095, -0.368)], trim, 0.006, 0.015)
    seam(p, at, [(-0.130, 0.140), (0.0, 0.148), (0.130, 0.140)], trim, 0.011, 0.018)
    seam(p, at, [(0.0, 0.140), (0.0, 0.000)], trim, 0.004, 0.019)
    for s in (-1, 1):
        seam(p, at, [(s * 0.045, 0.140), (s * 0.085, 0.075), (s * 0.135, 0.070)], trim, 0.004, 0.019)


def clothes_pile():
    p = c.Prop("clothes_pile", "clothes_pile")
    # the heart of the heap, so that no floor shows through
    def core(q):
        k = max(0.0, 1 - (q.x / 0.31) ** 2 - (q.z / 0.25) ** 2)
        h = (q.y + 0.06) / 0.12
        y = h * (0.006 + 0.075 * k ** 0.6 + 0.014 * math.sin(q.x * 31) * math.sin(q.z * 27))
        return c.Vector((q.x * (1 + 0.10 * math.sin(q.z * 17)), max(0.0, y), q.z * (1 + 0.12 * math.sin(q.x * 13))))

    p.add("body", c.soft_box((0.56, 0.12, 0.44), 0.05, core, flat=(10, 1, 8), round_=2, slot="fabric"))
    cloth(p, lay(0.190, -0.130, -0.45, 0.002, 0.7), [(-0.170, -0.170, 0.160), (0.040, -0.180, 0.180), (0.180, -0.150, 0.170)], "fabric")
    towel = lay(0.190, -0.130, -0.45, 0.002, 0.7)
    for v in (-0.140, -0.110):
        seam(p, towel, [(-0.172, v), (0.0, v), (0.163, v)], "paper", 0.006, 0.017)
    trousers(p, lay(-0.115, 0.075, 2.20, 0.020, 2.1), "plastic", "metal")
    shirt(p, lay(0.135, 0.085, 0.60, 0.042, 4.0), "enamel", "metal", True)
    shirt(p, lay(-0.070, -0.105, -2.6, 0.062, 1.2), "wood", "plastic")
    for cx, cz, turn, slot, ph in ((0.340, 0.230, 0.5, "plastic", 1.0), (-0.350, 0.200, -1.9, "paper", 2.0), (0.020, 0.000, 1.4, "plastic", 3.0)):
        at = lay(cx, cz, turn, 0.062 if abs(cx) < 0.1 else 0.0, ph)
        cloth(p, at, [(-0.090, -0.035, 0.035), (0.040, -0.033, 0.033), (0.075, -0.010, 0.080), (0.105, 0.005, 0.085)], slot, 0.018, 3)
        for v in (-0.085, -0.060):
            seam(p, at, [(-0.033, v), (0.033, v)], "metal", 0.004, 0.019)
    p.anchors["front"] = (0.0, 0.0, D / 2 + 0.40)
    p.anchors["interact"] = (0.0, 0.15, 0.20)
    p.col = [(-W / 2, W / 2, 0.0, H, -D / 2, D / 2)]
    return p


BUILDERS = {"clothes_pile": clothes_pile}
