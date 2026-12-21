"""P336 Gear Wave One: numpy + Blender helpers for build.py, preview.py, check.py (metres, z up, survivor frame)."""
import hashlib
import json
import struct
import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / 'P258_Clothes_WaveFour' / 'garment'))
import fitkit as fk  # noqa: E402
ARM = ('upperarm', 'lowerarm', 'hand', 'thumb', 'index', 'middle', 'ring', 'pinky', 'wrist')


def log(tag, *a):
    print('P336', tag, *a, flush=True)


def glb_images(path):
    """{image name: (mime, bytes)} of a GLB."""
    with open(path, 'rb') as f:
        f.read(12)
        n, _ = struct.unpack('<I4s', f.read(8))
        js = json.loads(f.read(n))
        _, _ = struct.unpack('<I4s', f.read(8))
        raw = f.read()
    out = {}
    for im in js.get('images', []):
        bv = js['bufferViews'][im['bufferView']]
        o = bv.get('byteOffset', 0)
        out[im['name']] = (im['mimeType'], raw[o:o + bv['byteLength']])
    return out


def save_textures(src_glb, out_dir, prefix):
    """The Tripo maps of a GLB as T_<prefix>_BC/_N/_ORM (original bytes, JPEG/PNG)."""
    out_dir.mkdir(parents=True, exist_ok=True)
    slots = {}
    for name, (mime, data) in glb_images(src_glb).items():
        low = name.lower()
        slot = 'BC' if 'basecolor' in low else 'N' if 'normal' in low else 'ORM' if low.endswith('_rm') else None
        if slot is None:
            continue
        p = out_dir / (f'T_{prefix}_{slot}' + ('.jpg' if 'jpeg' in mime else '.png'))
        p.write_bytes(data)
        slots[slot] = p
    return slots


def load_glb(path):
    """Import a GLB into the current (empty) scene: V (n,3 world), F (m,3), UV (m,3,2), material name."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(path))
    obj = next(o for o in bpy.context.scene.objects if o.type == 'MESH')
    me = obj.data
    M = obj.matrix_world
    V = np.array([M @ v.co for v in me.vertices], float)
    uv = me.uv_layers.active
    F, U = [], []
    for p in me.polygons:
        vs, ls = list(p.vertices), list(p.loop_indices)
        for k in range(1, len(vs) - 1):
            F.append((vs[0], vs[k], vs[k + 1]))
            U.append([uv.data[ls[0]].uv[:], uv.data[ls[k]].uv[:], uv.data[ls[k + 1]].uv[:]])
    return dict(V=V, F=np.array(F, int), UV=np.array(U, float), mat=me.materials[0].name if me.materials else '')


def weld(V, F, tol=1e-5):
    """Positions welded (the glTF seam copies become one): Vw (nw,3), Fw (m,3), raw->welded map."""
    key = np.round(V / tol).astype(np.int64)
    _, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True)
    inv = inv.ravel()
    Fw = inv[F]
    Fw = Fw[(Fw[:, 0] != Fw[:, 1]) & (Fw[:, 1] != Fw[:, 2]) & (Fw[:, 0] != Fw[:, 2])]
    return V[first], Fw, inv


def adjacency(Vw, Fw):
    E = np.concatenate([Fw[:, [0, 1]], Fw[:, [1, 2]], Fw[:, [2, 0]]])
    E = np.unique(np.sort(E, 1), axis=0)
    return E[:, 0], E[:, 1]


def components(Vw, Fw, merge=0.0025):
    """Pieces by shared vertices, pieces nearer than `merge` joined. Returns (root per welded vertex, [(root, tris)] desc)."""
    from mathutils.kdtree import KDTree
    n = len(Vw)
    p = list(range(n))

    def find(i):
        while p[i] != i:
            p[i] = p[p[i]]
            i = p[i]
        return i

    def union(a, b):
        ra, rb = find(a), find(b)
        if ra != rb:
            p[rb] = ra
    for a, b, c in Fw:
        union(int(a), int(b))
        union(int(a), int(c))
    kd = KDTree(n)
    for i, q in enumerate(Vw):
        kd.insert(q, i)
    kd.balance()
    for i, q in enumerate(Vw):
        for _, j, _ in kd.find_range(q, merge):
            if find(int(j)) != find(i):
                union(i, int(j))
    roots = np.array([find(i) for i in range(n)])
    fr = roots[Fw[:, 0]]
    u, c = np.unique(fr, return_counts=True)
    order = np.argsort(-c)
    return roots, [(int(u[k]), int(c[k])) for k in order]


def remove_fragments(Vw, Fw, roots, comps, min_tris=12, max_gap=0.006):
    """Drop detached pieces: tiny ones (<= min_tris tris) and ones farther than max_gap from the main piece."""
    main = comps[0][0]
    vm = roots == main
    idx = -np.ones(len(Vw), int)
    idx[np.nonzero(vm)[0]] = np.arange(int(vm.sum()))
    fm = Fw[roots[Fw[:, 0]] == main]
    tree = BVHTree.FromPolygons([tuple(q) for q in Vw[vm]], [tuple(int(x) for x in idx[t]) for t in fm])
    fr = roots[Fw[:, 0]]
    drop, rep = set(), []
    for r, n in comps[1:]:
        if n <= min_tris:
            drop.add(r)
            rep.append(dict(tris=n, gap=None, action='dropped (small)'))
            continue
        P = Vw[roots == r]
        d = min((tree.find_nearest(tuple(q))[3] for q in P[:3000]), default=9.9)
        far = d > max_gap
        rep.append(dict(tris=n, centre=P.mean(0).round(3).tolist(), gap=round(float(d), 4),
                        action='dropped (detached)' if far else 'kept (within gap)'))
        if far:
            drop.add(r)
    keep = ~np.isin(fr, list(drop)) if drop else np.ones(len(Fw), bool)
    return keep, rep


def make_object(name, V, F, UV, mat=None, link=True):
    """A Blender mesh object from arrays (V raw, F triangles, UV per triangle corner)."""
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(q) for q in V], [], [tuple(int(x) for x in t) for t in F])
    me.update()
    uvl = me.uv_layers.new(name='UVMap')
    uvl.data.foreach_set('uv', np.asarray(UV, float).reshape(-1))
    for pl in me.polygons:
        pl.use_smooth = True
    ob = bpy.data.objects.new(name, me)
    if mat is not None:
        me.materials.append(mat)
    if link:
        bpy.context.scene.collection.objects.link(ob)
    return ob


def gltf_material(name, tex):
    """Principled material: BC colour, N normal, ORM (R AO, G roughness, B metallic as glTF packs it)."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes['Principled BSDF']
    bc = nt.nodes.new('ShaderNodeTexImage')
    bc.image = bpy.data.images.load(str(tex['BC']))
    nt.links.new(bc.outputs['Color'], bsdf.inputs['Base Color'])
    n = nt.nodes.new('ShaderNodeTexImage')
    n.image = bpy.data.images.load(str(tex['N']))
    n.image.colorspace_settings.name = 'Non-Color'
    nm = nt.nodes.new('ShaderNodeNormalMap')
    nt.links.new(n.outputs['Color'], nm.inputs['Color'])
    nt.links.new(nm.outputs['Normal'], bsdf.inputs['Normal'])
    o = nt.nodes.new('ShaderNodeTexImage')
    o.image = bpy.data.images.load(str(tex['ORM']))
    o.image.colorspace_settings.name = 'Non-Color'
    sep = nt.nodes.new('ShaderNodeSeparateColor')
    nt.links.new(o.outputs['Color'], sep.inputs['Color'])
    nt.links.new(sep.outputs['Green'], bsdf.inputs['Roughness'])
    nt.links.new(sep.outputs['Blue'], bsdf.inputs['Metallic'])
    return mat


def tris_of(me):
    return np.array([p.vertices[:3] for p in me.polygons] +
                    [(p.vertices[0], p.vertices[2], p.vertices[3]) for p in me.polygons if len(p.vertices) == 4], int)


def load_body(rig_path):
    """Open a rig blend: the rig, its skin, rest vertices, triangles, weights and bones."""
    bpy.ops.wm.open_mainfile(filepath=str(rig_path))
    rig = bpy.data.objects['root']
    skin = next(o for o in bpy.data.objects if o.type == 'MESH' and o.name.endswith('_skin'))
    for pb in rig.pose.bones:
        pb.rotation_mode = 'QUATERNION'
        pb.matrix_basis = Matrix.Identity(4)
    bpy.context.view_layer.update()
    B = np.array([v.co[:] for v in skin.data.vertices], float)
    groups = [g.name for g in skin.vertex_groups]
    Wb = np.zeros((len(B), len(groups)), np.float32)
    for v in skin.data.vertices:
        for g in v.groups:
            Wb[v.index, g.group] = g.weight
    Wb /= np.maximum(Wb.sum(1, keepdims=True), 1e-9)
    J = {b.name: np.array(b.head_local[:]) for b in rig.data.bones}
    REST = {b.name: np.array(b.matrix_local) for b in rig.data.bones}
    return dict(rig=rig, skin=skin, B=B, BT=tris_of(skin.data), groups=groups, Wb=Wb,
                bones=[b.name for b in rig.data.bones], J=J, REST=REST)


def body_arms(bd):
    """Per-side arm weight (sum over the arm bones ending _l / _r)."""
    out = {}
    for s, tag in ((1, '_l'), (-1, '_r')):
        m = np.array([any(k in n for k in ARM) and n.endswith(tag) for n in bd['groups']])
        out[s] = bd['Wb'][:, m].sum(1)
    return out


def posed(rig, obj):
    """The object as its armature leaves it: vertices and triangles in world space."""
    ev = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    me = ev.to_mesh()
    V = np.array([obj.matrix_world @ v.co for v in me.vertices], float)
    T = tris_of(me)
    ev.to_mesh_clear()
    return V, T


def bvh_of(V, T):
    return BVHTree.FromPolygons([tuple(v) for v in V], [tuple(int(x) for x in t) for t in T])


def bary_at(V, T, fi, loc):
    a, b, c = (V[k] for k in T[fi])
    v0, v1, v2 = b - a, c - a, np.array(loc[:]) - a
    d00, d01, d11, d20, d21 = v0 @ v0, v0 @ v1, v1 @ v1, v2 @ v0, v2 @ v1
    den = max(d00 * d11 - d01 * d01, 1e-12)
    bv = (d11 * d20 - d01 * d21) / den
    bw = (d00 * d21 - d01 * d20) / den
    bary = np.clip([1 - bv - bw, bv, bw], 0, 1)
    return bary / max(bary.sum(), 1e-9)


def top(W, k=4, floor=0.005):
    """Keep the k largest weights per vertex, drop the tiny ones, renormalize."""
    W = W.copy()
    np.put_along_axis(W, np.argsort(-W, axis=1)[:, k:], 0.0, axis=1)
    W[W < floor] = 0.0
    return W / np.maximum(W.sum(1, keepdims=True), 1e-9)


def smooth_W(W, E, n, keep=0.5):
    """n steps of neighbour averaging of per-vertex weights over the edge list E (welded topology)."""
    nv = len(W)
    deg = np.bincount(E[:, 0], minlength=nv).astype(float) + np.bincount(E[:, 1], minlength=nv)
    for _ in range(n):
        S = np.zeros_like(W)
        np.add.at(S, E[:, 0], W[E[:, 1]])
        np.add.at(S, E[:, 1], W[E[:, 0]])
        W = keep * W + (1 - keep) * S / np.maximum(deg, 1)[:, None]
    return W


def mats(POSE, groups, REST):
    """Skinning matrix per group from bone pose matrices {name: 4x4}."""
    A = np.zeros((len(groups), 4, 4))
    for gi, n in enumerate(groups):
        A[gi] = np.asarray(POSE[n]) @ np.linalg.inv(REST[n]) if n in REST else np.eye(4)
    return A


def lbs(X, W, A):
    M = np.einsum('vg,gij->vij', W, A[:, :3, :])
    return np.einsum('vij,vj->vi', M[:, :, :3], X) + M[:, :, 3]


def pose_matrices(rig):
    bpy.context.view_layer.update()
    return {pb.name: np.array(pb.matrix) for pb in rig.pose.bones}


def set_pose(rig, M):
    for pb in rig.pose.bones:
        pb.rotation_mode = 'QUATERNION'
        pb.matrix_basis = Matrix.Identity(4)
    bpy.context.view_layer.update()
    if M is None:
        return
    for pb in rig.pose.bones:
        pb.matrix = Matrix(np.asarray(M[pb.name]).tolist())
        bpy.context.view_layer.update()


def bind(rig, obj, rest, Wv, groups):
    """Write rest coordinates and weights (raw vertices x welded groups) to obj, parent it to the rig."""
    me = obj.data
    me.vertices.foreach_set('co', np.asarray(rest, float).ravel())
    me.update()
    for g in list(obj.vertex_groups):
        obj.vertex_groups.remove(g)
    used = np.nonzero(Wv.sum(0) > 0)[0]
    for gi in used:
        vg = obj.vertex_groups.new(name=groups[gi])
        for vi in np.nonzero(Wv[:, gi] > 0)[0]:
            vg.add([int(vi)], float(Wv[vi, gi]), 'REPLACE')
    obj.parent = rig
    for m in list(obj.modifiers):
        obj.modifiers.remove(m)
    obj.modifiers.new('Armature', 'ARMATURE').object = rig
    return int(len(used))


def select_only(objs, active=None):
    for o in bpy.context.scene.objects:
        o.select_set(False)
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = active or objs[-1]


def export_fbx(rig, obj, path):
    """Wave3/4 FBX for Unreal: centimetres (rig and mesh scaled x100 in memory), one armature + one mesh."""
    bpy.context.scene.unit_settings.scale_length = 0.01
    g = Matrix.Scale(100, 4)
    rig.data.transform(g)
    for o in [obj]:
        o.data.transform(g)
        o.matrix_parent_inverse = Matrix.Identity(4)
    select_only([rig, obj], obj)
    bpy.ops.export_scene.fbx(filepath=str(path), use_selection=True, object_types={'ARMATURE', 'MESH'},
                             add_leaf_bones=False, use_mesh_modifiers=False, mesh_smooth_type='FACE',
                             bake_anim=False, apply_scale_options='FBX_SCALE_NONE', colors_type='LINEAR')
    gi = Matrix.Scale(0.01, 4)
    rig.data.transform(gi)
    obj.data.transform(gi)


def export_glb(rig, obj, path):
    """Skinned glTF (metres, y up as glTF wants): the armature and this one mesh, skins and weights kept."""
    select_only([rig, obj], obj)
    bpy.ops.export_scene.gltf(filepath=str(path), export_format='GLB', use_selection=True, export_yup=True,
                              export_apply=False, export_animations=False, export_skins=True,
                              export_image_format='AUTO')


def membrane(need, w, E, deg, lam=1.0, w0=0.01, iters=500):
    """Smooth let-out: close to `need` where w is large, falling off in ~sqrt(lam/w0) edges (P258 fit.py)."""
    D = need.copy()
    ww = (w + w0)[:, None]
    for _ in range(iters):
        S = np.zeros_like(D)
        np.add.at(S, E[:, 0], D[E[:, 1]])
        np.add.at(S, E[:, 1], D[E[:, 0]])
        D = (w[:, None] * need + lam * S) / (ww + lam * deg[:, None])
    return D


def clear_of(P, field, clear, E, deg, rounds=5, iters=500, margin=0.001):
    """Let cloth out until it is `clear` off a surface: field(P) -> (signed distance, normal)."""
    P = P.copy()
    worst, moved = 0.0, np.zeros(len(P), bool)
    for r in range(rounds):
        sd, n = field(P)
        hit = sd < clear
        if r == 0:
            worst = float(sd[hit].min()) if hit.any() else 0.0
        if not hit.any():
            break
        moved |= hit
        need = np.where(hit[:, None], n * (clear - sd + margin)[:, None], 0.0)
        P += membrane(need, hit * 20.0, E, deg, iters=iters)
    return P, int(moved.sum()), worst


def sd_body(P, Vb, bvh, reach=0.12):
    """Signed distance of points P from the posed body (bvh over its faces), with the outward normal."""
    sd = np.full(len(P), np.inf)
    nrm = np.zeros_like(P)
    for i, p in enumerate(P):
        loc, n, fi, d = bvh.find_nearest(Vector(p), reach)
        if loc is not None:
            sd[i] = d if (Vector(p) - loc).dot(n) >= 0 else -d
            nrm[i] = n[:]
    return sd, nrm


def transfer(P, Vb, Tb, Wb, faces=None, reach=1e9):
    """Weights at the nearest point of the body's faces (all, those in mask `faces`, or only within reach of a face)."""
    if faces is not None:
        Tb = Tb[faces]
    bvh = bvh_of(Vb, Tb)
    G = Wb.shape[1]
    W = np.zeros((len(P), G), np.float32)
    dist = np.full(len(P), np.inf)
    for i, p in enumerate(P):
        loc, n, fi, d = bvh.find_nearest(Vector(p), reach)
        if loc is not None:
            W[i] = bary_at(Vb, Tb, fi, loc) @ Wb[Tb[fi]]
            dist[i] = d
    return W, dist
