"""S127 M1 overcoat: the coat's geometry (numpy + mathutils), built as parametric grids round the measured MetaHuman.

A heavy straight wool overcoat, worn open (ref_coat_1.jpg): a torso+skirt shell of superellipse rings that hang straight down from the
hip, a yoke over the shoulders, two set-in sleeves, a thick notched collar and lapels, two slanted welt pockets, two buttons.
Everything is a function of a resolution factor `res` (1.0 = LOD0), so the LODs are rebuilt, not decimated, and share one UV layout.
"""
import math

import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

from okit import smoothstep, unit

NEXP = 2.7            # superellipse exponent of the rings (2 = ellipse, higher = squarer)
THICK = 0.0046        # wool thickness (the solid's)
EASE = 0.024          # clearance of the outer surface over the body (inner surface keeps ~19 mm)

MAT_WOOL, MAT_LINING, MAT_BUTTON, MAT_POCKET = 0, 1, 2, 3


# ------------------------------------------------------------------------------------------------------------------ mesh container
class Mesh3:
    def __init__(self):
        self.V = []
        self.F = []       # (verts, patch, [(u,v)...], mat, part)

    def vert(self, p):
        self.V.append(tuple(float(x) for x in p))
        return len(self.V) - 1

    def verts(self, P):
        return [self.vert(p) for p in P]

    def face(self, vs, patch, uvs, mat=MAT_WOOL, part="torso"):
        self.F.append((tuple(vs), patch, [tuple(map(float, q)) for q in uvs], mat, part))


def grid_faces(M, ids, patch_of, uv_of, part, mat=MAT_WOOL, closed=False, flip=False, skip=None):
    """ids[j][k] vertex ids; patch_of(j,k) / uv_of(j,k) -> (u,v) metres."""
    J, K = len(ids), len(ids[0])
    for j in range(J - 1):
        for k in range(K if closed else K - 1):
            k2 = (k + 1) % K
            if skip and skip(j, k):
                continue
            q = [(j, k), (j, k2), (j + 1, k2), (j + 1, k)]
            vs = [ids[a][b] for a, b in q]
            uvs = [uv_of(a, b if not (closed and b == 0 and k2 == 0 and k == K - 1) else K) for a, b in q]
            if flip:
                vs, uvs = vs[::-1], uvs[::-1]
            M.face(vs, patch_of(j, k), uvs, mat, part)


# ------------------------------------------------------------------------------------------------------------------ measuring
class Fit:
    """Everything the coat needs from the body, in one place."""

    def __init__(self, body):
        self.b = body
        j = body.j
        self.knee = j["calf_l"][2]
        self.z_hem = self.knee + 0.066
        self.z_neck = j["neck_01"][2]
        self.shoulder = j["upperarm_l"].copy()
        self.zS = self.shoulder[2]
        self.xS = self.shoulder[0]
        self.z_c = j["spine_04"][2]
        self.z_s = j["thigh_l"][2] - 0.07
        self.z_tip = self.zS + 0.004
        self.z_arm = self.zS - 0.085
        # neck from the plain mesh
        sel = body.fco[(abs(body.fco[:, 2] - (self.z_neck + 0.03)) < 0.01)]
        sel = sel[abs(sel[:, 0]) < 0.12]
        self.neck_c = np.array([0.0, 0.5 * (sel[:, 1].min() + sel[:, 1].max())])
        self.r_neck = 0.5 * max(sel[:, 0].max() - sel[:, 0].min(), sel[:, 1].max() - sel[:, 1].min())
        # a body tree with the head cut away: the shoulders' height under any (x, y)
        top = self.z_neck + 0.075
        faces = [f for f in body.ffaces if all(body.fco[i, 2] < top for i in f)]
        self.tree = BVHTree.FromPolygons([tuple(c) for c in body.fco], faces)
        self.top = top
        self._anchors()

    def ext(self, z, tol=0.03, torso=True):
        b = self.b
        sel = b.slice(z, b.torso if torso else None, tol)
        if len(sel) < 4:
            return None
        return float(abs(sel[:, 0]).max()), float(sel[:, 1].min()), float(sel[:, 1].max())

    def pooled(self, z0, z1, step=0.01):
        r = [self.ext(z, 0.012) for z in np.arange(z0, z1 + 1e-6, step)]
        r = [x for x in r if x]
        a = max(x[0] for x in r)
        yf = min(x[1] for x in r)
        yb = max(x[2] for x in r)
        return a, yf, yb

    def _anchors(self):
        a_s, yf_s, yb_s = self.pooled(self.z_s - 0.14, self.z_s + 0.10)
        a_c, yf_c, yb_c = self.pooled(self.z_c - 0.03, self.z_c + 0.10)
        a_r, yf_r, yb_r = self.pooled(self.z_arm - 0.02, self.z_arm + 0.04)
        a_t, yf_t, yb_t = self.pooled(self.z_tip - 0.05, self.z_tip + 0.03)
        e = EASE
        self.A_s, self.YF_s, self.YB_s = a_s + e + 0.008, yf_s - e - 0.004, yb_s + e + 0.002
        A_c, YF_c, YB_c = a_c + e + 0.004, yf_c - e - 0.004, yb_c + e
        A_r, YF_r, YB_r = max(a_r + e, A_c), yf_r - e, yb_r + e
        A_t = self.xS + 0.040
        YF_t, YB_t = yf_t - e, yb_t + e
        zs = [self.z_hem, self.z_s, self.z_c, self.z_arm, self.z_tip]
        # straight hang: the hem is a hair wider than the hip, the fronts and backs fall plumb
        A = [self.A_s + 0.008, self.A_s, A_c, A_r, A_t]
        YF = [self.YF_s - 0.004, self.YF_s, YF_c, YF_r, YF_t]
        YB = [self.YB_s + 0.004, self.YB_s, YB_c, YB_r, YB_t]
        zz = np.linspace(self.z_hem, self.z_tip, 400)
        self._zz = zz
        self._A = self._smooth(np.interp(zz, zs, A), 0.03)
        self._YF = self._smooth(np.interp(zz, zs, YF), 0.03)
        self._YB = self._smooth(np.interp(zz, zs, YB), 0.03)
        # never closer to the body than EASE (waist belly, bust)
        for i, z in enumerate(zz):
            r = self.ext(z, 0.015)
            if r:
                self._A[i] = max(self._A[i], r[0] + e * 0.9)
                self._YF[i] = min(self._YF[i], r[1] - e * 0.9)
                self._YB[i] = max(self._YB[i], r[2] + e * 0.9)
        self._A = self._smooth(self._A, 0.012)
        self._YF = self._smooth(self._YF, 0.012)
        self._YB = self._smooth(self._YB, 0.012)
        # the button level and the front opening
        self.z_btn = self.z_neck - 0.44 * (self.z_neck - self.z_hem)
        self.z_btn2 = self.z_neck - 0.555 * (self.z_neck - self.z_hem)
        self.g0 = 0.084
        self.g_neck = 0.040

    @staticmethod
    def _smooth(y, sigma_m, dz=None):
        n = len(y)
        dz = (0.9 / 400.0) if dz is None else dz
        s = max(sigma_m / dz, 0.5)
        k = np.arange(-int(4 * s), int(4 * s) + 1)
        w = np.exp(-0.5 * (k / s) ** 2)
        w /= w.sum()
        yp = np.concatenate([np.full(len(k), y[0]), y, np.full(len(k), y[-1])])
        return np.convolve(yp, w, mode="same")[len(k):len(k) + n]

    def prof(self, z):
        """a, y_front, y_back of the ring at height z."""
        z = np.clip(z, self._zz[0], self._zz[-1])
        return (float(np.interp(z, self._zz, self._A)), float(np.interp(z, self._zz, self._YF)), float(np.interp(z, self._zz, self._YB)))

    def gap(self, z):
        """Half width of the front opening at height z: plumb below the button, the roll line above it."""
        t = smoothstep(self.z_btn, self.z_neck + 0.01, z)
        return self.g0 + (self.g_neck - self.g0) * (t ** 0.8)

    def sx(self):
        return self.A_s / 0.215


# ------------------------------------------------------------------------------------------------------------------ rings
def ring_xy(phi, a, yf, yb, n=NEXP):
    s, c = np.sin(phi), np.cos(phi)
    ex = 2.0 / n
    x = a * np.sign(s) * np.abs(s) ** ex
    cc = np.sign(c) * np.abs(c) ** ex
    y = yf + (yb - yf) * (1 - cc) / 2
    return x, y


def open_ring(a, yf, yb, g, N, n=NEXP):
    """N points equally spaced along the superellipse from the left front edge (x = +g) round the back to the right one."""
    pg = math.asin(min((g / a) ** (n / 2), 0.999))
    phi = np.linspace(pg, 2 * math.pi - pg, 1200)
    x, y = ring_xy(phi, a, yf, yb, n)
    d = np.concatenate([[0], np.cumsum(np.hypot(np.diff(x), np.diff(y)))])
    t = np.linspace(0, d[-1], N)
    ph = np.interp(t, d, phi)
    x, y = ring_xy(ph, a, yf, yb, n)
    return np.stack([x, y], 1), t, d[-1]


# ------------------------------------------------------------------------------------------------------------------ the torso shell
class Torso:
    def __init__(self, fit, M, res=1.0, vent=True, pleats=True):
        self.fit = fit
        self.M = M
        self.res = res
        self.N = max(2 * int(round(20 * res)), 10)           # columns (even: the back centre is between two)
        self.vent = vent
        self.build(pleats)

    def build(self, pleats):
        f, M, N = self.fit, self.M, self.N
        res = self.res
        # rows: skirt from the hem, then the chest up to the armpit, then the shoulder dome up to the neck ring
        n_sk = max(int(round(17 * res)), 5)
        n_ch = max(int(round(9 * res)), 3)
        n_yk = max(int(round(6 * res)), 3)
        z_hem = f.z_hem
        z_arm = f.z_arm
        z_split = f.z_s + 0.04
        zs = list(np.linspace(z_hem, z_split, n_sk, endpoint=False)) + list(np.linspace(z_split, z_arm, n_ch + 1))
        self.zs = np.array(zs)
        J1 = len(zs)
        rows = []
        for z in zs:
            a, yf, yb = f.prof(z)
            g = f.gap(z)
            xy, t, L = open_ring(a, yf, yb, g, N)
            rows.append(np.column_stack([xy, np.full(N, z)]))
        a_r, yf_r, yb_r = f.prof(z_arm)
        g_r = f.gap(z_arm)
        a_n = f.r_neck + 0.008
        yf_n, yb_n = f.neck_c[1] - a_n, f.neck_c[1] + a_n
        a_tip = f.xS + 0.040
        z_sh = f.zS + 0.040 + 0.0              # the shoulder's crest over the joint (a tailored shoulder, a pad's worth)
        z_nk = f.z_neck + EASE + 0.012
        for q in range(1, n_yk + 1):
            te = q / n_yk
            w = a_r + (a_tip - a_r) * smoothstep(0.0, 0.40, te)
            w = w + (a_n - w) * smoothstep(0.50, 1.0, te) ** 1.15
            yf_t = yf_r + (yf_n - yf_r) * smoothstep(0.0, 1.0, te)
            yb_t = yb_r + (yb_n - yb_r) * smoothstep(0.0, 1.0, te)
            g_t = g_r + (f.g_neck - g_r) * te
            xy, _, _ = open_ring(w, yf_t, yb_t, g_t, N)
            if te <= 0.40:
                zq = z_arm + (z_sh - z_arm) * smoothstep(0.0, 0.40, te) ** 0.8
            else:
                zq = z_sh + (z_nk - z_sh) * smoothstep(0.40, 1.0, te)
            P = np.column_stack([xy, np.full(N, zq)])
            rows.append(P)
        R = np.array(rows)        # (J, N, 3)
        self.J = len(rows)
        self.J1 = J1
        if pleats:
            R = self.pleat(R, zs)
        R = self.clear(R)
        self.R = R
        # the vent: the two centre-back columns pull apart a little below the vent top
        kc = N // 2 - 1
        self.kc = kc
        z_vent = f.z_hem + 0.36
        self.z_vent = z_vent
        if self.vent:
            for j, z in enumerate(zs):
                if z < z_vent + 0.05:
                    t = smoothstep(f.z_hem, z_vent + 0.03, z)
                    for k, sg in ((kc, 1.0), (kc + 1, -1.0)):
                        nat = abs(R[j, k, 0])
                        R[j, k, 0] = sg * (0.0052 + (nat - 0.0052) * t)
        # vertices
        self.ids = [M.verts(R[j]) for j in range(self.J)]
        # uv in metres: u from the back centre along the row, v along the column from the hem
        U = np.zeros((self.J, N))
        Vv = np.zeros((self.J, N))
        for j in range(self.J):
            seg = np.linalg.norm(np.diff(R[j][:, :2], axis=0), axis=1)
            cum = np.concatenate([[0], np.cumsum(seg)])
            U[j] = cum - 0.5 * (cum[kc] + cum[kc + 1])
        for k in range(N):
            seg = np.linalg.norm(np.diff(R[:, k, :], axis=0), axis=1)
            Vv[:, k] = np.concatenate([[0], np.cumsum(seg)])
        self.U, self.Vv = U, Vv
        half = N // 2
        patch_of = lambda j, k: "torso_R" if k >= half else "torso_L"   # noqa: E731
        uv_of = lambda j, k: (U[j, min(k, N - 1)], Vv[j, min(k, N - 1)])  # noqa: E731

        def skip(j, k):
            return self.vent and k == kc and self.zs[min(j, J1 - 1)] < z_vent and j < J1 - 1
        grid_faces(M, self.ids, patch_of, uv_of, "torso", skip=skip)

    def clear(self, R, clr=EASE * 0.8):
        f = self.fit
        out = R.copy()
        moved = 0
        for j in range(R.shape[0]):
            for k in range(R.shape[1]):
                p = Vector(R[j, k])
                loc, nrm, idx, dist = f.tree.find_nearest(p)
                if loc is None:
                    continue
                d = (p - loc).dot(nrm)
                if d < clr:
                    out[j, k] = np.array((loc + nrm * clr)[:])
                    moved += 1
        self.cleared = moved
        return out

    def pleat(self, R, zs):
        """Heavy-wool gravity pleats: broad soft vertical folds, deeper toward the hem, mirrored left/right a little off."""
        f = self.fit
        N = R.shape[1]
        out = R.copy()
        rng = np.random.RandomState(7)
        waves = [(0.17, 1.0, rng.uniform(0, 6.28)), (0.105, 0.55, rng.uniform(0, 6.28)), (0.255, 0.7, rng.uniform(0, 6.28))]
        for j in range(R.shape[0]):
            z = R[j, 0, 2]
            free = 1.0 - smoothstep(f.z_s - 0.12, f.z_s + 0.17, z)         # 0 at the waist, 1 below the hip
            if z > f.z_s + 0.2:
                continue
            amp = 0.0145 * (0.25 + 0.75 * free) * (0.25 + 0.75 * free) + 0.0018
            seg = np.linalg.norm(np.diff(R[j][:, :2], axis=0), axis=1)
            s = np.concatenate([[0], np.cumsum(seg)])
            s -= 0.5 * (s[N // 2 - 1] + s[N // 2])
            for k in range(N):
                a, yf, yb = f.prof(z)
                p = R[j, k, :2]
                n = np.array([p[0] / (a * a), (p[1] - 0.5 * (yf + yb)) / (0.25 * (yb - yf) ** 2)])
                n = unit(n)
                d = 0.0
                for lam, w, ph in waves:
                    d += w * math.sin(2 * math.pi * abs(s[k]) / lam + ph + 0.8 * math.sin(z * 4.0 + ph))
                # quieter at the back centre seam and right at the hem edge
                d *= 0.5 if abs(s[k]) < 0.03 else 1.0
                out[j, k, :2] = p + n * d * amp * 0.62
        return out

    # the surface under a front (x, z): used to set pockets, buttons, the lapel
    def surface_tree(self):
        V = np.array(self.M.V)
        polys = [f[0] for f in self.M.F if f[4] == "torso"]
        return BVHTree.FromPolygons([tuple(v) for v in V], polys)

    def edge_ids(self, side):
        """Vertex ids along the front edge (side 'L' = +x, column 0; 'R' = the last column), hem to neck."""
        k = 0 if side == "L" else self.N - 1
        return [self.ids[j][k] for j in range(self.J)]


# ------------------------------------------------------------------------------------------------------------------ sleeves
def catmull_path(P, n):
    """A smooth path through the 3 points (extended at both ends): returns n points, tangents."""
    P = np.asarray(P, float)
    pts = [P[0] - (P[1] - P[0]) * 0.35, P[0], P[1], P[2], P[2] + (P[2] - P[1]) * 0.1]
    pts = np.array(pts)
    out = []
    seg_ts = np.linspace(0, 2, n)
    for t in seg_ts:
        i = int(min(math.floor(t), 1))
        u = t - i
        p0, p1, p2, p3 = pts[i], pts[i + 1], pts[i + 2], pts[i + 3]
        out.append(0.5 * ((2 * p1) + (-p0 + p2) * u + (2 * p0 - 5 * p1 + 4 * p2 - p3) * u * u + (-p0 + 3 * p1 - 3 * p2 + p3) * u ** 3))
    out = np.array(out)
    return out


class Sleeve:
    def __init__(self, fit, M, side, res=1.0, pleats=True):
        self.fit, self.M, self.side = fit, M, side
        b = fit.b
        sgn = 1.0 if side == "L" else -1.0
        self.sgn = sgn
        j = b.j
        P0 = j["upperarm_l"].copy()
        P1 = j["lowerarm_l"].copy()
        P2 = j["hand_l"].copy()
        # the sleeve ends a little before the wrist bone
        d = unit(P2 - P1)
        P2 = P2 - d * 0.004
        # the head of the sleeve sits a touch above and towards the neck
        P0 = P0 + np.array([-0.006, 0.0, 0.012])
        n_rows = max(int(round(22 * res)), 5)
        self.K = max(int(round(18 * res)), 8)
        K = self.K
        path = catmull_path([P0, P1, P2], 200)
        seg = np.linalg.norm(np.diff(path, axis=0), axis=1)
        cum = np.concatenate([[0], np.cumsum(seg)])
        L = cum[-1]
        # the first part of the path (before P0) is the extension; start the sleeve at P0
        s0 = float(np.sum(np.linalg.norm(np.diff(path[:1 + int(np.argmin(np.linalg.norm(path - P0, axis=1)))], axis=0), axis=1)))
        sv = np.linspace(s0, L, n_rows)
        pos = np.stack([np.interp(sv, cum, path[:, i]) for i in range(3)], 1)
        T = np.gradient(pos, axis=0)
        T = np.array([unit(t) for t in T])
        # body radius along the arm
        arm = b.co[b.arm_l]
        rb = []
        for i in range(n_rows):
            rel = arm - pos[i]
            along = rel @ T[i]
            m = abs(along) < 0.012
            if m.sum() < 5:
                rb.append(rb[-1] if rb else 0.08)
                continue
            q = rel[m] - np.outer(along[m], T[i])
            rb.append(float(np.percentile(np.linalg.norm(q, axis=1), 93)))
        rb = np.array(rb)
        rb = Fit._smooth(rb, 0.03, dz=(L - s0) / (n_rows - 1))
        taper = 1.0
        self.r = rb + 0.021 + 0.004 * (1 - smoothstep(0, 0.5 * (L - s0), sv - s0))
        # the cuff: a turned hem a few mm wider, just above its seam a thin groove
        cuff_h = 0.040
        self.sv, self.pos, self.T = sv, pos, T
        self.s0, self.L = s0, L
        # frames by parallel transport, U starts on the outside/top of the arm
        Z = np.array([0, 0, 1.0])
        U = unit(Z - np.dot(Z, T[0]) * T[0])
        frames = []
        for i in range(n_rows):
            if i:
                v = np.cross(T[i - 1], T[i])
                s = np.linalg.norm(v)
                if s > 1e-9:
                    ang = math.asin(min(s, 1.0))
                    ax = v / s
                    U = U * math.cos(ang) + np.cross(ax, U) * math.sin(ang) + ax * np.dot(ax, U) * (1 - math.cos(ang))
                U = unit(U - np.dot(U, T[i]) * T[i])
            V = np.cross(T[i], U)
            frames.append((U.copy(), V))
        phis = np.linspace(0, 2 * math.pi, K, endpoint=False)
        # seam at the underarm: start the ring at the back-under side; here phi=0 is the outer top, the seam is at phi=pi
        rows = []
        zfold = np.zeros(n_rows)
        for i in range(n_rows):
            Ui, Vi = frames[i]
            frac = (sv[i] - s0) / (L - s0)
            r = self.r[i]
            # the elbow: loose wool gathers at the inside of the bend
            elbow = math.exp(-((sv[i] - np.linalg.norm(P1 - P0) - 0.0) / 0.055) ** 2)
            ring = []
            for ph in phis:
                rr = r
                if pleats:
                    rr += 0.0042 * math.sin(2 * ph * 1.5 + 1.1 + 2.5 * frac) * smoothstep(0.1, 0.6, frac)
                    rr += -0.011 * elbow * max(0.0, math.cos(ph - math.pi * 0.95)) * (1 + 0.4 * math.sin(14 * sv[i]))
                if (L - sv[i]) < cuff_h:
                    rr += 0.0026 * smoothstep(cuff_h, cuff_h - 0.008, L - sv[i])
                if cuff_h - 0.0 < (L - sv[i]) < cuff_h + 0.010:
                    rr -= 0.0012
                dirv = math.cos(ph) * Ui + math.sin(ph) * Vi
                ring.append(pos[i] + dirv * rr)
            rows.append(np.array(ring))
        R = np.array(rows)
        if sgn < 0:
            R = R * np.array([-1.0, 1.0, 1.0])
            self.pos = pos * np.array([-1.0, 1.0, 1.0])
        self.R = R
        # the head: a closed dome back into the shoulder
        n_dome = max(int(round(4 * res)), 2)
        r0 = self.r[0]
        d0 = r0 * 0.78
        dome = []
        for q in range(1, n_dome + 1):
            t = q / n_dome
            back = d0 * math.sin(t * math.pi / 2)
            rad = r0 * math.cos(t * math.pi / 2 * 0.98)
            Ui, Vi = frames[0]
            ring = []
            for ph in phis:
                dirv = math.cos(ph) * Ui + math.sin(ph) * Vi
                ring.append(pos[0] - T[0] * back + dirv * rad)
            ring = np.array(ring)
            if sgn < 0:
                ring = ring * np.array([-1.0, 1.0, 1.0])
            dome.append(ring)
        allrows = list(dome[::-1]) + list(R)
        A = np.array(allrows)           # (rows, K, 3) from the dome's apex to the cuff
        self.A = A
        self.ids = [M.verts(A[j]) for j in range(len(A))]
        self.apex = M.vert(A[0].mean(0) - sgn * 0.0 * np.array([1, 0, 0]) + (A[0].mean(0) - A[1].mean(0)) * 0.55)
        # the uv: u round the sleeve (m), v along
        K = self.K
        circ = [float(np.sum(np.linalg.norm(np.diff(np.vstack([A[j], A[j][:1]]), axis=0), axis=1))) for j in range(len(A))]
        v_acc = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(A.mean(1), axis=0), axis=1))])
        self.circ, self.vacc = circ, v_acc
        patch = f"sleeve_{side}"
        uv_of = lambda j, k: (circ[j] * k / K, v_acc[j])   # noqa: E731
        grid_faces(M, self.ids, lambda j, k: patch, uv_of, "sleeve_" + side, closed=True, flip=(sgn > 0))
        # the apex fan
        a0 = self.ids[0]
        for k in range(K):
            k2 = (k + 1) % K
            vs = [self.apex, a0[k2], a0[k]] if sgn > 0 else [self.apex, a0[k], a0[k2]]
            M.face(vs, patch, [(0, -0.01), (circ[0] * (k + 1) / K, v_acc[0]), (circ[0] * k / K, v_acc[0])] if sgn > 0 else
                   [(0, -0.01), (circ[0] * k / K, v_acc[0]), (circ[0] * (k + 1) / K, v_acc[0])], MAT_WOOL, "sleeve_" + side)


# ------------------------------------------------------------------------------------------------------------------ surface helpers
def front_hit(tree, x, z, lift=0.0, ymid=0.0):
    """Point and outward normal of the torso's front under (x, z): a ray from inside the coat (mid depth) going to the front."""
    loc, nrm, idx, dist = tree.ray_cast(Vector((x, ymid, z)), Vector((0, -1.0, 0)))
    if loc is None:
        return None, None
    n = Vector(nrm)
    if n.y > 0:
        n = -n
    p = np.array(loc[:]) + np.array(n[:]) * lift
    return p, np.array(n[:])


def sheet(M, P, patch, part, mat=MAT_WOOL, uv=None, closed_u=False):
    """P: (J, K, 3) a grid of points (rows j, columns k) -> verts + quads. uv: (J,K,2) metres or None (chord lengths)."""
    J, K = P.shape[:2]
    ids = [M.verts(P[j]) for j in range(J)]
    if uv is None:
        U = np.zeros((J, K))
        V = np.zeros((J, K))
        for j in range(J):
            U[j] = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P[j], axis=0), axis=1))])
        for k in range(K):
            V[:, k] = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P[:, k], axis=0), axis=1))])
        uv = np.stack([U, V], -1)
    grid_faces(M, ids, lambda j, k: patch, lambda j, k: tuple(uv[j, k]), part, mat)
    return ids


# ------------------------------------------------------------------------------------------------------------------ lapel
def lapel(M, fit, T, tree, side, res=1.0):
    sgn = 1.0 if side == "L" else -1.0
    ymid = float(0.5 * (fit.prof(fit.z_btn)[1] + fit.prof(fit.z_btn)[2]))
    S = max(int(round(11 * res)), 3)
    C = max(int(round(6 * res)), 2)
    z_top = fit.z_neck + 0.010
    z_b = fit.z_btn
    off = 0.0025
    Pk_x = fit.gap(z_top) + 0.112 * fit.sx()
    Pts = np.zeros((S, C, 3))
    lift = THICK + 0.0042
    for i in range(S):
        s = i / (S - 1)
        zr = z_top + (z_b - z_top) * s
        xr = fit.gap(zr) + off
        xo = (Pk_x + (fit.g0 + 0.004 - Pk_x) * (s ** 1.5))
        zo = zr - 0.024 * (1 - s) ** 1.6
        for c in range(C):
            t = c / (C - 1)
            x = xr + (xo - xr) * t
            z = zr + (zo - zr) * t
            lf = lift + 0.0075 * (1 - t) ** 1.5 * math.sin(math.pi * min(1.0, s * 1.15 + 0.08)) + 0.0040 * t * (0.35 + 0.65 * (1 - s))
            p, n = front_hit(tree, sgn * x, z, lf, ymid=ymid)
            if p is None:
                loc, nn, idx, dist = tree.find_nearest(Vector((sgn * x, -0.1, z)))
                p = np.array(loc[:]) + np.array(nn[:]) * lf
            Pts[i, c] = p
    ids = sheet(M, Pts, f"lapel_{side}", f"lapel_{side}")
    return Pts


# ------------------------------------------------------------------------------------------------------------------ collar
def collar(M, fit, T, tree, res=1.0):
    """A notched collar: a stand round the neck, rolled over, the fall laid on the shoulders' own surface."""
    N = T.N
    J = T.J
    top = T.R[J - 1]                                        # the neck row
    Nc = max(int(round(26 * res)), 8)
    src = np.linspace(0, N - 1, Nc)
    base = np.array([np.interp(src, np.arange(N), top[:, i]) for i in range(3)]).T
    c_xy = fit.neck_c
    n_st, n_ar, n_fa = 2, 4, 4
    Rn = n_st + n_ar + n_fa
    rc = 0.0072
    out = np.zeros((Nc, Rn, 3))

    def surf_z(x, y):
        loc, nrm, idx, dist = tree.ray_cast(Vector((x, y, fit.z_neck + 0.3)), Vector((0, 0, -1)))
        return loc.z if loc is not None else None
    for i in range(Nc):
        p = abs(2 * i / (Nc - 1) - 1)                       # 1 at the front ends, 0 at the back
        b = base[i] + np.array([0, 0, 0.0034])
        o = unit(np.array([b[0] - c_xy[0], b[1] - c_xy[1], 0.0]))
        hs = 0.030 - 0.010 * smoothstep(0.35, 1.0, p) - 0.016 * smoothstep(0.80, 1.0, p)
        Tt = b + np.array([0, 0, hs]) + o * 0.006
        qd = unit(Tt - b)
        op = unit(o - qd * np.dot(o, qd))
        Cc = Tt + op * rc
        pts = [b + (Tt - b) * t for t in (0.0, 0.5)]
        for ph in np.linspace(0, math.pi * 0.85, n_ar):
            pts.append(Cc + rc * (-op * math.cos(ph) + qd * math.sin(ph)))
        # the arc's last point, then the fall: down and out, outside the stand, never into the shoulders
        fl = math.radians(50 + 10 * p)
        fd = unit(op * math.cos(fl) + np.array([0, 0, -1.0]) * math.sin(fl))
        hf = (0.050 - 0.010 * smoothstep(0.6, 1.0, p)) * (1 - 0.30 * smoothstep(0.88, 1.0, p)) * fit.sx() ** 0.5
        F0 = pts[-1]
        for t in np.linspace(1 / n_fa, 1, n_fa):
            q = F0 + fd * hf * t
            zs_ = surf_z(q[0], q[1])
            if zs_ is not None and zs_ > F0[2] - 0.06:
                q[2] = max(q[2], zs_ + THICK + 0.0034)
            pts.append(q)
        out[i] = np.array(pts)[:Rn]
    sheet(M, out, "collar", "collar")
    return out


# ------------------------------------------------------------------------------------------------------------------ pockets
def pocket(M, fit, tree, side, res=1.0):
    sgn = 1.0 if side == "L" else -1.0
    sx = fit.sx()
    zc = fit.z_s + 0.012
    xc = 0.138 * sx
    th = math.radians(-20)
    d = np.array([math.cos(th), math.sin(th)])                # (x, z) along the slit: out and down
    nd = np.array([-d[1], d[0]])                              # up-ish, across
    Lh = 0.047 * sx
    nu, nv = max(int(round(12 * res)), 4), 4
    prof = [0.0012, 0.0036, 0.0046, 0.0046, 0.0030]           # the welt across (from the opening up)
    wv = [-0.0, 0.0035, 0.0075, 0.0155, 0.0215]
    P = np.zeros((nu + 1, len(prof), 3))
    for a in range(nu + 1):
        t = -1 + 2 * a / nu
        for b in range(len(prof)):
            xz = np.array([xc, zc]) + d * Lh * t + nd * (wv[b] - 0.004)
            lf = prof[b] * (1.0 if 0 < a < nu else 0.35) 
            p, n = front_hit(tree, sgn * xz[0], xz[1], lf)
            if p is None:
                p = np.array([sgn * xz[0], -0.15, xz[1]])
            P[a, b] = p
    sheet(M, P, f"welt_{side}", "pocket")
    # the dark mouth under the welt
    Q = np.zeros((nu + 1, 2, 3))
    for a in range(nu + 1):
        t = -1 + 2 * a / nu
        for b, wv2 in enumerate((-0.0105, -0.0)):
            xz = np.array([xc, zc]) + d * Lh * 0.98 * t + nd * (wv2 - 0.004)
            p, n = front_hit(tree, sgn * xz[0], xz[1], 0.0007)
            if p is None:
                p = np.array([sgn * xz[0], -0.15, xz[1]])
            Q[a, b] = p
    sheet(M, Q, f"mouth_{side}", "pocket", mat=MAT_POCKET)
    return P


# ------------------------------------------------------------------------------------------------------------------ buttons and buttonholes
def button(M, p, n, tag, res=1.0):
    n = unit(n)
    u = unit(np.cross(n, np.array([0, 0, 1.0])))
    v = np.cross(n, u)
    segs = 14 if res >= 0.6 else 8
    prof = [(0.0108, 0.0008), (0.0111, 0.0030), (0.0100, 0.0050), (0.0072, 0.0048), (0.0042, 0.0038), (0.0, 0.0035)]
    rings = []
    for r, h in prof:
        ring = []
        for k in range(segs):
            a = 2 * math.pi * k / segs
            ring.append(p + n * h + (u * math.cos(a) + v * math.sin(a)) * r)
        rings.append(ring)
    ids = [M.verts(r) for r in rings[:-1]]
    c = M.vert(p + n * prof[-1][1])
    for j in range(len(ids) - 1):
        for k in range(segs):
            k2 = (k + 1) % segs
            vs = [ids[j][k], ids[j][k2], ids[j + 1][k2], ids[j + 1][k]]
            vs = vs[::-1]
            r0, r1 = prof[j][0], prof[j + 1][0]
            uvs = [(prof[j + 1][0] * math.cos(2 * math.pi * k / segs), prof[j + 1][0] * math.sin(2 * math.pi * k / segs)),
                   (prof[j + 1][0] * math.cos(2 * math.pi * k2 / segs), prof[j + 1][0] * math.sin(2 * math.pi * k2 / segs)),
                   (r0 * math.cos(2 * math.pi * k2 / segs), r0 * math.sin(2 * math.pi * k2 / segs)),
                   (r0 * math.cos(2 * math.pi * k / segs), r0 * math.sin(2 * math.pi * k / segs))]
            M.face(vs, tag, uvs, MAT_BUTTON, "button")
    last = ids[-1]
    for k in range(segs):
        k2 = (k + 1) % segs
        r = prof[-2][0]
        M.face([c, last[k], last[k2]][::-1] if False else [c, last[k2], last[k]][::-1], tag,
               [(0, 0), (r * math.cos(2 * math.pi * k / segs), r * math.sin(2 * math.pi * k / segs)),
                (r * math.cos(2 * math.pi * k2 / segs), r * math.sin(2 * math.pi * k2 / segs))][::-1] if False else
               [(0, 0), (r * math.cos(2 * math.pi * k2 / segs), r * math.sin(2 * math.pi * k2 / segs)),
                (r * math.cos(2 * math.pi * k / segs), r * math.sin(2 * math.pi * k / segs))][::-1],
               MAT_BUTTON, "button")


def buttons_and_holes(M, fit, tree, res=1.0):
    xb = fit.g0 + 0.026
    for i, z in enumerate((fit.z_btn, fit.z_btn2)):
        p, n = front_hit(tree, -xb, z, 0.0)
        if p is not None:
            button(M, p, n, f"btn_{i}", res)
        # the buttonhole on the other front: a dark slit between two raised lips, near the edge
        P = np.zeros((5, 2, 3))
        for a in range(5):
            x = fit.g0 + 0.006 + 0.020 * a / 4
            for b, dz in enumerate((-0.0019, 0.0019)):
                q, nn = front_hit(tree, x, z + dz, 0.0006)
                P[a, b] = q if q is not None else [x, -0.15, z]
        sheet(M, P, f"hole_{i}", "pocket", mat=MAT_POCKET)


# ------------------------------------------------------------------------------------------------------------------ the solid
def vertex_normals(V, faces):
    V = np.asarray(V)
    N = np.zeros_like(V)
    for f in faces:
        P = V[list(f)]
        n = np.zeros(3)
        for a in range(len(P)):
            b = (a + 1) % len(P)
            n += np.cross(P[a], P[b])
        for i in f:
            N[i] += n
    L = np.linalg.norm(N, axis=1, keepdims=True)
    return N / np.maximum(L, 1e-12)


SOLID_PARTS = ("torso", "sleeve_L", "sleeve_R", "lapel_L", "lapel_R", "collar")


def solidify(M, thick=THICK):
    """The inner shell (the lining) and the rim walls. Outer faces keep their order; returns the new Mesh3."""
    out = Mesh3()
    out.V = list(M.V)
    out.F = list(M.F)
    V = np.array(M.V)
    for part in SOLID_PARTS:
        fs = [f for f in M.F if f[4] == part]
        if not fs:
            continue
        used = sorted({i for f in fs for i in f[0]})
        N = vertex_normals(V, [f[0] for f in fs])
        mp = {}
        for i in used:
            mp[i] = out.vert(V[i] - N[i] * thick)
        for vs, patch, uvs, mat, pt in fs:
            out.F.append((tuple(mp[i] for i in vs[::-1]), patch + "_in", [q for q in uvs[::-1]], MAT_WOOL if part == "collar" else MAT_LINING, pt))
        edges = {}
        for vs, patch, uvs, mat, pt in fs:
            n = len(vs)
            for a in range(n):
                b = (a + 1) % n
                key = frozenset((vs[a], vs[b]))
                edges.setdefault(key, []).append((vs[a], vs[b], uvs[a], uvs[b], patch))
        for key, lst in edges.items():
            if len(lst) == 1:
                a, b, ua, ub, patch = lst[0]
                out.F.append(((a, mp[a], mp[b], b), patch, [ua, ua, ub, ub], MAT_WOOL, pt))
    return out
