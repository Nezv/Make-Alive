"""P163 / S127-M2: the high-top canvas sneaker's geometry (numpy only; builds on the boots' last and helpers, read only).

Parts (material): upper, eyestays, tongue, padded collar roll, ankle patch (0 canvas) · outsole + foxing wall, toe cap (1 rubber)
· eyelets (2 metal) · flat crisscross laces (3). The last is the boots' (lastfit.py) with a snugger fit and a collar at 14 cm.
"""
import math
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
LOWER = os.path.join(HERE, "..", "lower")
if LOWER not in sys.path:
    sys.path.insert(0, LOWER)
import bootgeo as G
import lastfit

MAT_CANVAS, MAT_RUBBER, MAT_METAL, MAT_LACE = 0, 1, 2, 3
MATS = ("MI_SneakerCanvas", "MI_SneakerRubber", "MI_Hardware", "MI_SneakerLace")
COLORS = ((0.040, 0.040, 0.043), (0.50, 0.47, 0.41), (0.62, 0.60, 0.56), (0.46, 0.43, 0.37))
ROUGH = (0.92, 0.62, 0.35, 0.9)
METAL = (0.0, 0.0, 1.0, 0.0)
unit = G.unit
Part = G.Part
SHAFT_TOP = 0.140
TOE_SEAM = (0.2045, 0.2015)


class SneakerLast(lastfit.Last):
    """The boots' implicit last with a snug shaft that ends at SHAFT_TOP and a padded collar that rolls out a little."""

    def __init__(self, m):
        super().__init__(m, margin_side=0.0105, margin_top=0.0095, heel_back=-0.012, toe_over=0.021, shaft_top=SHAFT_TOP,
                         shaft_pad=0.0085, n_shaft=2.5)
        # a sneaker's toe box is wider than the foot's tapering toes: widen the last toward the front
        sg = np.clip((self.s_grid - 0.13) / 0.10, 0, 1)
        self.a = self.a + 0.0075 * sg * sg * (3 - 2 * sg)

    def shaft_at(self, z):
        zc = np.clip(z, self.lz[0], self.lz[-1])
        i = lambda arr: np.interp(zc, self.lz, arr)
        flare = 1.0 + 0.060 * np.clip((z - (self.shaft_top - 0.030)) / 0.030, 0, 1) ** 1.4
        return i(self.sc), i(self.wc), i(self.as_) * flare, i(self.aw) * flare

    def spine(self, n_pts=400):
        Lf = self.s_front
        sc, wc, a_s, a_w = self.shaft_at(np.array([0.10, 0.12, 0.14]))
        sk = float(sc[1])
        pts = [(Lf - 0.016, 0.036), (Lf - 0.060, 0.040), (0.175, 0.048), (0.135, 0.058), (0.105, 0.072),
               (sk + 0.030, 0.088), (sk + 0.006, 0.106), (sk, 0.124), (sk, self.shaft_top)]
        P = np.array(pts, float)

        def cr(p0, p1, p2, p3, t):
            return 0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t + (-p0 + 3 * p1 - 3 * p2 + p3) * t ** 3)
        Q = np.vstack([P[0] * 2 - P[1], P, P[-1] * 2 - P[-2]])
        out = []
        for i in range(1, len(Q) - 2):
            for t in np.linspace(0, 1, n_pts // (len(P) - 1), endpoint=False):
                out.append(cr(Q[i - 1], Q[i], Q[i + 1], Q[i + 2], t))
        out.append(P[-1])
        out = np.array(out)
        seg = np.linalg.norm(np.diff(out, axis=0), axis=1)
        return out, np.concatenate([[0], np.cumsum(seg)])


# --------------------------------------------------------------------------------------------------------- upper
def upper(L, J=34, N=24):
    """The boots' ring grid; the toe cap (rings from the toe seam forward, and the tip fan) is rubber, the rest canvas."""
    up = G.upper(L, J=J, N=N, toe_seam=TOE_SEAM)
    sp = up.meta["sp"]
    J = up.meta["J"]
    cap = sp[:, 0] >= TOE_SEAM[0] - 0.0003
    mats = []
    for j in range(J - 1):
        for k in range(N):
            mats.append(MAT_RUBBER if cap[j + 1] else MAT_CANVAS)
    nrest = len(up.F) - len(mats)
    pole_fan = N
    mats += [MAT_RUBBER] * pole_fan
    mats += [MAT_CANVAS] * (nrest - pole_fan)
    up.facemat = mats
    up.mat = MAT_CANVAS
    return up


def collar_roll(L, up, r=0.0062):
    """A padded roll along the shaft's rim: a closed torus-like tube pushed a little outward so it reads as a cushion."""
    pts, dirs, sp = up.meta["pts"], up.meta["dirs"], up.meta["sp"]
    N = up.meta["N"]
    rim = pts[-1] + dirs[-1] * 0.0028
    rim = rim.copy()
    rim[:, 2] -= 0.0035
    V, F = [], []
    Q = 6
    for k in range(N):
        t = unit(rim[(k + 1) % N] - rim[k - 1])
        d = unit(dirs[-1][k])
        v = unit(np.cross(t, d))
        for q in range(Q):
            a = 2 * math.pi * q / Q
            V.append(rim[k] + d * r * 1.15 * math.cos(a) + np.array([0, 0, 1.0]) * r * math.sin(a) * 1.05 * 0 + v * r * math.sin(a))
    for k in range(N):
        k2 = (k + 1) % N
        for q in range(Q):
            q2 = (q + 1) % Q
            F.append([k * Q + q, k2 * Q + q, k2 * Q + q2, k * Q + q2])
    p = Part("collar_roll", V, F, MAT_CANVAS, orient="closed")
    return p


def ankle_patch(L, up, medial=True):
    """The round rubber label on the inner ankle: a low disc (the toes' side of the left shoe is -W, so medial = -W)."""
    pts, dirs, sp = up.meta["pts"], up.meta["dirs"], up.meta["sp"]
    N = up.meta["N"]
    # the ring points nearest the medial side at about z = 0.082 on the shaft
    zt = 0.084
    j = int(np.argmin(np.abs(sp[:, 2] - zt) + 100 * (sp[:, 0] < 0.02)))
    sgn = -1.0 if medial else 1.0
    k = int(np.argmax(sgn * pts[j, :, 1]))
    c = pts[j, k]
    n = unit(L.normal_at(c))
    t = unit(np.cross(n, np.array([0, 1.0, 0])))
    b = unit(np.cross(n, t))
    seg = 10
    V, F = [], []
    rr = [(0.0125, 0.0000), (0.0125, 0.0013), (0.0100, 0.0020), (0.0, 0.0023)]
    rings = []
    for r_, h_ in rr:
        if r_ == 0:
            rings.append([len(V)])
            V.append(c + n * h_)
        else:
            ids = []
            for q in range(seg):
                a = 2 * math.pi * q / seg
                ids.append(len(V))
                V.append(c + n * h_ + (t * math.cos(a) + b * math.sin(a)) * r_)
            rings.append(ids)
    for A, B in zip(rings[:-1], rings[1:]):
        for q in range(seg):
            q2 = (q + 1) % seg
            F.append([A[q], A[q2], B[0]] if len(B) == 1 else [A[q], A[q2], B[q2], B[q]])
    p = Part("patch", V, F, MAT_RUBBER, orient="surface")
    return p


def tongue(L, lace, rows=15):
    """The boots' tongue, but it only peeks 15 mm out of the padded collar."""
    u = np.concatenate([np.linspace(0.0, lace["L"], rows - 3), lace["L"] + np.array([0.003, 0.006, 0.009])])
    cols = [(-0.0125, 0.0009), (-0.0095, 0.0019), (0.0, 0.0024), (0.0095, 0.0019), (0.0125, 0.0009)]
    V = []
    for ua in u:
        for w, lift in cols:
            if ua <= lace["L"] + 1e-9:
                P, n, t = G.surf_at(L, lace, ua, w, lift)
                V.append(P[0])
            else:
                up = ua - lace["L"]
                P, n, t = G.surf_at(L, lace, lace["L"], w * (1 + 1.2 * up), lift)
                V.append((P + t * up + n * (0.35 * up))[0])
    V = np.array(V)
    C, R = len(cols), len(u)
    F = [[a * C + b, a * C + b + 1, (a + 1) * C + b + 1, (a + 1) * C + b] for a in range(R - 1) for b in range(C - 1)]
    return Part("tongue", V, F, MAT_CANVAS, grid=(R, C, False))


# --------------------------------------------------------------------------------------------------------- hardware + laces
def eyelets_and_laces(L, lace, n_pairs=7, lace_w=0.0092, lace_t=0.0016):
    parts = []
    us = np.linspace(0.012, lace["L"] - 0.012, n_pairs)
    E = {}
    for g in (1, -1):
        E[g] = G.surf_at(L, lace, us, g * 0.0146, 0.0021)
    Vm, Fm = [], []
    for i in range(n_pairs):
        for g in (1, -1):
            P, n, t = E[g]
            V, F = G.eyelet(P[i], n[i], t[i], 0.0043, 0.0021, 0.0011, seg=6)
            Fm.extend([[x + len(Vm) for x in f] for f in F])
            Vm.extend(list(V))
    parts.append(Part("eyelets", Vm, Fm, MAT_METAL, orient="surface"))
    Vl, Fl = [], []

    def add(path, nrm, w=lace_w, th=lace_t):
        V, F = G.tube(path, nrm, w, th)
        base = len(Vl)
        Vl.extend(list(V))
        Fl.extend([[x + base for x in f] for f in F])

    def hole(i, g, lower=0.0):
        P, n, t = E[g]
        return P[i] - n[i] * lower, n[i], t[i]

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
            add([a, mid + nm * (0.0036 + 0.0024 * j), b], [na, nm, nb])
    top = n_pairs - 1
    a, na, ta = hole(top, 1, 0.0008)
    b, nb, tb = hole(top, -1, 0.0008)
    nK = unit(na + nb)
    K = (a + b) / 2 + nK * 0.0042
    tK = unit(ta + tb)
    side = unit(a - b)
    add([a, K, b], [na, nK, nb])
    for g in (1, -1):
        loop = []
        for q in range(10):
            ang = 2 * math.pi * q / 9
            loop.append(K + g * side * 0.0150 * (1 - math.cos(ang)) + tK * 0.0075 * math.sin(ang) + nK * (0.0030 + 0.0035 * math.sin(ang / 2)))
        add(loop, [nK] * 10, 0.0080, 0.0017)
        tail = [K, K - tK * 0.016 + g * side * 0.008 + nK * 0.0030, K - tK * 0.036 + g * side * 0.016 + nK * 0.0022]
        add(tail, [nK] * 3, 0.0085, 0.0016)
    parts.append(Part("laces", Vl, Fl, MAT_LACE, orient="closed"))
    return parts


# --------------------------------------------------------------------------------------------------------- outsole
def outsole(L, n_gap=26):
    """A vulcanised sole: flat rubber slab with a foxing wall that climbs 11 mm up the upper's side."""
    s0, s1 = L.s_back - 0.002, L.s_front + 0.004
    Rh, Rt = 0.042, 0.056
    m_ = max(5, n_gap // 3)
    th = np.linspace(0, math.pi / 2, m_)
    heel = s0 + Rh * (1 - np.cos(th))                       # e = sin(th) there: a true circle in plan
    toe = (s1 - Rt * (1 - np.cos(th)))[::-1]
    mid = np.linspace(heel[-1], toe[0], max(2, n_gap - 2 * m_ + 2))[1:-1]
    S = np.concatenate([heel, mid, toe])
    c, a, zm, hz = L.prof(S)
    eh = np.clip((s0 + Rh - S) / Rh, 0, None)
    et = np.clip((S - (s1 - Rt)) / Rt, 0, None)
    e = np.maximum(np.sqrt(np.clip(1 - np.maximum(eh, et) ** 2, 0, 1)), 0.035)
    hw = (a + 0.0050) * e ** 0.8
    zt = G.zt_sole(S)
    zb = 0.0030
    rows = []
    for i in range(len(S)):
        h = hw[i]
        wall = 0.0075 * float(np.clip((e[i] - 0.25) / 0.35, 0, 1))
        k_ = min(1.0, h / 0.030)
        side = [(h - 0.007 * k_, zb), (h - 0.0012 * k_, zb + 0.0022), (h, zb + 0.0062), (h, zt[i] + wall), (h - 0.0030 * k_, zt[i] + wall + 0.0006),
                (h - 0.0055 * k_, zt[i])]
        ring = side + [(-x, z) for x, z in reversed(side)]
        rows.append([[S[i], c[i] + x, z] for x, z in ring])
    V = np.array(rows).reshape(-1, 3)
    R, M = len(rows), 12
    F = []
    for i in range(R - 1):
        for k in range(M):
            k2 = (k + 1) % M
            F.append([i * M + k, i * M + k2, (i + 1) * M + k2, (i + 1) * M + k])
    F.append(list(range(M))[::-1])
    F.append([(R - 1) * M + k for k in range(M)])
    p = Part("outsole", V, F, MAT_RUBBER, orient="closed")
    p.meta = dict(S=S, hw=hw, c=c)
    return p


def tread(L, sol):
    """Shallow cross ribs under the slab (3 mm), a herringbone-less grip that stays cheap."""
    S, hw, c = sol.meta["S"], sol.meta["hw"], sol.meta["c"]
    Vm, Fm = [], []
    s = S[0] + 0.020
    while s < S[-1] - 0.020:
        if 0.080 < s < 0.108:      # the arch is left bare
            s += 0.0125
            continue
        cc = np.interp(s, S, c)
        hh = np.interp(s, S, hw)
        wi = 2 * (hh - 0.0085) * 0.92
        ax = np.eye(3)
        V, F = G.box(np.array([s, cc, 0.0015]), ax, (0.0058, wi, 0.0030))
        F = [f for i, f in enumerate(F) if i != 1]
        Fm.extend([[x + len(Vm) for x in f] for f in F])
        Vm.extend(list(V))
        s += 0.016
    return Part("tread", Vm, Fm, MAT_RUBBER, orient="closed")


def build_parts(L, hi=False):
    k = 2 if hi else 1
    up = upper(L, J=34 * k, N=24 * k)
    up.uvgrid = (up.meta["J"], up.meta["N"], True)
    parts = [up]
    lace = G.lacing(L, up, s_start=0.165)
    for g in (1, -1):
        e = G.eyestay(L, lace, g, rows=22 * k)
        e.mat = MAT_CANVAS
        parts.append(e)
    parts.append(tongue(L, lace, rows=15 * k))
    parts.append(collar_roll(L, up))
    parts.append(ankle_patch(L, up, True))
    parts.extend(eyelets_and_laces(L, lace))
    sol = outsole(L, n_gap=26 * k)
    zt_top = G.zt_sole(up.V[:, 0])
    up.drop = [all(up.V[i, 2] < G.zt_sole(up.V[i, 0]) - 0.0004 for i in f) for f in up.F]
    parts.append(sol)
    parts.append(tread(L, sol))
    for p in parts:
        if p.grid and not hasattr(p, "uvgrid"):
            p.uvgrid = p.grid
    return parts, lace
