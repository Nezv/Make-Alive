"""Stage 2: the draped polo gets its collar, placket, pocket and turned edges (built on the draped surface), then is saved.

Everything here is mesh built from the draped cloth's own points: the collar is a folded strip sewn to the neckline's points
(stand up, rolled over at the crease, the fall dropping to two points), the placket two raised strips on the slit's edges."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bmesh
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
import kit
from kit import smoothstep


def unit(v):
    return v / max(np.linalg.norm(v), 1e-9)


class Builder:
    def __init__(self, ob):
        self.ob = ob
        self.bm = bmesh.new()
        self.bm.from_mesh(ob.data)
        self.uv = self.bm.loops.layers.uv["UV0"]
        self.part = self.bm.faces.layers.int["part"]
        self.hold = self.bm.verts.layers.float["hold"]
        self.bm.verts.ensure_lookup_table()
        self.bm.normal_update()
        self.surf = BVHTree.FromBMesh(self.bm)
        self.new_faces = []

    def v(self, p, hold=0.0):
        x = self.bm.verts.new(tuple(p))
        x[self.hold] = hold
        return x

    def face(self, verts, uvs, part):
        try:
            f = self.bm.faces.new(verts)
        except ValueError:
            return None
        f[self.part] = part
        for l, uv in zip(f.loops, uvs):
            l[self.uv].uv = uv
        self.new_faces.append(f)
        return f

    def sample(self, x, z, back=False, lift=0.0):
        o = Vector((x, 5.0 if back else -5.0, z))
        loc, nrm, idx, dist = self.surf.ray_cast(o, Vector((0, -1.0 if back else 1.0, 0)))
        if loc is None:
            return None, None
        n = Vector(nrm)
        if n.y * (1 if not back else -1) > 0:
            n = -n
        return np.array(loc) + np.array(n) * lift, np.array(n)

    def push_out(self, P, clearance, tree=None):
        tree = tree or self.surf
        out = P.copy()
        for i, p in enumerate(P):
            loc, nrm, idx, dist = tree.find_nearest(Vector(p))
            if loc is None:
                continue
            d = (Vector(p) - loc).dot(nrm)
            if d < clearance:
                out[i] = np.array(loc) + np.array(nrm) * clearance
        return out


def add_collar(B, body, m, sex):
    bm, bmv = B.bm, B.bm.verts
    ids = json.loads(B.ob["loops"])["collar"]
    basev = [bmv[i] for i in ids]
    base = np.array([v.co[:] for v in basev])
    N = len(ids)
    c_xy = np.array([0.0, m["cy_neck"]])
    j1, j2 = body.j["neck_01"], body.j["neck_02"]
    un = unit(j2 - j1)
    arc = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(base, axis=0), axis=1))])
    p = np.abs(2 * np.arange(N) / (N - 1) - 1)          # 1 at the two ends (front), 0 at the back
    hs = 0.026
    rc = 0.0036
    thick = 0.0030
    S_STAND, S_ARC, S_FALL = 3, 6, 6
    R = S_STAND + S_ARC + S_FALL
    M = np.zeros((N, R, 3))
    Nn = np.zeros((N, R, 3))
    for i in range(N):
        b = base[i]
        o = np.array([b[0] - c_xy[0], b[1] - c_xy[1], 0.0])
        o = unit(o)
        o3 = Vector((c_xy[0], c_xy[1], b[2] + 0.03))
        loc, nrm, idx, dist = body.bvh_all.ray_cast(o3, Vector(o))
        rcol = dist if loc is not None else m["r_neck"]
        rcol = float(np.clip(rcol, m["r_neck"] * 0.85, m["r_neck"] * 1.9))
        T = np.array([c_xy[0] + o[0] * (rcol + 0.0105), c_xy[1] + o[1] * (rcol + 0.0105), b[2] + hs])
        qd = unit(T - b)
        op = unit(o - qd * np.dot(o, qd))
        Cc = T + op * rc
        pts = [b + (T - b) * t for t in (0.0, 0.34, 0.67)]
        for ph in np.linspace(0, np.pi, S_ARC):
            pts.append(Cc + rc * (-op * np.cos(ph) + qd * np.sin(ph)))
        flare = 0.30 + 0.18 * smoothstep(0.5, 1.0, p[i])
        fdir = unit(-qd + op * np.tan(flare))
        hf = 0.040 + 0.030 * smoothstep(0.52, 1.0, p[i])
        F0 = pts[-1]
        for t in np.linspace(1 / S_FALL, 1, S_FALL):
            pts.append(F0 + fdir * hf * t)
        M[i] = np.array(pts)
    # normals across the strip
    for i in range(N):
        g = unit(base[min(i + 1, N - 1)] - base[max(i - 1, 0)])
        for k in range(R):
            tau = unit(M[i, min(k + 1, R - 1)] - M[i, max(k - 1, 0)])
            n = unit(np.cross(tau, g))
            Nn[i, k] = n
        o = unit(np.array([base[i][0] - c_xy[0], base[i][1] - c_xy[1], 0.0]))
        if np.dot(Nn[i, 1], o) < 0:
            Nn[i] = -Nn[i]
    # smooth the strip's shape along the ring (the draped neckline is a little noisy)
    for _ in range(2):
        Mn = M.copy()
        Mn[1:-1, 1:] = (M[:-2, 1:] + 2 * M[1:-1, 1:] + M[2:, 1:]) / 4
        M = Mn
    P = M + Nn * (thick / 2)
    Q = M - Nn * (thick / 2)
    P[:, 0] = base
    Q[:, 0] = base
    tip = M[:, -1] + np.array([unit(M[i, -1] - M[i, -2]) * 0.0014 for i in range(N)])
    # clearances: off the garment and the neck
    flat = lambda A: A.reshape(-1, 3)  # noqa: E731
    shape = P.shape
    Pf = B.push_out(flat(P), 0.0034)
    Qf = B.push_out(flat(Q), 0.0034 - thick * 0.0)
    P, Q = Pf.reshape(shape), Qf.reshape(shape)
    P[:, 0] = base
    Q[:, 0] = base
    for A in (P, Q):
        nf = body.bvh_all
        Af = flat(A)
        for q in range(len(Af)):
            loc, nrm, idx, dist = nf.find_nearest(Vector(Af[q]))
            if loc is not None and (Vector(Af[q]) - loc).dot(nrm) < 0.003:
                Af[q] = np.array(loc) + np.array(nrm) * 0.003
    P[:, 0] = base
    Q[:, 0] = base
    # mesh
    vp = [[None] * R for _ in range(N)]
    vq = [[None] * R for _ in range(N)]
    vt = [None] * N
    for i in range(N):
        vp[i][0] = vq[i][0] = basev[i]
        for k in range(1, R):
            vp[i][k] = B.v(P[i, k])
            vq[i][k] = B.v(Q[i, k])
        vt[i] = B.v(tip[i])
    seg = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(M[0], axis=0), axis=1))])
    for i in range(N - 1):
        for k in range(R - 1):
            u0, u1 = arc[i], arc[i + 1]
            v0, v1 = seg[k], seg[k + 1]
            B.face([vp[i][k], vp[i][k + 1], vp[i + 1][k + 1], vp[i + 1][k]], [(u0, v0), (u0, v1), (u1, v1), (u1, v0)], 4)
            B.face([vq[i][k], vq[i + 1][k], vq[i + 1][k + 1], vq[i][k + 1]], [(u0, v0), (u1, v0), (u1, v1), (u0, v1)], 4)
        vlast = seg[-1]
        B.face([vp[i][R - 1], vt[i], vt[i + 1], vp[i + 1][R - 1]], [(arc[i], vlast), (arc[i], vlast + 0.002), (arc[i + 1], vlast + 0.002), (arc[i + 1], vlast)], 4)
        B.face([vq[i][R - 1], vq[i + 1][R - 1], vt[i + 1], vt[i]], [(arc[i], vlast), (arc[i + 1], vlast), (arc[i + 1], vlast + 0.002), (arc[i], vlast + 0.002)], 4)
    for i in (0, N - 1):
        for k in range(R - 1):
            B.face([vp[i][k], vp[i][k + 1], vq[i][k + 1], vq[i][k]] if i == 0 else [vp[i][k], vq[i][k], vq[i][k + 1], vp[i][k + 1]],
                   [(0, 0)] * 4, 4)
    return dict(N=N, R=R)


def strip_along(B, path_ids, side_sign, rows, part, width_scale=1.0):
    """A raised ribbon along a run of the draped surface's points (the slit's edge): rows = [(across, lift)], across measured away
    from the path along the surface. The path's own points are the ribbon's first row, lifted by rows[0] lift via a wall."""
    bmv = B.bm.verts
    bmv.ensure_lookup_table()
    pv = [bmv[i] for i in path_ids]
    P = np.array([v.co[:] for v in pv])
    Nrm = np.array([v.normal[:] for v in pv])
    n = len(P)
    T = np.array([unit(P[min(j + 1, n - 1)] - P[max(j - 1, 0)]) for j in range(n)])
    W = np.array([unit(np.cross(Nrm[j], T[j])) for j in range(n)])
    W *= np.sign((W[:, 0] * side_sign).mean() or 1.0)
    prev = pv
    s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))])
    prev_across = 0.0
    cols = []
    for across, lift in rows:
        cur = [B.v(P[j] + W[j] * across * width_scale + Nrm[j] * lift) for j in range(n)]
        cols.append(cur)
        for j in range(n - 1):
            B.face([prev[j], prev[j + 1], cur[j + 1], cur[j]], [(prev_across, s[j]), (prev_across, s[j + 1]), (across, s[j + 1]), (across, s[j])], part)
        prev = cur
        prev_across = across
    return cols


def raised_rect(B, cx, cz, hw, hh, lift, part, nu=6, nv=2, back=False, bevel=0.0015):
    """A raised rectangle laid on the draped surface seen from the front, with bevelled edges (the pocket's welt, the placket's box)."""
    verts = {}
    for a in range(nu + 1):
        for b in range(nv + 1):
            fx = -1 + 2 * a / nu
            fz = -1 + 2 * b / nv
            edge = a in (0, nu) or b in (0, nv)
            p, n = B.sample(cx + fx * hw, cz + fz * hh, back, lift=0.0)
            if p is None:
                return
            verts[(a, b)] = B.v(p + n * (0.0006 if edge else lift))
    for a in range(nu):
        for b in range(nv):
            B.face([verts[(a, b)], verts[(a + 1, b)], verts[(a + 1, b + 1)], verts[(a, b + 1)]],
                   [(a * 2 * hw / nu, b * 2 * hh / nv), ((a + 1) * 2 * hw / nu, b * 2 * hh / nv),
                    ((a + 1) * 2 * hw / nu, (b + 1) * 2 * hh / nv), (a * 2 * hw / nu, (b + 1) * 2 * hh / nv)], part)


def rim(B, ring_ids, thick, part):
    """A turned edge: a wall dropped from a free edge's points to just behind them."""
    bmv = B.bm.verts
    bmv.ensure_lookup_table()
    P = [bmv[i] for i in ring_ids]
    n = len(P)
    Q = [B.v(np.array(p.co[:]) - np.array(p.normal[:]) * thick) for p in P]
    for j in range(n):
        j2 = (j + 1) % n
        if P[j] is P[j2]:
            continue
        B.face([P[j], Q[j], Q[j2], P[j2]], [(0, 0)] * 4, part)


def main():
    sex = os.environ.get("SEX", "F")
    OUT = os.environ["OUT"]
    bpy.ops.wm.open_mainfile(filepath=f"{OUT}/polo_{sex}_sim.blend")
    body = kit.Body(sex, reopen=False)
    ob = bpy.data.objects["polo"]
    m = json.loads(ob["measure"])
    loops = json.loads(ob["loops"])
    B = Builder(ob)
    add_collar(B, body, m, sex)
    # placket: two raised ribbons along the slit's edges, a stitched box under its point
    for key, sgn in (("slitR", 1.0), ("slitL", -1.0)):
        strip_along(B, loops[key], sgn, [(0.0, 0.0032), (0.0035, 0.0036), (0.0215, 0.0036), (0.0262, 0.0009)], 5)
    zB = m["zN"] - 0.130 * m["sx"]
    raised_rect(B, 0.0, zB - 0.006, 0.0125, 0.010, 0.0034, 5, nu=6, nv=3)
    # left chest welt pocket (her left is +x)
    raised_rect(B, 0.088 * m["sx"], zB - 0.040, 0.047, 0.0075, 0.0036, 6, nu=14, nv=2)
    for key in ("band", "cuffL", "cuffR"):
        rim(B, loops[key], 0.0028, 2 if key == "band" else 3)
    B.bm.normal_update()
    B.bm.to_mesh(ob.data)
    ob.data.update()
    print("FINISHED faces", len(ob.data.polygons), "tris", sum(len(p.vertices) - 2 for p in ob.data.polygons))
    bpy.ops.wm.save_as_mainfile(filepath=f"{OUT}/polo_{sex}_fin.blend")


if __name__ == "__main__":
    main()
