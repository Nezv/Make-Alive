"""S127 M1: the laced combat boot's geometry (inside Blender / plain numpy). `build(L, hi)` -> parts in the foot frame.

Parts (material): upper, liner, heel counter, tongue, eyestays (0 leather) · sole, lugs (1 rubber) · eyelets, hooks (2 metal)
· laces (3). Every part is a quad grid or a small closed solid; the upper is a ring grid cast from the last (lastfit.py).
"""
import math

import numpy as np

import lastfit

MAT_LEATHER, MAT_RUBBER, MAT_METAL, MAT_LACE = 0, 1, 2, 3
TILE = 0.25  # metres per UV0 tile


class Part:
    def __init__(self, name, V, F, mat, orient="surface", grid=None):
        self.name, self.V, self.F, self.mat, self.orient = name, np.asarray(V, float), [list(f) for f in F], mat, orient
        self.grid = grid       # (J, N, closed) for arclength UVs
        self.stitch = []       # vertex index pairs (local) that carry a stitch line


def unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)


def zt_sole(s):
    return np.interp(s, [-0.03, 0.07, 0.12, 0.20, 0.32], [0.0315, 0.0305, 0.0245, 0.0215, 0.0215])


# --------------------------------------------------------------------------------------------------------- upper
def upper(L, J=36, N=24, toe_seam=(0.2045, 0.2015)):
    pts, sp, T, Vd, fr = L.rings(J, N, extra_s=tuple(toe_seam) + (0.262, 0.250))
    J = pts.shape[0]
    dirs = unit(pts - sp[:, None, :])
    # the toe cap: its rings stand 1.4 mm proud of the rest, the seam being the two rings 3 mm apart
    lip = np.zeros(J)
    lip[sp[:, 0] >= toe_seam[0] - 0.0003] = 0.0014
    pts = pts + dirs * lip[:, None, None]
    V = list(pts.reshape(-1, 3))
    F = [f for f in grid_faces(J, N)]
    tip = L.tip(sp[0], T[0])
    pole = len(V)
    V.append(tip)
    for k in range(N):
        F.append([pole, (k + 1) % N, k])
    # the collar's liner: the rim's top, then down the inside
    top = pts[-1]
    c = sp[-1]
    rows = []
    for shrink, dz in ((0.0050, 0.0), (0.0068, -0.012), (0.0068, -0.040)):
        d = unit(top - c)
        rad = np.linalg.norm(top - c, axis=1, keepdims=True)
        P = top - d * shrink
        P = P.copy()
        P[:, 2] += dz
        rows.append(P)
    base = len(V)
    for P in rows:
        V.extend(list(P))
    prev = (J - 1) * N
    for ri in range(3):
        off = base + ri * N
        for k in range(N):
            k2 = (k + 1) % N
            a, b = (prev + k, prev + k2) if ri == 0 else (prev + k, prev + k2)
            F.append([a, b, off + k2, off + k])
        prev = off
    part = Part("upper", V, F, MAT_LEATHER, grid=None)
    # stitch lines: the toe cap's seam (just on its toe side) and the collar's top stitching
    jt = int(np.argmax(sp[:, 0] >= toe_seam[0] - 0.0003))
    jt = max(jt - 1, 0)
    # (the first ring index with s above the seam is the lip ring; the one before it, nearer the toe, carries the stitch)
    part.stitch += [(jt * N + k, jt * N + (k + 1) % N) for k in range(N)]
    part.stitch += [((J - 2) * N + k, (J - 2) * N + (k + 1) % N) for k in range(N)]
    part.meta = dict(J=J, N=N, sp=sp, T=T, Vd=Vd, fr=fr, pts=pts, dirs=dirs, pole=pole)
    return part


def grid_faces(J, N):
    F = []
    for j in range(J - 1):
        for k in range(N):
            k2 = (k + 1) % N
            F.append([j * N + k, j * N + k2, (j + 1) * N + k2, (j + 1) * N + k])
    return F


# --------------------------------------------------------------------------------------------------------- heel counter
def heel_counter(L, up):
    sp, pts, dirs, N = up.meta["sp"], up.meta["pts"], up.meta["dirs"], up.meta["N"]
    rows = [j for j in range(len(sp)) if sp[j, 2] > 0.052 and sp[j, 2] < 0.108 and sp[j, 0] < 0.14]
    rows = list(range(rows[0], rows[-1] + 1))
    cols = [(N // 2 + d) % N for d in range(-4, 5)]
    V, idx = [], {}
    for a, j in enumerate(rows):
        for b, k in enumerate(cols):
            edge = a in (0, len(rows) - 1) or b in (0, len(cols) - 1)
            V.append(pts[j, k] + dirs[j, k] * (0.0007 if edge else 0.0019))
    F = []
    R, C = len(rows), len(cols)
    for a in range(R - 1):
        for b in range(C - 1):
            F.append([a * C + b, a * C + b + 1, (a + 1) * C + b + 1, (a + 1) * C + b])
    p = Part("heel_counter", V, F, MAT_LEATHER, grid=(R, C, False))
    p.stitch += [(a * C + 1, (a + 1) * C + 1) for a in range(R - 1)] + [(a * C + C - 2, (a + 1) * C + C - 2) for a in range(R - 1)]
    return p


# --------------------------------------------------------------------------------------------------------- the lacing line
def lacing(L, up, n_pairs=8, s_start=0.150):
    """Surface frames on the front: for each lateral offset, points + normals along the dorsal line."""
    sp0, T0, V0, Ltot = L.frames(np.array([0.0]))
    fr = np.linspace(0.0, 1.0, 400)
    sp, T, Vd, Ltot = L.frames(fr)
    # start where the spine is over s_start on the foot
    j0 = int(np.argmax((sp[:, 0] <= s_start)))
    fr = fr[j0:]
    sp, T, Vd = sp[j0:], T[j0:], Vd[j0:]
    # arclength along the dorsal line
    r = L.cast(sp, Vd)
    D = sp + Vd * r[:, None]
    seg = np.linalg.norm(np.diff(D, axis=0), axis=1)
    cum = np.concatenate([[0], np.cumsum(seg)])
    return dict(fr=fr, sp=sp, T=T, Vd=Vd, D=D, cum=cum, L=cum[-1])


def surf_at(L, lace, u, w_off, lift=0.0):
    """Points on the boot's front at distance u (m) along the dorsal line and lateral offset w_off, lifted along the normal."""
    u = np.atleast_1d(np.asarray(u, float))
    fr = np.interp(u, lace["cum"], lace["fr"])
    sp, T, Vd, _ = L.frames(fr)
    o = sp + np.array([0, 1.0, 0]) * w_off
    r = L.cast(o, Vd)
    P = o + Vd * r[:, None]
    n = L.normal_at(P)
    tang = unit(np.cross(n, np.array([0, 1.0, 0])))  # along the line, up the boot
    return P + n * lift, n, tang


def eyestay(L, lace, g, rows=24):
    u = np.linspace(0.0, lace["L"] - 0.002, rows)
    cols = [(0.0068, 0.0004), (0.0095, 0.0021), (0.0208, 0.0021), (0.0258, 0.0004)]
    V = []
    for w, lift in cols:
        P, n, t = surf_at(L, lace, u, g * w, lift)
        V.append(P)
    V = np.stack(V, axis=1).reshape(-1, 3)  # (rows*4)
    C = len(cols)
    F = [[a * C + b, a * C + b + 1, (a + 1) * C + b + 1, (a + 1) * C + b] for a in range(rows - 1) for b in range(C - 1)]
    p = Part("eyestay_%s" % ("o" if g > 0 else "i"), V, F, MAT_LEATHER, grid=(rows, C, False))
    p.stitch += [(a * C + 2, (a + 1) * C + 2) for a in range(rows - 1)] + [(a * C + 1, (a + 1) * C + 1) for a in range(rows - 1)]
    return p


def tongue(L, lace, rows=17):
    u = np.concatenate([np.linspace(0.0, lace["L"], rows - 4), lace["L"] + np.array([0.006, 0.013, 0.020, 0.026])])
    cols = [(-0.0112, 0.0009), (-0.0085, 0.0017), (0.0, 0.0021), (0.0085, 0.0017), (0.0112, 0.0009)]
    V = []
    for ua in u:
        for w, lift in cols:
            if ua <= lace["L"] + 1e-9:
                P, n, t = surf_at(L, lace, ua, w, lift)
                V.append(P[0])
            else:  # above the collar the tongue stands up, leans out and flares
                up = ua - lace["L"]
                P, n, t = surf_at(L, lace, lace["L"], w * (1 + 2.4 * up), lift)
                V.append((P + t * up + n * (0.30 * up))[0])
    V = np.array(V)
    C = len(cols)
    R = len(u)
    F = [[a * C + b, a * C + b + 1, (a + 1) * C + b + 1, (a + 1) * C + b] for a in range(R - 1) for b in range(C - 1)]
    p = Part("tongue", V, F, MAT_LEATHER, grid=(R, C, False))
    return p


# --------------------------------------------------------------------------------------------------------- small solids
def box(c, ax, size, rot_axes=None):
    """A closed box: centre c, axes ax (3x3 unit rows), size (sx,sy,sz) -> V (8), F (6 quads, outward)."""
    sx, sy, sz = [s / 2 for s in size]
    V = []
    for dz in (-1, 1):
        for dy in (-1, 1):
            for dx in (-1, 1):
                V.append(c + ax[0] * dx * sx + ax[1] * dy * sy + ax[2] * dz * sz)
    F = [[0, 1, 3, 2], [4, 6, 7, 5], [0, 2, 6, 4], [1, 5, 7, 3], [0, 4, 5, 1], [2, 3, 7, 6]]
    return np.array(V), F


def eyelet(c, n, t, r_out, r_in, rise, seg=6, square=False):
    """A ring on the surface: a top annulus, an outer wall and the hole's wall, centred c, axis n."""
    b = unit(np.cross(n, t))
    t = unit(np.cross(b, n))
    V = []
    ang = [2 * math.pi * k / seg + (math.pi / seg if square else 0) for k in range(seg)]
    sc = (1 / math.cos(math.pi / seg)) if square else 1.0
    for rr, zz in ((r_out * sc, 0.0), (r_out * sc, rise), (r_in * sc, rise), (r_in * sc, -0.0010)):
        for a in ang:
            V.append(c + n * zz + (t * math.cos(a) + b * math.sin(a)) * rr)
    F = []
    for k in range(seg):
        k2 = (k + 1) % seg
        F.append([k, k2, seg + k2, seg + k])                           # outer wall
        F.append([seg + k, seg + k2, 2 * seg + k2, 2 * seg + k])       # top annulus
        F.append([2 * seg + k, 2 * seg + k2, 3 * seg + k2, 3 * seg + k])  # hole wall
    return np.array(V), F


def tube(path, normals, width, thick):
    """A four-sided ribbon along `path` (m,3) with the flat side across `normals`."""
    path = np.asarray(path, float)
    m = len(path)
    V, F = [], []
    for i in range(m):
        a = path[min(i + 1, m - 1)] - path[max(i - 1, 0)]
        t = unit(a)
        n = unit(normals[i] - t * (normals[i] @ t))
        b = unit(np.cross(n, t))
        for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
            V.append(path[i] + b * sx * width / 2 + n * sy * thick / 2)
    for i in range(m - 1):
        for k in range(4):
            k2 = (k + 1) % 4
            F.append([i * 4 + k, i * 4 + k2, (i + 1) * 4 + k2, (i + 1) * 4 + k])
    return np.array(V), F


# --------------------------------------------------------------------------------------------------------- hardware and laces
def hardware_and_laces(L, lace, n_pairs=8):
    parts = []
    g_sign = (1, -1)
    # eyelet positions along the line
    u0, u1 = 0.012, lace["L"] - 0.011
    us = np.linspace(u0, u1, n_pairs)
    E = {}
    for g in g_sign:
        P, n, t = surf_at(L, lace, us, g * 0.0146, 0.0021)
        E[g] = (P, n, t)
    Vm, Fm = [], []
    for i in range(n_pairs):
        for g in g_sign:
            P, n, t = E[g]
            hook = i >= n_pairs - 2
            V, F = eyelet(P[i], n[i], t[i], 0.0046 if hook else 0.0036, 0.0022 if hook else 0.0019, 0.0016 if hook else 0.0011,
                          seg=4 if hook else 6, square=hook)
            F = [[x + len(Vm) for x in f] for f in F]
            Vm.extend(list(V))
            Fm.extend(F)
    parts.append(Part("eyelets", Vm, Fm, MAT_METAL, orient="surface"))
    # laces
    Vl, Fl = [], []

    def add(path, nrm, w=0.0050, th=0.0021):
        V, F = tube(path, nrm, w, th)
        base = len(Vl)
        Vl.extend(list(V))
        Fl.extend([[x + base for x in f] for f in F])

    def hole(i, g, lower=0.0):
        P, n, t = E[g]
        return P[i] - n[i] * lower, n[i], t[i]

    # bottom bar
    a, na, _ = hole(0, 1, 0.0010)
    b, nb, _ = hole(0, -1, 0.0010)
    mid = (a + b) / 2
    nm = unit(na + nb)
    add([a, mid + nm * 0.0030, b], [na, nm, nb])
    for i in range(n_pairs - 1):
        for j, (g0, g1) in enumerate(((1, -1), (-1, 1))):
            a, na, _ = hole(i, g0, 0.0008)
            b, nb, _ = hole(i + 1, g1, 0.0008)
            mid = (a + b) / 2
            nm = unit(na + nb)
            lift = 0.0036 + 0.0024 * j
            add([a, mid + nm * lift, b], [na, nm, nb])
    # the bow at the top pair
    top = n_pairs - 1
    a, na, ta = hole(top, 1, 0.0008)
    b, nb, tb = hole(top, -1, 0.0008)
    nK = unit(na + nb)
    K = (a + b) / 2 + nK * 0.0042
    tK = unit(ta + tb)          # up the boot
    side = unit(a - b)          # toward the g = +1 side
    add([a, K, b], [na, nK, nb])
    for g in (1, -1):
        loop = []
        for q in range(8):
            ang = 2 * math.pi * q / 7
            loop.append(K + g * side * 0.0165 * (1 - math.cos(ang)) + tK * 0.0085 * math.sin(ang) + nK * (0.0030 + 0.0035 * math.sin(ang / 2)))
        add(loop, [nK] * 8, 0.0048, 0.0020)
        tail = [K, K - tK * 0.016 + g * side * 0.008 + nK * 0.0030, K - tK * 0.034 + g * side * 0.015 + nK * 0.0022]
        add(tail, [nK] * 3, 0.0048, 0.0019)
    parts.append(Part("laces", Vl, Fl, MAT_LACE, orient="closed"))
    return parts


# --------------------------------------------------------------------------------------------------------- sole
def sole(L, n_gap=26):
    s0, s1 = L.s_back - 0.007, L.s_front + 0.006
    st = list(np.linspace(s0, s1, n_gap))
    step_a, step_b = 0.073, 0.114
    zb_slab, zb_arch = 0.0062, 0.0165
    stations = []
    for s in st:
        stations.append((s, zb_arch if step_a < s < step_b else zb_slab))
    e = 0.0004
    stations += [(step_a - e, zb_slab), (step_a + e, zb_arch), (step_b - e, zb_arch), (step_b + e, zb_slab)]
    stations = [x for x in stations if not (abs(x[0] - step_a) < 0.003 or abs(x[0] - step_b) < 0.003) or abs(abs(x[0] - step_a) - e) < 1e-9 or abs(abs(x[0] - step_b) - e) < 1e-9]
    stations.sort(key=lambda x: x[0])
    S = np.array([x[0] for x in stations])
    ZB = np.array([x[1] for x in stations])
    c, a, zm, hz = L.prof(S)
    Rh, Rt = 0.042, 0.062
    eh = np.clip((s0 + Rh - S) / Rh, 0, None)
    et = np.clip((S - (s1 - Rt)) / Rt, 0, None)
    e = np.sqrt(np.clip(1 - np.maximum(eh, et) ** 2, 0, 1))
    e = np.maximum(e, 0.10)
    hw = (a + 0.0058) * e
    zt = zt_sole(S)
    zw = zt - 0.0085
    rows = []
    for i in range(len(S)):
        h, w0, zt_i, zw_i, zb = hw[i], c[i], zt[i], zw[i], ZB[i]
        ring = [(h - 0.006, zb), (h - 0.003, zb + 0.004), (h - 0.003, zw_i), (h, zw_i), (h, zt_i), (h - 0.0055, zt_i)]
        ring = ring + [(-x, z) for x, z in reversed(ring)]
        rows.append([[S[i], w0 + x, z] for x, z in ring])
    V = np.array(rows).reshape(-1, 3)
    R, M = len(rows), 12
    F = []
    for i in range(R - 1):
        for k in range(M):
            k2 = (k + 1) % M
            F.append([i * M + k, i * M + k2, (i + 1) * M + k2, (i + 1) * M + k])
    F.append(list(range(M))[::-1])
    F.append([(R - 1) * M + k for k in range(M)])
    p = Part("sole", V, F, MAT_RUBBER, orient="closed")
    # welt stitching: the top-inner edge of the welt, both sides
    for i in range(R - 1):
        p.stitch.append((i * M + 5, (i + 1) * M + 5))
        p.stitch.append((i * M + 6, (i + 1) * M + 6))
    p.meta = dict(S=S, hw=hw, c=c)
    return p


def lugs(L, sol, hi=False):
    S, hw, c = sol.meta["S"], sol.meta["hw"], sol.meta["c"]
    Vm, Fm = [], []
    rows = [(0.012 + i * 0.0165, 0.0150, 0.011) for i in range(3)] + [(0.134 + i * 0.0178, 0.0112, 0.012) for i in range(7)]
    for s, ds, dh in rows:
        cc = np.interp(s, S, c)
        for (wc, frac, yaw) in ((0.0, 0.55, 0.0), (-1.0, 0.40, -0.45), (1.0, 0.40, 0.45)):
            hh = np.interp(s, S, hw)
            wi = frac * hh * 2
            wcen = cc + wc * 0.60 * hh
            axes = np.array([[math.cos(yaw), -math.sin(yaw), 0], [math.sin(yaw), math.cos(yaw), 0], [0, 0, 1.0]])
            ok = False
            for _ in range(8):
                V, F = box(np.array([s, wcen, 0.0033]), axes, (ds, wi, 0.0066))
                top = V[V[:, 2] > 0.003]
                lim = np.interp(top[:, 0], S, hw) - 0.0045
                if np.all(np.abs(top[:, 1] - np.interp(top[:, 0], S, c)) <= lim):
                    ok = True
                    break
                wi *= 0.85
                wcen = cc + (wcen - cc) * 0.93
            if not ok or wi < 0.008:
                continue
            F = [f for i, f in enumerate(F) if i != 1]
            F = [[x + len(Vm) for x in f] for f in F]
            Vm.extend(list(V))
            Fm.extend(F)
    return Part("lugs", Vm, Fm, MAT_RUBBER, orient="closed")
