"""P039 · zombie occupation outfits 1 (office) and 2 (work / hi-vis), Female + Male MetaHuman. Blender only.

Run (one outfit + one sex per call; the stages are re-runnable):
  python tools/night/turn.py -- <blender.exe> -b --python tools/P035_ZombieLook_WaveOne/zombies/outfits_office_work.py -- STAGE OUTFIT SEX
  STAGE  geo     pieces -> work/gated/zombies/outfits_work/<outfit>_<S>_geo.blend (shells from the MetaHuman skin, trimmed)
         prep    join, UV0/UV1, MetaHuman weights, TearZone, PartTint, LOD0-3 -> ..._prep.blend
         bake    2K Normal / AO / Tear on UV1, master .blend + LOD0-3 FBX -> assets/zombies/outfits/<outfit>/
         render  review pictures (base body and the P037 gaunt body) -> outfits_work/pics_<outfit>_<S>_*.png
         all     geo + prep + bake + render (separate Blender processes are cleaner: run the stages one by one)
         sheet   (no OUTFIT/SEX) the two Nx2 review sheets in work/gated/zombies/
  OUTFIT office | work       SEX F | M

Method (S127 lesson): no cloth sim wrapping the body. Every skin-shaped garment is a smooth, loose, closed shell made from
the MetaHuman skin (subdivide -> push along the normals by an ease that depends on the body zone -> voxel remesh ->
quadriflow to the tri budget), then trimmed with exact planar / ellipse boundaries. Zombie look: big ease (hangs off the
bones), shirt hems hang free above the crotch (open underneath), trousers sag on the hips, hems are ragged. Folds are
displaced on the voxel mesh and baked into the low mesh's normal map. Collar, tie, hat are built by hand.
Units: metres, body faces -Y, Z up, the character's left is +X.
"""
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools", "P258_Clothes_WaveThree", "characters", "authored_garments", "polo"))

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector, noise
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree

import pkit
from pkit import Body, boundary_loops, only, smoothstep, vert_adj

WORK = os.path.join(ROOT, "work", "gated", "zombies", "outfits_work")
OUTA = os.path.join(ROOT, "assets", "zombies", "outfits")
GATED = os.path.join(ROOT, "work", "gated", "zombies")
os.makedirs(WORK, exist_ok=True)

TILE = 0.08                                   # UV0 fabric tile, m
LOD_SHARE = (None, 0.52, 0.25)                # of LOD0; LOD3 is capped at 480 tris
PX = int(os.environ.get("PX", "2048"))

# part id -> tint (neutral, grimy cloth). Kept in the vertex colour 'PartTint' (corner colour, RGB), id in face attr 'part'.
PARTS = {
    "shirt": (0, (0.62, 0.60, 0.54)), "collar": (1, (0.66, 0.64, 0.58)), "tie": (2, (0.09, 0.10, 0.13)),
    "trousers": (3, (0.13, 0.13, 0.145)), "belt": (4, (0.045, 0.036, 0.03)), "shoes": (5, (0.04, 0.032, 0.028)),
    "tee": (6, (0.36, 0.36, 0.34)), "vest": (7, (0.36, 0.31, 0.20)), "strip": (8, (0.36, 0.36, 0.33)),
    "workpants": (9, (0.25, 0.21, 0.155)), "boots": (10, (0.10, 0.075, 0.055)), "hat": (11, (0.58, 0.46, 0.15)),
    "patch": (12, (0.17, 0.14, 0.105)),
}


def log(*a):
    print("[P039]", *a, flush=True)


# ====================================================================================================================
# body context
# ====================================================================================================================
class Ctx:
    def __init__(self, sex):
        self.sex = sex
        self.b = Body(sex)
        b = self.b
        self.j = b.j
        kd = KDTree(len(b.fco))
        for i, p in enumerate(b.fco):
            kd.insert(p, i)
        kd.balance()
        self.kd = kd
        self.label = np.zeros(len(b.fco), np.int8)
        self.label[:b.n][b.arm_l] = 1
        self.label[:b.n][b.arm_r] = -1
        self.up_l = b.j["upperarm_l"]
        self.lo_l = b.j["lowerarm_l"]
        self.hand_l = b.j["hand_l"]
        self.arm_axis = (self.lo_l - self.up_l) / np.linalg.norm(self.lo_l - self.up_l)
        self.arm_len = float(np.linalg.norm(self.lo_l - self.up_l))
        self.fore_axis = (self.hand_l - self.lo_l) / np.linalg.norm(self.hand_l - self.lo_l)
        self.fore_len = float(np.linalg.norm(self.hand_l - self.lo_l))
        self.neck = b.j["neck_01"].copy()
        self.pelvis_z = float(b.j["pelvis"][2])
        self.crotch_z = self.pelvis_z - 0.175      # measured on F (0.754); the male anatomy fools the midline scan
        self.cy = float(b.j["pelvis"][1])
        self.foot_y = float(b.j["foot_l"][1])
        log(sex, "pelvis", round(self.pelvis_z, 3), "crotch", round(self.crotch_z, 3), "arm", round(self.arm_len, 3), round(self.fore_len, 3))

    def _crotch(self):
        co = self.b.co
        for z in np.arange(self.pelvis_z - 0.05, 0.5, -0.004):
            m = (np.abs(co[:, 2] - z) < 0.004) & (np.abs(co[:, 0]) < 0.006)
            if m.sum() < 2:
                return float(z)
        return 0.78

    def lab(self, P):
        return self.label[self.kd.find(P)[1]]

    def arm_t(self, P, side):
        P = np.asarray(P, float)
        if side < 0:
            P = P * np.array([-1, 1, 1])
        t_up = (P - self.up_l) @ self.arm_axis
        t_fo = (P - self.lo_l) @ self.fore_axis
        return np.where(t_up < self.arm_len, t_up, self.arm_len + np.maximum(t_fo, 0.0))


# ====================================================================================================================
# generic mesh helpers
# ====================================================================================================================
def bm_of(ob):
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    return bm


def bvh_of(ob):
    bm = bm_of(ob)
    t = BVHTree.FromBMesh(bm)
    bm.free()
    return t


def islands(bm):
    bm.faces.ensure_lookup_table()
    seen, out = set(), []
    for f in bm.faces:
        if f.index in seen:
            continue
        stack, isl = [f], []
        seen.add(f.index)
        while stack:
            a = stack.pop()
            isl.append(a)
            for e in a.edges:
                for b in e.link_faces:
                    if b.index not in seen:
                        seen.add(b.index)
                        stack.append(b)
        out.append(isl)
    out.sort(key=len, reverse=True)
    return out


def keep_islands(bm, n=1):
    for isl in islands(bm)[n:]:
        bmesh.ops.delete(bm, geom=isl, context="FACES")
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()


def tri_count(me):
    return sum(len(p.vertices) - 2 for p in me.polygons)


def bisect(bm, co, no, sel=None):
    """bisect the whole bmesh, or only the faces for which sel(center) is true"""
    if sel is None:
        geom = list(bm.verts) + list(bm.edges) + list(bm.faces)
    else:
        fs = [f for f in bm.faces if sel(np.array(f.calc_center_median()[:]))]
        es = list({e for f in fs for e in f.edges})
        vs = list({v for f in fs for v in f.verts})
        geom = vs + es + fs
    bmesh.ops.bisect_plane(bm, geom=geom, plane_co=Vector(co), plane_no=Vector(no))


def cut_by(bm, fn):
    bm.faces.ensure_lookup_table()
    dele = [f for f in bm.faces if fn(np.array(f.calc_center_median()[:]))]
    bmesh.ops.delete(bm, geom=dele, context="FACES")
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()


def loops_of(bm):
    bm.verts.ensure_lookup_table()
    return [l for l in boundary_loops(bm) if len(l) > 3]


def loop_xyz(bm, loop):
    return np.array([bm.verts[i].co[:] for i in loop])


def smooth_loop(bm, loop, iters=3):
    P = loop_xyz(bm, loop)
    for _ in range(iters):
        P = 0.5 * P + 0.25 * (np.roll(P, 1, 0) + np.roll(P, -1, 0))
    for i, p in zip(loop, P):
        bm.verts[i].co = Vector(p)


def snap_to(bvh, bm, loop, fn=None):
    """move the loop's verts to fn(p) (a new target) then onto the nearest surface of bvh (the untrimmed hi shell)"""
    for i in loop:
        v = bm.verts[i]
        p = Vector(fn(np.array(v.co[:]))) if fn else v.co.copy()
        loc = bvh.find_nearest(p)[0]
        v.co = loc if loc is not None else p


def new_mesh_obj(name, verts, faces, part):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(map(float, v)) for v in verts], [], [tuple(map(int, f)) for f in faces])
    me.update()
    for p in me.polygons:
        p.use_smooth = True
    ob = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(ob)
    set_part(ob, part)
    return ob


def set_part(ob, part, mask=None):
    me = ob.data
    a = me.attributes.get("part") or me.attributes.new("part", "INT", "FACE")
    vals = np.full(len(me.polygons), PARTS[part][0] if isinstance(part, str) else part, np.int32)
    if mask is not None:
        old = np.empty(len(me.polygons), np.int32)
        a.data.foreach_get("value", old)
        vals = np.where(mask, vals, old)
    a.data.foreach_set("value", vals)


def finish(ob, bm, part):
    bm.to_mesh(ob.data)
    bm.free()
    for p in ob.data.polygons:
        p.use_smooth = True
    ob.data.update()
    set_part(ob, part)


# ====================================================================================================================
# the shell: skin region -> eased, smooth, closed -> voxel -> quadriflow
# ====================================================================================================================
def build_shell(c, name, keep_face, ease_fn, quads, nkeep=1, voxel=0.006, smooth=6, flat_floor=False, seed=1):
    bm = bmesh.new()
    verts = [bm.verts.new(p) for p in c.b.fco]
    for f in c.b.ffaces:
        try:
            bm.faces.new([verts[i] for i in f])
        except ValueError:
            pass
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=2e-4)
    bm.faces.ensure_lookup_table()
    dele = []
    for f in bm.faces:
        cen = np.array(f.calc_center_median()[:])
        if not keep_face(cen, int(c.lab(cen))):
            dele.append(f)
    bmesh.ops.delete(bm, geom=dele, context="FACES")
    keep_islands(bm, nkeep)
    me = bpy.data.meshes.new(name + "_reg")
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name + "_reg", me)
    bpy.context.collection.objects.link(ob)
    only([ob])
    md = ob.modifiers.new("sub", "SUBSURF")
    md.levels = 2
    md.render_levels = 2
    bpy.ops.object.modifier_apply(modifier="sub")
    n = len(me.vertices)
    V = np.empty(n * 3)
    me.vertices.foreach_get("co", V)
    V = V.reshape(-1, 3)
    N = np.empty(n * 3)
    me.vertices.foreach_get("normal", N)
    N = N.reshape(-1, 3)
    lab = np.array([c.lab(p) for p in V])
    V = V + N * ease_fn(V, N, lab)[:, None]
    me.vertices.foreach_set("co", V.ravel())
    me.update()
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.holes_fill(bm, edges=[e for e in bm.edges if e.is_boundary], sides=0)
    bm.to_mesh(me)
    bm.free()
    pre = me.copy()
    hi = low = None
    for att, vx in enumerate((voxel, voxel * 1.08, voxel * 0.92, voxel * 1.16, voxel * 1.25)):
        if att:
            old = ob.data
            ob.data = pre.copy()
            me = ob.data
            bpy.data.meshes.remove(old)
        me.remesh_voxel_size = vx
        me.remesh_voxel_adaptivity = 0.0
        only([ob])
        bpy.ops.object.voxel_remesh()
        if smooth:
            sm = ob.modifiers.new("sm", "SMOOTH")
            sm.factor = 0.6
            sm.iterations = smooth
            bpy.ops.object.modifier_apply(modifier="sm")
        bm = bmesh.new()
        bm.from_mesh(me)
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bmesh.ops.triangulate(bm, faces=bm.faces)
        if flat_floor:
            for v in bm.verts:
                v.co.z = max(v.co.z, 0.0)
            bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=2e-5)
            bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=2e-5)
            bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bad = sum(1 for e in bm.edges if not e.is_manifold)
        bm.to_mesh(me)
        bm.free()
        ob.name = me.name = name + "_hi"
        hi = ob
        log(name, "voxel", round(vx, 4), "tris", len(me.polygons), "non-manifold edges", bad)
        if bad:
            continue
        low = hi.copy()
        low.data = hi.data.copy()
        low.name = low.data.name = name
        bpy.context.collection.objects.link(low)
        only([low])
        dm = low.modifiers.new("d", "DECIMATE")
        dm.ratio = min(1.0, 50000.0 / max(len(low.data.polygons), 1))
        bpy.ops.object.modifier_apply(modifier="d")
        bpy.ops.object.quadriflow_remesh(mode="FACES", target_faces=int(quads), use_mesh_symmetry=False, use_preserve_sharp=False,
                                         use_preserve_boundary=False, seed=seed)
        if len(low.data.polygons) <= quads * 1.7:
            break
        log(name, "quadriflow refused, retrying", len(low.data.polygons))
        if att == 4:   # last resort: keep the triangles, collapse them to the quad budget x2
            only([low])
            dm = low.modifiers.new("d2", "DECIMATE")
            dm.ratio = min(1.0, 2.0 * quads / max(len(hi.data.polygons), 1))
            low.data = hi.data.copy()
            bpy.ops.object.modifier_apply(modifier="d2")
            log(name, "fallback decimate polys", len(low.data.polygons))
            break
        bpy.data.objects.remove(low)
        low = None
    assert low is not None, name + ": no manifold voxel mesh"
    if flat_floor:
        for v in low.data.vertices:
            v.co.z = max(v.co.z, 0.0)
    log(name, "quadriflow verts", len(low.data.vertices), "polys", len(low.data.polygons))
    return hi, low


def fold_detail(ob, amp=0.0016, seed=0, heavy=False):
    """fold / crease displacement on the hi mesh (vectorised sines + a few noise lookups)"""
    me = ob.data
    n = len(me.vertices)
    V = np.empty(n * 3)
    me.vertices.foreach_get("co", V)
    V = V.reshape(-1, 3)
    N = np.empty(n * 3)
    me.vertices.foreach_get("normal", N)
    N = N.reshape(-1, 3)
    # low-frequency noise on a coarse grid for the domain warp
    d = np.zeros(n)
    rng = np.random.default_rng(seed + 3)
    ph = rng.random(6) * 6.28
    w = (np.sin(V[:, 0] * 31 + ph[0]) * np.sin(V[:, 2] * 23 + ph[1]) + np.sin(V[:, 1] * 27 + V[:, 2] * 11 + ph[2])) * 0.9
    k = 34.0 if heavy else 52.0
    d = (np.sin(V[:, 0] * k + w + V[:, 1] * 17 + ph[3]) * 0.55
         + np.sin(V[:, 2] * (22 if heavy else 36) + V[:, 0] * 14 + 0.8 * w + ph[4]) * 0.35
         + np.sin(V[:, 0] * 150 + V[:, 2] * 90 + 2.0 * w + ph[5]) * 0.18)
    V = V + N * (d * amp)[:, None]
    me.vertices.foreach_set("co", V.ravel())
    me.update()


# ====================================================================================================================
# ease profiles (metres along the skin normals): loose, hanging
# ====================================================================================================================
def ease_top(c, base, belly, sleeve0, sleeve1, hem_z, flare, shoulder_k=0.45):
    waist_z = float(c.j["spine_02"][2])
    sh_z = float(c.j["spine_05"][2])

    def fn(V, N, lab):
        e = np.full(len(V), base)
        e += belly * np.exp(-((V[:, 2] - waist_z) / 0.16) ** 2) * (0.6 + 0.4 * np.clip(-N[:, 1] + 0.4, 0, 1))
        e += flare * smoothstep(hem_z + 0.20, hem_z - 0.02, V[:, 2])
        e *= 1 - shoulder_k * smoothstep(sh_z + 0.03, sh_z + 0.11, V[:, 2])
        Vm = V * np.where(lab[:, None] < 0, [-1, 1, 1], [1, 1, 1])
        t = np.clip(c.arm_t(Vm, 1) / (c.arm_len + c.fore_len), 0, 1)
        arm = sleeve0 + (sleeve1 - sleeve0) * t
        return np.where(lab != 0, arm, e)
    return fn


def ease_legs(c, hip, thigh, knee, ankle, waist_z, waist_extra, inner_k=0.30):
    zk = float(c.j["calf_l"][2])
    xs = [0.07, zk, c.pelvis_z - 0.12, c.pelvis_z + 0.02]
    ys = [ankle, knee, thigh, hip]

    def fn(V, N, lab):
        z = V[:, 2]
        e = np.interp(z, xs, ys)
        inward = np.clip(-N[:, 0] * np.sign(V[:, 0]), 0, 1)
        e = e * (1 - (1 - inner_k) * inward)
        e = e + waist_extra * smoothstep(waist_z - 0.10, waist_z, z)
        return e
    return fn


def ease_foot(sole, upper, toe, top_z):
    def fn(V, N, lab):
        e = np.where(V[:, 2] < 0.03, sole, upper)
        e = e + toe * np.clip(-N[:, 1], 0, 1)
        return e
    return fn


# ====================================================================================================================
# pieces
# ====================================================================================================================
def theta_of(c, cen):
    """angle round the body axis, 0 = front (-Y), + toward the character's left (+X)"""
    return math.atan2(cen[0], -(cen[1] - c.cy))


def neck_ellipse(c, gap):
    b = c.b
    nz = float(c.neck[2])
    m = (np.abs(b.fco[:, 2] - (nz + 0.01)) < 0.012) & (np.abs(b.fco[:, 0]) < 0.1) & (np.abs(b.fco[:, 1] - c.neck[1]) < 0.1)
    P = b.fco[m]
    A = float(np.abs(P[:, 0]).max()) + gap
    B = float((P[:, 1].max() - P[:, 1].min()) / 2) + gap
    CY = float((P[:, 1].max() + P[:, 1].min()) / 2)
    return A, B, CY


def make_top(c, name, part, hem_z, sleeve_t, ease_fn, quads, hem_fn, ell, vopen=None, strips=None, seed=1):
    """a shirt-like top. sleeve_t: metres along the arm (< arm_len: upper arm; more: into the forearm).
    hem_fn(theta) -> z of the hem at that angle (>= hem_z). ell=(A,B,CY) neck opening; vopen=(depth, half-slope) front V."""
    MARG = 0.05
    ztop = float(c.neck[2]) + 0.045
    nz = float(c.neck[2])
    A, B, CY = ell

    def keep(cen, lb):
        if cen[2] < hem_z - MARG or cen[2] > ztop:
            return False
        if lb != 0 and c.arm_t(cen, lb) > sleeve_t + MARG:
            return False
        return True
    hi, low = build_shell(c, name, keep, ease_fn, quads, seed=seed)
    bm = bm_of(low)
    bvh = bvh_of(hi)
    for side in (1, -1):
        if sleeve_t <= c.arm_len:
            a = c.arm_axis * np.array([side, 1, 1])
            co = c.up_l * np.array([side, 1, 1]) + a * sleeve_t
        else:
            a = c.fore_axis * np.array([side, 1, 1])
            co = c.lo_l * np.array([side, 1, 1]) + a * (sleeve_t - c.arm_len)
        bisect(bm, co, a, sel=lambda cen, s=side: cen[0] * s > 0.09)
    bisect(bm, (0, 0, hem_z), (0, 0, 1))
    if strips:
        for co, no, sel in strips["planes"]:
            bisect(bm, co, no, sel=sel)
    if vopen:
        depth, k = vopen
        apex = nz - depth
        for sgn in (1, -1):
            nrm = Vector((sgn, 0, -k)).normalized()
            bisect(bm, (0, 0, apex), nrm, sel=lambda cen: cen[1] < CY - 0.03 and abs(cen[0]) < 0.07 and apex - 0.03 < cen[2] < nz + 0.08)

    def kill(cen):
        z = cen[2]
        if z < hem_fn(theta_of(c, cen)) - 1e-5:
            return True
        lb = int(c.lab(cen))
        if lb != 0 and abs(cen[0]) > 0.09 and c.arm_t(cen, lb) > sleeve_t + 1e-5:
            return True
        if z > nz - 0.06:
            q = np.array([cen[0] / A, (cen[1] - CY) / B])
            if q @ q < 1.0:
                return True
        if z > nz + 0.07:
            return True
        if vopen:
            depth, k = vopen
            if cen[1] < CY - 0.012 and z > nz - depth and abs(cen[0]) < k * (z - (nz - depth)) + 1e-6 and z < nz + 0.05:
                return True
        return False
    cut_by(bm, kill)
    keep_islands(bm, 1)
    for lp in loops_of(bm):
        P = loop_xyz(bm, lp)
        cen = P.mean(0)
        smooth_loop(bm, lp, 2)
        if cen[2] < hem_z + 0.12 and abs(cen[0]) < 0.09:      # the hem: land it on its angle function
            snap_to(bvh, bm, lp, lambda p: np.array([p[0], p[1], hem_fn(theta_of(c, p))]))
        else:
            snap_to(bvh, bm, lp)
    finish(low, bm, part)
    if strips:
        m = np.array([strips["pred"](np.array(p.center[:])) for p in low.data.polygons])
        set_part(low, "strip", mask=m)
    return hi, low, bvh


def make_trousers(c, name, part, hem_zl, hem_zr, waist_z, tilt, ease_fn, quads, ragged=(0.0, 0.0), seed=2):
    """long trousers: waist plane (tilted: low in front), hems per leg (z, optional ragged amplitude)"""
    MARG = 0.05
    foot_y = c.foot_y
    zlo = min(hem_zl, hem_zr)

    def keep(cen, lb):
        if lb != 0 or cen[2] < zlo - MARG or cen[2] > waist_z + MARG + 0.04:
            return False
        if cen[2] < 0.16 and cen[1] < foot_y - 0.045:
            return False
        return True
    hi, low = build_shell(c, name, keep, ease_fn, quads, seed=seed)
    bm = bm_of(low)
    bvh = bvh_of(hi)
    nrm = Vector((0, -tilt, 1)).normalized()
    cop = Vector((0, c.cy, waist_z))

    def above(cen):
        return (Vector(cen) - cop).dot(nrm) > 0

    def hem_of(cen, amp=None):
        side = 1 if cen[0] > 0 else -1
        base = hem_zl if side > 0 else hem_zr
        a = ragged[0] if side > 0 else ragged[1]
        if a <= 0:
            return base
        th = math.atan2(cen[1] - float(c.j["calf_l"][1]), cen[0] - side * 0.10)
        return base + a * (0.5 + 0.5 * noise.noise(Vector((th * 1.6, side * 3.1, seed + 0.3)))) + 0.4 * a * math.sin(th * 7 + side)

    bisect(bm, (0, c.cy, waist_z), nrm)

    def kill(cen):
        if above(cen):
            return True
        if cen[2] < hem_of(cen) - 1e-5:
            return True
        return False
    cut_by(bm, kill)
    keep_islands(bm, 1)
    for lp in loops_of(bm):
        P = loop_xyz(bm, lp)
        cen = P.mean(0)
        smooth_loop(bm, lp, 2)
        if cen[2] > waist_z - 0.25:
            snap_to(bvh, bm, lp)
        else:
            snap_to(bvh, bm, lp, lambda p: np.array([p[0], p[1], hem_of(p)]))
    finish(low, bm, part)
    return hi, low, bvh


def make_shoe(c, name, part, side, top_fn, ease_fn, quads, seed=3):
    """one shoe / boot: the foot's skin below the throat line, flat floor; top_fn(y) -> z of the opening"""
    zmax = top_fn(c.foot_y) + 0.05

    def keep(cen, lb):
        return lb == 0 and cen[0] * side > 0.02 and cen[2] < zmax

    hi, low = build_shell(c, f"{name}_{'l' if side > 0 else 'r'}", keep, ease_fn, quads, voxel=0.0045, smooth=1, flat_floor=True, seed=seed)
    bm = bm_of(low)
    bvh = bvh_of(hi)
    cut_by(bm, lambda cen: cen[2] > top_fn(cen[1]))
    keep_islands(bm, 1)
    for lp in loops_of(bm):
        smooth_loop(bm, lp, 2)
        snap_to(bvh, bm, lp)
    finish(low, bm, part)
    return hi, low, bvh


def hang_collar(c, shirt_bvh, ell, nz, gap_deg=24, n=26, stand=0.026, leaf=0.050, tip=0.040):
    """a real stand + folded leaf collar along the neck ellipse, open at the front (the tie goes there). Returns verts, faces."""
    A, B, CY = ell
    rows = 4
    verts, faces = [], []
    th0, th1 = math.radians(gap_deg) / 2, 2 * math.pi - math.radians(gap_deg) / 2
    ths = np.linspace(th0, th1, n)
    grid = []
    for th in ths:
        s, co_ = math.sin(th), math.cos(th)
        # front = th 0 -> y = CY - B
        ex, ey = A * s, CY - B * co_
        r = np.array([s, -co_])                         # outward in xy (approx.)
        hit = shirt_bvh.ray_cast(Vector((ex * 1.18, ey + (-co_) * 0.0 + (ey - CY) * 0.18, 1.9)), Vector((0, 0, -1)))
        zs = hit[0].z if hit[0] is not None else float(c.neck[2]) - 0.02
        front = max(0.0, math.cos(th)) ** 1.5           # 1 at the front, 0 at the back
        base = np.array([ex, ey, zs - 0.004])
        inner0 = base - np.append(r, 0) * 0.003
        top = inner0 + np.array([0, 0, stand * (0.75 + 0.25 * (1 - front))]) - np.append(r, 0) * 0.003
        fold = top + np.append(r, 0) * 0.009 + np.array([0, 0, 0.004])
        L = leaf + (tip - leaf + 0.03) * front * 0 + 0.028 * front
        low_pt = fold + np.append(r, 0) * (0.018 + 0.012 * front) - np.array([0, 0, L])
        # land the leaf's lower edge on the shirt
        ph = shirt_bvh.ray_cast(Vector((low_pt[0], low_pt[1], 1.9)), Vector((0, 0, -1)))
        if ph[0] is not None and low_pt[2] < ph[0].z + 0.004:
            low_pt[2] = ph[0].z + 0.004
        grid.append([inner0, top, fold, low_pt])
    for i, col in enumerate(grid):
        for p in col:
            verts.append(p)
    for i in range(n - 1):
        for r in range(rows - 1):
            a, b = i * rows + r, (i + 1) * rows + r
            faces.append((a, b, b + 1, a + 1))
    return verts, faces


def make_tie(c, shirt_bvh, ell, nz, sway=0.035, name="tie"):
    """a loose crooked necktie: knot below the collar gap, the blade hangs on the shirt, swings out toward the hem"""
    A, B, CY = ell
    zf = shirt_bvh.ray_cast(Vector((0, CY - B * 1.3, 1.9)), Vector((0, 0, -1)))
    ztop = nz - 0.085 + 0.018
    n_t = 13
    L = 0.43
    verts, faces = [], []
    # the knot: a small tapered ring box
    kn_w = [0.034, 0.046, 0.038]
    kn_z = [ztop + 0.014, ztop - 0.014, ztop - 0.042]
    kx = 0.004
    ring = []
    for w, z in zip(kn_w, kn_z):
        hit = shirt_bvh.ray_cast(Vector((kx, CY - B * 1.5 - 0.1, z)), Vector((0, 1, 0)))
        y0 = hit[0].y if hit[0] is not None else CY - B
        ring.append([(kx - w / 2, y0 - 0.011, z), (kx + w / 2, y0 - 0.011, z), (kx + w / 2 * 0.8, y0 - 0.002, z + 0.001), (kx - w / 2 * 0.8, y0 - 0.002, z + 0.001)])
    for r in ring:
        verts += r
    for r in range(2):
        for k in range(4):
            a, b = r * 4 + k, r * 4 + (k + 1) % 4
            faces.append((a, b, b + 4, a + 4))
    faces.append((0, 1, 2, 3))
    base_i = len(verts)
    # blade
    z0 = ring[-1][0][2]
    zbot = z0 - L
    prev = None
    rows = []
    for i in range(n_t):
        t = i / (n_t - 1)
        z = z0 - L * t
        x = kx + sway * t + 0.02 * math.sin(t * 2.7)
        hit = shirt_bvh.ray_cast(Vector((x, CY - B * 1.5 - 0.3, z)), Vector((0, 1, 0)))
        if hit[0] is None:
            continue
        p = hit[0]
        nrm = hit[1]
        out = 0.007 + 0.045 * t * t                       # hangs free, swings out
        p = Vector(p) + nrm * out
        w = 0.016 + 0.040 * smoothstep(0.0, 0.55, t) * (1.0 - 0.0)
        if i == n_t - 1:
            w *= 0.15
        side = Vector((1, 0, 0))
        side = (side - nrm * side.dot(nrm)).normalized()
        rows.append((p - side * w / 2, p, p + side * w / 2))
    for r in rows:
        verts += list(r)
    m = len(rows)
    for i in range(m - 1):
        for k in range(2):
            a = base_i + i * 3 + k
            b = base_i + (i + 1) * 3 + k
            faces.append((a, a + 1, b + 1, b))
    return verts, faces


def make_hat(c, name="hat"):
    """a hard hat: dome with a crest ridge, a short brim all round and a longer peak, sitting a little crooked"""
    b = c.b
    hz = float(c.j["head"][2])
    m = (b.fco[:, 2] > hz + 0.03) & (np.abs(b.fco[:, 0]) < 0.14) & (np.abs(b.fco[:, 1] - c.j["head"][1]) < 0.16)
    P = b.fco[m]
    top = float(P[:, 2].max())
    hw = float(np.percentile(np.abs(P[P[:, 2] > top - 0.09][:, 0]), 98))
    ys = P[P[:, 2] > top - 0.09][:, 1]
    hd = float((ys.max() - ys.min()) / 2)
    cy = float((ys.max() + ys.min()) / 2)
    rx, ry = hw + 0.016, hd + 0.016
    zb = top - 0.075
    H = 0.100
    nseg = 20
    rings = []     # (radius scale, z offset, brim)
    phis = [0, 18, 36, 54, 70, 82, 90]
    for ph in phis:
        a = math.radians(ph)
        rings.append((math.sin(a), H * math.cos(a), 0.0))
    rings.append((1.0, -0.004, 0.010))     # brim lip
    rings.append((1.0, -0.010, 0.014))
    rings.append((0.93, -0.012, 0.0))      # underside back in
    verts, faces = [], []
    for ri, (rs, dz, brim) in enumerate(rings):
        for k in range(nseg):
            th = 2 * math.pi * k / nseg
            s, co_ = math.sin(th), -math.cos(th)         # th=0 front (-Y)
            front = max(0.0, -co_ * -1) if False else max(0.0, math.cos(th))
            pk = 0.034 * front ** 2 if brim > 0 else 0.0   # the peak
            x = s * (rx * rs + brim + pk * 0.3)
            y = co_ * (ry * rs + brim + pk)
            z = zb + dz
            if ri <= 5:
                z += 0.0065 * math.exp(-((x / 0.014) ** 2)) * (1 - ri / 6.0)    # the crest ridge along the dome
            verts.append((x, y, z))
    for ri in range(len(rings) - 1):
        for k in range(nseg):
            a, b_ = ri * nseg + k, ri * nseg + (k + 1) % nseg
            faces.append((a, b_, b_ + nseg, a + nseg))
    verts.append((0, 0, zb + H))
    top_i = len(verts) - 1
    for k in range(nseg):
        faces.append((k, top_i, (k + 1) % nseg)) if False else None
    ob = new_mesh_obj(name, verts, faces, "hat")
    # a little crooked: tipped back 9 deg and 5 deg to one side, about the dome's base centre
    pivot = Vector((0, cy, zb))
    R = Matrix.Rotation(math.radians(-9), 4, "X") @ Matrix.Rotation(math.radians(5), 4, "Y")
    T = Matrix.Translation(Vector((0.004, cy, 0.0)))
    for v in ob.data.vertices:
        p = Vector(v.co) + Vector((0, 0, 0))
        v.co = T @ (pivot + R @ (p - Vector((0, 0, 0)) - Vector((0, 0, 0))) - pivot * 0) if False else p
    for v in ob.data.vertices:
        p = Vector(v.co)
        p = (R @ (p - Vector((0, 0, zb)))) + Vector((0, 0, zb))
        v.co = p + Vector((0.004, cy, 0.0))
    ob.data.update()
    return ob


# ====================================================================================================================
# stage geo
# ====================================================================================================================
def stage_geo(outfit, sex):
    c = Ctx(sex)
    j = c.j
    pieces = []     # (low obj, hi obj or None)
    ell_open = neck_ellipse(c, 0.030)
    nz = float(c.neck[2])
    hem_z = c.crotch_z + 0.06
    waist_z = c.pelvis_z + 0.005
    tilt = 0.30

    # ---- trousers first: the shirts need their waist -------------------------------------------------------------------
    def shirt_tail(th):
        return hem_z + 0.040 * (1 - math.cos(2 * th)) / 2 + (0.006 if th > 0 else 0.0)

    if outfit == "office":
        ef = ease_legs(c, hip=0.022, thigh=0.042, knee=0.052, ankle=0.060, waist_z=waist_z, waist_extra=0.018, inner_k=0.42)
        th, tl, _ = make_trousers(c, "trousers", "trousers", 0.095, 0.095, waist_z, tilt, ef, 1250, ragged=(0.0, 0.10), seed=5)
        pieces.append((tl, th))
        # shirt: untucked, loose, sleeves to the wrists, open collar
        ef = ease_top(c, 0.026, 0.036, 0.032, 0.044, hem_z, 0.020)
        sh, sl, sbvh = make_top(c, "shirt", "shirt", hem_z, c.arm_len + 0.93 * c.fore_len, ef, 950, shirt_tail, ell_open, vopen=(0.085, 0.55), seed=7)
        pieces.append((sl, sh))
        # collar + tie
        cv, cf = hang_collar(c, sbvh, ell_open, nz)
        pieces.append((new_mesh_obj("collar", cv, cf, "collar"), None))
        tv, tf = make_tie(c, sbvh, ell_open, nz)
        pieces.append((new_mesh_obj("tie", tv, tf, "tie"), None))
        # dress shoes
        top_fn = lambda y: min(0.100, max(0.050, 0.092 - 0.30 * max(0.0, c.foot_y - y) + 0.20 * max(0.0, y - c.foot_y)))
        ef = ease_foot(sole=0.016, upper=0.011, toe=0.024, top_z=0.09)
        for side in (1, -1):
            h_, l_, _ = make_shoe(c, "shoe", "shoes", side, top_fn, ef, 230)
            pieces.append((l_, h_))
    else:
        ef = ease_legs(c, hip=0.026, thigh=0.040, knee=0.048, ankle=0.060, waist_z=waist_z, waist_extra=0.010, inner_k=0.45)
        th, tl, _ = make_trousers(c, "trousers", "workpants", 0.150, 0.150, waist_z, tilt, ef, 1100, ragged=(0.0, 0.0), seed=6)
        pieces.append((tl, th))
        ef = ease_top(c, 0.020, 0.024, 0.024, 0.030, hem_z, 0.034)
        eh, el, ebvh = make_top(c, "tee", "tee", hem_z + 0.03, 0.55 * c.arm_len, ef, 520, lambda t: hem_z + 0.03 + 0.03 * (1 - math.cos(2 * t)) / 2,
                                neck_ellipse(c, 0.026), seed=8)
        pieces.append((el, eh))
        hem_v = c.pelvis_z - 0.075
        ef = ease_top(c, 0.042, 0.020, 0.042, 0.042, hem_v, 0.014, shoulder_k=0.25)
        wz, cz = float(j["spine_02"][2]) - 0.10, float(j["spine_03"][2]) + 0.05
        bands = [(wz, wz + 0.05), (cz, cz + 0.05)]
        torso_sel = lambda cen: abs(cen[0]) < 0.30
        planes = [((0, 0, z), (0, 0, 1), torso_sel) for b_ in bands for z in b_]
        for xv in (0.07, 0.105):
            for sg in (1, -1):
                planes.append(((sg * xv, 0, 0), (1, 0, 0), lambda cen: abs(cen[0]) < 0.14 and cen[2] < cz + 0.07))

        def spred(cen):
            if any(a <= cen[2] <= b_ for a, b_ in bands) and abs(cen[0]) < 0.30:
                return True
            return 0.07 <= abs(cen[0]) <= 0.105 and hem_v < cen[2] < cz + 0.05
        vh, vl, vbvh = make_top(c, "vest", "vest", hem_v, 0.03, ef, 580, lambda t: hem_v, neck_ellipse(c, 0.040), vopen=(0.100, 0.50),
                                strips=dict(planes=planes, pred=spred), seed=9)
        pieces.append((vl, vh))
        top_fn = lambda y: 0.205
        ef = ease_foot(sole=0.020, upper=0.014, toe=0.026, top_z=0.2)
        for side in (1, -1):
            h_, l_, _ = make_shoe(c, "boot", "boots", side, top_fn, ef, 320)
            pieces.append((l_, h_))
        pieces.append((make_hat(c), None))

    # ---- hi meshes get folds ------------------------------------------------------------------------------------------------
    for k, (lo, hi) in enumerate(pieces):
        if hi is not None:
            fold_detail(hi, amp=0.0022 if "boot" not in lo.name and "shoe" not in lo.name else 0.0006, seed=k, heavy=(outfit == "work"))
    # ---- store ----------------------------------------------------------------------------------------------------------------
    for lo, hi in pieces:
        tint_mesh(lo)
        lo.name = "L_" + lo.name
        if hi is not None:
            hi.name = "H_" + lo.name[2:]
    for o in list(bpy.data.objects):
        if not (o.name.startswith("L_") or o.name.startswith("H_")):
            bpy.data.objects.remove(o)
    tot = sum(tri_count(o.data) for o in bpy.data.objects if o.name.startswith("L_"))
    log("LOD0 tris per piece", {o.name: tri_count(o.data) for o in bpy.data.objects if o.name.startswith("L_")}, "total", tot)
    scn = bpy.context.scene
    scn["meta"] = json.dumps(dict(sex=sex, outfit=outfit, ell=list(ell_open), hem_z=hem_z, waist_z=waist_z, crotch_z=c.crotch_z, tris=tot))
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(WORK, f"{outfit}_{sex}_geo.blend"))



# ====================================================================================================================
# stage prep: join, UVs, weights, TearZone, LODs
# ====================================================================================================================
LEFT_KEYS = ("upperarm", "lowerarm", "hand", "thigh", "calf", "foot", "ball")


def stage_prep(outfit, sex):
    from pkit import RIGS
    bpy.ops.wm.open_mainfile(filepath=RIGS[sex])
    skin = [o for o in bpy.data.objects if o.name.endswith("_skin")][0]
    rig = bpy.data.objects["root"]
    gb = os.path.join(WORK, f"{outfit}_{sex}_geo.blend")
    with bpy.data.libraries.load(gb) as (src, dst):
        dst.objects = [n for n in src.objects if n.startswith("L_")]
    objs = []
    for o in dst.objects:
        bpy.context.scene.collection.objects.link(o)
        o.parent = None
        o.matrix_world = Matrix.Identity(4)
        objs.append(o)
    only(objs)
    bpy.ops.object.join()
    po = bpy.context.view_layer.objects.active
    po.name = po.data.name = f"{outfit}_{sex}_LOD0"
    me = po.data
    bm = bmesh.new()
    bm.from_mesh(me)
    big = [f for f in bm.faces if len(f.verts) > 4]
    bmesh.ops.triangulate(bm, faces=big, quad_method="BEAUTY", ngon_method="BEAUTY")
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.calc_area() < 1e-9], context="FACES")
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    bm.to_mesh(me)
    bm.free()
    me.validate()
    n = len(me.vertices)
    log("LOD0 tris", tri_count(me), "verts", n)
    V = np.array([v.co[:] for v in me.vertices])
    # ---- UV0 tile box projection; UV1 atlas
    uv0 = me.uv_layers.new(name="UV0")
    for p in me.polygons:
        ax_ = int(np.abs(np.array(p.normal[:])).argmax())
        for li in p.loop_indices:
            cc = V[me.loops[li].vertex_index]
            uv = (cc[0], cc[2]) if ax_ == 1 else ((cc[1], cc[2]) if ax_ == 0 else (cc[0], cc[1]))
            uv0.data[li].uv = (uv[0] / TILE, uv[1] / TILE)
    uv1 = me.uv_layers.new(name="UV1")
    me.uv_layers.active = uv1
    only([po])
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.004, area_weight=0.0, correct_aspect=True, scale_to_bounds=False)
    bpy.ops.uv.average_islands_scale()
    bpy.ops.uv.pack_islands(margin=0.004, rotate=False)
    bpy.ops.object.mode_set(mode="OBJECT")
    me.uv_layers.active = uv0
    uv0.active_render = True
    # ---- weights from the MetaHuman skin
    for g in skin.vertex_groups:
        po.vertex_groups.new(name=g.name)
    mod = po.modifiers.new("wt", "DATA_TRANSFER")
    mod.object = skin
    mod.use_vert_data = True
    mod.data_types_verts = {"VGROUP_WEIGHTS"}
    mod.vert_mapping = "POLYINTERP_NEAREST"
    only([po])
    bpy.ops.object.datalayout_transfer(modifier=mod.name)
    bpy.ops.object.modifier_apply(modifier=mod.name)
    G = len(po.vertex_groups)
    W = np.zeros((n, G))
    for v in me.vertices:
        for g in v.groups:
            W[v.index, g.group] = g.weight
    ed = np.array([e.vertices[:] for e in me.edges])
    deg = np.bincount(ed.ravel(), minlength=n).astype(float)
    for _ in range(3):
        acc = np.zeros_like(W)
        np.add.at(acc, ed[:, 0], W[ed[:, 1]])
        np.add.at(acc, ed[:, 1], W[ed[:, 0]])
        W = 0.5 * W + 0.5 * acc / np.maximum(deg, 1)[:, None]
    W[W < 0.01] = 0.0
    # the hat is the head's: 100 % head
    pa = np.zeros(len(me.polygons), np.int32)
    me.attributes["part"].data.foreach_get("value", pa)
    hat_id = PARTS["hat"][0]
    if "head" not in po.vertex_groups:      # the skin has no head: the bone is in the rig
        po.vertex_groups.new(name="head")
        W = np.concatenate([W, np.zeros((n, 1))], axis=1)
    names = [g.name for g in po.vertex_groups]
    hv = np.zeros(n, bool)
    for p in me.polygons:
        if pa[p.index] == hat_id:
            hv[list(p.vertices)] = True
    if hv.any():
        W[hv] = 0.0
        W[hv, names.index("head")] = 1.0
    top = np.argsort(-W, axis=1)[:, 4:]
    np.put_along_axis(W, top, 0.0, axis=1)
    sums = W.sum(1, keepdims=True)
    W = W / np.maximum(sums, 1e-9)
    for vg in po.vertex_groups:
        vg.remove(range(n))
    for vi in range(n):
        for gi in np.nonzero(W[vi] > 0)[0]:
            po.vertex_groups[int(gi)].add([vi], float(W[vi, gi]), "REPLACE")
    used = {names[gi] for gi in np.nonzero(W.sum(0) > 0)[0]}
    for g in list(po.vertex_groups):
        if g.name not in used:
            po.vertex_groups.remove(g)
    log("bones used", len(po.vertex_groups), "unweighted verts", int((sums[:, 0] <= 0).sum()))
    amod = po.modifiers.new("rig", "ARMATURE")
    amod.object = rig
    po.parent = rig
    # ---- TearZone: R = left arm/sleeve or leg, G = right, B = rest of body/torso, A = hem / cuff / neck edge wear
    gl = {i: g.name for i, g in enumerate(po.vertex_groups)}
    Rr = np.zeros(n)
    Gg = np.zeros(n)
    for v in me.vertices:
        for g in v.groups:
            nm_ = gl[g.group]
            if any(k in nm_ for k in LEFT_KEYS):
                if nm_.endswith("_l"):
                    Rr[v.index] += g.weight
                elif nm_.endswith("_r"):
                    Gg[v.index] += g.weight
    Rr, Gg = np.clip(Rr * 1.1, 0, 1), np.clip(Gg * 1.1, 0, 1)
    Bb = np.clip(1.0 - np.maximum(Rr, Gg), 0, 1)
    bm = bmesh.new()
    bm.from_mesh(me)
    bverts = np.array([v.co[:] for v in bm.verts if any(e.is_boundary for e in v.link_edges)])
    bm.free()
    kd = KDTree(max(len(bverts), 1))
    for i, p in enumerate(bverts):
        kd.insert(p, i)
    kd.balance()
    dist = np.array([kd.find(p)[2] for p in V]) if len(bverts) else np.full(n, 9.0)
    Aw = np.clip(1.0 - dist / 0.05, 0, 1)
    ca = me.color_attributes.new("TearZone", "BYTE_COLOR", "POINT")
    ca.data.foreach_set("color", np.stack([Rr, Gg, Bb, Aw], 1).astype(np.float32).ravel())
    po["TearZone"] = "R=left arm/sleeve or left leg, G=right arm/sleeve or right leg, B=torso/hips/rest, A=hem/cuff/neck edge wear"
    po["PartTint"] = "corner colour: neutral cloth tint per part; face int attribute 'part' = id: " + json.dumps({k: v[0] for k, v in PARTS.items()})
    for p in me.polygons:
        p.use_smooth = True
    # ---- LODs
    only([po])
    base = tri_count(me)
    lods = [po]
    for li in (1, 2, 3):
        tgt = LOD_SHARE[li] * base if li < 3 else min(480, 0.085 * base)
        o = po.copy()
        o.data = po.data.copy()
        o.name = o.data.name = f"{outfit}_{sex}_LOD{li}"
        bpy.context.scene.collection.objects.link(o)
        only([o])
        d = o.modifiers.new("dec", "DECIMATE")
        d.decimate_type = "COLLAPSE"
        d.use_collapse_triangulate = True
        d.ratio = min(1.0, tgt / base)
        bpy.ops.object.modifier_apply(modifier="dec")
        o.parent = rig
        for m_ in o.modifiers:
            if m_.type == "ARMATURE":
                m_.object = rig
        lods.append(o)
        log(f"LOD{li}", tri_count(o.data), "tris")
    po["meta"] = bpy.data.scenes[0].get("meta", "") if False else ""
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(WORK, f"{outfit}_{sex}_prep.blend"))
    log("SAVED prep")

# ====================================================================================================================
# stage bake: Normal (hi -> low), AO, Tear on UV1 (2K), master .blend, FBX LOD0-3
# ====================================================================================================================
NO_HI_PARTS = ("collar", "tie", "hat")


def img_to_np(img):
    a = np.empty(len(img.pixels), dtype=np.float32)
    img.pixels.foreach_get(a)
    return a.reshape(img.size[1], img.size[0], 4)


def save_png(arr, path):
    from PIL import Image
    a = np.clip(arr, 0, 1)
    mode = "RGBA" if a.shape[-1] == 4 else "RGB"
    Image.fromarray((a[::-1] * 255 + 0.5).astype(np.uint8), mode).save(path)


def bake_pass(sc, high, lo, kind, img, margin=8, extrusion=0.006, ray=0.02, samples=1):
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = samples
    nodes = []
    for m in lo.data.materials:
        nt = m.node_tree
        nd = nt.nodes.new("ShaderNodeTexImage")
        nd.image = img
        nt.nodes.active = nd
        nodes.append((nt, nd))
    for o in bpy.data.objects:
        o.select_set(False)
    for h in (high or []):
        h.select_set(True)
    lo.select_set(True)
    bpy.context.view_layer.objects.active = lo
    bs = sc.render.bake
    bs.use_selected_to_active = bool(high)
    bs.cage_extrusion = extrusion
    bs.max_ray_distance = ray
    bs.margin = margin
    bs.use_clear = False
    bpy.ops.object.bake(type=kind)
    for nt, nd in nodes:
        nt.nodes.remove(nd)


def raster_uv(px, uvs, cols, fill=None):
    """barycentric fill of triangles (uv in 0..1, y up) into an (px,px,C) array; returns array and coverage mask"""
    C = cols.shape[-1]
    out = np.zeros((px, px, C), np.float32)
    cov = np.zeros((px, px), bool)
    for (a, b, c_), (ca, cb, cc) in zip(uvs, cols):
        P = np.array([a, b, c_]) * px
        x0, x1 = int(max(0, math.floor(P[:, 0].min()))), int(min(px - 1, math.ceil(P[:, 0].max())))
        y0, y1 = int(max(0, math.floor(P[:, 1].min()))), int(min(px - 1, math.ceil(P[:, 1].max())))
        if x1 < x0 or y1 < y0:
            continue
        xs, ys = np.meshgrid(np.arange(x0, x1 + 1) + 0.5, np.arange(y0, y1 + 1) + 0.5)
        d = (P[1, 1] - P[2, 1]) * (P[0, 0] - P[2, 0]) + (P[2, 0] - P[1, 0]) * (P[0, 1] - P[2, 1])
        if abs(d) < 1e-9:
            continue
        w0 = ((P[1, 1] - P[2, 1]) * (xs - P[2, 0]) + (P[2, 0] - P[1, 0]) * (ys - P[2, 1])) / d
        w1 = ((P[2, 1] - P[0, 1]) * (xs - P[2, 0]) + (P[0, 0] - P[2, 0]) * (ys - P[2, 1])) / d
        w2 = 1 - w0 - w1
        m = (w0 >= -0.02) & (w1 >= -0.02) & (w2 >= -0.02)
        val = w0[..., None] * ca + w1[..., None] * cb + w2[..., None] * cc
        sl = (slice(y0, y1 + 1), slice(x0, x1 + 1))
        out[sl][m] = val[m]
        cov[sl] |= m
    return out, cov


def fbm(px, seed, octaves=5):
    rng = np.random.default_rng(seed)
    from PIL import Image
    acc = np.zeros((px, px), np.float32)
    amp, tot = 1.0, 0.0
    for o in range(octaves):
        g = 6 * 2 ** o
        base = rng.random((g, g)).astype(np.float32)
        im = Image.fromarray((base * 255).astype(np.uint8)).resize((px, px), Image.BICUBIC)
        acc += amp * np.asarray(im, np.float32) / 255.0
        tot += amp
        amp *= 0.55
    return acc / tot


def stage_bake(outfit, sex):
    from pkit import RIGS
    out_dir = os.path.join(OUTA, outfit)
    os.makedirs(out_dir, exist_ok=True)
    bpy.ops.wm.open_mainfile(filepath=os.path.join(WORK, f"{outfit}_{sex}_prep.blend"))
    sc = bpy.context.scene
    rig = bpy.data.objects["root"]
    skin = [o for o in bpy.data.objects if o.name.endswith("_skin")][0]
    lods = [bpy.data.objects[f"{outfit}_{sex}_LOD{i}"] for i in range(4)]
    low = lods[0]
    me = low.data
    # the hi meshes
    with bpy.data.libraries.load(os.path.join(WORK, f"{outfit}_{sex}_geo.blend")) as (src, dst):
        dst.objects = [n for n in src.objects if n.startswith("H_")]
    his = []
    for o in dst.objects:
        bpy.context.scene.collection.objects.link(o)
        o.parent = None
        for pgn in o.data.polygons:
            pgn.use_smooth = True
        his.append(o)
    mat = tint_material()
    for o in lods:
        o.data.materials.clear()
        o.data.materials.append(mat)
    low.data.uv_layers.active = low.data.uv_layers["UV1"]
    prefix = os.path.join(out_dir, f"T_{outfit}_{sex}")
    # ---- Normal
    img = bpy.data.images.new("bake_n", PX, PX, alpha=False)
    img.generated_color = (0.5, 0.5, 1, 1)
    bake_pass(sc, his, low, "NORMAL", img, extrusion=0.008, ray=0.03)
    n_arr = img_to_np(img).copy()
    # flat normals under the hand-built pieces (no hi poly: the cage would catch the shirt)
    pa = np.zeros(len(me.polygons), np.int32)
    me.attributes["part"].data.foreach_get("value", pa)
    flat_ids = {PARTS[k][0] for k in NO_HI_PARTS}
    uv1 = me.uv_layers["UV1"].data
    tris_uv = []
    for p in me.polygons:
        if int(pa[p.index]) in flat_ids:
            uvs = [np.array(uv1[li].uv) for li in p.loop_indices]
            for k in range(1, len(uvs) - 1):
                tris_uv.append((uvs[0], uvs[k], uvs[k + 1]))
    if tris_uv:
        fl, m = raster_uv(PX, tris_uv, np.tile(np.array([0.5, 0.5, 1.0, 1.0], np.float32), (len(tris_uv), 3, 1)))
        n_arr[m] = np.array([0.5, 0.5, 1.0, 1.0], np.float32)
    # ray misses at island edges bake sideways normals; the folds are millimetres, so a tilt past ~50 degrees is a miss -> flat
    bad = n_arr[..., 2] < 0.82
    n_arr[bad, 0] = 0.5
    n_arr[bad, 1] = 0.5
    n_arr[bad, 2] = 1.0
    log("normal texels reset", int(bad.sum()))
    save_png(n_arr[..., :3], prefix + "_N.png")
    log("baked N")
    # ---- AO: vertex AO against the garment + the skin, baked through an emission pass
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.verts.ensure_lookup_table()
    bvh_l = BVHTree.FromBMesh(bm)
    bm2 = bmesh.new()
    bm2.from_mesh(skin.data)
    bvh_s = BVHTree.FromBMesh(bm2)
    rng = np.random.default_rng(7)
    NS, MAXD = 40, 0.06
    ao = np.ones(len(bm.verts))
    for v in bm.verts:
        nn = np.array(v.normal[:])
        nn /= max(np.linalg.norm(nn), 1e-9)
        t = np.cross(nn, [0.0, 0.0, 1.0] if abs(nn[2]) < 0.9 else [1.0, 0.0, 0.0])
        t /= np.linalg.norm(t)
        bt = np.cross(nn, t)
        occ = 0.0
        o_ = np.array(v.co[:]) + nn * 0.0015
        for _ in range(NS):
            u1, u2 = rng.random(2)
            r_, ph = math.sqrt(u1), 2 * math.pi * u2
            d = t * (r_ * math.cos(ph)) + bt * (r_ * math.sin(ph)) + nn * math.sqrt(max(0.0, 1 - u1))
            for tr in (bvh_l, bvh_s):
                hit = tr.ray_cast(Vector(o_), Vector(d), MAXD)
                if hit[0] is not None:
                    occ += 1.0 - hit[3] / MAXD
                    break
        ao[v.index] = 1.0 - occ / NS
    bm.free()
    bm2.free()
    ed = np.array([e.vertices[:] for e in me.edges])
    deg = np.bincount(ed.ravel(), minlength=len(ao)).astype(float)
    for _ in range(2):
        acc = np.zeros_like(ao)
        np.add.at(acc, ed[:, 0], ao[ed[:, 1]])
        np.add.at(acc, ed[:, 1], ao[ed[:, 0]])
        ao = 0.5 * ao + 0.5 * acc / np.maximum(deg, 1)
    log("vertex AO mean", float(ao.mean()), "min", float(ao.min()))
    aa = me.color_attributes.new("aov", "BYTE_COLOR", "POINT")
    aa.data.foreach_set("color", np.stack([ao, ao, ao, np.ones_like(ao)], 1).astype(np.float32).ravel())
    m_ao = bpy.data.materials.new("m_aov")
    m_ao.use_nodes = True
    nt = m_ao.node_tree
    for n_ in list(nt.nodes):
        nt.nodes.remove(n_)
    at = nt.nodes.new("ShaderNodeAttribute")
    at.attribute_name = "aov"
    em = nt.nodes.new("ShaderNodeEmission")
    outn = nt.nodes.new("ShaderNodeOutputMaterial")
    nt.links.new(at.outputs["Color"], em.inputs["Color"])
    nt.links.new(em.outputs["Emission"], outn.inputs["Surface"])
    me.materials.clear()
    me.materials.append(m_ao)
    img = bpy.data.images.new("bake_ao", PX, PX, alpha=False)
    img.generated_color = (1, 1, 1, 1)
    bake_pass(sc, None, low, "EMIT", img)
    ao_arr = img_to_np(img)
    # fabric weave breaks up the smooth vertex AO a bit
    ao_arr[..., :3] *= (0.94 + 0.06 * fbm(PX, 11))[..., None]
    save_png(ao_arr[..., :3], prefix + "_AO.png")
    me.color_attributes.remove(aa)
    me.materials.clear()
    me.materials.append(mat)
    log("baked AO")
    # ---- Tear: RGB = TearZone zones, A = ragged edge-wear mask (TearZone A x noise)
    tz = np.array([cc.color[:] for cc in me.color_attributes["TearZone"].data], np.float32)
    uvs_, cols_ = [], []
    for p in me.polygons:
        vi = list(p.vertices)
        li = list(p.loop_indices)
        for k in range(1, len(vi) - 1):
            idx = [0, k, k + 1]
            uvs_.append(tuple(np.array(uv1[li[q]].uv) for q in idx))
            cols_.append(tuple(tz[vi[q]] for q in idx))
    ras, cov = raster_uv(PX, uvs_, np.array(cols_, np.float32))
    nz_ = fbm(PX, 5, 6)
    ras[..., 3] = np.clip(ras[..., 3] * 1.25 - 0.55 * np.abs(nz_ - 0.5) * 2 + 0.12, 0, 1) * cov
    save_png(ras, prefix + "_Tear.png")
    log("baked Tear")
    # ---- hook up for the preview, drop helpers, master, FBX
    nimg = bpy.data.images.load(prefix + "_N.png")
    nimg.colorspace_settings.name = "Non-Color"
    nt = mat.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    uvn = nt.nodes.new("ShaderNodeUVMap")
    uvn.uv_map = "UV1"
    tn = nt.nodes.new("ShaderNodeTexImage")
    tn.image = nimg
    nm = nt.nodes.new("ShaderNodeNormalMap")
    nm.uv_map = "UV1"
    nt.links.new(uvn.outputs["UV"], tn.inputs["Vector"])
    nt.links.new(tn.outputs["Color"], nm.inputs["Color"])
    nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])
    mat.name = f"M_zombie_{outfit}_{sex}"
    for o in lods:
        o.data.uv_layers.active = o.data.uv_layers["UV0"]
    for h in his:
        bpy.data.objects.remove(h, do_unlink=True)
    bpy.data.objects.remove(skin, do_unlink=True)
    for o in list(bpy.data.objects):
        if o.type == "MESH" and o not in lods:
            bpy.data.objects.remove(o, do_unlink=True)
    sc.render.engine = "BLENDER_EEVEE"
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(out_dir, f"{outfit}_{sex}_master.blend"), copy=True)
    grow = Matrix.Scale(100, 4)
    sc.unit_settings.scale_length = 0.01
    rig.data.transform(grow)
    for o in lods:
        o.data.transform(grow)
        o.matrix_parent_inverse = Matrix.Identity(4)
    for i, ob in enumerate(lods):
        only([rig, ob])
        bpy.ops.export_scene.fbx(filepath=os.path.join(out_dir, f"SKM_{outfit}_{sex}_LOD{i}.fbx"), use_selection=True,
                                 object_types={"ARMATURE", "MESH"}, add_leaf_bones=False, use_mesh_modifiers=False,
                                 mesh_smooth_type="FACE", bake_anim=False, apply_scale_options="FBX_SCALE_NONE")
    rep = dict(outfit=outfit, sex=sex, tris=[tri_count(o.data) for o in lods], verts=[len(o.data.vertices) for o in lods],
               bones=len(lods[0].vertex_groups), px=PX, parts={k: v[0] for k, v in PARTS.items()})
    json.dump(rep, open(os.path.join(out_dir, f"{outfit}_{sex}_report.json"), "w"), indent=1)
    log("exported", rep["tris"])

# ====================================================================================================================
# colours, pictures
# ====================================================================================================================
TINT_BY_ID = {v[0]: v[1] for v in PARTS.values()}


def tint_mesh(ob):
    """corner colour 'PartTint' (RGB tint of the cloth, A=1) from the face attribute 'part'"""
    me = ob.data
    pa = np.zeros(len(me.polygons), np.int32)
    me.attributes["part"].data.foreach_get("value", pa)
    ca = me.color_attributes.get("PartTint") or me.color_attributes.new("PartTint", "BYTE_COLOR", "CORNER")
    col = np.zeros((len(me.loops), 4), np.float32)
    col[:, 3] = 1
    for p in me.polygons:
        t = tuple(x ** 2.2 for x in TINT_BY_ID.get(int(pa[p.index]), (0.5, 0.5, 0.5)))
        col[p.loop_start:p.loop_start + p.loop_total, :3] = t
    ca.data.foreach_set("color", col.ravel())


def tint_material(normal_img=None):
    m = bpy.data.materials.get("tint") or bpy.data.materials.new("tint")
    m.use_nodes = True
    nt = m.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bs = nt.nodes.new("ShaderNodeBsdfPrincipled")
    vc = nt.nodes.new("ShaderNodeVertexColor")
    vc.layer_name = "PartTint"
    nt.links.new(vc.outputs["Color"], bs.inputs["Base Color"])
    bs.inputs["Roughness"].default_value = 0.85
    nt.links.new(bs.outputs["BSDF"], out.inputs["Surface"])
    if normal_img is not None:
        uvn = nt.nodes.new("ShaderNodeUVMap")
        uvn.uv_map = "UV1"
        tn = nt.nodes.new("ShaderNodeTexImage")
        tn.image = normal_img
        nm = nt.nodes.new("ShaderNodeNormalMap")
        nm.uv_map = "UV1"
        nt.links.new(uvn.outputs["UV"], tn.inputs["Vector"])
        nt.links.new(tn.outputs["Color"], nm.inputs["Color"])
        nt.links.new(nm.outputs["Normal"], bs.inputs["Normal"])
    return m


VIEWS = {
    "front": ((0, -3.2, 0.92), (0, 0, 0.86), 62),
    "side": ((-3.2, 0, 0.92), (0, 0, 0.86), 62),
    "back": ((0, 3.2, 0.92), (0, 0, 0.86), 62),
    "q34": ((-2.1, -2.5, 1.05), (0, 0, 0.86), 62),
    "top_front": ((0, -1.7, 1.45), (0, 0, 1.25), 60),
    "top_q": ((-1.1, -1.5, 1.50), (0, 0, 1.25), 62),
    "collar": ((0.18, -0.70, 1.55), (0, -0.04, 1.42), 58),
    "legs": ((0.9, -1.9, 0.50), (0, 0, 0.42), 60),
    "head": ((-0.55, -1.0, 1.75), (0, 0, 1.62), 55),
    "feet": ((0.35, -0.75, 0.30), (0.09, -0.08, 0.04), 55),
    "feet_s": ((-0.75, -0.1, 0.18), (0.09, -0.08, 0.05), 55),
}


def full_faces(sex):
    with bpy.data.libraries.load(pkit.PLAIN[sex]) as (src, dst):
        dst.meshes = [m for m in src.meshes]
    mesh = max(dst.meshes, key=lambda m: len(m.vertices))
    faces = [tuple(p.vertices) for p in mesh.polygons]
    for m in list(dst.meshes):
        bpy.data.meshes.remove(m)
    return faces


def render_scene(sex, blend, prefix_names, tag, views, gaunt=False, res=(720, 1000), wire=False, normal_img=None, skin_rgb=(0.50, 0.40, 0.34)):
    """open the rig scene, add the body (plain fit mesh, optionally the P037 gaunt morph) and the garment objects named
    prefix_names from `blend`, render the views to WORK/pics_<tag>_<view>.png"""
    body = Body(sex)
    for o in list(bpy.data.objects):
        o.hide_render = True
        o.hide_set(True)
    me_b = bpy.data.meshes.new("body_fit")
    V = body.fco.copy()
    if gaunt:
        d = np.load(os.path.join(ROOT, "assets", "zombies", "body", f"ZombieBody_{sex}.npz"), allow_pickle=True)
        V = V + d["gaunt"]                 # "gaunt" is already the morph delta (metres)
    me_b.from_pydata([tuple(map(float, v)) for v in V], [], full_faces(sex))
    me_b.update()
    for p in me_b.polygons:
        p.use_smooth = True
    bo = bpy.data.objects.new("body_fit", me_b)
    bpy.context.collection.objects.link(bo)
    pkit.assign(bo, pkit.material("skin", skin_rgb, 0.6))
    with bpy.data.libraries.load(blend) as (src, dst):
        dst.objects = [n for n in src.objects if any(n.startswith(p) for p in prefix_names)]
    if normal_img is not None:          # loaded here: Body() may have reopened the rig scene
        normal_img = bpy.data.images.load(normal_img, check_existing=True)
        normal_img.colorspace_settings.name = "Non-Color"
    mat = tint_material(normal_img)
    objs = []
    for o in dst.objects:
        if o is None:
            continue
        bpy.context.collection.objects.link(o)
        o.parent = None
        o.matrix_world = Matrix.Identity(4)
        for m in list(o.modifiers):
            if m.type == "ARMATURE":
                o.modifiers.remove(m)
        o.data.materials.clear()
        o.data.materials.append(mat)
        if "PartTint" not in o.data.color_attributes:
            tint_mesh(o)
        if wire:
            pkit.wire(o, True)
        objs.append(o)
    # mesh shape: unposed rest
    sc = pkit.studio(res)
    out = {}
    for nm in views:
        eye, tgt, lens = VIEWS[nm]
        path = os.path.join(WORK, f"pics_{tag}_{nm}.png")
        pkit.shoot(path, eye, tgt, lens)
        out[nm] = path
    return out


def stage_render(outfit, sex):
    from PIL import Image
    od = os.path.join(OUTA, outfit)
    master = os.path.join(od, f"{outfit}_{sex}_master.blend")
    nimg_path = os.path.join(od, f"T_{outfit}_{sex}_N.png")
    name = f"{outfit}_{sex}_LOD"

    def one(tag, prefix, views, **kw):
        bpy.ops.wm.read_factory_settings(use_empty=True) if False else None
        return render_scene(sex, master, prefix, f"{outfit}_{sex}_{tag}", views, normal_img=nimg_path, **kw)
    one("base", [name + "0"], ["front", "side", "back", "top_q", "collar", "legs", "head", "q34"])
    bpy.ops.wm.open_mainfile(filepath=pkit.RIGS[sex])
    one("gaunt", [name + "0"], ["front", "top_q", "legs", "q34"], gaunt=True)
    bpy.ops.wm.open_mainfile(filepath=pkit.RIGS[sex])
    one("wire", [name + "0"], ["front", "top_q"], wire=True)
    for i in range(4):
        bpy.ops.wm.open_mainfile(filepath=pkit.RIGS[sex])
        one(f"lod{i}", [name + str(i)], ["front"], res=(420, 600))


def stage_sheet():
    from PIL import Image, ImageDraw, ImageFont
    try:
        font = ImageFont.truetype("C:/Windows/Fonts/segoeui.ttf", 26)
        fs = ImageFont.truetype("C:/Windows/Fonts/segoeui.ttf", 20)
    except Exception:
        font = fs = ImageFont.load_default()
    CW, CH = 800, 1000

    def pair(outfit, tag, view, crop=(0.18, 0.82)):
        ims = []
        for sx in "FM":
            f = os.path.join(WORK, f"pics_{outfit}_{sx}_{tag}_{view}.png")
            im = Image.open(f).convert("RGB") if os.path.exists(f) else Image.new("RGB", (720, 1000), (40, 40, 44))
            w = im.width
            ims.append(im.crop((int(w * crop[0]), 0, int(w * crop[1]), im.height)).resize((CW // 2, CH)))
        c = Image.new("RGB", (CW, CH))
        c.paste(ims[0], (0, 0))
        c.paste(ims[1], (CW // 2, 0))
        return c

    def ref_cell(path, crop=None):
        im = Image.open(path).convert("RGB")
        if crop:
            im = im.crop(crop)
        s = min(CW / im.width, CH / im.height)
        im = im.resize((int(im.width * s), int(im.height * s)), Image.LANCZOS)
        c = Image.new("RGB", (CW, CH), (20, 20, 22))
        c.paste(im, ((CW - im.width) // 2, (CH - im.height) // 2))
        return c

    def sheet(cells, titles, path, head):
        TH = 56
        S = Image.new("RGB", (4 * CW, 2 * (CH + 34) + TH), (14, 14, 16))
        d = ImageDraw.Draw(S)
        d.text((14, 12), head, fill=(235, 235, 235), font=font)
        for k, (c, t) in enumerate(zip(cells, titles)):
            x, y = (k % 4) * CW, TH + (k // 4) * (CH + 34)
            S.paste(c, (x, y + 34))
            d.text((x + 10, y + 5), t, fill=(200, 200, 205), font=fs)
        S.save(path)

    ref1 = ref_cell(os.path.join(ROOT, "library", "references", "ref_body_zombie.jpg"))
    ref2 = ref_cell(os.path.join(ROOT, "library", "references", "ref_model_garment_zombies.png"), (120, 0, 360, 203))
    cells = [pair("office", "base", "front"), pair("office", "base", "side"), pair("office", "base", "back"), ref1,
             pair("work", "base", "front"), pair("work", "base", "side"), pair("work", "base", "back"), ref2]
    titles = ["1 Office · F | M · front", "1 Office · side", "1 Office · back", "ref_body_zombie.jpg (body target, ordinary clothes)",
              "2 Work / hi-vis · F | M · front", "2 Work · side", "2 Work · back", "ref_model_garment_zombies.png (occupation variety)"]
    sheet(cells, titles, os.path.join(GATED, "outfits_1_2_4x2.png"), "P039 · zombie occupation outfits 1 office + 2 work, MetaHuman F | M (base body, rest pose, neutral colours)")

    def lods_cell(outfit):
        c = Image.new("RGB", (CW, CH), (20, 20, 22))
        d = ImageDraw.Draw(c)
        rep = json.load(open(os.path.join(OUTA, outfit, f"{outfit}_F_report.json")))
        for i in range(4):
            f = os.path.join(WORK, f"pics_{outfit}_F_lod{i}_front.png")
            if os.path.exists(f):
                im = Image.open(f).convert("RGB")
                w = im.width
                im = im.crop((int(w * 0.14), 40, int(w * 0.86), 560)).resize((190, 330))
                x, y = (i % 4) * 200 + 5, 40
                c.paste(im, (x, y))
                d.text((x, y + 335), f"LOD{i} {rep['tris'][i]} tris", fill=(220, 220, 225), font=fs)
        repm = json.load(open(os.path.join(OUTA, outfit, f"{outfit}_M_report.json")))
        d.text((10, 420), f"F LOD0..3: {rep['tris']}", fill=(220, 220, 225), font=fs)
        d.text((10, 450), f"M LOD0..3: {repm['tris']}", fill=(220, 220, 225), font=fs)
        d.text((10, 490), "1 draw call, 1 material, 1 UV0 tile + UV1 atlas (2K N/AO/Tear)", fill=(180, 180, 185), font=fs)
        d.text((10, 520), "TearZone RGBA: R left arm/leg, G right, B torso/hips, A edge wear", fill=(180, 180, 185), font=fs)
        wf = os.path.join(WORK, f"pics_{outfit}_F_wire_top_q.png")
        if os.path.exists(wf):
            im = Image.open(wf).convert("RGB")
            w = im.width
            im = im.crop((int(w * 0.1), 0, int(w * 0.9), im.height)).resize((400, 460))
            c.paste(im, (200, 545 if False else 545))
        return c
    cells = []
    titles = []
    for o, nm in (("office", "1 Office"), ("work", "2 Work")):
        cells += [pair(o, "gaunt", "front"), pair(o, "gaunt", "top_q"), pair(o, "base", "legs"), lods_cell(o)]
        titles += [f"{nm} · on the P037 gaunt body (garments unchanged)", f"{nm} · gaunt, upper 3/4", f"{nm} · base body, legs + shoes", f"{nm} · LODs, wire, notes"]
    sheet(cells, titles, os.path.join(GATED, "outfits_1_2_detail_4x2.png"), "P039 · detail: fit on the gaunt morph, close-ups, LOD ladder")

# ====================================================================================================================
# main
# ====================================================================================================================
def stage_fit(outfit, sex):
    """garment LOD0 vs the base body and vs the P037 gaunt body: verts inside the body, the deepest one, the median gap"""
    import json
    od = os.path.join(OUTA, outfit)
    body = Body(sex)
    d = np.load(os.path.join(ROOT, "assets", "zombies", "body", f"ZombieBody_{sex}.npz"), allow_pickle=True)
    faces = full_faces(sex)
    res = {}
    with bpy.data.libraries.load(os.path.join(od, f"{outfit}_{sex}_master.blend")) as (src, dst):
        dst.objects = [n for n in src.objects if n.startswith(f"{outfit}_{sex}_LOD0")]
    for o in dst.objects:
        P = np.array([v.co[:] for v in o.data.vertices])  # metres, rig space (parent is the identity)
        for tag, Vb in (("base", body.fco), ("gaunt", body.fco + d["gaunt"])):
            bvh = BVHTree.FromPolygons([tuple(map(float, v)) for v in Vb], faces)
            inside, gaps = 0, []
            for p_ in P:
                loc, nrm, idx, dist = bvh.find_nearest(Vector(p_))
                if loc is None:
                    continue
                sgn = (Vector(p_) - loc).dot(nrm)
                if sgn < 0:
                    inside += 1
                gaps.append(dist if sgn >= 0 else -dist)
            g = np.array(gaps)
            res[tag] = dict(verts=len(P), inside_body=inside, deepest_mm=round(float(-g.min() * 1000), 1) if (g < 0).any() else 0.0,
                            median_gap_mm=round(float(np.median(g) * 1000), 1))
            log(outfit, sex, tag, res[tag])
    with open(os.path.join(od, f"{outfit}_{sex}_fit.json"), "w") as f:
        json.dump(res, f, indent=1)


def main():
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    stage = args[0]
    if stage == "geo":
        stage_geo(args[1], args[2])
    elif stage == "prep":
        stage_prep(args[1], args[2])
    elif stage == "render":
        stage_render(args[1], args[2])
    elif stage == "sheet":
        stage_sheet()
    elif stage == "fit":
        stage_fit(args[1], args[2])
    elif stage == "bake":
        stage_bake(args[1], args[2])
    elif stage == "view":      # quick look at a geo / prep blend: view OUTFIT SEX BLENDTAG PREFIX VIEWS
        outfit, sex, which, prefix = args[1:5]
        views = args[5].split(",")
        render_scene(sex, os.path.join(WORK, f"{outfit}_{sex}_{which}.blend"), prefix.split(","), f"{outfit}_{sex}_{which}", views)


if __name__ == "__main__":
    main()
