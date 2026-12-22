"""The last let-out of a fitted garment (P258): no skin or polo stands through the finished cloth. fit.py uses pressed_out()."""
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree


def pressed_out(X, T, layers, clear=0.003, deep=0.035, spread=0.022, rounds=8):
    """The finished cloth (points X, outward faces T) let out where a layer under it stands through or almost touches it.
    Asked from the layer's side (layers: points and their normals), which finds a bulge that comes up between the cloth's own
    points. Only a wide, smooth push is added. -> the points, how many layer points stood out before and after."""
    X, first, left = X.copy(), None, 0
    Q = np.concatenate([q for q, _ in layers])
    N = np.concatenate([n for _, n in layers])
    lo, hi = X.min(0) - 0.05, X.max(0) + 0.05
    ok = ((Q > lo) & (Q < hi)).all(1)
    Q, N = Q[ok], N[ok]
    look = np.arange(len(Q))
    for r in range(rounds + 1):
        bvh = BVHTree.FromPolygons(X.tolist(), T.tolist())
        at, need = [], []
        for i in look:
            q, n = Vector(Q[i]), Vector(N[i])
            loc, m, _, d = bvh.ray_cast(q + n * 1e-5, n, 0.08)
            if loc is not None:
                if d < clear and m.dot(n) > 0.3:
                    at.append(i)
                    need.append(clear + 0.001 - d)
                continue
            loc, m, _, d = bvh.ray_cast(q, -n, deep)
            if loc is not None and m.dot(n) > 0.3:
                at.append(i)
                need.append(clear + 0.001 + d)
                left += r == rounds
        if first is None:
            first = sum(x > clear + 0.001 for x in need)
        if r == rounds or not at:
            break
        at, need = np.array(at), np.array(need)
        tree = KDTree(len(at))
        for k, i in enumerate(at):
            tree.insert(Q[i], k)
        tree.balance()
        for v in range(len(X)):
            found = tree.find_range(Vector(X[v]), 3 * spread)
            if found:
                k = np.array([f[1] for f in found])
                w = np.exp(-np.array([f[2] for f in found]) ** 2 / (2 * spread ** 2))
                X[v] += (w * need[k]) @ N[at[k]] / max(w.sum(), 1.0)
    return X, first, left
