"""Background Blender: one garment fitted to the MetaHuman body and skinned to its rig (P258, Wave Four).

  P258_ITEM=<item> SEX=F|M blender -b --factory-startup --python fit.py      (through tools/night/turn.py)

Reads cache/lods.blend (LOD0-LOD3 and the grid the fit is worked out on), models/dice/her_rig.blend or models/dice_male/his_rig.blend, the wave 3 polo the
survivors wear under it (assets/garments/wave3/polo/polo_<S>_master.blend) and the New Game screen's ten melee poses
(work/gated/P258_fit/poses_<S>.npz, from poses.py). Writes work/gated/P258_fit/<item>_<S>.blend: the rig, her or his
skin, a stand-in neck and head, the polo, the grid, and <item>_<S>_LOD0..3 skinned to the rig in its rest pose (the bind pose of
SKM_MHC_Hero*_BodyMesh); and <item>_<S>_fit.json, what was done and how each pose came out.

How:
1. The garment is scaled and placed on the body: its chest round hers with the item's ease, resting on her shoulders,
   shifted front-back to where the least cloth is inside her trunk.
2. The body's arms are turned into the sleeves: each sleeve's centreline is found by cutting it from the cuff up, and
   the upper arm, then the forearm, is turned to lie along it (least squares over points down the bone).
3. In that pose a hood is stretched onto the head as a whole, and the cloth is let out until it is clear of the skin, the
   neck and head and the polo: the points that are too close ask to move out, and the whole cloth takes one field through
   those asks, far smoother than its folds, so the folds stay as they were made.
4. Weights come from the posed skin: a sleeve's cloth from its own arm only, the rest from the trunk, the neck and the
   head only, blended across the armhole. So a sleeve's underside never follows the chest, nor the chest's side the arm.
5. Under the arms (within pit_reach of the armpit, and at most pit_span from the seam's blend) the blend is then chosen
   per vertex from the ten poses: the share of arm and trunk that keeps the cloth out of the skin in all of them (an arm
   brought down or across does not drive its sleeve into the chest).
6. Each vertex is taken back to the rest pose through its own blend of bone matrices (inverse linear blend skinning):
   posed again as in step 2 the garment is the shape Tripo made; in other poses it moves as the skin under it does.
7. All of that is worked out on the grid (reduce.py: the outside alone, 20,000 triangles) and carried to LOD0-LOD3 as one
   smooth field.
"""
import json
import os
import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fitkit as fk  # noqa: E402
from items import CACHE, ITEM, NAME, ROOT  # noqa: E402
from part import part_fused  # noqa: E402
from press import pressed_out  # noqa: E402

SEX = os.environ.get('SEX', 'F')
RIG = ROOT / ('models/dice/her_rig.blend' if SEX == 'F' else 'models/dice_male/his_rig.blend')
POLO = ROOT / f'assets/garments/wave3/polo/polo_{SEX}_master.blend'
OUT = ROOT / 'work/gated/P258_fit'
OUT.mkdir(parents=True, exist_ok=True)
FIT = ITEM['fit']
CLEAR_BODY = FIT.get('clear_body', 0.010)    # m, cloth to skin in the fit pose
CLEAR_POLO = FIT.get('clear_polo', 0.007)    # m, cloth to the polo's outside
CLEAR_HEAD = FIT.get('clear_head', 0.008)    # m, a hood to the head and its hair
CLEAR_POSE = FIT.get('clear_pose', 0.004)    # m, cloth to skin wanted in every melee pose
LODS = 4
INFLUENCES = 6
ARM = ('upperarm', 'lowerarm', 'hand', 'thumb', 'index', 'middle', 'ring', 'pinky', 'wrist')
log = lambda *a: print('FIT', *a, flush=True)  # noqa: E731

# ---- the scene -----------------------------------------------------------------------------------------------------
bpy.ops.wm.open_mainfile(filepath=str(RIG))
skin = next(o for o in bpy.data.objects if o.type == 'MESH' and o.name.endswith('_skin'))
rig = bpy.data.objects['root']
assert rig.matrix_world == Matrix.Identity(4) and skin.matrix_world == Matrix.Identity(4)
for pb in rig.pose.bones:
    pb.rotation_mode = 'QUATERNION'
    pb.matrix_basis = Matrix.Identity(4)
bpy.context.view_layer.update()

with bpy.data.libraries.load(str(CACHE / 'lods.blend')) as (src, dst):
    dst.objects = [f'{NAME}_LOD{i}' for i in range(LODS)] + ['grid']
grid = dst.objects[-1]
lods = []
for o in dst.objects[:LODS]:
    bpy.context.scene.collection.objects.link(o)
    o.name = o.data.name = f'{NAME}_{SEX}_LOD{len(lods)}'
    lods.append(o)
with bpy.data.libraries.load(str(POLO)) as (src, dst):
    dst.objects = [f'polo_{SEX}_LOD0']
polo = dst.objects[0]
bpy.context.scene.collection.objects.link(polo)
polo.parent = rig
for m in polo.modifiers:
    if m.type == 'ARMATURE':
        m.object = rig


def tris_of(me):
    return np.array([p.vertices[:3] for p in me.polygons] + [(p.vertices[0], p.vertices[2], p.vertices[3]) for p in me.polygons if len(p.vertices) == 4])


def posed(obj):
    """The object's vertices as its armature leaves them (world frame), and its triangles."""
    dg = bpy.context.evaluated_depsgraph_get()
    ev = obj.evaluated_get(dg)
    me = ev.to_mesh()
    V = np.array([obj.matrix_world @ v.co for v in me.vertices])
    T = tris_of(me)
    ev.to_mesh_clear()
    return V, T


def bvh_of(V, T):
    return BVHTree.FromPolygons([tuple(v) for v in V], [tuple(t) for t in T])


def bary_at(V, T, fi, loc):
    a, b, c = (V[k] for k in T[fi])
    v0, v1, v2 = b - a, c - a, np.array(loc[:]) - a
    d00, d01, d11, d20, d21 = v0 @ v0, v0 @ v1, v1 @ v1, v2 @ v0, v2 @ v1
    den = max(d00 * d11 - d01 * d01, 1e-12)
    bv = (d11 * d20 - d01 * d21) / den
    bw = (d00 * d21 - d01 * d20) / den
    bary = np.clip([1 - bv - bw, bv, bw], 0, 1)
    return bary / max(bary.sum(), 1e-9)


# everything below is worked out on the grid (the garment's outside, light) and carried to the LODs at the end
V0 = np.array([v.co[:] for v in grid.data.vertices])
T0 = tris_of(grid.data)
E0 = np.array([e.vertices[:] for e in grid.data.edges])
nV = len(V0)
A_i = np.concatenate([E0[:, 0], E0[:, 1]])
A_j = np.concatenate([E0[:, 1], E0[:, 0]])
deg = np.bincount(A_i, minlength=nV).astype(float)


def smooth(X, n, keep=0.5):
    """n steps of neighbour averaging over the cloth's edges."""
    for _ in range(n):
        S = np.zeros_like(X)
        np.add.at(S, A_i, X[A_j])
        X = keep * X + (1 - keep) * S / np.maximum(deg, 1).reshape((-1,) + (1,) * (X.ndim - 1))
    return X


# ---- the sleeves in the garment's own frame ------------------------------------------------------------------------
rims = fk.rims(V0, T0)
nb = [[] for _ in range(nV)]
for a, b in E0:
    nb[a].append(b)
    nb[b].append(a)
sleeves = {}
for s in (1, -1):                      # +x is the wearer's left
    cand = [r for r in rims if r[1][0] * s > 0.12 and r[2] < 0.5]
    loop, c, per = max(cand, key=lambda r: abs(r[1][0]))
    C, R = fk.sleeve_line(V0, T0, c, fk.cuff_inward(V0, c))
    t, q, d = fk.polyline_param(C, V0)
    cand_v = (d < 1.7 * np.interp(t, np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(C, axis=0), axis=1))]), R)) & \
             (t < fk.polyline_param(C, C[-1:])[0][0] - 0.01)
    seen = np.zeros(nV, bool)          # grown from the cuff over the mesh through candidates only: the sleeve's own cloth
    stack = [int(v) for v in loop]
    seen[stack] = True
    while stack:
        v = stack.pop()
        for w in nb[v]:
            if not seen[w] and cand_v[w]:
                seen[w] = True
                stack.append(w)
    sleeves[s] = dict(cuff=c, rim=loop, line=C, radius=R, member=seen, along=t)
    log(f'sleeve {"L" if s > 0 else "R"}: cuff {np.round(c, 3)}, {len(C)} cuts to {np.round(C[-1], 3)}, '
        f'{seen.sum()} vertices, radius {R.min():.3f}-{R.max():.3f}')
sleeve_any = sleeves[1]['member'] | sleeves[-1]['member']
torso = ~sleeve_any

# ---- the body, and a neck and head for it ----------------------------------------------------------------------------
B = np.array([v.co[:] for v in skin.data.vertices])
BT = tris_of(skin.data)
groups = [g.name for g in skin.vertex_groups]
for n in ('neck_01', 'neck_02', 'head'):
    if n not in groups:
        groups.append(n)
gix = {n: i for i, n in enumerate(groups)}
Wb = np.zeros((len(B), len(groups)), np.float32)
for v in skin.data.vertices:
    for g in v.groups:
        Wb[v.index, g.group] = g.weight
Wb /= np.maximum(Wb.sum(1, keepdims=True), 1e-9)
side_of = {s: np.array([any(k in n for k in ARM) and n.endswith('_l' if s > 0 else '_r') for n in groups]) for s in (1, -1)}
arm_w = {s: Wb[:, side_of[s]].sum(1) for s in (1, -1)}
J = {b.name: np.array(b.head_local[:]) for b in rig.data.bones}
REST = {b.name: np.array(b.matrix_local) for b in rig.data.bones}
size = (J['neck_01'][2] - J['pelvis'][2]) / (1.431 - 0.928)          # against hers


def neck_tube():
    """The MetaHuman body ends at the neck's base (the neck is the head's mesh): a tube from that cut up to the head, so
    that collars and hoods have a neck to clear. Rings from the cut's own shape narrow to a neck's round, weighted from
    the cut's skin to neck_01, neck_02 and the head."""
    Vw, Tw, inv = fk.weld(B, BT, 1e-5)
    loop = max(fk.rims(Vw, Tw), key=lambda r: r[1][2])[0]
    Rm = Vw[loop]
    cy = J['neck_01'][1]
    ang = np.arctan2(Rm[:, 1] - cy, Rm[:, 0])
    o = np.argsort(ang)
    K = 36
    th = np.linspace(-np.pi, np.pi, K, endpoint=False)
    rim = np.stack([np.interp(th, ang[o], Rm[o, d], period=2 * np.pi) for d in range(3)], 1)
    first = np.array([np.nonzero(inv == loop[np.argmin(np.linalg.norm(Rm - p, axis=1))])[0][0] for p in rim])
    w_rim = Wb[first]
    r_n = 0.054 * size
    z_top = J['head'][2] + 0.03 * size
    z_c = rim[:, 2].max() + 0.01
    rings, wts = [], []
    keys = [(J['neck_01'][2], 'neck_01'), (J['neck_02'][2], 'neck_02'), (J['head'][2], 'head')]

    def bone_w(z):
        w = np.zeros(len(groups), np.float32)
        zs = [k[0] for k in keys]
        if z <= zs[0]:
            w[gix['neck_01']] = 1
        elif z >= zs[-1]:
            w[gix['head']] = 1
        else:
            i = int(np.searchsorted(zs, z)) - 1
            u = (z - zs[i]) / (zs[i + 1] - zs[i])
            w[gix[keys[i][1]]] = 1 - u
            w[gix[keys[i + 1][1]]] = u
        return w

    for j, t in enumerate(np.linspace(0, 1, 7)):
        sm = t * t * (3 - 2 * t)
        zz = (1 - sm) * rim[:, 2] + sm * z_c
        yc = np.interp(zz, [J['neck_01'][2], J['neck_02'][2]], [J['neck_01'][1], J['neck_02'][1]])
        circ = np.stack([r_n * np.cos(th), yc + r_n * np.sin(th), zz], 1)
        P_ = (1 - sm) * rim + sm * circ
        P_[:, 2] = zz
        rings.append(P_)
        wts.append(np.array([(1 - sm) * w_rim[k] + sm * bone_w(zz[k]) for k in range(K)]))
    for zz in np.linspace(z_c, z_top, 5)[1:]:
        yc = np.interp(zz, [J['neck_01'][2], J['neck_02'][2], J['head'][2]], [J['neck_01'][1], J['neck_02'][1], J['head'][1]])
        rings.append(np.stack([r_n * np.cos(th), yc + r_n * np.sin(th), np.full(K, zz)], 1))
        wts.append(np.array([bone_w(zz)] * K))
    X = np.vstack(rings)
    W = np.vstack(wts)
    T = []
    for j in range(len(rings) - 1):
        for k in range(K):
            a, b, c, d = j * K + k, j * K + (k + 1) % K, (j + 1) * K + (k + 1) % K, (j + 1) * K + k
            T += [(a, b, c), (a, c, d)]
    T = np.array(T)
    n = np.cross(X[T[0, 1]] - X[T[0, 0]], X[T[0, 2]] - X[T[0, 0]])
    if n @ (X[T[0, 0]] - np.array([0, cy, X[T[0, 0], 2]])) < 0:
        T = T[:, ::-1]
    return X, T, W / W.sum(1, keepdims=True)


X_n, T_n, W_n = neck_tube()
Bc = np.vstack([B, X_n])                      # the body to clear: skin and neck
BTc = np.vstack([BT, T_n + len(B)])
Wc = np.vstack([Wb, W_n])
nB = len(B)
# the head: an ellipsoid on the head bone (with room for hair), rest frame
HEAD_C = J['head'] + np.array([0.0, -0.012, 0.078]) * size
HEAD_AX = np.array([0.080, 0.100, 0.116]) * size + FIT.get('hair', 0.012)
log(f'neck tube: {len(X_n)} points to z {X_n[:, 2].max():.3f}; head centre {np.round(HEAD_C, 3)}, axes {np.round(HEAD_AX, 3)}')


def mats(Mpose):
    """Skinning matrices per group from the bones' pose matrices (armature space) {name: 4x4}."""
    A = np.zeros((len(groups), 4, 4))
    for gi, n in enumerate(groups):
        A[gi] = Mpose[n] @ np.linalg.inv(REST[n]) if n in REST else np.eye(4)
    return A


def lbs(X, W, A):
    M = np.einsum('vg,gij->vij', W, A[:, :3, :])
    return np.einsum('vij,vj->vi', M[:, :, :3], X) + M[:, :, 3]


def head_sd(P, A):
    """Signed distance (approximate: along the ray from the centre) of points P from the posed head, and its normal."""
    H = A[gix['head']]
    c = H[:3, :3] @ HEAD_C + H[:3, 3]
    q = (P - c) @ H[:3, :3]                   # into the head's rest axes
    f = np.linalg.norm(q / HEAD_AX, axis=1)
    r = np.linalg.norm(q, axis=1)
    sd = r - r / np.maximum(f, 1e-9)
    g = q / HEAD_AX ** 2
    n = g @ H[:3, :3].T
    return sd, n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)


def sd_body(P, Vb, bvh, A, reach=0.15):
    """Signed distance of points P from the posed body (skin, neck: bvh over Vb; head: ellipsoid), with the normal and
    the nearest skin face (-1 for the head or nothing near)."""
    sd = np.full(len(P), np.inf)
    nrm = np.zeros_like(P)
    face = np.full(len(P), -1)
    for i, p in enumerate(P):
        loc, n, fi, d = bvh.find_nearest(Vector(p), reach)
        if loc is not None:
            sd[i] = d if (Vector(p) - loc).dot(n) >= 0 else -d
            nrm[i] = n[:]
            face[i] = fi
    hs, hn = head_sd(P, A)
    use = hs < sd
    sd[use], nrm[use], face[use] = hs[use], hn[use], -1
    return sd, nrm, face


# ---- 1. scale and place ----------------------------------------------------------------------------------------------
armpit_g = min(sleeves[s]['line'][-1][2] for s in (1, -1))          # where the sleeve cuts end, garment frame
armpit_b = J['upperarm_l'][2] - FIT.get('armpit_drop', 0.08) * size  # the body's armpit height under the shoulder joint


def girth(P):
    """Half-width and half-depth of a torso band (robust percentiles)."""
    return (np.percentile(np.abs(P[:, 0]), 97), (np.percentile(P[:, 1], 98) - np.percentile(P[:, 1], 2)) / 2)


Gb = V0[torso & (V0[:, 2] > armpit_g - 0.06) & (V0[:, 2] < armpit_g)]
g_hw, g_hd = FIT.get('girth') or girth(Gb)     # given where the source's sleeves are fused to its sides that high up
bm_ = (B[:, 2] > armpit_b - 0.06) & (B[:, 2] < armpit_b) & (arm_w[1] < 0.3) & (arm_w[-1] < 0.3)
b_hw, b_hd = girth(B[bm_])
s0 = FIT.get('scale_' + SEX) or FIT['ease'] * (b_hw + b_hd) / (g_hw + g_hd)   # the chest's girth with the item's ease
band = (0.10 * size, 0.14 * size)       # the shoulders' top, a hand's width out from the neck
b_top = B[(np.abs(B[:, 0]) > band[0]) & (np.abs(B[:, 0]) < band[1]) & (np.abs(B[:, 1] - J['neck_01'][1]) < 0.06), 2].max()
A_rest = mats({n: REST[n] for n in REST})
bvh_rest = bvh_of(Bc, BTc)
body_arm = np.concatenate([np.maximum(arm_w[1], arm_w[-1]), np.zeros(len(X_n))])
probe = np.random.default_rng(1).choice(np.nonzero(torso)[0], min(2500, int(torso.sum())), replace=False)


def drop(sc):
    """The height at which the cloth, at scale sc, rests on the shoulders with CLEAR_BODY under it. A hooded item's hood
    rises in that band, so it is hung by its armpit instead: pit_below under the body's (FIT['pit_below'])."""
    if 'pit_below' in FIT:
        return armpit_b - FIT['pit_below'] * size + FIT.get('lift', 0.0) - armpit_g * sc
    gm = (np.abs(V0[:, 0]) * sc > band[0]) & (np.abs(V0[:, 0]) * sc < band[1]) & torso
    return b_top + CLEAR_BODY + FIT.get('lift', 0.0) - np.percentile(V0[gm, 2], 99) * sc


def cost(sc, dy):
    """Mean squared depth of the torso's cloth inside CLEAR_BODY of the trunk, and a little of its gap."""
    sd, _, face = sd_body(V0[probe] * sc + np.array([0.0, dy, drop(sc)]), Bc, bvh_rest, A_rest, 0.25)
    ok = (face >= 0) & np.isfinite(sd)
    ok[ok] = body_arm[BTc[face[ok]]].max(1) <= 0.3
    pen = np.maximum(0.0, CLEAR_BODY - sd[ok])
    gap = np.maximum(0.0, sd[ok] - CLEAR_BODY)
    return float((pen ** 2).mean() + 0.1 * (gap ** 2).mean()), float(np.percentile(pen, 99)), float(np.median(gap))


best = None
for sc in s0 * np.linspace(0.96, 1.06, 6):
    for dy in np.arange(-0.08, 0.081, 0.01):
        c = cost(sc, dy)
        if best is None or c[0] < best[0][0]:
            best = (c, sc, dy)
(_, pen99, gap50), scale, dy = best
T_fit = np.array([0.0, dy, drop(scale)])
log(f'girth garment {g_hw:.3f} x {g_hd:.3f}, body {b_hw:.3f} x {b_hd:.3f} under the arms: ease scale {s0:.3f}')
log(f'scale {scale:.3f}, move {np.round(T_fit, 3)}: trunk cloth 99th pct {pen99 * 1000:.0f} mm too deep, median gap '
    f'{gap50 * 1000:.0f} mm; garment armpit {armpit_g:.3f} -> {armpit_g * scale + T_fit[2]:.3f} (body {armpit_b:.3f})')


def place(P):
    return P * scale + T_fit


P = place(V0)


# ---- 2. the arms into the sleeves --------------------------------------------------------------------------------------
def aim(bone, target_dir):
    """Turn a pose bone (armature space) so the vector from its head to its child's head points along target_dir."""
    pb = rig.pose.bones[bone]
    child = {'upperarm': 'lowerarm', 'lowerarm': 'hand'}[bone[:-2]] + bone[-2:]
    rot = (rig.pose.bones[child].head - pb.head).rotation_difference(Vector(target_dir))
    pb.matrix = Matrix.Translation(pb.head) @ rot.to_matrix().to_4x4() @ Matrix.Translation(-pb.head) @ pb.matrix
    bpy.context.view_layer.update()


def along(C, start, length):
    """The point of polyline C (cuff first, extended past the cuff) at `length` from `start`, walking towards the cuff."""
    pts = np.vstack([C[0] - (C[1] - C[0]) / np.linalg.norm(C[1] - C[0]) * 0.4, C])[::-1]
    dist = np.linalg.norm(pts - start, axis=1)
    for i in range(int(np.argmin(dist)), len(pts) - 1):
        if dist[i + 1] >= length:
            a, b = pts[i], pts[i + 1]
            d_, f_ = b - a, a - start
            qa, qb, qc = d_ @ d_, 2 * f_ @ d_, f_ @ f_ - length ** 2
            u = (-qb + np.sqrt(max(qb * qb - 4 * qa * qc, 0))) / (2 * qa)
            return a + np.clip(u, 0, 1) * d_
    return pts[-1]


def to_line(X, C):
    """Distance of each point of X to polyline C."""
    A, AB = C[:-1], C[1:] - C[:-1]
    t = np.clip(np.einsum('nmk,mk->nm', X[:, None, :] - A[None], AB) / np.einsum('mk,mk->m', AB, AB)[None], 0, 1)
    return np.linalg.norm(X[:, None, :] - (A[None] + t[..., None] * AB[None]), axis=-1).min(1)


def around(d0, span=50.0, step=2.5):
    """Unit directions within span degrees of d0, on a grid."""
    d0 = d0 / np.linalg.norm(d0)
    u = np.cross(d0, [0.0, 0.0, 1.0]) if abs(d0[2]) < 0.9 else np.cross(d0, [1.0, 0.0, 0.0])
    u /= np.linalg.norm(u)
    v = np.cross(d0, u)
    a = np.tan(np.radians(np.arange(-span, span + 1e-6, step)))
    D = d0[None, None] + a[:, None, None] * u[None, None] + a[None, :, None] * v[None, None]
    D = D.reshape(-1, 3)
    return D / np.linalg.norm(D, axis=1, keepdims=True)


def on_line(start, length, d0, C, t0):
    """The direction from start, of a bone `length` long, whose points (from t0 of the way down it) lie nearest the
    sleeve's centreline C: the arm in the middle of its sleeve, wherever the sleeve bends or hangs."""
    D = around(d0)
    t = np.linspace(t0, 1.0, 8)
    X = start[None, None] + D[:, None] * (t[None, :, None] * length)
    cost = (to_line(X.reshape(-1, 3), C) ** 2).reshape(len(D), len(t)).mean(1)
    return D[int(np.argmin(cost))], float(np.sqrt(cost.min()))


for s, tag in ((1, 'l'), (-1, 'r')):
    S = np.array(rig.pose.bones[f'upperarm_{tag}'].head)
    C = np.vstack([place(sleeves[s]['line']), S])    # where the sleeve is one with the garment's side it runs to the joint
    out = C[0] - C[min(4, len(C) - 2)]
    Cx = np.vstack([C[0] + out / np.linalg.norm(out) * 0.4, C])
    L1 = (rig.pose.bones[f'lowerarm_{tag}'].head - rig.pose.bones[f'upperarm_{tag}'].head).length
    L2 = (rig.pose.bones[f'hand_{tag}'].head - rig.pose.bones[f'lowerarm_{tag}'].head).length
    # the upper arm, then the forearm, laid along the sleeve's centreline (least squares over points down each bone; the
    # shoulder joint itself may sit above a dropped sleeve, so the upper arm counts from a third of the way down)
    d1, e1 = on_line(S, L1, along(C, S, L1) - S, Cx, 0.35)
    aim(f'upperarm_{tag}', d1)
    En = np.array(rig.pose.bones[f'lowerarm_{tag}'].head)
    d2, e2 = on_line(En, L2, along(C, En, L2) - En, Cx, 0.1)
    aim(f'lowerarm_{tag}', d2)
    log(f'arm {tag}: upper arm {np.degrees(np.arcsin(-d1[2])):.0f} deg below level, {e1 * 1000:.0f} mm off the sleeve\'s '
        f'centre (rms), forearm {e2 * 1000:.0f} mm; wrist {np.round(np.array(rig.pose.bones[f"hand_{tag}"].head), 3)}, '
        f'cuff {np.round(place(sleeves[s]["cuff"][None])[0], 3)}')
POSE = {pb.name: np.array(pb.matrix) for pb in rig.pose.bones}
A_fit = mats(POSE)

# ---- 3. clear of the body and of the polo ------------------------------------------------------------------------------
Bf = lbs(Bc, Wc, A_fit)
Bp_blender, _ = posed(skin)
log(f'skinning check: numpy and Blender pose the skin {np.abs(Bf[:nB] - Bp_blender).max() * 1000:.2f} mm apart')
bvh_fit = bvh_of(Bf, BTc)
Qp, QTp = posed(polo)
QTp, n_flip = fk.outward(Qp, QTp, Bf[:nB], BT)
bvh_polo = bvh_of(Qp, QTp)
log(f'polo: {n_flip} of {len(QTp)} triangles turned to face out')


def hood_on(P):
    """The hood moved and stretched onto the head: Tripo's hood is smaller than a head with hair. One stretch per axis and
    one move for everything above the neck's base, coming in over 10 cm of neck, chosen so that the head has CLEAR_HEAD
    round it with the least change. No vertex moves on its own, so the hood keeps its shape."""
    z0 = J['neck_01'][2] + 0.01 * size
    w = fk.smoothstep(z0, z0 + 0.10 * size, P[:, 2])[:, None]
    up = P[P[:, 2] > z0 + 0.05 * size]
    o = np.array([0.0, (up[:, 1].min() + up[:, 1].max()) / 2, z0])
    test = np.random.default_rng(2).permutation(np.nonzero(w[:, 0] > 0.3)[0])[:3000]

    def moved(x, i=slice(None)):
        return P[i] + w[i] * ((P[i] - o) * (x[:3] - 1) + np.array([0.0, x[3], x[4]]))

    def cost(x):
        sd, _ = head_sd(moved(x, test), A_fit)
        return 4e3 * (np.maximum(0, CLEAR_HEAD - sd) ** 2).mean() + 0.02 * ((x[:3] - x[:3].mean()) ** 2).sum() \
            + 0.01 * ((x[:3] - 1) ** 2).sum() + 0.6 * (x[3:] ** 2).sum()

    x, step = np.array([1.05, 1.05, 1.05, 0.0, 0.0]), np.array([0.08, 0.08, 0.08, 0.03, 0.03])
    best = cost(x)
    while step.max() > 0.002:
        better = False
        for k in range(5):
            for d in (step[k], -step[k]):
                y = x.copy()
                y[k] += d
                c = cost(y)
                if c < best:
                    x, best, better = y, c, True
        if not better:
            step = step / 2
    sd, _ = head_sd(moved(x), A_fit)
    log(f'hood: stretched {np.round(x[:3], 3)}, moved {np.round(x[3:] * 1000)} mm (y, z); {(sd < 0).sum()} vertices still in the head')
    return moved(x)


def let_out(need, w, lam=1.0, w0=0.003, iters=900):
    """A smooth displacement field drawn towards `need` where w is large, dying away over about sqrt(lam / w0) edges
    elsewhere (Jacobi steps of: w (D - need) + w0 D + lam * Laplacian(D) = 0)."""
    D = need.copy()
    ww = (w + w0)[:, None]
    for _ in range(iters):
        S = np.stack([np.bincount(A_i, D[A_j, k], nV) for k in range(3)], 1)
        D = (w[:, None] * need + lam * S) / (ww + lam * deg[:, None])
    return D


def clear_of(P, field, clear, rounds=8):
    """The cloth let out until it is about `clear` off a surface: field(P) -> (signed distance, normal). Only a field far
    smoother than the cloth's folds is ever added (a tailor's let-out): asking every vertex for its own clearance, as the
    first version did, crumpled collar, hood and shoulders. What stays a few millimetres in is hidden: the layers under a
    garment are cut away where it covers them (export.py)."""
    P = P.copy()
    worst, moved = 0.0, np.zeros(len(P), bool)
    for r in range(rounds):
        sd, n = field(P)
        hit = sd < clear
        if r == 0:
            worst = float(sd[hit].min()) if hit.any() else 0.0
        if hit.sum() < 0.002 * len(P):
            break
        moved |= hit
        need = np.where(hit[:, None], n * np.minimum(clear - sd, 0.03)[:, None], 0.0)
        P += smooth(let_out(smooth(need, 4), smooth(hit * 0.35, 4)), 12)
    return P, int(moved.sum()), worst


def body_field(P):
    sd, n, _ = sd_body(P, Bf, bvh_fit, A_fit)
    return sd, n


def polo_field(P):
    sd = np.full(len(P), np.inf)
    n = np.zeros_like(P)
    for i, p in enumerate(P):
        loc, nn, _, d = bvh_polo.find_nearest(Vector(p), 0.06)
        if loc is not None:
            sd[i] = d if (Vector(p) - loc).dot(nn) >= 0 else -d
            n[i] = nn[:]
    return sd, n


def crossings(P, T=T0):
    """How many pairs of the cloth's triangles pass through each other (pairs that share a corner are not counted)."""
    bvh = bvh_of(P, T)
    return sum(1 for a, b in bvh.overlap(bvh) if a < b and not set(T[a]) & set(T[b]))


def arm_field(P):
    """For a sleeve's cloth: how far its own arm still stands out in front of it, straight out of the cloth. The nearest skin
    cannot say it: cloth sunk past the middle of the arm lies nearest to the arm's far side, and was let out that way (an arm
    came out through the front of the sweatshirt's sleeve)."""
    T, _ = fk.outward(P, T0, Bf, BTc)
    fn = np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]])
    vn = smooth(np.stack([np.bincount(T.ravel(), np.repeat(fn[:, k], 3), nV) for k in range(3)], 1), 25)
    vn /= np.maximum(np.linalg.norm(vn, axis=1, keepdims=True), 1e-12)
    sd = np.full(len(P), np.inf)
    for s in (1, -1):
        share = np.concatenate([arm_w[s], np.zeros(len(X_n))])
        for surface in (bvh_of(Bf, BTc[share[BTc].min(1) > 0.1]), bvh_of(Qp, QTp[(side_q[s])[QTp].all(1)])):
            for i in np.nonzero(sleeves[s]['member'] | ((P[:, 0] * s > 0.06) & (P[:, 2] > armpit_b)))[0]:
                o, d, far = Vector(P[i]), Vector(vn[i]), 0.0
                while far < 0.14:                             # to where the arm is left for good
                    loc, n, _, step = surface.ray_cast(o + d * (far + 1e-4), d, 0.14 - far)
                    if loc is None:
                        break
                    far += step + 1e-4
                    if n.dot(d) > 0:
                        sd[i] = min(sd[i], -far)
    return sd, vn


near_q = np.array([bvh_fit.find_nearest(Vector(q))[2] for q in Qp])      # the polo's own sleeves: over skin that is mostly arm
side_q = {s: np.concatenate([arm_w[s], np.zeros(len(X_n))])[BTc[near_q]].mean(1) > 0.1 for s in (1, -1)}
P_start = P.copy()
if os.environ.get('FIT_DUMP'):
    np.savez(os.environ['FIT_DUMP'], P=P, T=T0, B=Bf, BT=BTc, Q=Qp, QT=QTp)
x0 = crossings(V0)
if FIT.get('hood'):
    P = hood_on(P)
P, n_a, w_a = clear_of(P, arm_field, 0.0)
log(f'sleeves: {n_a} vertices let out in front of their arm (deepest {w_a * 1000:.0f} mm)')
P, n_b, w_b = clear_of(P, body_field, CLEAR_BODY)
P, n_p, w_p = clear_of(P, polo_field, CLEAR_POLO)
P, n_b2, _ = clear_of(P, body_field, CLEAR_BODY, rounds=3)
mv = np.linalg.norm(P - P_start, axis=1)
log(f'clearance: {n_b} cloth vertices let out off the body (deepest {w_b * 1000:.0f} mm in), {n_p} off the polo '
    f'(deepest {w_p * 1000:.0f} mm), {n_b2} again; moved {mv.mean() * 1000:.1f} mm on average, {mv.max() * 1000:.0f} mm at most; '
    f'cloth through itself: {x0} triangle pairs as Tripo made it, {crossings(P)} now')


# ---- 4. weights: a sleeve from its arm, the rest from the trunk, neck and head -----------------------------------------
def transfer(P, keep_vertex):
    """Weights at the nearest point of the posed body's (skin and neck) faces whose three corners are all kept; the
    cloth nearer the head than that takes the head's."""
    keep = keep_vertex[BTc].all(1)
    T = BTc[keep]
    bvh = bvh_of(Bf, T)
    W = np.zeros((len(P), len(groups)), np.float32)
    hs, _ = head_sd(P, A_fit)
    for i, p in enumerate(P):
        loc, _, fi, d = bvh.find_nearest(Vector(p))
        W[i] = bary_at(Bf, T, fi, loc) @ Wc[T[fi]]
        if hs[i] < d:
            u = float(np.clip((d - hs[i]) / 0.04, 0, 1))      # into the head's share over 4 cm
            W[i] *= 1 - u
            W[i, gix['head']] += u
    return W


arm_c = {s: np.concatenate([arm_w[s], np.zeros(len(X_n))]) for s in (1, -1)}
W_t = transfer(P, (arm_c[1] < 0.5) & (arm_c[-1] < 0.5))
# a sleeve's weights from the skin with any real share of its arm (the shoulder's skin too, whose weights are mixed):
# from the arm-only skin the top of the sleeve turned with the arm while the shoulder under it did not, and opened
W_a = {s: transfer(P, arm_c[s] >= FIT.get('arm_keep', 0.15)) for s in (1, -1)}
side = np.where(P[:, 0] >= 0, 1, -1)


def which_part():
    """0: the trunk's cloth, 1: a sleeve's. Sure places first: the cloth round the cuts down each sleeve, and what lies over
    an arm and faces away from it, are sleeve; what lies over the trunk and faces away from it is trunk. The rest takes
    after its surroundings over the surface, hardly ever across a crease turned inwards: Tripo fuses a loose sleeve to the
    garment's side well under the armhole, and that crease is the only border there is."""
    share = transfer(P, np.ones(len(Bc), bool))
    fn = np.cross(P[T0[:, 1]] - P[T0[:, 0]], P[T0[:, 2]] - P[T0[:, 0]])
    vn = np.stack([np.bincount(T0.ravel(), np.repeat(fn[:, k], 3), nV) for k in range(3)], 1)
    vn = smooth(vn, 1)
    vn /= np.maximum(np.linalg.norm(vn, axis=1, keepdims=True), 1e-12)

    def away(q):
        return np.einsum('ij,ij->i', vn, P - q) / np.maximum(np.linalg.norm(P - q, axis=1), 1e-6)

    sleeve, arms, against = np.zeros(nV, bool), np.zeros(nV), np.zeros(nV, bool)
    for s, tag in ((1, 'l'), (-1, 'r')):
        axis = np.array([POSE[f'{b}_{tag}'][:3, 3] for b in ('upperarm', 'lowerarm', 'hand')])
        mine = share[:, side_of[s]].sum(1)
        arms += mine
        facing = away(fk.polyline_param(axis, P)[1])
        sleeve |= (sleeves[s]['member'] & (facing > 0)) | ((mine > 0.9) & (facing > 0.3) & (side == s))
        against |= (side == s) & (facing < -0.3) & (sleeves[s]['along'] > 0.12)   # the side a sleeve hangs against faces its arm; not the cuff's turned edge
    spine = np.array([J[f'spine_0{k}'] for k in range(1, 6)])
    at = np.stack([np.interp(P[:, 2], spine[:, 2], spine[:, k]) for k in range(2)] + [P[:, 2]], 1)
    trunk = ((arms < 0.1) | against) & (away(at) > 0.3) & ~sleeve
    d = P[A_j] - P[A_i]
    inwards = np.maximum(0, -np.einsum('ij,ij->i', vn[A_j] - vn[A_i], d) / np.maximum(np.linalg.norm(d, axis=1), 1e-9))
    link = np.exp(-inwards * 8) + 0.003
    total = np.bincount(A_i, link, nV)
    u = np.where(sleeve, 1.0, np.where(trunk, 0.0, 0.5))
    for _ in range(1500):
        u = np.where(sleeve, 1.0, np.where(trunk, 0.0, np.bincount(A_i, link * u[A_j], nV) / total))
    log(f'sleeve or trunk: {sleeve.sum()} and {trunk.sum()} of {nV} vertices sure, {(np.abs(u - 0.5) < 0.3).sum()} in between')
    return u


def top(W, k=INFLUENCES):
    W = W.copy()
    np.put_along_axis(W, np.argsort(-W, axis=1)[:, k:], 0.0, axis=1)
    W[W < 0.005] = 0.0
    return W / np.maximum(W.sum(1, keepdims=True), 1e-9)


def weights(blend):
    Wa = np.where((side == 1)[:, None], W_a[1], W_a[-1])
    return top(smooth(W_t * (1 - blend[:, None]) + Wa * blend[:, None], 3))


def unpose(P, W, A=A_fit):
    M = np.einsum('vg,gij->vij', W, A)
    ph = np.concatenate([P, np.ones((len(P), 1))], 1)
    return np.linalg.solve(M, ph[:, :, None])[:, :3, 0]


# Tripo fuses a loose sleeve to the garment's side. The arm's and the trunk's weights would tear a fused place this far (m)
# apart in the rest pose: there the cloth is cut along the border, in the links here and in the LODs' faces by part.py
FUSED = FIT.get('fused', 0.06) * size
part = which_part()
gap = np.linalg.norm(unpose(P, top(W_t)) - unpose(P, top(np.where((side == 1)[:, None], W_a[1], W_a[-1]))), axis=1)
part += (np.round(part) - part) * fk.smoothstep(FUSED * 0.6, FUSED, gap)
torn = ((part[A_i] > 0.5) != (part[A_j] > 0.5)) & (np.maximum(gap[A_i], gap[A_j]) > FUSED)
A_i, A_j = A_i[~torn], A_j[~torn]
deg = np.bincount(A_i, minlength=nV).astype(float)
log(f'fused: {int(torn.sum() / 2)} links cut between a sleeve and the side it hangs against')
blend = smooth(part, FIT.get('blend', 6))            # a soft seam across the armhole


# ---- 5. the blend under the arms, chosen from the poses ------------------------------------------------------------------
pz = np.load(OUT / f'poses_{SEX}.npz')
pose_ids = [str(x) for x in pz['ids']]
pose_A = [mats({n: pz['M'][k, j] for j, n in enumerate(pz['bones'])}) for k in range(len(pose_ids))]
pose_body = []
for A in pose_A:
    Xb = lbs(Bc, Wc, A)
    pose_body.append((Xb, bvh_of(Xb, BTc), A))
W0 = weights(blend)
rest0 = unpose(P, W0)
# only the cloth round the armpit itself (under the shoulder joint): a reach round the joint took half the garment in, and
# sleeves partly on the trunk stayed behind their arm (gaps at the top of the arm, a sleeve beside the forearm)
pit = {s: J[f'upperarm_{t}'] - np.array([0.0, 0.0, FIT.get('armpit_drop', 0.08) * size]) for s, t in ((1, 'l'), (-1, 'r'))}
reach = np.minimum(np.linalg.norm(rest0 - pit[1], axis=1), np.linalg.norm(rest0 - pit[-1], axis=1))
region = np.nonzero(reach < FIT.get('pit_reach', 0.09) * size)[0]
SPAN = FIT.get('pit_span', 0.5)                       # how far a vertex's blend may go from the seam's
Wt_r = top(W_t[region])
Wa_r = top(np.where((side[region] == 1)[:, None], W_a[1][region], W_a[-1][region]))
alphas = np.linspace(0, 1, 11)
pen_b = np.zeros((len(region), len(alphas)))        # into the body, summed over the poses
xs = []
for Xb, bvh, A in pose_body:
    xt = lbs(rest0[region], Wt_r, A)
    xa = lbs(rest0[region], Wa_r, A)
    xs.append((xt, xa))
    for ai, al in enumerate(alphas):
        sd, _, _ = sd_body((1 - al) * xt + al * xa, Xb, bvh, A, 0.1)
        pen_b[:, ai] += np.maximum(0.0, CLEAR_POSE - sd) ** 2
MU = FIT.get('pit_keep', 0.004) ** 2
T0o, _ = fk.outward(P, T0, Bf, BTc)                  # the cloth's faces turned to face away from the body
in_region = np.isin(np.arange(nV), region)
start = blend.copy()


def cloth_pen(blend):
    """Per region vertex and blend: how deep it goes, in the poses, into the other part of the cloth (a sleeve's cloth
    into the trunk's, the trunk's into its side's sleeve), the parts posed with the blend as it is."""
    out = np.zeros((len(region), len(alphas)))
    Wn = weights(blend)
    restn = unpose(P, Wn)
    part = {'trunk': blend < 0.2, 1: (blend > 0.8) & (side == 1), -1: (blend > 0.8) & (side == -1)}
    for (xt, xa), (Xb, bvh, A) in zip(xs, pose_body):
        X = lbs(restn, Wn, A)
        trees = {k: bvh_of(X, T0o[m[T0o].all(1)]) for k, m in part.items()}
        for ri, v in enumerate(region):
            b = blend[v]
            if 0.2 <= b <= 0.8:
                continue
            tree = trees['trunk'] if b > 0.8 else trees[int(side[v])]
            for ai, al in enumerate(alphas):
                p = Vector((1 - al) * xt[ri] + al * xa[ri])
                loc, n, _, d = tree.find_nearest(p, 0.05)
                if loc is not None and (p - loc).dot(n) < -0.003:
                    out[ri, ai] += (d - 0.003) ** 2
    return out


def pick(cost):
    new = blend.copy()
    far = np.where(np.abs(alphas[None, :] - start[region, None]) > SPAN + 1e-6, 1e9, 0.0)
    new[region] = alphas[np.argmin(cost + far + MU * (alphas[None, :] - start[region, None]) ** 2, axis=1)]
    return np.where(in_region, smooth(new, 4), blend)


now = np.argmin(np.abs(alphas[None, :] - blend[region, None]), 1)
rows = np.arange(len(region))
pen_c = cloth_pen(blend)
log(f'under the arms, {len(region)} vertices within reach: in the poses {pen_b[rows, now].sum():.4f} into the body, '
    f'{pen_c[rows, now].sum():.4f} into the cloth (sums of squared metres)')
for it in range(FIT.get('pit_rounds', 2)):
    blend = pick(pen_b + pen_c)
    pen_c = cloth_pen(blend)
    now = np.argmin(np.abs(alphas[None, :] - blend[region, None]), 1)
    log(f'  round {it + 1}: {int((np.abs(blend - start) > 0.05).sum())} vertices took another blend of arm and trunk: '
        f'{pen_b[rows, now].sum():.4f} into the body, {pen_c[rows, now].sum():.4f} into the cloth')
W = weights(blend)
rest = unpose(P, W)

# ---- how the poses come out --------------------------------------------------------------------------------------------
report = {'item': NAME, 'sex': SEX, 'scale': scale, 'move': T_fit.tolist(), 'poses': {}, 'lods': []}
for pid, (Xb, bvh, A) in zip(['rest', 'fit'] + pose_ids, [(Bc, bvh_rest, A_rest), (Bf, bvh_fit, A_fit)] + pose_body):
    X = lbs(rest, W, A)
    sd, _, _ = sd_body(X, Xb, bvh, A, 0.1)
    report['poses'][pid] = {'inside_skin': int((sd < -0.002).sum()), 'deepest_mm': round(float(-min(sd.min(), 0)) * 1000, 1),
                            'through_itself': crossings(X)}
log('poses (cloth vertices more than 2 mm inside the body, deepest, triangle pairs through the cloth):')
for pid, r in report['poses'].items():
    log(f'  {pid:18s} {r["inside_skin"]:5d} {r["deepest_mm"]:6.1f} mm {r["through_itself"]:6d}')

# ---- 6. the other LODs from LOD0 ---------------------------------------------------------------------------------------
D0 = P - place(V0)
near0 = KDTree(nV)
for i, p in enumerate(V0):
    near0.insert(p, i)
near0.balance()
SPREAD, NEAR = 0.010, 14            # m, vertices: how the grid's fit is averaged onto a LOD's vertex
EVEN = 0.030                        # m: the border between a sleeve and the side is evened out over about this


grid_bvh = bvh_of(V0, T0)


def from_grid(me):
    """Placement and weights for a LOD's vertices, averaged from the grid's nearest: one smooth field, so the folds, the
    turned hems and the inside of the hood go along with the outside they lie against. Where a sleeve was fused to the side
    each vertex listens to its own part only. Also each vertex' part (1: sleeve) and how far the two would tear apart there."""
    Vi = np.array([v.co[:] for v in me.vertices])
    E = np.array([e.vertices[:] for e in me.edges])
    a, b = np.concatenate([E[:, 0], E[:, 1]]), np.concatenate([E[:, 1], E[:, 0]])
    count = np.maximum(np.bincount(a, minlength=len(Vi)), 1)
    own, tear = np.zeros(len(Vi)), np.zeros(len(Vi))
    for i, p in enumerate(Vi):
        loc, _, fi, _ = grid_bvh.find_nearest(Vector(p))
        w = bary_at(V0, T0, fi, loc)
        own[i], tear[i] = w @ blend[T0[fi]], w @ gap[T0[fi]]
    step = np.median(np.linalg.norm(Vi[E[:, 0]] - Vi[E[:, 1]], axis=1)) * scale
    for _ in range(max(6, int((EVEN / step) ** 2))):          # an even border, not one that wanders with the nearest face
        own = 0.5 * own + 0.5 * np.bincount(a, own[b], len(Vi)) / count
        tear = 0.5 * tear + 0.5 * np.bincount(a, tear[b], len(Vi)) / count
    own = own > 0.5
    around_ = [[] for _ in Vi]
    for v, w_ in zip(a, b):
        around_[v].append(w_)
    todo = np.ones(len(Vi), bool)                             # specks of one part inside the other take the other's side
    for v in range(len(Vi)):
        if todo[v]:
            speck, stack = [v], [v]
            todo[v] = False
            while stack:
                for w_ in around_[stack.pop()]:
                    if todo[w_] and own[w_] == own[v]:
                        todo[w_] = False
                        speck.append(w_)
                        stack.append(w_)
            if len(speck) < 0.01 * len(Vi) and any(own[w_] != own[v] for q in speck for w_ in around_[q]):
                own[speck] = ~own[v]
    Di = np.zeros_like(Vi)
    Wi = np.zeros((len(Vi), len(groups)), np.float32)
    for i, p in enumerate(Vi):
        found = near0.find_n(p, NEAR if tear[i] < FUSED * 0.6 else NEAR * 6)
        ids = np.array([f[1] for f in found])
        d2 = np.array([f[2] for f in found]) ** 2
        if tear[i] >= FUSED * 0.6:
            mine = (blend[ids] > 0.5) == own[i]
            if mine.any():
                ids, d2 = ids[mine][:NEAR], d2[mine][:NEAR]
        k = np.exp(-(d2 - d2.min()) / (2 * SPREAD ** 2))
        k /= k.sum()
        Di[i] = k @ D0[ids]
        Wi[i] = k @ W[ids]
    return place(Vi) + Di, top(Wi), own, tear


def bind(obj, rest, Wv):
    me = obj.data
    me.vertices.foreach_set('co', rest.ravel())
    me.update()
    for g in list(obj.vertex_groups):
        obj.vertex_groups.remove(g)
    used = np.nonzero(Wv.sum(0) > 0)[0]
    for gi in used:
        vg = obj.vertex_groups.new(name=groups[gi])
        for vi in np.nonzero(Wv[:, gi] > 0)[0]:
            vg.add([int(vi)], float(Wv[vi, gi]), 'REPLACE')
    obj.parent = rig
    mod = obj.modifiers.new('rig', 'ARMATURE')
    mod.object = rig
    for p in me.polygons:
        p.use_smooth = True
    return len(used)


def normals_of(X, T):
    fn = np.cross(X[T[:, 1]] - X[T[:, 0]], X[T[:, 2]] - X[T[:, 0]])
    n = np.stack([np.bincount(T.ravel(), np.repeat(fn[:, k], 3), len(X)) for k in range(3)], 1)
    return n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)


hands = Wc[:, [g for n, g in gix.items() if n.startswith(('hand',) + ARM[3:8])]].sum(1) > 0.2    # a hand hangs out of its cuff
under = [(Bf[~hands], normals_of(Bf, BTc)[~hands]), (Qp, normals_of(Qp, QTp))]
for i in range(LODS):
    Pi, Wi, sleeve_i, tear_i = from_grid(lods[i].data)
    Pi, stood, stand = pressed_out(Pi, tris_of(lods[i].data), under)
    log(f'LOD{i}: {stood} points of the skin and the polo stood through the cloth, {stand} now')
    bones = bind(lods[i], unpose(Pi, Wi), Wi)
    cut, patched = part_fused(lods[i].data, sleeve_i, tear_i, FUSED)
    log(f'LOD{i}: {cut} faces joining a sleeve to the side cut, {patched} closing the openings')
    report['lods'].append({'vertices': len(lods[i].data.vertices), 'bones': bones})
rest_lod0 = np.array([v.co[:] for v in lods[0].data.vertices])
grid.name = grid.data.name = f'{NAME}_{SEX}_grid'          # export.py reads the hide volume off it
bpy.context.scene.collection.objects.link(grid)
bind(grid, unpose(pressed_out(P, T0o, under)[0], W), W)
grid.hide_render = True
log('bound', [(i, d['vertices'], d['bones']) for i, d in enumerate(report['lods'])])


# ---- the stand-ins for the checks: the neck tube (skinned) and the head (on the head bone) -----------------------------
def stand_in(name, X, T, W=None, bone=None):
    me = bpy.data.meshes.new(name)
    me.from_pydata(X.tolist(), [], T.tolist())
    me.update()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    ob.parent = rig
    if W is not None:
        for gi in np.nonzero(W.sum(0) > 0)[0]:
            vg = ob.vertex_groups.new(name=groups[gi])
            for vi in np.nonzero(W[:, gi] > 0)[0]:
                vg.add([int(vi)], float(W[vi, gi]), 'REPLACE')
        ob.modifiers.new('rig', 'ARMATURE').object = rig
    else:
        ob.parent_type = 'BONE'
        ob.parent_bone = bone
        ob.matrix_parent_inverse = (rig.matrix_world @ Matrix.Translation(rig.data.bones[bone].tail_local)).inverted()
    ob['stand_in'] = True
    return ob


stand_in('stand_in_neck', X_n, T_n, W_n)
bm = bmesh.new()
bmesh.ops.create_uvsphere(bm, u_segments=24, v_segments=16, radius=1.0)
Xs = np.array([v.co[:] for v in bm.verts]) * HEAD_AX + HEAD_C
Ts = np.array([[v.index for v in f.verts][:3] for f in bm.faces] + [[f.verts[0].index, f.verts[2].index, f.verts[3].index] for f in bm.faces if len(f.verts) == 4])
bm.free()
stand_in('stand_in_head', Xs, Ts, bone='head')

rig['fit_pose'] = json.dumps({n: M.tolist() for n, M in POSE.items()})
for pb in rig.pose.bones:
    pb.matrix_basis = Matrix.Identity(4)
bpy.context.view_layer.update()
Pr, _ = posed(lods[0])
log(f'rest check: LOD0 from its armature in the rest pose moves {np.abs(Pr - rest_lod0).max() * 1000:.2f} mm off the rest shape')
(OUT / f'{NAME}_{SEX}_fit.json').write_text(json.dumps(report, indent=1), encoding='utf-8')
bpy.context.preferences.filepaths.save_version = 0
bpy.ops.wm.save_as_mainfile(filepath=str(OUT / f'{NAME}_{SEX}.blend'), compress=True)
log('saved', OUT / f'{NAME}_{SEX}.blend')
