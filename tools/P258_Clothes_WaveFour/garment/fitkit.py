"""Plain numpy helpers for fit.py (P258, Wave Four): rims, plane slices and sleeve centrelines of a triangle mesh.

Everything is in metres, z up, the garment's front towards -y (the MetaHuman body's frame in her_rig.blend / his_rig.blend).
No Blender in here, so it runs in a plain Python too."""
import numpy as np


def weld(V, F, tol=1e-6):
    """Vertices at one place (the glTF and UV-seam copies) made one: returns (V, F, map old -> new)."""
    key = np.round(V / tol).astype(np.int64)
    _, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True)
    return V[first], inv.ravel()[F], inv.ravel()


def edges_of(F):
    """Every triangle edge once, sorted (a < b), with the triangles on it: (E (m,2), face index per (tri, k) edge)."""
    e = np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]])
    e.sort(1)
    E, inv, count = np.unique(e, axis=0, return_inverse=True, return_counts=True)
    return E, inv.reshape(3, -1).T, count


def rims(V, F):
    """The open rims (boundary loops): a list of (vertex index array in order, centroid, perimeter)."""
    E, tri_e, count = edges_of(F)
    b = E[count == 1]
    nxt = {}
    for a, c in b:
        nxt.setdefault(a, []).append(c)
        nxt.setdefault(c, []).append(a)
    seen, out = set(), []
    for start in nxt:
        if start in seen:
            continue
        loop, prev, cur = [start], None, start
        seen.add(start)
        while True:
            options = [n for n in nxt[cur] if n != prev and n not in seen]
            if not options:
                break
            prev, cur = cur, options[0]
            seen.add(cur)
            loop.append(cur)
        loop = np.array(loop)
        P = V[loop]
        out.append((loop, P.mean(0), float(np.linalg.norm(P - np.roll(P, 1, 0), axis=1).sum())))
    return out


def slice_loops(V, F, p, d):
    """The mesh cut by the plane through p with normal d: a list of point arrays, one per connected piece of the cut."""
    s = (V - p) @ d
    sf = s[F]
    cross = (sf.max(1) > 0) & (sf.min(1) <= 0)
    T = F[cross]
    if not len(T):
        return []
    E, tri_e, _ = edges_of(T)
    sa, sb = s[E[:, 0]], s[E[:, 1]]
    hit = (np.minimum(sa, sb) <= 0) & (np.maximum(sa, sb) > 0)
    t = np.where(hit, sa / np.where(hit, sa - sb, 1), 0)
    pts = V[E[:, 0]] + (V[E[:, 1]] - V[E[:, 0]]) * t[:, None]
    # union-find over the crossed edges: a triangle joins its (two) crossed edges
    parent = np.arange(len(E))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for k in range(len(T)):
        es = [e for e in tri_e[k] if hit[e]]
        for e in es[1:]:
            ra, rb = find(es[0]), find(e)
            if ra != rb:
                parent[ra] = rb
    roots = np.array([find(i) for i in range(len(E))])
    return [pts[(roots == r) & hit] for r in np.unique(roots[hit])]


def sleeve_line(V, F, cuff, inward, step=0.012, stop_ratio=1.8, max_len=0.75):
    """The sleeve's centreline from its cuff: cross-sections marched towards the body, each centred on the last. Stops where
    the cut grows past stop_ratio times the sleeve's running width (the armpit: sleeve and body are one cut there).
    Returns (centres (k,3), radii (k,))."""
    d = np.asarray(inward, float) / np.linalg.norm(inward)
    p = np.asarray(cuff, float) + d * 2 * step
    centres, radii = [], []
    walked = 0.0
    while walked < max_len:
        loops = [L for L in slice_loops(V, F, p, d) if len(L) >= 6]
        if not loops:
            break
        best = min(loops, key=lambda L: np.linalg.norm(L.mean(0) - p))
        c = best.mean(0)
        r = float(np.linalg.norm(best - c, axis=1).max())
        if len(radii) >= 3 and r > stop_ratio * np.median(radii[-6:]):
            break
        if centres and np.linalg.norm(c - centres[-1]) > 3 * step:
            break
        centres.append(c)
        radii.append(r)
        if len(centres) >= 3:
            nd = centres[-1] - centres[-3]
            nd /= np.linalg.norm(nd)
            d = 0.6 * d + 0.4 * nd
            d /= np.linalg.norm(d)
        p = c + d * step
        walked += step
    return np.array(centres), np.array(radii)


def cuff_inward(V, cuff, reach=0.12):
    """Which way the sleeve runs from its cuff: towards the middle of the cloth within reach of the cuff's centre."""
    near = V[np.linalg.norm(V - cuff, axis=1) < reach]
    d = near.mean(0) - cuff
    return d / np.linalg.norm(d)


def smoothstep(a, b, x):
    t = np.clip((np.asarray(x, float) - a) / (b - a), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def polyline_param(C, P):
    """For points P, the arc length of their nearest point on the polyline C (k,3), and that point."""
    seg = C[1:] - C[:-1]
    L = np.linalg.norm(seg, axis=1)
    cum = np.concatenate([[0], np.cumsum(L)])
    best_t = np.full(len(P), 0.0)
    best_d = np.full(len(P), np.inf)
    best_q = np.zeros_like(P)
    for i in range(len(seg)):
        u = np.clip(((P - C[i]) @ seg[i]) / max(L[i] ** 2, 1e-12), 0, 1)
        q = C[i] + u[:, None] * seg[i]
        dd = np.linalg.norm(P - q, axis=1)
        better = dd < best_d
        best_d[better], best_t[better], best_q[better] = dd[better], cum[i] + u[better] * L[i], q[better]
    return best_t, best_q, best_d


def outward(V, T, Vs, Ts):
    """Triangles T of a thin layer (V) wound so that each faces away from the body (Vs, Ts): a face whose normal points
    against the nearest skin's is turned over. Garments sewn in Blender and Tripo shells mix both windings (collars,
    folded hems), and a clearance test by the normal would push the next layer into them there. Blender only."""
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree
    bvh = BVHTree.FromPolygons([tuple(v) for v in Vs], [tuple(t) for t in Ts])
    T = np.array(T).copy()
    a, b, c = V[T[:, 0]], V[T[:, 1]], V[T[:, 2]]
    N = np.cross(b - a, c - a)
    C = (a + b + c) / 3
    flip = np.zeros(len(T), bool)
    for i, p in enumerate(C):
        loc, n, _, _ = bvh.find_nearest(Vector(p))
        flip[i] = N[i] @ np.array(n[:]) < 0
    T[flip] = T[flip][:, ::-1]
    return T, int(flip.sum())
