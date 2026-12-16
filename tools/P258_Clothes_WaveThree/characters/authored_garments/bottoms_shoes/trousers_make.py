"""P163 / S127-M2: the work/cargo trousers and the fitted leggings for one sex, end to end (inside Blender, after trousers_build.py and xpbd.py).

  blender -b --python tools/P258_Clothes_WaveThree/characters/authored_garments/bottoms_shoes/trousers_make.py -- <F|M> <cargo|leggings> [px] [--nobake]

In : models/s127/<sex>_<name>4_in.npz + _res.npz (the draped pattern, see trousers_build.py)
Out: assets/garments/wave3/{cargo_trousers,leggings_skirt}/ <name>_<sex>_master.blend, SKM_<name>_<sex>_LOD0..3.fbx, T_<name>_<sex>_{N,AO,Wear}.png, <name>_<sex>_report.json

Generated from lower/jeans_make.py (read only) and then edited: the same welding, atlas, weights, attributes, bakes and LODs; the cargo
version adds bellows pockets with flaps (cargo_pockets), the leggings none of the hardware.

LOD0 is the pattern's own triangulation (the solver's first mesh, welded along the seams) moved to where the refined drape put the same
points, so every pattern panel keeps clean fabric UVs; the folds finer than that live in the baked normal map. The belt, its loops, the
buckle and the rivets are built by jeansgeo.py on the draped waistband.
"""
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
LOWER = os.path.join(HERE, "..", "lower")
sys.path.insert(0, HERE)
sys.path.insert(0, LOWER)
GAR = os.path.join(HERE, "..", "..", "garments")
sys.path.insert(0, GAR)
import bmesh
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

import bootbuild as BB
import jeansgeo as JG
import kit
import pipeline as PL

A = kit.args()
SEX = A[0]
NAME = A[1]                       # cargo | leggings
CARGO = NAME == "cargo"
PX = int(next((a for a in A[2:] if a.isdigit()), 2048))
BAKE = "--nobake" not in A
OUT = os.path.join(kit.OUT_ASSETS, "cargo_trousers" if CARGO else "leggings_skirt")
PAT = NAME + "4"
WORK = os.path.join(kit.ROOT, "models", "s127")
os.makedirs(OUT, exist_ok=True)
LOD_TOTAL = [None, 4500, 2000, 800] if CARGO else [None, 3000, 1400, 600]
EXTRAS_SHARE = [None, 0.30, 0.30, 0.30] if CARGO else [None, 0.0, 0.0, 0.0]
UV1_SCALE = 0.80
TILE = 0.14
DENIM = (0.30, 0.255, 0.165) if CARGO else (0.030, 0.030, 0.033)      # khaki twill / matte black jersey
LEATHER, METAL = (0.085, 0.055, 0.035), (0.62, 0.62, 0.64)
MAT_NAME = "MI_CargoTwill" if CARGO else "MI_Leggings"


# ----------------------------------------------------------------------------------------------------------------- weld
def weld(V, F, UV, seam):
    n = len(V)
    parent = np.arange(n)

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x
    for i, j in seam:
        a, b = find(i), find(j)
        if a != b:
            parent[b] = a
    roots = np.array([find(i) for i in range(n)])
    uniq, inv = np.unique(roots, return_inverse=True)
    W = np.zeros((len(uniq), 3))
    cnt = np.bincount(inv)
    for k in range(3):
        W[:, k] = np.bincount(inv, weights=V[:, k]) / cnt
    F2 = inv[F]
    keep = (F2[:, 0] != F2[:, 1]) & (F2[:, 1] != F2[:, 2]) & (F2[:, 0] != F2[:, 2])
    return W, F2[keep], UV[F][keep], keep


def pack_atlas(face_uv, comp):
    """Shelf-pack each panel's flat bounding box into the unit square (one common scale), as the wave 2 finisher does."""
    ids = np.unique(comp)
    boxes = {c: (face_uv[comp == c].reshape(-1, 2).min(0), face_uv[comp == c].reshape(-1, 2).max(0)) for c in ids}
    sizes = {c: (b[1] - b[0]) for c, b in boxes.items()}
    area = sum(s[0] * s[1] for s in sizes.values())
    scale = 0.86 / np.sqrt(area * 1.25)
    for _ in range(40):
        x = y = rowh = 0.0
        pos, ok = {}, True
        for c in sorted(ids, key=lambda c: -sizes[c][1]):
            w, h = sizes[c] * scale
            if x + w > 0.98:
                x, y, rowh = 0.0, y + rowh + 0.01, 0.0
            pos[c] = (x, y)
            x += w + 0.01
            rowh = max(rowh, h)
            if y + h > 0.98:
                ok = False
        if ok:
            break
        scale *= 0.93
    out = np.zeros_like(face_uv)
    where = {}
    for c in ids:
        m = comp == c
        out[m] = (face_uv[m] - boxes[c][0]) * scale + np.array(pos[c]) + 0.005
        where[c] = (boxes[c][0], scale, np.array(pos[c]) + 0.005)
    return out, where


# ------------------------------------------------------------------------------------------------------- mesh helpers
def corner_array(Fl, UVl):
    return np.array([c for f in UVl for c in f], float)


def box_uv(V, F, tile):
    UV = []
    for f in F:
        P = V[f]
        n = np.cross(P[1] - P[0], P[2] - P[0]) if len(f) >= 3 else np.zeros(3)
        ax = int(np.argmax(np.abs(n)))
        a, b = [i for i in range(3) if i != ax]
        UV.append([(p[a] / tile, p[b] / tile) for p in P])
    return UV


def orient_closed(V, F):
    """Flip each connected closed shell outward (positive signed volume)."""
    parent = list(range(len(V)))

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x
    for f in F:
        for a in f[1:]:
            parent[find(a)] = find(f[0])
    vol = {}
    for fi, f in enumerate(F):
        r = find(f[0])
        for k in range(1, len(f) - 1):
            vol[r] = vol.get(r, 0.0) + np.dot(V[f[0]], np.cross(V[f[k]], V[f[k + 1]])) / 6.0
    return [f[::-1] if vol[find(f[0])] < 0 else f for f in F], [vol[find(f[0])] < 0 for f in F]


def flip_uv(F, UV, flags):
    return [uv[::-1] if fl else uv for uv, fl in zip(UV, flags)]


class Parts:
    """Growing set of faces with materials and corner UV0 (for the belt, loops, buckle, rivets)."""

    def __init__(self):
        self.V, self.F, self.M, self.UV, self.n = [], [], [], [], 0

    def add(self, V, F, mat, UV, orient=True):
        V = np.asarray(V, float)
        if orient:
            F, fl = orient_closed(V, F)
            UV = flip_uv(F, UV, fl)
        self.V.append(V)
        self.F += [[i + self.n for i in f] for f in F]
        self.M += [mat] * len(F)
        self.UV += UV
        self.n += len(V)

    def arrays(self):
        return np.vstack(self.V), self.F, self.M, self.UV


def make_object(name, V, F, M, UV0, UV1=None):
    ob = kit.mesh_from(name, V, F, uv=corner_array(F, UV0), smooth=True)
    me = ob.data
    if UV1 is not None:
        lay = me.uv_layers.new(name="UV1")
        lay.data.foreach_set("uv", np.asarray(UV1, float).ravel())
    for c, n, r, m in ((DENIM, MAT_NAME, 0.9 if CARGO else 0.72, 0.0), (METAL, "MI_Hardware", 0.35, 1.0), (LEATHER, "MI_BeltLeather", 0.55, 0.0)):
        me.materials.append(kit.make_mat(n, c, r, m))
    for p, mi in zip(me.polygons, M):
        p.material_index = mi
    return ob


# ----------------------------------------------------------------------------------------------------------- attributes
def set_attrs(ob, crotch):
    P = np.array([v.co[:] for v in ob.data.vertices])
    z, x = P[:, 2], P[:, 0]
    hem = np.clip((0.30 - z) / 0.20, 0, 1) ** 1.4 * (z < 0.30)
    knee_z = 0.51
    knee = np.exp(-((z - knee_z) / 0.05) ** 2)
    left = np.clip(0.5 + x / 0.04, 0, 1)
    legs = np.clip((crotch + 0.02 - z) / 0.10, 0, 1)
    pelvis = np.clip((z - (crotch - 0.10)) / 0.12, 0, 1)
    wear = ob.data.color_attributes.new("wear", 'FLOAT_COLOR', 'POINT')
    wear.data.foreach_set("color", np.column_stack([np.zeros(len(P)), hem, knee * (z < crotch), np.ones(len(P))]).ravel())
    tz = ob.data.color_attributes.new("TearZone", 'FLOAT_COLOR', 'POINT')
    tz.data.foreach_set("color", np.column_stack([legs * left, legs * (1 - left), pelvis, np.maximum(hem, 0.7 * knee * (z < crotch))]).ravel())


# ----------------------------------------------------------------------------------------------------------------- main
def push_out_of_boots(X, F, margin=0.007, reach=0.02, iters=16):
    """The sparse drape collision can leave a lace loop through the denim: lift the violating points off the boots'
    LOD0 surface, then spread the lift over the neighbouring cloth so the hem stays smooth."""
    import bmesh
    import scipy.sparse as sp
    from mathutils.bvhtree import BVHTree
    trees, bms = [], []
    for folder in ("boots", "sneakers"):       # the trousers must clear both pairs of footwear
        path = os.path.join(kit.OUT_ASSETS, folder, f"{folder}_{SEX}_master.blend")
        with bpy.data.libraries.load(path) as (src, dst):
            dst.meshes = [n for n in src.meshes if n == f"SKM_{folder}_{SEX}_LOD0"]
        bm = bmesh.new(); bm.from_mesh(dst.meshes[0]); bmesh.ops.triangulate(bm, faces=bm.faces[:])
        trees.append(BVHTree.FromBMesh(bm)); bms.append(bm)
    n = len(X); D = np.zeros((n, 3)); hit = np.zeros(n, bool)
    for i, x in enumerate(X):
        if x[2] > 0.26:
            continue
        p = np.array(x, float)
        for _pass in range(5):                 # out of one pair may land inside the other: repeat until clear of both
            moved = False
            for tree in trees:
                loc, nor, _fi, dist = tree.find_nearest(Vector(p.tolist()), reach)
                if loc is not None and (Vector(p.tolist()) - loc).dot(nor) < margin:
                    p = np.array(loc + nor * margin); moved = True
            if not moved:
                break
        if np.linalg.norm(p - x) > 1e-9:
            D[i] = p - x; hit[i] = True
    F = np.asarray([f[:3] for f in F]); e = np.vstack([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]])
    A = sp.coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), shape=(n, n)).tocsr(); A = ((A + A.T) > 0).astype(float)
    deg = np.maximum(np.asarray(A.sum(1)).ravel(), 1)[:, None]
    D0 = D.copy()
    for _ in range(iters):
        D = A @ D / deg
        D[hit] = np.maximum(D[hit] * 0 + D0[hit], 0) if False else D0[hit]
    X2 = X + D
    fixed = 0
    for i, x in enumerate(X2):                 # last pass after the spreading: nothing may stay inside either shoe
        if x[2] > 0.26:
            continue
        p = np.array(x, float)
        for _pass in range(6):
            moved = False
            for tree in trees:
                loc, nor, _fi, dist = tree.find_nearest(Vector(p.tolist()), 0.05)
                if loc is not None and (Vector(p.tolist()) - loc).dot(nor) < 0.004:
                    p = np.array(loc + nor * 0.004); moved = True
            if not moved:
                break
        if np.linalg.norm(p - x) > 1e-9:
            X2[i] = p; fixed += 1
    [b.free() for b in bms]; kit.log("cloth lifted off the footwear:", int(hit.sum()), "points; final clamp", fixed)
    return X2


def tidy_ankle(W, F, z_hi=0.30, z_lo=0.16, iters=80):
    """The drape leaves the cuff crumpled where it meets the shoe: Taubin-smooth the welded cloth, ever harder towards the
    hem, then lift it off both pairs of footwear again (the smoothing may sink it)."""
    import scipy.sparse as sp
    n = len(W)
    e = np.vstack([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]])
    A = sp.coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), shape=(n, n)).tocsr(); A = ((A + A.T) > 0).astype(float)
    deg = np.maximum(np.asarray(A.sum(1)).ravel(), 1)[:, None]
    t = np.clip((z_hi - W[:, 2]) / (z_hi - z_lo), 0, 1)
    w = (t * t * (3 - 2 * t))[:, None]
    X = W.copy()
    for k in range(iters):
        for lam in (0.55, -0.58):
            X = X + w * lam * (A @ X / deg - X)
        if k % 20 == 19:
            X = push_out_of_boots(X, F)
    return push_out_of_boots(X, F)


def tuck_into_shoes(W, F, inside=0.0035, iters=3):
    """Leggings are tucked into the footwear: everything below the collars must lie inside both the boots' and the sneakers' surface
    (a few mm in), or the knit shows through the leather. Pull the ankle vertices in, smooth lightly, pull again."""
    import bmesh
    import scipy.sparse as sp
    from mathutils.bvhtree import BVHTree
    trees = []
    for folder in ("boots", "sneakers"):
        path = os.path.join(kit.OUT_ASSETS, folder, f"{folder}_{SEX}_master.blend")
        with bpy.data.libraries.load(path) as (src, dst):
            dst.meshes = [n for n in src.meshes if n == f"SKM_{folder}_{SEX}_LOD0"]
        bm = bmesh.new(); bm.from_mesh(dst.meshes[0]); bmesh.ops.triangulate(bm, faces=bm.faces[:])
        trees.append((BVHTree.FromBMesh(bm), max(v.co.z for v in bm.verts) - 0.012)); bm.free()
    n = len(W)
    e = np.vstack([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]])
    A = sp.coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), shape=(n, n)).tocsr(); A = ((A + A.T) > 0).astype(float)
    deg = np.maximum(np.asarray(A.sum(1)).ravel(), 1)[:, None]

    def pull(X):
        moved = 0
        for i, x in enumerate(X):
            if x[2] > 0.20 or x[2] < 0.025:
                continue
            p = np.array(x, float)
            for _ in range(4):
                changed = False
                for tree, zc in trees:
                    if p[2] > zc:
                        continue
                    loc, nor, _fi, dist = tree.find_nearest(Vector(p.tolist()), 0.04)
                    if loc is not None and (Vector(p.tolist()) - loc).dot(nor) > -inside:
                        p = np.array(loc - nor * inside); changed = True
                if not changed:
                    break
            if np.linalg.norm(p - x) > 1e-9:
                X[i] = p; moved += 1
        return moved
    X = W.copy()
    for k in range(iters):
        m = pull(X)
        t = np.clip((0.22 - X[:, 2]) / 0.06, 0, 1)[:, None]
        for lam in (0.5, -0.53):
            X = X + t * lam * (A @ X / deg - X)
        kit.log("tuck pass", k, "moved", m)
    pull(X)
    return X


# --------------------------------------------------------------------------------------------------- cargo pockets
def _ss(a, b, x):
    t = min(max((x - a) / (b - a), 0.0), 1.0)
    return t * t * (3 - 2 * t)


def _closed(Vo, Vi):
    """A closed shell from an outer and an inner grid (J,N,3) of the same layout: faces (quads) wound consistently."""
    J, N, _ = Vo.shape
    V = np.concatenate([Vo.reshape(-1, 3), Vi.reshape(-1, 3)])
    o = lambda j, k: j * N + k
    i_ = lambda j, k: J * N + j * N + k
    F = []
    for j in range(J - 1):
        for k in range(N - 1):
            F.append([o(j, k), o(j, k + 1), o(j + 1, k + 1), o(j + 1, k)])
            F.append([i_(j + 1, k), i_(j + 1, k + 1), i_(j, k + 1), i_(j, k)])
    for k in range(N - 1):
        F.append([o(0, k + 1), o(0, k), i_(0, k), i_(0, k + 1)])
        F.append([o(J - 1, k), o(J - 1, k + 1), i_(J - 1, k + 1), i_(J - 1, k)])
    for j in range(J - 1):
        F.append([o(j, 0), o(j + 1, 0), i_(j + 1, 0), i_(j, 0)])
        F.append([o(j + 1, N - 1), o(j, N - 1), i_(j, N - 1), i_(j + 1, N - 1)])
    return V, F


def cargo_pockets(ex, Wb, Fb, cx, cy, knee_z, seam_pts):
    """A bellows cargo pocket with a pointed flap and a button on each thigh, built on the draped cloth's outer surface."""
    bvh = BVHTree.FromPolygons([tuple(v) for v in Wb], [tuple(f) for f in Fb])
    W, H = 0.150, 0.168
    z0 = knee_z + 0.080                      # the pocket's bottom edge, a hand above the knee
    z1 = z0 + H
    D0 = 0.027                               # how far the face stands off the cloth at the middle
    UU = [-1, -0.94, -0.88, -0.78, -0.4, 0.0, 0.4, 0.78, 0.88, 0.94, 1]
    VV = [0.0, 0.05, 0.10, 0.19, 0.5, 0.8, 1.0]
    FU = {1.0: 0.0, 0.94: 0.52, 0.88: 0.36, 0.78: 1.0}       # a gusset: rises, tucks in, then the face

    def fu(a):
        a = abs(a)
        if a >= 1.0:
            return 0.0
        pts = [(0.0, 1.0), (0.78, 1.0), (0.88, 0.36), (0.94, 0.52), (1.0, 0.0)]
        for (x0, y0), (x1, y1) in zip(pts[:-1], pts[1:]):
            if a <= x1:
                return y0 + (y1 - y0) * (a - x0) / (x1 - x0)
        return 0.0

    def fv(b):
        pts = [(0.0, 0.0), (0.05, 0.52), (0.10, 0.36), (0.19, 1.0), (1.0, 1.0)]
        for (x0, y0), (x1, y1) in zip(pts[:-1], pts[1:]):
            if b <= x1:
                return y0 + (y1 - y0) * (b - x0) / (x1 - x0)
        return 1.0

    def depth(uu, vv):                       # the face's offset from the cloth (m)
        return D0 * (0.80 + 0.20 * (1 - vv)) * min(fu(uu), fv(vv))

    placed = 0
    for side in (1, -1):
        th_c = math.radians(-35)             # set below from the side seam

        def axis(z):
            m = (np.abs(Wb[:, 2] - z) < 0.02) & (Wb[:, 0] * side > 0.01)
            return Wb[m, 0].mean(), Wb[m, 1].mean()

        def surf(th, z):
            ax, ay = axis(z)
            d = np.array([side * math.cos(th), math.sin(th), 0.0])
            o = Vector((ax, ay, z))
            hit = bvh.ray_cast(o, Vector(d.tolist()), 0.45)
            if hit[0] is None:
                return None
            n = np.array(hit[1][:])
            if n @ d < 0:
                n = -n
            return np.array(hit[0][:]), n / np.linalg.norm(n), (np.array(hit[0][:]) - np.array(o[:]))[:2].dot(d[:2])

        def grid(us, zs_, f_out, f_in):
            """us (N,) metres across (0 = the pocket's centre line), zs_ (J,N) heights; f_out/f_in -> offsets (J,N). Returns Vo, Vi."""
            J, N = zs_.shape
            Vo, Vi = np.zeros((J, N, 3)), np.zeros((J, N, 3))
            for j in range(J):
                for k in range(N):
                    r0 = surf(th_c, zs_[j, k])
                    if r0 is None:
                        return None
                    th = th_c + us[k] / max(r0[2], 0.05)
                    r = surf(th, zs_[j, k])
                    if r is None:
                        return None
                    Vo[j, k] = r[0] + r[1] * f_out[j, k]
                    Vi[j, k] = r[0] + r[1] * f_in[j, k]
            return Vo, Vi

        # the pocket sits in front of the side seam (its back edge just touching it), so the seam's crease never runs through it
        zm = 0.5 * (z0 + z1)
        sp = seam_pts[(seam_pts[:, 0] * side > 0.02) & (seam_pts[:, 2] > z0 - 0.06) & (seam_pts[:, 2] < z1 + 0.06)]
        ax_, ay_ = axis(zm)
        ths = np.arctan2(sp[:, 1] - ay_, side * (sp[:, 0] - ax_))
        ths = ths[np.abs(ths) < math.radians(55)]
        th_seam = float(np.median(ths)) if len(ths) else math.radians(-10)
        r_mid = surf(th_seam, zm)
        r_mid = r_mid[2] if r_mid is not None else 0.11
        th_c = th_seam - 0.02 - 0.5 * W / r_mid + 0.012
        kit.log("cargo pocket side", side, "seam at", round(math.degrees(th_seam), 1), "deg, pocket centre", round(math.degrees(th_c), 1), "deg, r", round(r_mid, 3))
        # the pocket body
        us = np.array(UU) * W / 2
        zs_ = np.tile(np.array([z0 + v * H for v in VV])[:, None], (1, len(UU)))
        fo = np.array([[0.0006 + depth(u, v) for u in UU] for v in VV])
        fi = np.full_like(fo, -0.0005)
        g = grid(us, zs_, fo, fi)
        if g is None:
            kit.log("cargo pocket: no surface on side", side)
            continue
        V, F = _closed(*g)
        ex.add(V, F, 0, box_uv(V, F, 0.14))
        # the flap: a little wider than the pocket, pointed, standing 1 cm above its top edge
        Wf = W + 0.012
        NF, JF = 9, 5
        uf = np.linspace(-1, 1, NF)
        z_top_f = z1 + 0.011
        zb = lambda a: z1 - 0.050 - 0.012 * (1 - abs(a))
        zsf = np.array([[z_top_f + (zb(a) - z_top_f) * j / (JF - 1) for a in uf] for j in range(JF)])
        pocket_u = lambda a: a * Wf / W          # the flap's column in the pocket's own -1..1
        def under(a, z):                         # the pocket face's depth below that point of the flap (0 above the pocket's top edge)
            s = _ss(z1 + 0.011, z1 - 0.004, z)
            return depth(min(abs(pocket_u(a)), 1.0), min((z - z0) / H, 1.0)) * s
        fi_f = np.array([[0.0004 + under(a, zsf[j, k]) for k, a in enumerate(uf)] for j in range(JF)])
        fo_f = fi_f + 0.0032
        g = grid(uf * Wf / 2, zsf, fo_f, fi_f)
        if g is None:
            continue
        V, F = _closed(*g)
        ex.add(V, F, 0, box_uv(V, F, 0.14))
        # the button, near the flap's point
        zc = float(zb(0.0)) + 0.017
        r0 = surf(th_c, zc)
        if r0 is not None:
            p0, n0 = r0[0] + r0[1] * (0.0004 + under(0, zc) + 0.0032), r0[1]
            t1 = np.cross(n0, [0, 0, 1.0]); t1 /= np.linalg.norm(t1)
            t2 = np.cross(n0, t1)
            ns = 8
            ro, ri, pts = [], [], []
            for k in range(ns):
                a = 2 * math.pi * k / ns
                ro.append(p0 + n0 * 0.0006 + (t1 * math.cos(a) + t2 * math.sin(a)) * 0.0072)
                ri.append(p0 + n0 * 0.0036 + (t1 * math.cos(a) + t2 * math.sin(a)) * 0.0060)
            Vb = np.array(ro + ri + [p0 + n0 * 0.0040, p0 + n0 * 0.0002])
            Fb_ = []
            for k in range(ns):
                k2 = (k + 1) % ns
                Fb_ += [[k, k2, ns + k2, ns + k], [ns + k, ns + k2, 2 * ns], [k2, k, 2 * ns + 1]]
            ex.add(Vb, Fb_, 1, box_uv(Vb, Fb_, 0.05))
        placed += 1
    return placed


def main():
    kit.log(NAME, SEX)
    bpy.ops.wm.open_mainfile(filepath=kit.RIGS[SEX])
    rig = next(o for o in bpy.data.objects if o.type == 'ARMATURE')
    sk = next(o for o in bpy.data.objects if o.type == 'MESH')
    res = np.load(os.path.join(WORK, f"{SEX}_{PAT}_res.npz"), allow_pickle=True)
    inp = np.load(os.path.join(WORK, f"{SEX}_{PAT}_in.npz"), allow_pickle=True)
    n0 = len(inp["V"])
    names = inp["panel_of"]
    res = {k: res[k] for k in res.files}
    # --- LOD0 cloth: the pattern's own triangles, at the refined drape's positions
    Wb, Fb, fuv, keep = weld(res["X"][:n0], inp["F"], inp["UV"], inp["seam"])
    if CARGO:
        Wb = tidy_ankle(Wb, Fb)
    else:
        Wb = tuck_into_shoes(Wb, Fb)
    face_name = names[inp["F"][keep][:, 0]]
    ids = {n: i for i, n in enumerate(sorted(set(face_name)))}
    comp = np.array([ids[n] for n in face_name])
    atlas, where = pack_atlas(fuv, comp)
    uv1_cloth = atlas * UV1_SCALE
    uv0_cloth = fuv / TILE
    kit.log("cloth base", len(Wb), "verts", len(Fb), "tris", "panels", list(ids))
    # waistband, waist axis, crotch
    band = np.isin(face_name, [n for n in ids if n.startswith(("fband", "bband"))])
    bandV = np.unique(Fb[band])
    z_top = float(Wb[bandV, 2].max())
    z_bot = float(np.percentile(Wb[bandV, 2], 3))
    cx, cy = float(Wb[bandV, 0].mean()), float(Wb[bandV, 1].mean())
    centre_line = Wb[(np.abs(Wb[:, 0]) < 0.012) & (Wb[:, 2] > 0.5)]
    crotch = float(centre_line[:, 2].min())
    kit.log("band z", z_bot, z_top, "axis", cx, cy, "crotch", crotch)
    # --- the cloth as an object (two UV layers)
    cloth = make_object(f"{NAME}_{SEX}_cloth", Wb, [list(f) for f in Fb], [0] * len(Fb),
                        [[tuple(c) for c in tri] for tri in uv0_cloth], UV1=uv1_cloth.reshape(-1, 2))
    bm = BVHTree.FromPolygons([tuple(v) for v in Wb], [tuple(f) for f in Fb])
    surf = JG.Surf(bm, cx, cy)
    # --- belt, loops, buckle, cargo pockets (the cargo trousers only)
    ex = Parts()
    placed = 0
    features = json.loads(str(inp["construction"]))
    z_mid = 0.5 * (z_top + z_bot) + 0.0005
    band_h = z_top - z_bot
    if CARGO:
        bw, bt = min(0.034, band_h - 0.004), 0.0036
        front_gap = math.radians(5.5)
        Vb, Fb_, UVb, info = JG.build_belt(surf, z_mid, bw, bt, 0, 72, front_gap, 0.095)
        ex.add(Vb, Fb_, 2, UVb)
        tail_th = info["ths"][info["tail_idx"][-1]] if len(info["tail_idx"]) else 0.7
        # loops
        peak = bt + 0.0016
        for deg in (34, 90, 150, 180, 210, 270, 326):
            th = math.radians(deg)
            lift = peak + (bt + 0.0004 if front_gap <= th <= tail_th + 0.03 else 0.0)
            Vl, Fl = JG.build_loop(surf, th, z_bot + 0.0015, z_top - 0.0015, 0.012, 0.0018, lift, 0)
            ex.add(Vl, Fl, 0, box_uv(Vl, Fl, 0.14))
        # keeper (leather) round belt and tail, just left of the buckle
        th_k = front_gap + math.radians(11)
        Vk, Fk = JG.build_loop(surf, th_k, z_mid - bw / 2 - 0.0012, z_mid + bw / 2 + 0.0012, 0.0085, 0.0018, bt * 2 + 0.0034, 0, off=0.0004)
        ex.add(Vk, Fk, 2, box_uv(Vk, Fk, 0.1))
        # buckle at the front centre
        k0 = info["centres"][0]
        th_b = 0.0
        d_f = surf.dir(th_b)
        r_b = surf.radius(th_b, z_mid) + 0.0008 + bt + 0.0034
        centre_b = np.array([cx + d_f[0] * r_b, cy + d_f[1] * r_b, z_mid])
        lat = np.array([math.cos(th_b), math.sin(th_b), 0.0])
        Vs, Fs = JG.build_buckle(centre_b, d_f, lat, 0, outer_w=0.054, outer_h=min(0.044, bw + 0.012))
        for v, f in zip(Vs, [None] * len(Vs)):
            pass
        off = 0
        for v in Vs:
            n = len(v)
            sel = [fa for fa in Fs if min(fa) >= off and max(fa) < off + n]
            loc = [[i - off for i in fa] for fa in sel]
            ex.add(v, loc, 1, box_uv(v, loc, 0.05))
            off += n
        names_s = np.array([str(n) for n in face_name])
        shared = np.intersect1d(np.unique(Fb[np.char.startswith(names_s, "front")]), np.unique(Fb[np.char.startswith(names_s, "back")]))
        placed = cargo_pockets(ex, Wb, Fb, cx, cy, float(rig.data.bones["calf_l"].head_local.z), Wb[shared])
        kit.log("cargo pockets built, loops 7 + keeper, belt stations 72")
    have_ex = bool(ex.V)
    extras = None
    if have_ex:
        EV, EF, EM, EUV0 = ex.arrays()
        extras = make_object(f"{NAME}_{SEX}_extras", EV, EF, EM, EUV0, UV1=np.zeros((sum(len(f) for f in EF), 2)))
        # UV1 of the extras: smart project, packed small into the free strip above the panels' atlas
        PL.uv1_smart(extras, margin=0.01)
        u1 = extras.data.uv_layers["UV1"]
        a = np.empty(len(u1.data) * 2, np.float32)
        u1.data.foreach_get("uv", a)
        a = a.reshape(-1, 2)
        mn, mx = a.min(0), a.max(0)
        s = 0.16 / max(mx[0] - mn[0], mx[1] - mn[1])
        a = (a - mn) * s + np.array([0.012, 0.826])
        u1.data.foreach_set("uv", a.ravel())
        BB.shade(extras, 55)
    for p in cloth.data.polygons:
        p.use_smooth = True
    # --- LOD0 object (cloth + extras joined), attributes, weights
    c0 = cloth.copy()
    c0.data = cloth.data.copy()
    bpy.context.scene.collection.objects.link(c0)
    if have_ex:
        e0 = extras.copy()
        e0.data = extras.data.copy()
        bpy.context.scene.collection.objects.link(e0)
        lod0 = kit.join([c0, e0], f"SKM_{NAME}_{SEX}_LOD0")
    else:
        lod0 = c0
        lod0.name = lod0.data.name = f"SKM_{NAME}_{SEX}_LOD0"
    set_attrs(lod0, crotch)
    kit.transfer_weights(sk, lod0)
    kit.limit_and_normalize(lod0)
    kit.log("LOD0 tris", kit.tri_count(lod0), "cloth", len(Fb), "extras", kit.tri_count(extras) if have_ex else 0)
    # --- the high master: the refined drape, solid, plus the same hard parts
    Vh, Fh, _uvh, _k = weld(res["X"], res["F"], res["UV"], res["seam"])
    high_c = kit.mesh_from(f"{NAME}_{SEX}_high_cloth", Vh, [list(f) for f in Fh], smooth=True)
    kit.only([high_c])
    if "--sheet" not in A:
        m = high_c.modifiers.new("solid", 'SOLIDIFY')
        m.thickness = 0.0018
        m.offset = 0.0
        bpy.ops.object.modifier_apply(modifier=m.name)
    if have_ex:
        e1 = extras.copy()
        e1.data = extras.data.copy()
        bpy.context.scene.collection.objects.link(e1)
        high = kit.join([high_c, e1], f"{NAME}_{SEX}_high")
    else:
        high = high_c
        high.name = high.data.name = f"{NAME}_{SEX}_high"
    kit.log("high tris", kit.tri_count(high))
    files = {}
    if BAKE:
        prefix = os.path.join(OUT, f"T_{NAME}_{SEX}")
        files = PL.bake_maps(high, lod0, PX, prefix, stitch_edges=None, extrusion=0.012, ray=0.05, ao_high=False)
        # the pattern's own detail (stitches, felled seams, pocket and hem ridges) into the normal map, cavity into the AO
        import construction
        feats = [f for f in features if f.get("kind") != "loop"]
        atl = {n: (where[i][0], where[i][1] * UV1_SCALE, where[i][2] * UV1_SCALE) for n, i in ids.items()}
        maps = construction.render(feats, lambda p: atl[p], PX)
        scale = next(iter(atl.values()))[1]
        rgba = construction.pack(maps, PX, 1000.0 / (scale * PX))[::-1].astype(np.float32) / 255.0
        nimg = bpy.data.images.load(files["N"])
        n_arr = PL.img_to_np(nimg).copy()
        denim_only = np.zeros(rgba.shape[:2], bool)
        dxy = (rgba[..., :2] - 0.5) * 2.0
        nn = n_arr[..., :3] * 2 - 1
        nn[..., :2] += dxy
        nn[..., 2] = np.sqrt(np.clip(1 - nn[..., 0] ** 2 - nn[..., 1] ** 2, 0.05, 1))
        nn /= np.linalg.norm(nn, axis=-1, keepdims=True)
        n_arr[..., :3] = nn * 0.5 + 0.5
        PL.save_np(n_arr, files["N"])
        aimg = bpy.data.images.load(files["AO"])
        ao = PL.img_to_np(aimg).copy()
        ao[..., :3] *= rgba[..., 3:4]
        PL.save_np(ao, files["AO"])
        PL.hook_textures(lod0, files)
        # keep the thread mask for the material (B of the detail, UV1 space) as an extra channel of the wear map
        w_img = bpy.data.images.load(files["Wear"])
        w = PL.img_to_np(w_img).copy()
        kit.log("baked", files)
    # --- LODs: the cloth and the hard parts are decimated apart, so a rivet is never welded into a seam
    lods = [lod0]
    for i in (1, 2, 3):
        tot = LOD_TOTAL[i]
        if have_ex:
            ex_t = max(int(tot * EXTRAS_SHARE[i]), 60)
            cl = PL.make_lod(cloth, f"cl{i}", tot - ex_t)
            ex_l = PL.make_lod(extras, f"ex{i}", ex_t)
            lod = kit.join([cl, ex_l], f"SKM_{NAME}_{SEX}_LOD{i}")
        else:
            lod = PL.make_lod(cloth, f"SKM_{NAME}_{SEX}_LOD{i}", tot)
        set_attrs(lod, crotch)
        kit.transfer_weights(sk, lod)
        kit.limit_and_normalize(lod)
        lods.append(lod)
    for o in lods:
        o.parent = rig
        o.matrix_parent_inverse = o.matrix_parent_inverse.__class__.Identity(4)
        if not any(md.type == 'ARMATURE' for md in o.modifiers):
            o.modifiers.new("rig", "ARMATURE").object = rig
    rep = {"sex": SEX, "px": PX, "lods": {}, "cargo_pockets": placed, "belt_loops": 7 if CARGO else 0, "keeper": 1 if CARGO else 0, "z_band": [z_bot, z_top], "crotch": crotch}
    for i, o in enumerate(lods):
        r = kit.mesh_report(o)
        r["groups"] = sorted(g.name for g in o.vertex_groups)
        r["materials"] = [mm.name for mm in o.data.materials]
        r["uv"] = [u.name for u in o.data.uv_layers]
        r["attributes"] = [a.name for a in o.data.color_attributes]
        rep["lods"][f"LOD{i}"] = r
        kit.log(f"LOD{i}", r["tris"], "tris")
    # cleanup scene to the master
    for o in list(bpy.data.objects):
        if o.type == 'MESH' and o not in lods and o is not sk:
            bpy.data.objects.remove(o)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, f"{NAME}_{SEX}_master.blend"), compress=True)
    PL.to_centimetres(rig, lods)
    for i, o in enumerate(lods):
        PL.export_fbx(rig, [o], os.path.join(OUT, f"SKM_{NAME}_{SEX}_LOD{i}.fbx"))
    json.dump(rep, open(os.path.join(OUT, f"{NAME}_{SEX}_report.json"), "w"), indent=1)
    kit.log("DONE", NAME, SEX)


if not os.environ.get("TM_NO_MAIN"):
    main()
