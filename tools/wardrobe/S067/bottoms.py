"""One builder for every bottom (S067): a pelvis of 24-point rings that splits into two 16-point leg tubes."""
import math

import numpy as np
from mathutils import Vector

import kit
from body import ray_radius

HALF = 12                       # pelvis columns from front centre (0) to back centre (12), +x side
LEG = 16                        # leg columns: 0..12 are the pelvis half, 13..15 the crotch, back to front


def leg_phi(i):
    return math.radians(90 + (i - 6) * 22.5)


def pelvis_point(B, z, theta, ease):
    poly, cy = B.torso_slice(z)
    d = (math.sin(theta), -math.cos(theta))
    r = ray_radius(poly, np.array((0.0, cy)), d) + ease
    return Vector((r * d[0], cy + r * d[1], z))


def leg_point(B, row, phi, crease=0.0):
    z, ease, rmin = row[:3]
    o = row[3] if len(row) > 3 else {}
    facing = math.cos(phi - math.radians(o.get("at", 0)))
    zz = B.z(z + o.get("slant", 0.0) * facing + o.get("tilt", 0.0) * math.sin(phi))
    poly, mid = B.leg_slice(zz)
    d = (math.sin(phi), -math.cos(phi))
    r = max(ray_radius(poly, mid, d) + ease, rmin) + o.get("push", 0.0) * max(facing, 0.0) + o.get("band", 0.0) + crease
    return Vector((max(mid[0] + r * d[0], 0.0025), mid[1] + r * d[1], zz))


def build(B, V):
    P = kit.Piece(f"male_bottom_{V['name']}")
    S = P.shell("cloth")
    mat = V["mat"]
    crease = V.get("crease", 0.0)
    # pelvis rows, bottom to top
    rows = []
    for k, (z, ease) in enumerate(V["pelvis"]):
        right, left = [], []
        for j in range(HALF + 1):
            extra = crease * 0.5 if j in (2, 10) else 0.0
            p = pelvis_point(B, B.z(z), math.radians(15 * j), ease + extra)
            if j in (0, HALF):
                p.x = 0.0
            right.append(S.add(p))
            left.append(right[-1] if j in (0, HALF) else S.add(Vector((-p.x, p.y, p.z))))
        rows.append((right, left))
    for (r0, l0), (r1, l1) in zip(rows, rows[1:]):
        S.bridge(r0, r1, mat, "torso", False)
        S.bridge(l0, l1, mat, "torso", False, True)
    for z in V.get("pelvis_creases", ()):
        S.crease(rows[z][0])
        S.crease(rows[z][1])
    # the crotch: shared by both legs
    low_r, low_l = rows[0]
    back, front = S.v[low_r[HALF]], S.v[low_r[0]]
    strap = []
    for t, up in ((0.27, 0.010), (0.52, 0.0), (0.77, 0.016)):
        strap.append(S.add(Vector((0.0, back.y + (front.y - back.y) * t, B.z(V["crotch"] + up)))))
    legs = []
    for side, top, flip in ((1, low_r + strap, False), (-1, low_l + strap, True)):
        part = "leg1" if side > 0 else "leg2"
        rings = [top]
        for row in V["leg"]:
            ring = []
            for i in range(LEG):
                extra = crease if i in (2, 10) and not (len(row) > 3 and row[3].get("nocrease")) else 0.0
                p = leg_point(B, row, leg_phi(i), extra)
                ring.append(S.add(Vector((p.x * side, p.y, p.z))))
            rings.append(ring)
        for n, (upper, lower) in enumerate(zip(rings, rings[1:])):
            S.bridge(lower, upper, mat, "any" if n == 0 else part, True, flip)
        legs.append(rings)
        # hard edges: front and back crease, side seam, folds
        for i in V.get("seams", ()):
            S.crease([r[i] for r in rings])
        for n, row in enumerate(V["leg"], 1):
            o = row[3] if len(row) > 3 else {}
            if o.get("sharp") == "all":
                S.crease(rings[n], True)
            elif o.get("sharp"):
                ids = [i for i in range(LEG) if math.cos(leg_phi(i) - math.radians(o.get("at", 0))) > 0.3]
                ids.sort(key=lambda i: math.atan2(math.sin(leg_phi(i) - math.radians(o.get("at", 0))),
                                                  math.cos(leg_phi(i) - math.radians(o.get("at", 0)))))
                S.crease([rings[n][i] for i in ids])
    for j in V.get("seams", ()):
        if j <= HALF:
            S.crease([r[0][j] for r in rows])
            S.crease([r[1][j] for r in rows])
    S.crease([r[0][0] for r in rows])                       # the fly
    S.crease([r[0][HALF] for r in rows])

    hem = min(row[0] for row in V["leg"])
    waist = V["pelvis"][-1][0]
    q = B.q
    region = (~B.arm) & (q[:, 2] > hem + V.get("hem_margin", 0.014)) & (q[:, 2] < waist - 0.006)
    left = kit.fit([S], B.pts, B.normals, B.label, region)
    S.lips(0.005)
    surface = kit.Surface(S)
    if V.get("details"):
        V["details"](B, P, S, rows, legs, surface)
    return P, {"piece": P, "shells": [S], "region": region, "unfit": left, "hem": hem, "waist": waist}


# ---- details ---------------------------------------------------------------------------------------------------
def ring_of(rows, k):
    """Pelvis row k as one closed ring of vertex ids, counterclockwise from the front."""
    right, left = rows[k]
    return right + left[1:HALF][::-1]


def band(P, S, lower, upper, mat, out=0.0045, closed=True):
    """A closed raised band (belt, waistband, rib) over two rings of shell vertices."""
    d = P.detail("band")

    def moved(ids, amount, dz):
        pts = [S.v[i] for i in ids]
        mid = sum(pts, Vector()) / len(pts)
        out_ids = []
        for p in pts:
            r = Vector((p.x - mid.x, p.y - mid.y, 0)).normalized()
            out_ids.append(d.add(p + r * amount + Vector((0, 0, dz))))
        return out_ids

    a, b = moved(lower, out, 0), moved(upper, out, 0)
    c, e = moved(upper, 0.0008, -0.001), moved(lower, 0.0008, 0.001)
    for lo, hi in ((a, b), (b, c), (c, e), (e, a)):
        d.bridge(lo, hi, mat, "lip", closed)
    for ring in (a, b):
        d.crease(ring, closed)
    return d


def belt(B, P, S, rows, buckle=True, mat="belt", loops=True):
    top, low = ring_of(rows, len(rows) - 1), ring_of(rows, len(rows) - 2)
    band(P, S, low, top, mat, 0.0048)
    d = P.detail("belt_bits")
    zc = (S.v[low[0]].z + S.v[top[0]].z) / 2
    h = (S.v[top[0]].z - S.v[low[0]].z) / 2
    front = (S.v[low[0]] + S.v[top[0]]) / 2 + Vector((0, -0.0065, 0))
    if buckle:
        for sx, sz, wx, wz in ((0, 1, 0.022, 0.0035), (0, -1, 0.022, 0.0035), (1, 0, 0.0035, h), (-1, 0, 0.0035, h)):
            kit.box(d, front + Vector((sx * 0.019, -0.001, sz * (h - 0.001))), Vector((wx, 0, 0)),
                    Vector((0, 0.003, 0)), Vector((0, 0, wz)), "metal")
    if loops:
        for j in (3, 9, 15, 21):
            p = (S.v[low[j]] + S.v[top[j]]) / 2
            r = Vector((p.x, p.y, 0)).normalized()
            t = r.cross(Vector((0, 0, 1))).normalized()
            kit.box(d, Vector((p.x, p.y, zc)) + r * 0.0068, -t * 0.005, -r * 0.0022, Vector((0, 0, h + 0.004)), P_mat(S))


def P_mat(S):
    return S.mat[0]


def seam_line(B, P, surface, view, path, mat, radius=0.0022, mirror=True):
    """A raised stitch ridge along (a, z) points."""
    d = P.detail("seam")
    for sign in ((1, -1) if mirror else (1,)):
        pts = []
        for a, z in path:
            loc, out = surface.at(view, B.x(a) if view != "side" else B.y(a), B.z(z))
            p = loc + out * radius * 0.5
            pts.append(Vector((p.x * sign, p.y, p.z)))
        kit.tube(d, pts, radius, mat, 3)


def quad(B, view, corners):
    return [((B.x(a) if view != "side" else B.y(a)), B.z(z)) for a, z in corners]


def patch(B, P, surface, view, corners, mat, lift=0.006, mirror=True, nu=3, nv=3):
    return kit.patch(P, surface, view, quad(B, view, corners), mat, lift, nu, nv, mirror)
