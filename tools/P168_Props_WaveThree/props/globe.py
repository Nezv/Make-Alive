"""The library floor globe (P373 batch 63), not lootable: `globe`. 0.74 x 1.20 x 0.74 m.

A large globe in a wooden floor stand, standing free: four turned legs on cross stretchers, a flat horizon ring, a
brass meridian holding the tilted axis, and the sphere itself with raised land masses and latitude lines."""
import math

import bmesh

import common as c
from common import kit

W, H, D = 0.74, 1.20, 0.74
HW = W / 2
R, CY = 0.250, 0.880
TILT = math.radians(23.4)
# land: (longitude, latitude, half width, half height) in degrees, roughly the world's masses
LAND = [(-105, 50, 38, 20), (-90, 32, 18, 14), (-88, 17, 9, 8), (-42, 74, 17, 9), (-60, -8, 20, 18),
        (-64, -32, 10, 20), (18, 8, 24, 22), (25, -18, 14, 18), (12, 48, 24, 13), (55, 56, 48, 18), (105, 52, 38, 20),
        (78, 24, 13, 15), (103, 27, 20, 14), (47, 24, 12, 11), (108, 2, 16, 5), (135, -25, 19, 13), (47, -19, 4, 8),
        (0, -86, 180, 12)]


def coast(lon, lat):
    """Below zero on land."""
    wob = 0.22 * math.sin(math.radians(lon * 7 + lat * 3)) + 0.20 * math.sin(math.radians(lat * 11 - lon * 4))
    best = 9.0
    for x, y, w, h in LAND:
        d = ((lon - x + 180) % 360 - 180) / w
        e = (lat - y) / h
        best = min(best, d * d + e * e - 1.0 - wob)
    return best


def clip(tri, sign):
    """The part of a (lon, lat, field) triangle where sign * field < 0, its new corners on the coast."""
    out = []
    for i in range(3):
        a, b = tri[i], tri[(i + 1) % 3]
        if sign * a[2] < 0:
            out.append(a)
        if (a[2] < 0) != (b[2] < 0):
            t = a[2] / (a[2] - b[2])
            out.append((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, 0.0))
    return out


def sphere(p):
    nu, nv = 64, 32
    grid = [[(-180 + 360 * i / nu, -90 + 180 * j / nv) for j in range(nv + 1)] for i in range(nu + 1)]
    grid = [[(x, y, coast(x, y) or 1e-6) for x, y in col] for col in grid]
    for land, sign in ((False, -1), (True, 1)):
        bm = bmesh.new()
        made = {}
        r = R + (0.0030 if land else 0.0)

        def vert(q):
            lon, lat = math.radians(q[0]), math.radians(q[1])
            co = (r * math.cos(lat) * math.sin(lon), CY + r * math.sin(lat), r * math.cos(lat) * math.cos(lon))
            key = tuple(round(v, 6) for v in co)
            if key not in made:
                made[key] = bm.verts.new(co)
            return made[key]

        for i in range(nu):
            for j in range(nv):
                q = [grid[i][j], grid[i + 1][j], grid[i + 1][j + 1], grid[i][j + 1]]
                for tri in ((q[0], q[1], q[2]), (q[0], q[2], q[3])):
                    poly = list(dict.fromkeys(vert(v) for v in clip(tri, sign)))
                    if len(poly) >= 3:
                        bm.faces.new(poly)
        piece = c.piece(bm, "wood" if land else "enamel")
        piece.rot("Z", -TILT, (0, CY, 0))
        p.add("body", piece)
    # equator and the tropics as fine raised lines
    for lat in (-23.4, 0.0, 23.4):
        a = math.radians(lat)
        ring = [((R + 0.0035) * math.cos(a) * math.sin(t), CY + (R + 0.0035) * math.sin(a),
                 (R + 0.0035) * math.cos(a) * math.cos(t)) for t in (2 * math.pi * i / 48 for i in range(48))]
        p.add("body", c.tube(ring, 0.0016, 4, slot="metal").rot("Z", -TILT, (0, CY, 0)))


def mounting(p):
    # the meridian, a flat brass hoop in the x-y plane, and the axis pins on the tilt
    r0, r1 = R + 0.022, R + 0.044
    p.add("body", kit.lathe([(-0.008, r0), (-0.008, r1), (0.008, r1), (0.008, r0)], (0, CY, 0), "z", 48, closed=True,
                            slot="metal", bev=0.002))
    for s in (-1, 1):
        pin = kit.cyl(0.009, *sorted((CY + s * (R - 0.004), CY + s * (R + 0.052))), (0, 0), "y", 10, slot="metal",
                      bev=0.001)
        cap = kit.lathe([(CY + s * (R + 0.044), 0.018), (CY + s * (R + 0.056), 0.018), (CY + s * (R + 0.070), 0.0)],
                        (0, 0, 0), "y", 12, slot="metal", bev=0)
        for q in (pin, cap):
            p.add("body", q.rot("Z", -TILT, (0, CY, 0)))
    # the horizon ring at the equator's height
    p.add("body", kit.lathe([(CY - 0.028, 0.300), (CY - 0.028, 0.362), (CY - 0.012, 0.370), (CY, 0.362),
                             (CY, 0.300)], (0, 0, 0), "y", 48, closed=True, slot="wood", bev=0.002))
    p.add("body", kit.lathe([(CY, 0.318), (CY + 0.0015, 0.318), (CY + 0.0015, 0.346), (CY, 0.346)], (0, 0, 0), "y",
                            48, closed=True, slot="paper", bev=0))


def stand(p):
    for k in range(4):
        a = math.pi * k / 2 + math.pi / 4
        x, z = 0.325 * math.cos(a), 0.325 * math.sin(a)
        p.add("body", kit.lathe([(0.0, 0.020), (0.030, 0.030), (0.060, 0.018), (0.140, 0.026), (0.170, 0.034),
                                 (0.200, 0.024), (0.300, 0.019), (0.520, 0.032), (0.640, 0.022), (0.700, 0.032),
                                 (0.730, 0.026), (CY - 0.020, 0.028)], (x, 0, z), "y", 14, slot="wood", bev=0))
    for k in range(2):
        a = math.pi * k / 2 + math.pi / 4
        bar = c.box(-0.325, 0.325, 0.150, 0.180, -0.020, 0.020, slot="wood", bev=0.008)
        p.add("body", bar.rot("Y", a))
    p.add("body", kit.lathe([(0.170, 0.070), (0.200, 0.060), (0.230, 0.022), (0.430, 0.018), (0.500, 0.045),
                             (0.540, 0.030), (CY - r_low(), 0.022)], (0, 0, 0), "y", 18, slot="wood", bev=0))


def r_low():
    return R + 0.046


def globe():
    p = c.Prop("globe", "globe")
    sphere(p)
    mounting(p)
    stand(p)
    p.anchors["front"] = (0.0, 0.0, HW + 0.45)
    p.anchors["interact"] = (0.0, CY, R)
    p.col = [(-HW, HW, 0.0, H, -HW, HW)]
    return p


BUILDERS = {"globe": globe}
