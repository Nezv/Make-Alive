"""S127 M1: assemble one laced combat boot (all parts, one mesh, four material slots) in rig/world space (inside Blender)."""
import math

import bpy
import numpy as np

import bootgeo as G
import kit
import lastfit

MATS = ("MI_BootLeather", "MI_BootRubber", "MI_Hardware", "MI_BootLace")
COLORS = ((0.075, 0.048, 0.030), (0.012, 0.012, 0.013), (0.62, 0.60, 0.56), (0.20, 0.17, 0.12))
ROUGH = (0.55, 0.85, 0.35, 0.9)
METAL = (0.0, 0.0, 1.0, 0.0)


def components(F, n):
    parent = list(range(n))

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x
    for f in F:
        for v in f[1:]:
            a, b = find(f[0]), find(v)
            if a != b:
                parent[b] = a
    return np.array([find(f[0]) for f in F])


def face_normals(V, F):
    N, C, A = [], [], []
    for f in F:
        p = V[f]
        n = np.zeros(3)
        for i in range(1, len(f) - 1):
            n += np.cross(p[i] - p[0], p[i + 1] - p[0])
        a = np.linalg.norm(n)
        N.append(n / max(a, 1e-12))
        C.append(p.mean(0))
        A.append(a)
    return np.array(N), np.array(C), np.array(A)


def orient(part, L):
    V, F = part.V, part.F
    Nn, Cc, Aa = face_normals(V, F)
    if part.orient == "surface":
        ref = L.normal_at(Cc)
        vote = np.sum(Aa * np.einsum("ij,ij->i", Nn, ref))
        if vote < 0:
            part.F = [f[::-1] for f in F]
    else:  # closed small solids: each component faces away from its own centre
        comp = components(F, len(V))
        out = []
        for c in np.unique(comp):
            idx = np.nonzero(comp == c)[0]
            cen = np.average(Cc[idx], axis=0, weights=Aa[idx])
            vote = np.sum(Aa[idx] * np.einsum("ij,ij->i", Nn[idx], Cc[idx] - cen))
            for i in idx:
                out.append((i, F[i][::-1] if vote < 0 else F[i]))
        out.sort()
        part.F = [f for _, f in out]


def uv_grid(P, R, C, closed):
    P = P.reshape(R, C, 3)
    Cn = C + (1 if closed else 0)
    U = np.zeros((R, Cn))
    for c in range(1, Cn):
        U[:, c] = U[:, c - 1] + np.linalg.norm(P[:, c % C] - P[:, (c - 1) % C], axis=1)
    Vv = np.zeros((R, C))
    for r in range(1, R):
        Vv[r] = Vv[r - 1] + np.linalg.norm(P[r] - P[r - 1], axis=1)
    return U, Vv


def corner_uvs(part):
    """UV0, metres / TILE: arclength on grid parts, a plain per-face projection elsewhere."""
    V, F = part.V, part.F
    out = np.zeros((sum(len(f) for f in F), 2))
    pos = 0
    nrm, cen, _ = face_normals(V, F)
    grid = getattr(part, "uvgrid", None)
    ng = 0
    if grid:
        R, C, closed = grid
        U, Vv = uv_grid(V[:R * C], R, C, closed)
        ng = (R - 1) * (C if closed else C - 1)
    for i, f in enumerate(F):
        if grid and i < ng:
            C_ = grid[1]
            r, c = divmod(i, C_ if grid[2] else C_ - 1)
            cs = [(r, c), (r, c + 1), (r + 1, c + 1), (r + 1, c)]
            for rr, cc in cs:
                u = U[rr, cc]
                out[pos] = (u / G.TILE, Vv[rr, cc % C_] / G.TILE)
                pos += 1
        else:
            n = np.abs(nrm[i])
            ax = int(np.argmax(n))
            keep = [a for a in range(3) if a != ax]
            for vi in f:
                out[pos] = (V[vi][keep[0]] / G.TILE, V[vi][keep[1]] / G.TILE)
                pos += 1
    return out


def build_parts(L, hi=False):
    k = 2 if hi else 1
    up = G.upper(L, J=36 * k, N=24 * k)
    up.uvgrid = (up.meta["J"], up.meta["N"], True)
    parts = [up]
    parts.append(G.heel_counter(L, up))
    lace = G.lacing(L, up)
    for g in (1, -1):
        parts.append(G.eyestay(L, lace, g, rows=24 * k))
    parts.append(G.tongue(L, lace, rows=17 * k))
    parts.extend(G.hardware_and_laces(L, lace))
    sol = G.sole(L, n_gap=26 * k)
    Vu = up.V
    up.drop = [all(Vu[i, 2] < G.zt_sole(Vu[i, 0]) - 0.0004 for i in f) for f in up.F]
    parts.append(sol)
    parts.append(G.lugs(L, sol))
    for p in parts:
        if p.grid and not hasattr(p, "uvgrid"):
            p.uvgrid = p.grid
    return parts, lace


def arrays(L, mirror=False, hi=False, parts=None):
    """All parts of one boot as flat arrays in rig space: V, faces, material per face, UV0 per corner, stitch pairs."""
    if parts is None:
        parts, _ = build_parts(L, hi)
    fr = L.m["frame"]
    Vs, Fs, Ms, UVs, stitch = [], [], [], [], []
    off = 0
    for p in parts:
        orient(p, L)
        uv = corner_uvs(p)
        if hasattr(p, "drop"):  # faces that lie inside the sole
            keep, ci, rows = [], 0, []
            for f, dr in zip(p.F, p.drop):
                if not dr:
                    keep.append(f)
                    rows.append(uv[ci:ci + len(f)])
                ci += len(f)
            p.F, uv = keep, np.vstack(rows)
        W = fr.to_world(p.V)
        if mirror:
            W = W * np.array([-1, 1, 1])
        F = [f[::-1] for f in p.F] if mirror else p.F
        Vs.append(W)
        Fs.extend([[i + off for i in f] for f in F])
        Ms.extend([p.mat] * len(F))
        if mirror:  # reversing a face's winding also reverses its corner order: reverse the UVs the same way
            ci, rev = 0, []
            for f in p.F:
                rev.append(uv[ci:ci + len(f)][::-1])
                ci += len(f)
            uv = np.vstack(rev)
        UVs.append(uv)
        stitch.extend([(a + off, b + off) for a, b in p.stitch])
        off += len(p.V)
    return np.vstack(Vs), Fs, Ms, np.vstack(UVs), stitch


def concat(items):
    V, F, M, UV, S = [], [], [], [], []
    off = 0
    for v, f, m, uv, st in items:
        V.append(v)
        F.extend([[i + off for i in fa] for fa in f])
        M.extend(m)
        UV.append(uv)
        S.extend([(a + off, b + off) for a, b in st])
        off += len(v)
    V = np.vstack(V)
    used = np.zeros(len(V), bool)
    for fa in F:
        used[fa] = True
    remap = -np.ones(len(V), int)
    remap[used] = np.arange(int(used.sum()))
    F = [[int(remap[i]) for i in fa] for fa in F]
    S = [(int(remap[a]), int(remap[b])) for a, b in S if used[a] and used[b]]
    return V[used], F, M, np.vstack(UV), S


def to_object(name, V, F, M, UV):
    ob = kit.mesh_from(name, V, F, uv=UV, smooth=False)
    me = ob.data
    for i, c in enumerate(COLORS):
        me.materials.append(kit.make_mat(MATS[i], c, ROUGH[i], METAL[i]))
    for i, pl in enumerate(me.polygons):
        pl.material_index = M[i]
    return ob


def assemble(name, L, mirror=False, hi=False, parts=None):
    V, F, M, UV, S = arrays(L, mirror, hi, parts)
    return to_object(name, V, F, M, UV), S


def shade(ob, angle=38):
    """Smooth shading with a crease angle (auto smooth by angle)."""
    me = ob.data
    for p in me.polygons:
        p.use_smooth = True
    try:
        bpy.context.view_layer.objects.active = ob
        for o in bpy.data.objects:
            o.select_set(o is ob)
        bpy.ops.object.shade_smooth_by_angle(angle=math.radians(angle))
    except Exception as e:  # pragma: no cover
        print("shade_smooth_by_angle failed", e)
