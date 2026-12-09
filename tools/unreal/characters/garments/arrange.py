"""Putting flat panels around a body before the simulation (S100). Inside Blender.

The panels are only *arranged*: each flat point (u, w) is laid on a loop measured from the body (a slice of it), a
little outside, and anything still inside the body is pushed out. The folds, the drape and the fit come from the
simulation afterwards, never from here.

Wraps (`panel.wrap`):
  trunk {face: front|back}    : around the torso (or, below the crotch, around both legs together)
  column {face, side}         : around one leg, and above the crotch around that half of the trunk (trousers)
  arm {side}                  : around the arm, w = distance down the arm from the shoulder joint
  leg {face, side}            : around one leg only (boots, shin guards)
"""
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

import body as B


def _ccw(loop):
    x, y = loop[:, 0], loop[:, 1]
    a = 0.5 * (np.dot(x, np.roll(y, -1)) - np.dot(y, np.roll(x, -1)))
    return loop if a > 0 else loop[::-1].copy()


class Loop:
    """A closed loop, arclength-parametrised from a start index; position and outward normal at distance c."""

    def __init__(self, pts, start_dir=None, start_point=None):
        p = np.asarray(pts, float)
        self.pts = p
        q = np.vstack([p, p[:1]])
        seg = np.linalg.norm(np.diff(q, axis=0), axis=1)
        self.cum = np.concatenate([[0], np.cumsum(seg)])
        self.L = float(self.cum[-1])
        self.q = q
        self.s0 = 0.0

    def at(self, c):
        s = (self.s0 + c) % self.L
        x = np.interp(s, self.cum, self.q[:, 0])
        y = np.interp(s, self.cum, self.q[:, 1])
        z = np.interp(s, self.cum, self.q[:, 2])
        return np.array([x, y, z])

    def tangent(self, c):
        e = 0.004
        return self.at(c + e) - self.at(c - e)


def trunk_front_loop(loop3):
    """Loop ordered CCW in xy (viewed from above, +x right, +y up), the start at the front centre (x=0, y min)."""
    p = _ccw(np.asarray(loop3, float))
    L = Loop(p)
    # the front centre: where the loop crosses x = 0 with the smaller y, going toward +x
    best = None
    q = L.q
    for i in range(len(q) - 1):
        a, b = q[i], q[i + 1]
        if a[0] <= 0 < b[0]:
            t = -a[0] / (b[0] - a[0])
            y = a[1] + (b[1] - a[1]) * t
            s = L.cum[i] + (L.cum[i + 1] - L.cum[i]) * t
            if best is None or y < best[0]:
                best = (y, s)
    L.s0 = best[1] if best else 0.0
    return L


def hull_xy(points):
    """Convex hull (x,y) of 3D points, as a 3D loop at their mean z (monotone chain)."""
    P = sorted(set((round(float(x), 5), round(float(y), 5)) for x, y, _ in points))
    if len(P) < 3:
        return np.array(points)

    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])

    lo, up = [], []
    for p in P:
        while len(lo) >= 2 and cross(lo[-2], lo[-1], p) <= 0:
            lo.pop()
        lo.append(p)
    for p in reversed(P):
        while len(up) >= 2 and cross(up[-2], up[-1], p) <= 0:
            up.pop()
        up.append(p)
    h = lo[:-1] + up[:-1]
    z = float(np.mean([p[2] for p in points]))
    # resample the hull densely so arclength interpolation is smooth
    h = np.array([[x, y, z] for x, y in h])
    return h


def densify(loop, step=0.004):
    q = np.vstack([loop, loop[:1]])
    out = []
    for a, b in zip(q[:-1], q[1:]):
        n = max(1, int(np.linalg.norm(b - a) / step))
        for k in range(n):
            out.append(a + (b - a) * k / n)
    return np.array(out)


class Fit:
    """A posed body plus the loops measured on it."""

    def __init__(self, body, arm_deg=32.0):
        self.rest = body
        self.m = dict(body.m)
        self.arm_deg = arm_deg
        self.v = body.v.copy()
        self._pose_arms()
        self._derive(body)
        self.bvh = BVHTree.FromPolygons([tuple(map(float, p)) for p in self.v], [tuple(map(int, t)) for t in body.t])
        self._cache = {}

    def _xtorso(self, zmax):
        """A function z -> half width of the torso (above the crotch) or of the two legs (below), at rest."""
        body, m = self.rest, self.m
        zs = np.arange(0.0, zmax + 0.02, 0.02)
        xs = []
        for z in zs:
            ps = [p for p in body.slice_z(z) if len(p) >= 8]
            cand = []
            for p in ps:
                if z >= m['crotch']:
                    if p[:, 0].min() < -0.02 and p[:, 0].max() > 0.02:
                        cand.append(p[:, 0].max())
                else:
                    if abs(p[:, 0].mean()) < 0.22 and p[:, 0].mean() > 0.02:
                        cand.append(p[:, 0].max())
            xs.append(max(cand) if cand else (xs[-1] if xs else 0.15))
        xs = np.maximum.accumulate(np.array(xs)[::-1])[::-1] if False else np.array(xs)
        return lambda z: np.interp(z, zs, xs)

    # ---- the pose: the arms swung out in the frontal plane about the shoulder joints, a smooth falloff ------
    def _pose_arms(self):
        m = self.m
        ax, ay = m['arm_fit']
        zj = m['underarm'] + 0.05
        self.joint = {}
        self.arm_down = {}
        th = np.radians(self.arm_deg)
        v = self.v
        for s in (1, -1):
            J = np.array([s * np.polyval(ax, zj), np.polyval(ay, zj), zj])
            d = np.array([s * ax[0], ay[0], 1.0])
            d = -d / np.linalg.norm(d)  # down the arm
            d[0] = abs(d[0]) * s if False else d[0]
            self.joint[s] = J
        # arm weight: distance from the arm axis segment (joint -> wrist) and side
        for s in (1, -1):
            J = self.joint[s]
            wrist_z = 0.45 * m['height'] * 0.0 + (m['underarm'] - 0.55)
            ax_pt = lambda z: np.array([s * np.polyval(ax, z), np.polyval(ay, z), z])
            A = J
            Bp = ax_pt(wrist_z)
            ab = Bp - A
            t = np.clip(((v - A) @ ab) / (ab @ ab), 0, 1.0)
            closest = A + ab * t[:, None]
            dist = np.linalg.norm(v - closest, axis=1)
            side = (v[:, 0] * s > 0.03)
            r0, r1 = 0.055, 0.115
            w = np.clip((r1 - dist) / (r1 - r0), 0, 1)
            w = w * w * (3 - 2 * w)
            # nothing above the shoulder joint moves (collar bone, neck); fade in below it
            fade = np.clip((J[2] + 0.015 - v[:, 2]) / 0.05, 0, 1)
            # below the armpit the arm (and hand) is simply everything outside the torso and legs
            zlow = m['underarm'] - 0.06
            xt = self._xtorso(zlow)
            outside = np.clip((v[:, 0] * s - xt(v[:, 2]) - 0.004) / 0.012, 0, 1)
            low = np.clip((zlow + 0.03 - v[:, 2]) / 0.03, 0, 1) * (v[:, 2] > 0.5)
            w = np.maximum(w * fade * side, outside * low * side)
            ang = -s * th * w  # rotation about +y, per vertex
            dx, dz = v[:, 0] - J[0], v[:, 2] - J[2]
            c, sn = np.cos(ang), np.sin(ang)
            nx = J[0] + dx * c + dz * sn
            nz = J[2] - dx * sn + dz * c
            v[:, 0], v[:, 2] = nx, nz
        # joint + arm axis after the pose (down direction rotated by the full angle)
        for s in (1, -1):
            d0 = np.array([s * ax[0], ay[0], 1.0])
            d0 = -d0 / np.linalg.norm(d0)
            a = -s * th
            c, sn = np.cos(a), np.sin(a)
            d = np.array([d0[0] * c + d0[2] * sn, d0[1], -d0[0] * sn + d0[2] * c])
            self.arm_down[s] = d / np.linalg.norm(d)

    def _derive(self, body):
        """More named measures a pattern may use (neck, shoulder line, the armpit depth along the arm)."""
        m, rv = self.m, body.v
        ls = [p for p in body.slice_z(m['neck']) if len(p) >= 8]
        nl = min(ls, key=lambda p: abs(p[:, 0].mean()))
        m['neck_hw'] = float((nl[:, 0].max() - nl[:, 0].min()) / 2)
        sel = (abs(abs(rv[:, 0]) - (m['neck_hw'] + 0.012)) < 0.008) & (rv[:, 2] < m['neck'] + 0.03) & (rv[:, 2] > m['underarm'])
        m['nk_z'] = float(rv[sel, 2].max())
        sx = m['shoulder_x']
        sel = (abs(rv[:, 0]) > 0.72 * sx) & (abs(rv[:, 0]) < 0.95 * sx) & (rv[:, 2] > m['underarm'])
        m['sh_z'] = float(rv[sel, 2].max())
        self.m['sh_z'] = m['sh_z']
        # armpit depth along the arm: first distance down the posed arm where the perpendicular slice is the arm alone
        ref = None
        for s_ in np.arange(0.0, 0.22, 0.01):
            J, d = self.joint[1], self.arm_down[1]
            c = J + d * s_
            ls = [p for p in self._slice_plane(c, d) if len(p) >= 8]
            if not ls:
                continue
            near = min(ls, key=lambda q: np.linalg.norm(q.mean(0) - c))
            g = B.loop_len(near)
            if ref is None and g < 0.30 + 0.5 * (m['upper_arm_girth'] - 0.245) and np.linalg.norm(near.mean(0) - c) < 0.04:
                m['ua'] = float(s_)
                m['upper_arm_girth'] = float(g)
                break
        m.setdefault('ua', 0.08)
        m['arm_len'] = 0.33 * m['height']
        m['wrist_g'] = 0.78 * m['ankle_girth']

    # ---- loops -------------------------------------------------------------------------------------------
    def _slice_z(self, z):
        key = ('z', round(z / 0.004))
        if key not in self._cache:
            b = B.Body(self.v, self.rest.t) if False else None
            self._cache[key] = self._slice_plane((0, 0, z), (0, 0, 1))
        return self._cache[key]

    def _slice_plane(self, p, n):
        # reuse Body.slice on the posed vertices
        tmp = B.Body.__new__(B.Body)
        tmp.v, tmp.t = self.v, self.rest.t
        return B.Body.slice(tmp, p, n)

    def trunk_loop(self, z):
        m = self.m
        key = ('t', round(z / 0.004))
        if key in self._cache:
            return self._cache[key]
        if z >= m['crotch'] - 0.002:
            best = None
            for zz in (z, z + 0.008, z + 0.016, z + 0.03):
                for p in self._slice_z(zz):
                    if len(p) >= 8 and p[:, 0].min() < -0.02 and p[:, 0].max() > 0.02:
                        if best is None or B.loop_len(p) > B.loop_len(best):
                            best = p
                if best is not None:
                    break
            loop = trunk_front_loop(densify(best))
        else:
            pts = []
            for p in self._slice_z(z):
                if len(p) >= 8 and abs(p[:, 0].mean()) > 0.02:
                    pts.extend(p)
            loop = trunk_front_loop(densify(hull_xy(pts)))
        self._cache[key] = loop
        return loop

    def leg_loop(self, z, side):
        key = ('l', side, round(z / 0.004))
        if key in self._cache:
            return self._cache[key]
        best = None
        for p in self._slice_z(z):
            if len(p) >= 8 and p[:, 0].mean() * side > 0.02 and not (p[:, 0].min() < -0.01 < 0.01 < p[:, 0].max()):
                if best is None or B.loop_len(p) > B.loop_len(best):
                    best = p
        if best is None:
            raise ValueError(f"no leg loop at z={z:.3f}")
        # a leg's own front: the start is the point facing -y
        p = _ccw(densify(best))
        L = Loop(p)
        # the front = the point with min y (toward -y), travelling toward +x (CCW)
        i = int(np.argmin(L.q[:-1, 1]))
        L.s0 = float(L.cum[i])
        self._cache[key] = L
        return L

    def column_loop(self, z, side):
        """One leg's column: below the crotch the leg itself; above, that half of the trunk."""
        m = self.m
        if z < m['crotch'] - 0.002:
            return self.leg_loop(z, side)
        T = self.trunk_loop(z)
        pts = T.q[:-1].copy()
        w = pts[:, 0].max() - pts[:, 0].min()
        pts[:, 0] = side * w / 4 + pts[:, 0] * 0.5
        L = Loop(_ccw(pts))
        i = int(np.argmin(L.q[:-1, 1]))
        L.s0 = float(L.cum[i])
        return L

    def arm_loop(self, s_dist, side):
        """The loop around the arm at distance s_dist down from the shoulder joint (perpendicular to the axis).
        Returns (Loop in 3D, the axis point). Param starts at the top of the arm, goes toward the front (-y)."""
        key = ('a', side, round(s_dist / 0.005))
        if key in self._cache:
            return self._cache[key]
        J, d = self.joint[side], self.arm_down[side]
        c = J + d * s_dist
        ls = [p for p in self._slice_plane(c, d) if len(p) >= 8]
        near = min(ls, key=lambda q: np.linalg.norm(q.mean(0) - c))
        up = np.array([0, 0, 1.0])
        e1 = up - d * (up @ d)
        e1 /= np.linalg.norm(e1)
        e2 = np.cross(d, e1)
        if e2[1] > 0:
            e2 = -e2  # e2 points toward the front (-y)
        P = densify(near)
        rel = P - c
        a = np.arctan2(rel @ e2, rel @ e1)  # 0 at the top, + toward the front
        order = np.argsort(a)
        # a closed loop ordered by angle (the arm is star-shaped about its axis)
        P = P[order]
        L = Loop(np.vstack([P]))
        # start where the angle crosses 0: index of the point just after a=0
        asort = a[order]
        k = int(np.searchsorted(asort, 0.0))
        L.s0 = float(L.cum[k % len(P)])
        self._cache[key] = (L, c, e1, e2)
        return self._cache[key]

    # ---- inside / push out ---------------------------------------------------------------------------------
    def push_out(self, pts, clear=0.004, iters=3):
        pts = pts.copy()
        for _ in range(iters):
            moved = 0
            for i, p in enumerate(pts):
                loc, nrm, idx, dist = self.bvh.find_nearest(Vector(p.tolist()))
                if loc is None:
                    continue
                inside = (Vector(p.tolist()) - loc).dot(nrm) < 0
                if inside or dist < clear:
                    pts[i] = np.array(loc + nrm * clear)
                    moved += 1
            if not moved:
                break
        return pts


def _wrange(p):
    ws = np.vstack([e.pts for e in p.edges])[:, 1]
    return ws.min() + 1e-4, ws.max() - 1e-4


def arrange(fit, panels, uv_by_panel, gap_min=0.012):
    """uv_by_panel: {panel name: (n,2)} -> {panel name: (n,3)} positions around the posed body."""
    m = fit.m
    # circumference of the fabric per wrap group at each height (sum of the widths of its panels)
    out = {}
    groups = {}
    for p in panels.values():
        w = p.wrap
        key = (w.get('type'), w.get('side', 0) if w.get('type') in ('column', 'leg', 'arm') else 0)
        groups.setdefault(key, []).append(p)

    def total_width(group, wv):
        tot = 0.0
        exact = any(p.wrap.get('exact') for p in group)  # S118: only the panels that are there at this height (waistbands, yokes)
        if exact and any(p.width_at(wv) is not None for p in group):
            return sum(p.width_at(wv) or 0.0 for p in group)
        for p in group:
            x = p.width_at(wv)
            if x is None:
                # beyond the panel: use its nearest height
                ws = np.vstack([e.pts for e in p.edges])[:, 1]
                x = p.width_at(float(np.clip(wv, ws.min() + 1e-4, ws.max() - 1e-4)))
            tot += x or 0
        return tot

    for key, group in groups.items():
        typ, side = key
        for p in group:
            uv = uv_by_panel[p.name]
            P = np.zeros((len(uv), 3))
            face = p.wrap.get('face', 'front')
            for i, (u, w) in enumerate(uv):
                if typ in ('trunk', 'column', 'leg'):
                    z = float(np.clip(w, 0.03, m['height'] - 0.15))
                    grp = [q for q in groups[key] if q.wrap.get('type') == typ]
                    Wtot = total_width(grp, w)

                    def around(loop, c):
                        pos = loop.at(c)
                        t = loop.tangent(c)
                        n = np.array([t[1], -t[0], 0.0])
                        return pos, n / max(np.linalg.norm(n), 1e-9)

                    if typ == 'column':
                        sd = p.wrap['side']
                        t_ = float(np.clip((z - (m['crotch'] - 0.03)) / 0.06, 0, 1))
                        t_ = t_ * t_ * (3 - 2 * t_)
                        P_leg = P_tr = None
                        if t_ < 1.0:   # the leg's own loop (held at the crotch height above it)
                            loop = fit.leg_loop(min(z, m['crotch'] - 0.012), sd)
                            L = loop.L
                            d = max(gap_min, (Wtot - L) / (2 * np.pi))
                            kk = L / max(Wtot, 1e-6)
                            c = u * kk if face == 'front' else L / 2 - u * kk
                            pos, n = around(loop, c)
                            P_leg = pos + n * d
                        if t_ > 0.0:   # above the crotch the trousers wrap the whole trunk; this panel is a quarter of it
                            loop = fit.trunk_loop(max(z, m['crotch'] + 0.004))
                            L = loop.L
                            Wc = Wtot * 2.0           # the fabric all round: both legs
                            d = max(gap_min, (Wc - L) / (2 * np.pi))
                            kk = L / max(Wc, 1e-6)
                            c0 = sd * L / 8.0
                            c = c0 + u * kk if face == 'front' else L / 2 - (c0 + u * kk)
                            pos, n = around(loop, c)
                            P_tr = pos + n * d
                        P[i] = P_leg if P_tr is None else (P_tr if P_leg is None else P_leg * (1 - t_) + P_tr * t_)
                    else:
                        loop = fit.trunk_loop(z) if typ == 'trunk' else fit.leg_loop(z, p.wrap['side'])
                        L = loop.L
                        d = max(gap_min, (Wtot - L) / (2 * np.pi))
                        kk = L / max(Wtot, 1e-6)
                        c = u * kk if face == 'front' else L / 2 - u * kk
                        pos, n = around(loop, c)
                        P[i] = pos + n * d
                elif typ == 'arm':
                    sd = p.wrap['side']
                    sdist = w  # distance down from the shoulder joint
                    sref = max(sdist, m['ua'] + 0.02)
                    loop, c0, e1, e2 = fit.arm_loop(min(sref, 0.60), sd)
                    d = fit.arm_down[sd]
                    Wt = p.width_at(float(np.clip(w, *_wrange(p)))) or loop.L
                    dd = max(0.006, (Wt - loop.L) / (2 * np.pi))
                    kk = loop.L / max(Wt, 1e-6)
                    pos_on = loop.at(u * kk)
                    r = pos_on - c0
                    r = r - d * (r @ d)
                    base = fit.joint[sd] + d * sdist
                    P[i] = base + r + (r / max(np.linalg.norm(r), 1e-9)) * dd
            P = fit.push_out(P, clear=0.006)
            out[p.name] = P
    return out
