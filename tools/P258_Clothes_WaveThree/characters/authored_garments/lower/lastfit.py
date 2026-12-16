"""S127 M1 lower garments: the boot's last, measured on a MetaHuman rig file (inside Blender).

`measure(side)` gives the left foot's frame and its profile; `Last` evaluates an implicit boot-shaped volume (a foot loft
soft-united with a shaft loft) and `Last.rings()` casts rays from a spine through it, giving a clean quad ring grid.
The foot frame: s forward from the heel's back (m), w outward from the foot's centre line (m), z up.
"""
import math

import bpy
import numpy as np

FOOT_GROUPS = ("foot", "ball", "ankle", "bigtoe", "indextoe", "middletoe", "ringtoe", "littletoe")


def smooth1(a, sigma):
    """Gaussian smoothing of a 1-D array in index units, edges held."""
    n = int(max(1, round(sigma * 3)))
    k = np.exp(-0.5 * (np.arange(-n, n + 1) / sigma) ** 2)
    k /= k.sum()
    p = np.pad(a, n, mode='edge')
    return np.convolve(p, k, mode='valid')


class Frame:
    def __init__(self, O, f, sg):
        self.O = np.asarray(O, float)   # heel-back ground point (3)
        self.f = np.asarray(f, float)   # forward unit (xy, 3)
        self.l = np.array([-f[1], f[0], 0.0]) * (1 if f[0] * sg >= 0 else 1)  # lateral, see fix below
        self.sg = sg
        # outward lateral: +x for the left foot
        if self.l[0] * sg < 0:
            self.l = -self.l

    def to_foot(self, P):
        P = np.asarray(P, float)
        d = P - self.O
        return np.stack([d @ self.f, d @ self.l, d[..., 2]], axis=-1)

    def to_world(self, Q):
        Q = np.asarray(Q, float)
        return self.O + Q[..., 0:1] * self.f + Q[..., 1:2] * self.l + Q[..., 2:3] * np.array([0, 0, 1.0])


def weights_by_prefix(sk, side, prefixes=FOOT_GROUPS):
    names = {g.index: g.name for g in sk.vertex_groups}
    w = np.zeros(len(sk.data.vertices))
    for i, vt in enumerate(sk.data.vertices):
        for g in vt.groups:
            n = names[g.group]
            if n.endswith("_" + side) and n.startswith(prefixes):
                w[i] += g.weight
    return w


def measure(sk, side="l"):
    """The foot's frame, per-station profile (s grid) and leg slices, from the body mesh `sk` (rest pose, world = rig space)."""
    sg = 1 if side == "l" else -1
    v = np.array([sk.matrix_world @ vt.co for vt in sk.data.vertices])
    fw = weights_by_prefix(sk, side)
    foot = v[fw > 0.5]
    g = foot[foot[:, 2] < 0.03][:, :2]
    c = g.mean(0)
    _, _, vt = np.linalg.svd(g - c, full_matrices=False)
    ax = vt[0]
    if ax[1] > 0:
        ax = -ax
    f = np.array([ax[0], ax[1], 0.0])
    f /= np.linalg.norm(f)
    p = (foot[:, :2] - c) @ ax
    O = np.array([c[0] + p.min() * ax[0], c[1] + p.min() * ax[1], 0.0])
    fr = Frame(O, f, sg)
    F = fr.to_foot(foot)
    length = float(F[:, 0].max())
    sg_grid = np.arange(0.0, length + 1e-6, 0.005)
    qmin = np.zeros(len(sg_grid))
    qmax = np.zeros(len(sg_grid))
    ztop = np.zeros(len(sg_grid))
    for i, s in enumerate(sg_grid):
        m = np.abs(F[:, 0] - s) < 0.007
        if m.sum() < 2:
            m = np.abs(F[:, 0] - s) < 0.02
        qmin[i], qmax[i], ztop[i] = F[m, 1].min(), F[m, 1].max(), F[m, 2].max()
    sm = lambda a: smooth1(a, 1.6)
    prof = dict(s=sg_grid, qmin=sm(qmin), qmax=sm(qmax), ztop=sm(ztop))
    # the leg above the foot
    LEG = v[(v[:, 0] * sg > 0.03) & (fw < 0.5) & (v[:, 2] > 0.09) & (v[:, 2] < 0.40)]
    LF = fr.to_foot(LEG)
    zl = np.array([0.10, 0.14, 0.18, 0.22, 0.26, 0.30])
    rows = []
    for z in zl:
        m = np.abs(LF[:, 2] - z) < 0.014
        P = LF[m]
        # the leg only: drop points far from the median (the other leg is excluded by x, the hand by z)
        rows.append([P[:, 0].min(), P[:, 0].max(), P[:, 1].min(), P[:, 1].max()])
    legs = dict(z=zl, smin=np.array([r[0] for r in rows]), smax=np.array([r[1] for r in rows]),
                wmin=np.array([r[2] for r in rows]), wmax=np.array([r[3] for r in rows]))
    return dict(frame=fr, length=length, prof=prof, leg=legs, side=side, ankle_z=0.079)


class Last:
    """The implicit boot volume. `h(S, W, Z)` < 1 inside. Dimensions in metres, foot frame."""

    def __init__(self, m, margin_side=0.0135, margin_top=0.012, heel_back=-0.013, toe_over=0.024,
                 sole_top_heel=0.030, shaft_top=0.178, shaft_pad=0.017, n_foot=3.0, n_shaft=2.3, blend=14.0):
        self.m = m
        pr = m["prof"]
        self.s_grid = pr["s"]
        self.c = (pr["qmin"] + pr["qmax"]) / 2
        self.a = (pr["qmax"] - pr["qmin"]) / 2 + margin_side
        self.s_back = heel_back
        self.s_front = m["length"] + toe_over
        zt = pr["ztop"] + margin_top
        # toe box: never lower than a boot's toe box; instep follows the foot
        toe_floor = np.interp(self.s_grid, [0.0, 0.17, 0.20, 0.24, m["length"] + 0.01], [0.0, 0.0, 0.052, 0.050, 0.048])
        self.zt = smooth1(np.maximum(zt, toe_floor), 2.0)
        self.zm = self.zt / 2
        self.hz = self.zt / 2
        self.n1, self.n2, self.k = n_foot, n_shaft, blend
        self.shaft_top = shaft_top
        lg = m["leg"]
        self.lz = lg["z"]
        self.sc = (lg["smin"] + lg["smax"]) / 2
        self.wc = (lg["wmin"] + lg["wmax"]) / 2
        self.as_ = (lg["smax"] - lg["smin"]) / 2 + shaft_pad
        self.aw = (lg["wmax"] - lg["wmin"]) / 2 + shaft_pad
        self.sole_top_heel = sole_top_heel

    # --- profile lookups
    def prof(self, s):
        g = self.s_grid
        return (np.interp(s, g, self.c), np.interp(s, g, self.a), np.interp(s, g, self.zm), np.interp(s, g, self.hz))

    def shaft_at(self, z):
        zc = np.clip(z, self.lz[0], self.lz[-1])
        i = lambda arr: np.interp(zc, self.lz, arr)
        flare = 1.0 + 0.045 * np.clip((z - (self.shaft_top - 0.035)) / 0.035, 0, 1) ** 1.5  # the padded collar's roll out
        return i(self.sc), i(self.wc), i(self.as_) * flare, i(self.aw) * flare

    def h(self, S, W, Z):
        S, W, Z = np.broadcast_arrays(np.asarray(S, float), np.asarray(W, float), np.asarray(Z, float))
        c, a, zm, hz = self.prof(S)
        Rh, Rt = 0.042, 0.050
        eh = np.clip((self.s_back + Rh - S) / Rh, 0, None)
        et = np.clip((S - (self.s_front - Rt)) / Rt, 0, None)
        e = np.sqrt(np.clip(1 - np.maximum(eh, et) ** 2, 0, 1))
        ew = np.maximum(e ** 0.8, 1e-3)
        ez = np.maximum(e ** 0.55, 1e-3)
        h1 = ((np.abs(W - c) / (a * ew)) ** self.n1 + (np.abs(Z - zm) / (hz * ez)) ** self.n1) ** (1 / self.n1)
        h1 = np.where((S < self.s_back) | (S > self.s_front), 9.0, h1)
        sc, wc, a_s, a_w = self.shaft_at(Z)
        h2 = ((np.abs(S - sc) / a_s) ** self.n2 + (np.abs(W - wc) / a_w) ** self.n2) ** (1 / self.n2)
        h2 = np.where((Z > self.shaft_top + 1e-4) | (Z < 0.045), 9.0, h2)
        mn = np.minimum(h1, h2)
        k = self.k
        return mn - np.log(np.exp(-k * (h1 - mn)) + np.exp(-k * (h2 - mn))) / k

    # --- the spine and the rings
    def spine(self, n_pts=400):
        m = self.m
        Lf = self.s_front
        c0 = self.prof(np.array([0.2]))[0][0]
        sc, wc, a_s, a_w = self.shaft_at(np.array([0.13, 0.16, 0.18]))
        sk = float(sc[1])
        pts = [(Lf - 0.016, 0.036), (Lf - 0.060, 0.040), (0.175, 0.048), (0.135, 0.058), (0.105, 0.072),
               (sk + 0.030, 0.092), (sk + 0.006, 0.118), (sk, 0.150), (sk, self.shaft_top)]
        P = np.array(pts, float)
        # Catmull-Rom through the points, uniformly resampled by arc length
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
        cum = np.concatenate([[0], np.cumsum(seg)])
        return out, cum

    def frames(self, fr):
        """Spine centres, tangents and dorsal vectors at arclength fractions `fr` (foot frame)."""
        out, cum = self.spine()
        L = cum[-1]
        fr = np.asarray(fr, float)
        J = len(fr)
        pos = np.interp(fr * L, cum, out[:, 0]), np.interp(fr * L, cum, out[:, 1])
        sp = np.stack([pos[0], np.zeros(J), pos[1]], axis=1)
        eps = 0.002 / L
        a = np.stack([np.interp(np.clip(fr - eps, 0, 1) * L, cum, out[:, 0]), np.interp(np.clip(fr - eps, 0, 1) * L, cum, out[:, 1])], 1)
        b = np.stack([np.interp(np.clip(fr + eps, 0, 1) * L, cum, out[:, 0]), np.interp(np.clip(fr + eps, 0, 1) * L, cum, out[:, 1])], 1)
        d = b - a
        d /= np.linalg.norm(d, axis=1, keepdims=True)
        c_foot = np.interp(sp[:, 0], self.s_grid, self.c)
        wc_leg = np.interp(sp[:, 2], self.lz, self.wc)
        mix = np.clip((sp[:, 2] - 0.07) / 0.05, 0, 1)
        sp[:, 1] = c_foot * (1 - mix) + wc_leg * mix
        T = np.stack([d[:, 0], np.zeros(J), d[:, 1]], axis=1)
        Vd = np.stack([T[:, 2], np.zeros(J), -T[:, 0]], axis=1)
        return sp, T, Vd, L

    def cast(self, C, dirs, hi=0.22):
        """Distance along each ray from the inside point C (..,3) in direction dirs (..,3) to the surface."""
        lo = np.zeros(C.shape[:-1])
        hi = np.full(C.shape[:-1], hi)
        for _ in range(48):
            mid = (lo + hi) / 2
            P = C + dirs * mid[..., None]
            inside = self.h(P[..., 0], P[..., 1], P[..., 2]) < 1.0
            lo = np.where(inside, mid, lo)
            hi = np.where(inside, hi, mid)
        return (lo + hi) / 2

    def normal_at(self, P, e=0.0007):
        P = np.asarray(P, float)
        g = np.zeros_like(P)
        for i in range(3):
            d = np.zeros(3)
            d[i] = e
            g[..., i] = self.h(*(P + d).T) - self.h(*(P - d).T) if P.ndim == 2 else self.h(*(P + d)) - self.h(*(P - d))
        return g / np.maximum(np.linalg.norm(g, axis=-1, keepdims=True), 1e-9)

    def rings(self, J, N, extra_s=(), theta0=0.0):
        """Ring grid by ray casting from the spine. Returns pts (J,N,3) foot frame, spine centres, tangents, dorsal vectors, fractions."""
        out, cum = self.spine()
        L = cum[-1]
        fr = list(np.linspace(0, 1, J))
        for s_seam in extra_s:  # rings forced to specific foot-frame s on the foot part
            idx = np.argmin(np.abs(out[:, 0] - s_seam) + 100 * (out[:, 1] > 0.065))
            fr.append(cum[idx] / L)
        fr = np.array(sorted(fr))
        J = len(fr)
        sp, T, Vd, L = self.frames(fr)
        Lw = np.array([0, 1.0, 0])
        th = theta0 + 2 * math.pi * np.arange(N) / N
        dirs = np.cos(th)[None, :, None] * Vd[:, None, :] + np.sin(th)[None, :, None] * Lw[None, None, :]
        C = sp[:, None, :] + np.zeros((J, N, 3))
        r = self.cast(C, dirs)
        pts = C + dirs * r[..., None]
        return pts, sp, T, Vd, fr

    def tip(self, sp0, T0):
        """The boot's toe tip point seen from the first ring's centre, along the spine's start direction (-T)."""
        d = -T0 / np.linalg.norm(T0)
        r = self.cast(sp0[None, :], d[None, :])[0]
        return sp0 + d * r
