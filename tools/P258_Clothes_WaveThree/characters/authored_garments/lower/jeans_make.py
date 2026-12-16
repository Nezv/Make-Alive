"""S127 M1: the straight jeans with belt for one sex, end to end (inside Blender, after jeans_build.py and xpbd.py).

  blender -b --python tools/P258_Clothes_WaveThree/characters/authored_garments/lower/jeans_make.py -- <F|M> [px] [--nobake]

In : models/s127/<sex>_jeans3_in.npz + _res.npz (the draped pattern, see jeans_build.py)
Out: assets/garments/wave3/jeans/ jeans_<sex>_master.blend, SKM_jeans_<sex>_LOD0..3.fbx, T_jeans_<sex>_{N,AO,Wear}.png, jeans_<sex>_report.json

LOD0 is the pattern's own triangulation (the solver's first mesh, welded along the seams) moved to where the refined drape put the same
points, so every pattern panel keeps clean fabric UVs; the folds finer than that live in the baked normal map. The belt, its loops, the
buckle and the rivets are built by jeansgeo.py on the draped waistband.
"""
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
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
PX = int(A[1]) if len(A) > 1 and A[1].isdigit() else 2048
BAKE = "--nobake" not in A
OUT = os.path.join(kit.OUT_ASSETS, "jeans")
WORK = os.path.join(kit.ROOT, "models", "s127")
os.makedirs(OUT, exist_ok=True)
LOD_TOTAL = [None, 4500, 2000, 800]
EXTRAS_SHARE = [None, 0.30, 0.30, 0.30]
UV1_SCALE = 0.80
TILE = 0.14
DENIM, LEATHER, METAL = (0.16, 0.165, 0.175), (0.085, 0.055, 0.035), (0.62, 0.62, 0.64)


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
    for c, n, r, m in ((DENIM, "MI_Denim", 0.9, 0.0), (METAL, "MI_Hardware", 0.35, 1.0), (LEATHER, "MI_BeltLeather", 0.55, 0.0)):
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
def push_out_of_boots(X, F, margin=0.003, reach=0.012, iters=12):
    """The sparse drape collision can leave a lace loop through the denim: lift the violating points off the boots'
    LOD0 surface, then spread the lift over the neighbouring cloth so the hem stays smooth."""
    import bmesh
    import scipy.sparse as sp
    from mathutils.bvhtree import BVHTree
    path = os.path.join(kit.OUT_ASSETS, "boots", f"boots_{SEX}_master.blend")
    with bpy.data.libraries.load(path) as (src, dst):
        dst.meshes = [n for n in src.meshes if n == f"SKM_boots_{SEX}_LOD0"]
    bm = bmesh.new(); bm.from_mesh(dst.meshes[0]); bmesh.ops.triangulate(bm, faces=bm.faces[:])
    tree = BVHTree.FromBMesh(bm)
    n = len(X); D = np.zeros((n, 3)); hit = np.zeros(n, bool)
    for i, x in enumerate(X):
        if x[2] > 0.26:
            continue
        v = Vector(x.tolist())
        loc, nor, _fi, dist = tree.find_nearest(v, reach)
        if loc is not None and (v - loc).dot(nor) < margin:
            D[i] = np.array(loc + nor * margin) - x; hit[i] = True
    F = np.asarray([f[:3] for f in F]); e = np.vstack([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]])
    A = sp.coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), shape=(n, n)).tocsr(); A = ((A + A.T) > 0).astype(float)
    deg = np.maximum(np.asarray(A.sum(1)).ravel(), 1)[:, None]
    D0 = D.copy()
    for _ in range(iters):
        D = A @ D / deg
        D[hit] = np.maximum(D[hit] * 0 + D0[hit], 0) if False else D0[hit]
    bm.free(); kit.log("denim lifted off the boots:", int(hit.sum()), "points")
    return X + D


def main():
    kit.log("jeans", SEX)
    bpy.ops.wm.open_mainfile(filepath=kit.RIGS[SEX])
    rig = next(o for o in bpy.data.objects if o.type == 'ARMATURE')
    sk = next(o for o in bpy.data.objects if o.type == 'MESH')
    res = np.load(os.path.join(WORK, f"{SEX}_jeans3_res.npz"), allow_pickle=True)
    inp = np.load(os.path.join(WORK, f"{SEX}_jeans3_in.npz"), allow_pickle=True)
    n0 = len(inp["V"])
    names = inp["panel_of"]
    res = {k: res[k] for k in res.files}
    res["X"] = push_out_of_boots(res["X"], res["F"])
    # --- LOD0 cloth: the pattern's own triangles, at the refined drape's positions
    Wb, Fb, fuv, keep = weld(res["X"][:n0], inp["F"], inp["UV"], inp["seam"])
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
    cloth = make_object(f"jeans_{SEX}_cloth", Wb, [list(f) for f in Fb], [0] * len(Fb),
                        [[tuple(c) for c in tri] for tri in uv0_cloth], UV1=uv1_cloth.reshape(-1, 2))
    bm = BVHTree.FromPolygons([tuple(v) for v in Wb], [tuple(f) for f in Fb])
    surf = JG.Surf(bm, cx, cy)
    # --- belt, loops, buckle, rivets
    ex = Parts()
    z_mid = 0.5 * (z_top + z_bot) + 0.0005
    band_h = z_top - z_bot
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
    # rivets (pocket corners), from the pattern's construction
    features = json.loads(str(inp["construction"]))
    placed = 0
    uvmin = {}
    for ft in features:
        if ft.get("kind") != "hardware" or ft.get("part") != "rivet":
            continue
        pn = ft["panel"]
        fi = np.nonzero(face_name == pn)[0]
        if len(fi) == 0:
            continue
        at = np.asarray(ft["at"], float)
        tri = fuv[fi]
        a, b, c = tri[:, 0], tri[:, 1], tri[:, 2]
        d = (b[:, 1] - c[:, 1]) * (a[:, 0] - c[:, 0]) + (c[:, 0] - b[:, 0]) * (a[:, 1] - c[:, 1])
        d = np.where(np.abs(d) < 1e-14, 1e-14, d)
        l1 = ((b[:, 1] - c[:, 1]) * (at[0] - c[:, 0]) + (c[:, 0] - b[:, 0]) * (at[1] - c[:, 1])) / d
        l2 = ((c[:, 1] - a[:, 1]) * (at[0] - c[:, 0]) + (a[:, 0] - c[:, 0]) * (at[1] - c[:, 1])) / d
        l3 = 1 - l1 - l2
        ok = np.nonzero((l1 >= -1e-6) & (l2 >= -1e-6) & (l3 >= -1e-6))[0]
        if not len(ok):
            kit.log("rivet: no place", ft)
            continue
        k = ok[0]
        f = Fb[fi[k]]
        pt = Wb[f[0]] * l1[k] + Wb[f[1]] * l2[k] + Wb[f[2]] * l3[k]
        nrm = JG.unit(np.cross(Wb[f[1]] - Wb[f[0]], Wb[f[2]] - Wb[f[0]]))
        out = np.array([pt[0] - cx, pt[1] - cy, 0.0])
        if np.dot(nrm, out) < 0:
            nrm = -nrm
        Vr, Fr = JG.build_rivet(pt - nrm * 0.0004, nrm, 8, 0)
        Fr = [f2 if np.dot(np.cross(Vr[f2[1]] - Vr[f2[0]], Vr[f2[2]] - Vr[f2[0]]), nrm) > 0 else f2[::-1] for f2 in Fr]
        ex.add(Vr, Fr, 1, box_uv(Vr, Fr, 0.02), orient=False)
        placed += 1
    kit.log("rivets", placed, "loops 7 + keeper, belt stations 72")
    EV, EF, EM, EUV0 = ex.arrays()
    extras = make_object(f"jeans_{SEX}_extras", EV, EF, EM, EUV0, UV1=np.zeros((sum(len(f) for f in EF), 2)))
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
    c0, e0 = cloth.copy(), extras.copy()
    c0.data, e0.data = cloth.data.copy(), extras.data.copy()
    for o in (c0, e0):
        bpy.context.scene.collection.objects.link(o)
    lod0 = kit.join([c0, e0], f"SKM_jeans_{SEX}_LOD0")
    set_attrs(lod0, crotch)
    kit.transfer_weights(sk, lod0)
    kit.limit_and_normalize(lod0)
    kit.log("LOD0 tris", kit.tri_count(lod0), "cloth", len(Fb), "extras", kit.tri_count(extras))
    # --- the high master: the refined drape, solid, plus the same hard parts
    Vh, Fh, _uvh, _k = weld(res["X"], res["F"], res["UV"], res["seam"])
    high_c = kit.mesh_from(f"jeans_{SEX}_high_cloth", Vh, [list(f) for f in Fh], smooth=True)
    kit.only([high_c])
    if "--sheet" not in A:
        m = high_c.modifiers.new("solid", 'SOLIDIFY')
        m.thickness = 0.0018
        m.offset = 0.0
        bpy.ops.object.modifier_apply(modifier=m.name)
    e1 = extras.copy()
    e1.data = extras.data.copy()
    bpy.context.scene.collection.objects.link(e1)
    high = kit.join([high_c, e1], f"jeans_{SEX}_high")
    kit.log("high tris", kit.tri_count(high))
    files = {}
    if BAKE:
        prefix = os.path.join(OUT, f"T_jeans_{SEX}")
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
        n_ex = kit.tri_count(extras)
        ex_t = max(int(tot * EXTRAS_SHARE[i]), 60)
        cl_t = tot - ex_t
        cl = PL.make_lod(cloth, f"cl{i}", cl_t)
        ex_l = PL.make_lod(extras, f"ex{i}", ex_t)
        lod = kit.join([cl, ex_l], f"SKM_jeans_{SEX}_LOD{i}")
        set_attrs(lod, crotch)
        kit.transfer_weights(sk, lod)
        kit.limit_and_normalize(lod)
        lods.append(lod)
        if BAKE:
            for mm in lod.data.materials:
                pass
    for o in lods:
        o.parent = rig
        o.matrix_parent_inverse = o.matrix_parent_inverse.__class__.Identity(4)
        if not any(md.type == 'ARMATURE' for md in o.modifiers):
            o.modifiers.new("rig", "ARMATURE").object = rig
    rep = {"sex": SEX, "px": PX, "lods": {}, "rivets": placed, "belt_loops": 7, "keeper": 1, "z_band": [z_bot, z_top], "crotch": crotch}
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
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, f"jeans_{SEX}_master.blend"), compress=True)
    PL.to_centimetres(rig, lods)
    for i, o in enumerate(lods):
        PL.export_fbx(rig, [o], os.path.join(OUT, f"SKM_jeans_{SEX}_LOD{i}.fbx"))
    json.dump(rep, open(os.path.join(OUT, f"jeans_{SEX}_report.json"), "w"), indent=1)
    kit.log("DONE jeans", SEX)


main()
