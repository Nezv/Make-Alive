"""The cloth solver (S100): position-based dynamics on the sewn panels, in numpy/scipy (plain Python, no Blender).

    python xpbd.py <in.npz> <out.npz> [steps]

In (written by `build.py`): the arranged panel vertices `V` and triangles `F`, their flat coordinates `UV` (metres, the
fabric's own lengths: every spring's rest length comes from these, never from the 3D arrangement), the sewn vertex
pairs `seam` (k,2), body surface samples `BP` / `BN` (points, outward normals), fabric parameters, spacing `h`.
Out: the draped vertices `X` (the seams still two vertices apart by a hair; `weld` merges them).

What it does, per sub-step: gravity (ramped in after the seams have closed), then in-plane springs (stretch and shear
come from the triangle edges), bending springs across every shared edge, sewing springs of rest length 0, collision
with the body (nearest body sample, pushed out along its normal, with friction) and with the cloth itself (a vertex
too close to another that is not a near neighbour is pushed apart). Jacobi style: all corrections of a pass are
averaged, so the result does not depend on the order of the triangles.
"""
import sys
import time

import numpy as np
from scipy.sparse import coo_matrix, identity
from scipy.spatial import cKDTree


def edges_of(F):
    e = np.vstack([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]])
    e = np.sort(e, axis=1)
    key = e[:, 0].astype(np.int64) * (e.max() + 1) + e[:, 1]
    _, idx = np.unique(key, return_index=True)
    return e[idx]


def hinges_of(F):
    """(a, b, c, d): triangles (a,b,c) and (b,a,d) share edge a-b; c and d are the opposite vertices."""
    d = {}
    for t, (i, j, k) in enumerate(F):
        for a, b, c in ((i, j, k), (j, k, i), (k, i, j)):
            d.setdefault((min(a, b), max(a, b)), []).append(c)
    out = []
    for (a, b), cs in d.items():
        if len(cs) == 2:
            out.append((a, b, cs[0], cs[1]))
    return np.array(out, int)


class Solver:
    def __init__(self, V, F, UV, seam, BP, BN, fabric, h, thickness=0.0035, verbose=True, stiff=None, pin=None):
        self.n = len(V)
        # S118: a waistband hangs from its own level: the z each pinned vertex is held at (NaN: free)
        self.pin = None if pin is None else np.asarray(pin, float)
        self.pinned = None if pin is None else ~np.isnan(self.pin)
        # S118: cloth with some cling (jeans press on the thigh, they do not hang straight over its hollows): per sub-step, a
        # vertex near the body moves this share of the gap beyond xp_cling_gap toward it; none at the hem (the lowest third) or at the crotch
        self.cling = float(fabric.get('xp_cling', 0.0))
        self.cling_on = False
        zlo, zhi = float(V[:, 2].min()), float(V[:, 2].max())
        span = zhi - zlo  # in from the lowest third, out again toward the crotch (the seat and the crotch are cut with room)
        self.cling_k = (np.clip((V[:, 2] - (zlo + 0.35 * span)) / (0.15 * span), 0.0, 1.0)
                        * np.clip(1.0 - (V[:, 2] - (zlo + 0.62 * span)) / (0.10 * span), 0.0, 1.0))
        self.stiff = np.ones(len(V)) if stiff is None else np.asarray(stiff, float)  # per vertex, times the fabric's (S118)
        self.x = V.astype(np.float64).copy()
        self.v = np.zeros_like(self.x)
        self.F = F
        self.uv = UV
        self.seam = np.asarray(seam, int).reshape(-1, 2)
        self.fab = fabric
        self.h = h
        self.thick = thickness
        self.tree = cKDTree(BP)
        self.BP, self.BN = BP, BN
        self.E = edges_of(F)
        # rest lengths from the flat layout (per panel the uv are metres of fabric)
        self.rest_e = np.linalg.norm(UV[self.E[:, 0]] - UV[self.E[:, 1]], axis=1)
        H = hinges_of(F)
        self.H = H
        self.k_e = 0.5 * (self.stiff[self.E[:, 0]] + self.stiff[self.E[:, 1]])
        # woven cloth gives on the bias (S118): an edge at 45 degrees to the warp and weft stretches more easily
        d_uv = UV[self.E[:, 1]] - UV[self.E[:, 0]]
        bias = np.abs(np.sin(2.0 * np.arctan2(d_uv[:, 1], d_uv[:, 0])))
        self.k_e = self.k_e * (1.0 - fabric.get('xp_bias', 0.0) * bias)
        self.k_h = 0.25 * (self.stiff[H[:, 0]] + self.stiff[H[:, 1]] + self.stiff[H[:, 2]] + self.stiff[H[:, 3]]) if len(H) else np.zeros(0)
        self.rest_h = np.linalg.norm(UV[H[:, 2]] - UV[H[:, 3]], axis=1) if len(H) else np.zeros(0)
        self.verbose = verbose
        # neighbourhood for self collision: vertices within 2 edges (also through the seams) never repel each other
        rows = np.concatenate([self.E[:, 0], self.E[:, 1], self.seam[:, 0], self.seam[:, 1]])
        cols = np.concatenate([self.E[:, 1], self.E[:, 0], self.seam[:, 1], self.seam[:, 0]])
        A = coo_matrix((np.ones(len(rows)), (rows, cols)), shape=(self.n, self.n)).tocsr()
        A = A + identity(self.n, format="csr")
        A3 = A @ A @ A
        A3.data[:] = 1
        self.near = A3.tocsr()

    def _project_pairs(self, i, j, rest, k, wi=0.5):
        d = self.x[i] - self.x[j]
        l = np.linalg.norm(d, axis=1)
        l = np.maximum(l, 1e-9)
        c = (l - rest) * k
        corr = (c / l)[:, None] * d * 0.5
        return corr

    def _accumulate(self, i, j, corr, dx, cnt):
        for ax in range(3):
            dx[:, ax] -= np.bincount(i, weights=corr[:, ax], minlength=self.n)
            dx[:, ax] += np.bincount(j, weights=corr[:, ax], minlength=self.n)
        cnt += np.bincount(i, minlength=self.n) + np.bincount(j, minlength=self.n)

    def substep(self, dt, grav, k_sew, collide_self=True):
        f = self.fab
        x = self.x
        prev = x.copy()
        self.v[:, 2] -= 9.81 * grav * dt
        self.v *= (1.0 - f.get('xp_damp', 0.04))
        x += self.v * dt
        dx = np.zeros_like(x)
        cnt = np.zeros(self.n)
        # stretch / shear
        i, j = self.E[:, 0], self.E[:, 1]
        corr = self._project_pairs(i, j, self.rest_e, np.minimum(f['xp_stretch'] * self.k_e, 1.0))
        self._accumulate(i, j, corr, dx, cnt)
        # bending across hinges
        if len(self.H):
            i, j = self.H[:, 2], self.H[:, 3]
            corr = self._project_pairs(i, j, self.rest_h, np.minimum(f['xp_bend'] * self.k_h, 1.0))
            self._accumulate(i, j, corr, dx, cnt)
        # sewing
        if k_sew > 0 and len(self.seam):
            i, j = self.seam[:, 0], self.seam[:, 1]
            corr = self._project_pairs(i, j, np.zeros(len(i)), k_sew)
            self._accumulate(i, j, corr, dx, cnt)
        cnt = np.maximum(cnt, 1)
        step = dx / cnt[:, None] * 1.4
        # a vertex moves at most 0.6 spacing in one sub-step
        mag = np.linalg.norm(step, axis=1)
        cap = 0.6 * self.h
        sc = np.where(mag > cap, cap / np.maximum(mag, 1e-12), 1.0)
        x += step * sc[:, None]
        self._body(prev)
        if self.cling > 0 and self.cling_on:
            self._cling()
        if self.pinned is not None and self.pinned.any():
            m = self.pinned
            x[m, 2] += (self.pin[m] - x[m, 2]) * 0.7
        if collide_self:
            self._self_collide(prev)
        self.v = (x - prev) / dt

    def _body(self, prev):
        x = self.x
        dist, idx = self.tree.query(x)
        p, n = self.BP[idx], self.BN[idx]
        s = np.einsum('ij,ij->i', x - p, n)
        hit = s < self.thick
        if hit.any():
            push = (self.thick - s[hit])[:, None] * n[hit]
            xn = x[hit] + push
            # friction: keep part of the tangential motion of the step
            mv = xn - prev[hit]
            nm = n[hit]
            tan = mv - np.einsum('ij,ij->i', mv, nm)[:, None] * nm
            xn = xn - tan * self.fab.get('xp_friction', 0.35)
            x[hit] = xn
        return hit

    def _cling(self):
        x = self.x
        dist, idx = self.tree.query(x)
        n = self.BN[idx]
        s = np.einsum('ij,ij->i', x - self.BP[idx], n)
        gap = s - self.thick - float(self.fab.get('xp_cling_gap', 0.012))  # only what stands off further than this is pulled in
        near = (gap > 0) & (s < 0.09)
        pull = np.where(near, gap * self.cling * self.cling_k, 0.0)
        x -= pull[:, None] * n

    def _self_collide(self, prev):
        x = self.x
        r = 2.0 * self.thick
        tr = cKDTree(x)
        pairs = tr.query_pairs(r, output_type='ndarray')
        if len(pairs) == 0:
            return
        i, j = pairs[:, 0], pairs[:, 1]
        # drop near neighbours
        m = np.asarray(self.near[i, j]).ravel() == 0
        i, j = i[m], j[m]
        if len(i) == 0:
            return
        d = x[i] - x[j]
        l = np.maximum(np.linalg.norm(d, axis=1), 1e-9)
        push = ((r - l) / l)[:, None] * d * 0.5
        dx = np.zeros_like(x)
        cnt = np.zeros(self.n)
        for ax in range(3):
            dx[:, ax] += np.bincount(i, weights=push[:, ax], minlength=self.n) - np.bincount(
                j, weights=push[:, ax], minlength=self.n)
        cnt += np.bincount(i, minlength=self.n) + np.bincount(j, minlength=self.n)
        x += dx / np.maximum(cnt, 1)[:, None] * 0.8

    def seam_gap(self):
        if not len(self.seam):
            return 0.0, 0.0
        g = np.linalg.norm(self.x[self.seam[:, 0]] - self.x[self.seam[:, 1]], axis=1)
        return float(g.mean()), float(g.max())

    def run(self, steps_close=300, steps_drape=500, dt=1 / 600.0, report=100):
        t0 = time.time()
        total = steps_close + steps_drape
        for s in range(total):
            if s < steps_close:
                grav = 0.15 * s / steps_close          # a hint of gravity while the seams close
                k_sew = 0.08 + 0.4 * s / steps_close
            else:
                a = min(1.0, (s - steps_close) / 80.0)
                grav = 0.15 + 0.85 * a
                k_sew = 0.9
            self.cling_on = s >= steps_close
            if s > total - steps_drape // 3:
                self.fab = dict(self.fab, xp_damp=0.15)       # the last third settles: heavy damping
            self.substep(dt, grav, k_sew, collide_self=(s % 2 == 0))
            if self.verbose and s % report == 0:
                m, M = self.seam_gap()
                print(f"  step {s}/{total}  seam gap mean {m * 1000:.1f} max {M * 1000:.1f} mm  "
                      f"speed {np.abs(self.v).max():.2f}  {time.time() - t0:.0f}s", flush=True)
        return self.x


def smooth(sol, iters, lam=0.5, mu=-0.53):
    """Taubin smoothing of the draped cloth (S118): folds shorter than about 2 cm are noise from the refine steps, so a few
    passes take them out and keep the larger folds (the shrinking of one pass is undone by the next). The cloth is put
    back outside the body afterwards."""
    E = sol.E
    n = sol.n
    deg = np.maximum(np.bincount(E.ravel(), minlength=n), 1)
    for _ in range(iters):
        for k in (lam, mu):
            nb = np.zeros_like(sol.x)
            for ax in range(3):
                nb[:, ax] = np.bincount(E[:, 0], weights=sol.x[E[:, 1], ax], minlength=n) + np.bincount(
                    E[:, 1], weights=sol.x[E[:, 0], ax], minlength=n)
            sol.x += k * (nb / deg[:, None] - sol.x)
    sol._body(sol.x.copy())


def subdivide(V, F, UV, seam, stiff=None, pin=None):
    """One midpoint subdivision (each triangle into four). Sewn pairs follow: the midpoints of two partner edges are
    sewn together. Positions and flat coordinates are interpolated."""
    n = len(V)
    E = edges_of(F)
    key = {(int(a), int(b)): n + k for k, (a, b) in enumerate(E)}
    mid = np.array([n + k for k in range(len(E))])
    V2 = np.vstack([V, 0.5 * (V[E[:, 0]] + V[E[:, 1]])])
    UV2 = np.vstack([UV, 0.5 * (UV[E[:, 0]] + UV[E[:, 1]])])
    F2 = []
    for a, b, c in F:
        ab, bc, ca = key[(min(a, b), max(a, b))], key[(min(b, c), max(b, c))], key[(min(c, a), max(c, a))]
        F2 += [[a, ab, ca], [b, bc, ab], [c, ca, bc], [ab, bc, ca]]
    partner = {}
    for i, j in seam:
        partner.setdefault(int(i), []).append(int(j))
        partner.setdefault(int(j), []).append(int(i))
    new_pairs = [(int(i), int(j)) for i, j in seam]
    seen = set()
    for (a, b), m in key.items():
        for pa in partner.get(a, []):
            for pb in partner.get(b, []):
                k2 = (min(pa, pb), max(pa, pb))
                if k2 in key and k2 != (a, b) and (a, b) < k2:
                    new_pairs.append((m, key[k2]))
    S2 = None if stiff is None else np.concatenate([stiff, 0.5 * (stiff[E[:, 0]] + stiff[E[:, 1]])])
    P2 = None if pin is None else np.concatenate([pin, 0.5 * (pin[E[:, 0]] + pin[E[:, 1]])])  # NaN if either end is free
    return V2, np.array(F2), UV2, np.array(new_pairs, int).reshape(-1, 2), S2, P2


def main():
    inp, out = sys.argv[1], sys.argv[2]
    d = np.load(inp, allow_pickle=True)
    fab = d['fabric'].item()
    stiff = d['stiff'] if 'stiff' in d else None
    pin = d['pin'] if 'pin' in d else None
    sol = Solver(d['V'], d['F'], d['UV'], d['seam'], d['BP'], d['BN'], fab, float(d['h']), stiff=stiff, pin=pin)
    close = int(d['close']) if 'close' in d else 300
    drape = int(d['drape']) if 'drape' in d else 500
    if len(sys.argv) > 3:
        close = drape = int(sys.argv[3])
    X = sol.run(close, drape)
    V, F, UV, seam, h = X, d['F'], d['UV'], d['seam'], float(d['h'])
    levels = int(d['refine']) if 'refine' in d else 0
    for lv in range(levels):
        V, F, UV, seam, stiff, pin = subdivide(V, F, UV, seam, stiff, pin)
        h /= 2
        print(f"refine {lv + 1}: {len(V)} vertices {len(F)} triangles, spacing {h * 1000:.1f} mm", flush=True)
        sol = Solver(V, F, UV, seam, d['BP'], d['BN'], fab, h, thickness=min(0.0035, 0.5 * h * 2), stiff=stiff, pin=pin)
        sol.fab = dict(fab, xp_damp=0.12)
        sol.cling_on = True
        steps = 160
        for s in range(steps):
            sol.substep(1 / 600.0, 0.35, 0.9, collide_self=(s % 2 == 0))
        if levels and lv == levels - 1 and fab.get('xp_smooth', 0):
            smooth(sol, int(fab['xp_smooth']))
        V = sol.x
        m, M = sol.seam_gap()
        print(f"  seam gap mean {m * 1000:.1f} max {M * 1000:.1f} mm", flush=True)
    np.savez(out, X=V, F=F, UV=UV, seam=seam)


if __name__ == "__main__":
    main()
