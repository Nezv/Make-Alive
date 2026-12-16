"""P040 · zombie occupation outfits 3 (police / military security) and 4 (hospital scrubs + patient gown), Female + Male MetaHuman.
Blender only. Own copy of the P039 pipeline (shell-from-skin garments, hand-built hard pieces), different pieces.

Run (one outfit + one sex per call; the stages are re-runnable; every call goes through tools/night/turn.py):
  python tools/night/turn.py -- <blender.exe> -b --python tools/P035_ZombieLook_WaveOne/zombies/outfits_security_medical.py -- STAGE OUTFIT SEX
  STAGE  geo     pieces -> work/gated/zombies/outfits_secmed/<outfit>_<S>_geo.blend
         prep    join, UV0/UV1, MetaHuman weights, TearZone, PartTint, LOD0-3 (helmet = its own mesh) -> ..._prep.blend
         bake    2K Normal / AO / Tear on UV1, master .blend + LOD0-3 FBX -> assets/zombies/outfits/<security|medical>/
         render  review pictures (base body and the P037 gaunt body) -> outfits_secmed/pics_<outfit>_<S>_*.png
         sheet   (no OUTFIT/SEX) the Nx2 review sheets in work/gated/zombies/
  OUTFIT security | medical | medical_gown      SEX F | M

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

WORK = os.path.join(ROOT, "work", "gated", "zombies", "outfits_secmed")
OUTA = os.path.join(ROOT, "assets", "zombies", "outfits")
GATED = os.path.join(ROOT, "work", "gated", "zombies")
os.makedirs(WORK, exist_ok=True)

TILE = 0.08                                   # UV0 fabric tile, m
LOD_SHARE = (None, 0.52, 0.25)                # of LOD0; LOD3 is capped at 480 tris
PX = int(os.environ.get("PX", "2048"))

# part id -> tint (neutral, grimy cloth). Kept in the vertex colour 'PartTint' (corner colour, RGB), id in face attr 'part'.
PARTS = {
    # security: charcoal uniform shirt, coyote plate carrier, dark cargo trousers, dark boots, helmet
    "shirt": (0, (0.15, 0.155, 0.16)), "collar": (1, (0.17, 0.175, 0.18)), "tie": (2, (0.55, 0.55, 0.50)),
    "trousers": (3, (0.115, 0.12, 0.125)), "belt": (4, (0.045, 0.04, 0.036)), "boots": (10, (0.075, 0.062, 0.05)),
    "vest": (7, (0.33, 0.27, 0.19)), "strip": (8, (0.23, 0.19, 0.135)), "plate": (13, (0.38, 0.31, 0.22)),
    "pouch": (14, (0.29, 0.24, 0.17)), "holster": (15, (0.035, 0.035, 0.035)), "patch": (12, (0.60, 0.59, 0.54)),
    "pad": (16, (0.06, 0.06, 0.06)), "helmet": (11, (0.20, 0.21, 0.20)), "visor": (17, (0.15, 0.17, 0.18)),
    "hinge": (18, (0.06, 0.06, 0.06)),
    # medical: pale scrubs, patient gown, clogs
    "scrub": (6, (0.60, 0.62, 0.59)), "scrubpants": (9, (0.55, 0.57, 0.54)), "clog": (5, (0.52, 0.45, 0.34)),
    "pocket": (19, (0.46, 0.48, 0.46)), "gown": (20, (0.66, 0.65, 0.60)), "gownties": (21, (0.52, 0.51, 0.47)), "gown_skirt": (22, (0.66, 0.65, 0.60)),
}
HELMET_PARTS = ("helmet", "visor", "hinge")
HAND_PARTS = ("collar", "tie", "belt", "plate", "pouch", "holster", "patch", "pad", "helmet", "visor", "hinge", "pocket", "gownties", "gown_skirt")
BLOOD = (0.27, 0.006, 0.004)


def log(*a):
    print("[P040]", *a, flush=True)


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
        if att >= 2:
            log(name, "quadriflow refused 3x: collapse-decimate to", int(quads * 1.6), "tris")
            low.data = hi.data.copy()
            low.data.name = name
            bm = bmesh.new()
            bm.from_mesh(low.data)
            bmesh.ops.dissolve_limit(bm, angle_limit=math.radians(3), verts=bm.verts, edges=bm.edges)
            bmesh.ops.triangulate(bm, faces=bm.faces)
            bm.to_mesh(low.data)
            bm.free()
            only([low])
            dm = low.modifiers.new("d", "DECIMATE")
            dm.ratio = min(1.0, quads * 1.6 / max(len(low.data.polygons), 1))
            bpy.ops.object.modifier_apply(modifier="d")
            break
        log(name, "quadriflow refused, retrying", len(low.data.polygons))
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


def make_top(c, name, part, hem_z, sleeve_t, ease_fn, quads, hem_fn, ell, vopen=None, strips=None, seed=1, extra_kill=None):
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
        if extra_kill is not None and extra_kill(cen):
            return True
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


def cast(bvhs, origin, direction, maxd=4.0):
    """nearest ray hit over several BVH trees -> (loc, normal, index, dist) or None"""
    best = None
    d = Vector(direction).normalized()
    for t in bvhs:
        h = t.ray_cast(Vector(origin), d, maxd)
        if h[0] is not None and (best is None or h[3] < best[3]):
            best = h
    return best


def cast_far(bvhs, origin, direction, maxd=4.0):
    """the farthest surface along the ray (the outside of everything between the axis and the air)"""
    o = Vector(origin)
    d = Vector(direction).normalized()
    last = None
    for _ in range(8):
        h = cast(bvhs, o, d, maxd)
        if h is None:
            break
        last = h
        o = h[0] + d * 1e-3
    return last


def box_obj(name, part, center, nrm, size, up=(0, 0, 1), taper=1.0, bevel=0.0):
    """a hard box: size = (width along the surface, depth along the normal, height along `up`); bevel 0 -> split (hard) edges"""
    n = Vector(nrm).normalized()
    u = Vector(up)
    s = n.cross(u)
    if s.length < 1e-5:
        s = Vector((1, 0, 0))
    s.normalize()
    u = s.cross(n).normalized()
    M = Matrix(((s.x, n.x, u.x, center[0]), (s.y, n.y, u.y, center[1]), (s.z, n.z, u.z, center[2]), (0, 0, 0, 1)))
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co.x *= size[0]
        v.co.y *= size[1]
        v.co.z *= size[2]
        if taper != 1.0 and v.co.z > 0:
            v.co.x *= taper
            v.co.y *= taper
    if bevel > 0:
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=bevel, segments=1, affect="EDGES")
    else:
        bmesh.ops.split_edges(bm, edges=list(bm.edges))
    bmesh.ops.transform(bm, matrix=M, verts=bm.verts)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = True
    ob = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(ob)
    set_part(ob, part)
    return ob


def box_on(name, part, bvhs, origin, direction, size, off=0.0, up=(0, 0, 1), taper=1.0, bevel=0.0, extra=(0, 0, 0)):
    """drop a box on the first surface the ray meets (sits on it, plus `off` standing off)"""
    h = cast(bvhs, origin, direction)
    if h is None:
        log("box_on MISS", name, origin, direction)
        return None
    loc, nr = h[0], h[1]
    center = Vector(loc) + nr * (size[1] / 2 + off) + Vector(extra)
    return box_obj(name, part, center, nr, size, up=up, taper=taper, bevel=bevel)


def make_belt(c, name, part, zc, tilt, bvhs, hgt=0.052, thick=0.013, n=56):
    """a belt ring on the outside of whatever shells (bvhs) are at its height; front sits lower by `tilt`"""
    yc = c.cy
    verts, faces = [], []
    for i in range(n):
        th = 2 * math.pi * i / n
        d = Vector((math.sin(th), -math.cos(th), 0))
        h = cast_far(bvhs, (0, yc, zc), d)
        P = h[0] if h is not None else Vector((0, yc, zc)) + d * 0.2
        r_in = (Vector((P.x, P.y, 0)) - Vector((0, yc, 0))).length
        zz = zc + tilt * (P.y - yc)
        for r, z in ((r_in + 0.002, zz + hgt / 2), (r_in + thick, zz + hgt / 2), (r_in + thick, zz - hgt / 2), (r_in + 0.002, zz - hgt / 2)):
            verts.append((d.x * r, yc + d.y * r, z))
    for i in range(n):
        a, b = i * 4, ((i + 1) % n) * 4
        for k in range(3):
            faces.append((a + k, b + k, b + k + 1, a + k + 1))
    return new_mesh_obj(name, verts, faces, part)


def slice_ellipse(V, z, band=0.012):
    m = np.abs(V[:, 2] - z) < band
    P = V[m]
    return float(np.abs(P[:, 0]).max()), float((P[:, 1].max() - P[:, 1].min()) / 2), float((P[:, 1].max() + P[:, 1].min()) / 2)


def make_gown_skirt(c, top_hi, z0, z_hem, name="gown_skirt", n=44, rows=10, gap=0.26, ragged=0.03, seed=4):
    """open-back A-line skirt hanging from z0 (the gown top's hem) to z_hem, around both legs"""
    Vb = c.b.co[c.b.torso]                    # body without the arms (they stick out at hip height in the A-pose)
    Vt = np.array([v.co[:] for v in top_hi.data.vertices])
    A0, B0, Y0 = slice_ellipse(Vt, z0 + 0.012)
    zs = np.concatenate([[z0 + 0.04, z0 + 0.003], np.linspace(z0 - 0.02, z_hem, rows)])
    ths = np.linspace(math.pi + gap, 3 * math.pi - gap, n)   # th = 0 is the front (-Y): the opening is at the back (th = pi)
    verts, faces = [], []
    nrow = len(zs)
    for k, z in enumerate(zs):
        t = float(np.clip((z0 - z) / max(z0 - z_hem, 1e-6), 0, 1))
        if k == 0:
            A, B, Y = A0 - 0.006, B0 - 0.006, Y0
        elif k == 1:
            A, B, Y = A0 + 0.003, B0 + 0.003, Y0
        else:
            Ab, Bb, Yb = slice_ellipse(Vb, min(z, z0 - 0.02), 0.02)
            e = 0.030 + 0.115 * t ** 0.9
            A1, B1, Y1 = Ab + e, Bb + e * 0.85, Yb
            w = float(smoothstep(0.0, 0.25, t))
            A, B, Y = A0 + (A1 - A0) * w, B0 + (B1 - B0) * w, Y0 + (Y1 - Y0) * w
            A, B = max(A, Ab + 0.022), max(B, Bb + 0.022)
        for th in ths:
            fold = 1.0 + 0.045 * math.sin(7 * th + 0.8) * t + 0.025 * math.sin(13 * th + 2.1) * t
            zz = z
            if k == nrow - 1:
                zz = z + ragged * (0.5 + 0.5 * noise.noise(Vector((th * 1.7, seed, 0.3)))) * -1.0 + 0.012 * math.sin(th * 9)
            verts.append((math.sin(th) * A * fold, Y - math.cos(th) * B * fold, zz))
    for k in range(nrow - 1):
        for i in range(n - 1):
            a, b = k * n + i, k * n + i + 1
            faces.append((a, a + n, b + n, b))
    return new_mesh_obj(name, verts, faces, "gown_skirt")


def theta_dz(f, a0=-0.050, a1=0.055, a2=-0.010, th=0.0):
    return a0 + a1 * f + a2 * math.cos(2 * th)


def make_helmet(c, name="helmet"):
    """riot / ballistic helmet: hard dome with a comb, brow lip, ear flaps and a flared neck guard, + a flipped-up visor
    on two hinge blocks. Returns [helmet, visor, hinge, hinge] objects (not yet rotated: see helmet_pose)."""
    b = c.b
    hz = float(c.j["head"][2])
    m = (b.fco[:, 2] > hz + 0.03) & (np.abs(b.fco[:, 0]) < 0.14) & (np.abs(b.fco[:, 1] - c.j["head"][1]) < 0.16)
    P = b.fco[m]
    top = float(P[:, 2].max())
    band = P[P[:, 2] > top - 0.09]
    hw = float(np.percentile(np.abs(band[:, 0]), 98))
    ys = band[:, 1]
    hd = float((ys.max() - ys.min()) / 2)
    cy = float((ys.max() + ys.min()) / 2)
    lo = P[(P[:, 2] < top - 0.10) & (P[:, 2] > top - 0.16)]
    hw_lo = float(np.abs(lo[:, 0]).max()) if len(lo) else hw
    rx, ry = hw + 0.022, hd + 0.024
    zb = top - 0.082
    H = 0.114
    nseg = 28
    phis = [0, 14, 30, 46, 62, 76, 90]
    rows = []                                 # (ring fn(th) -> (radial scale x, radial scale y, z))
    for ph in phis:
        a = math.radians(ph)
        rows.append(("dome", a))
    for t in (0.0, 0.33, 0.66, 1.0):
        rows.append(("skirt", t))
    rows.append(("lip_out", 1.0))
    rows.append(("lip_in", 1.0))
    verts, faces = [], []
    ref_hw = max(hw_lo + 0.020, rx)
    for kind, v in rows:
        for k in range(nseg):
            th = 2 * math.pi * k / nseg
            s_, c_ = math.sin(th), math.cos(th)         # c_ = 1 at the front (-Y)
            dz = theta_dz(c_, th=th)
            side = abs(s_)
            if kind == "dome":
                sx, sy = rx * math.sin(v), ry * math.sin(v)
                z = zb + H * math.cos(v)
                if v < math.radians(70):                 # the comb along the dome
                    z += 0.0085 * math.exp(-((s_ * sx / 0.016) ** 2)) * (1 - v / math.radians(70))
            else:
                t = v if kind == "skirt" else 1.0
                z = zb + dz * t
                grow = 1.0 + 0.04 * max(-c_, 0.0) * t + 0.03 * side * t
                sx, sy = ref_hw * (1 + (grow - 1)) , ry * grow
                sx = rx + (ref_hw - rx) * side * t + rx * 0.03 * max(-c_, 0) * t
                sy = ry * grow
                if kind == "lip_out":
                    sx += 0.009
                    sy += 0.009
                    z -= 0.003
                elif kind == "lip_in":
                    sx -= 0.004
                    sy -= 0.004
                    z += 0.007
            verts.append((s_ * sx, cy - c_ * sy, z))
    nrow = len(rows)
    for ri in range(nrow - 1):
        for k in range(nseg):
            a, b_ = ri * nseg + k, ri * nseg + (k + 1) % nseg
            faces.append((a, b_, b_ + nseg, a + nseg))
    verts.append((0, cy, zb + H))
    top_i = len(verts) - 1
    for k in range(nseg):
        faces.append((k, (k + 1) % nseg, top_i)) if False else None
    helm = new_mesh_obj(name, verts, faces, "helmet")
    # flipped-up visor: a curved plate floating over the dome's front, on two hinge blocks
    vv, vf = [], []
    thetas = np.linspace(-0.92, 0.92, 11)
    phs = [math.radians(a) for a in (40, 52, 64, 76, 86)]
    for pi_, ph in enumerate(phs):
        for th in thetas:
            nx, ny, nz = math.sin(th) * math.sin(ph), -math.cos(th) * math.sin(ph), math.cos(ph)
            off = 0.010 + 0.040 * (pi_ / (len(phs) - 1)) ** 1.5          # tilted: the lower edge stands well off the dome (flipped up)
            vv.append((nx * (rx + off), cy + ny * (ry + off), zb + H * math.cos(ph) + nz * off + 0.004))
    nt = len(thetas)
    for i in range(len(phs) - 1):
        for k in range(nt - 1):
            a = i * nt + k
            vf.append((a, a + 1, a + 1 + nt, a + nt))
    visor = new_mesh_obj(name + "_visor", vv, vf, "visor")
    hinges = []
    for sg in (1, -1):
        th = sg * 0.95
        ph = math.radians(66)
        pos = Vector((math.sin(th) * (rx * 0.97 + 0.012), cy - math.cos(th) * (ry * 0.97 + 0.012), zb + H * math.cos(ph) * 0.95))
        nr = Vector((math.sin(th), -math.cos(th), 0))
        hinges.append(box_obj(name + "_hinge", "hinge", pos, nr, (0.026, 0.020, 0.036)))
    objs = [helm, visor] + hinges
    # a little crooked, like the hat: tipped back and to one side about the dome's base centre
    R = Matrix.Rotation(math.radians(-6), 4, "X") @ Matrix.Rotation(math.radians(4), 4, "Y")
    piv = Vector((0, cy, zb))
    for o in objs:
        for v in o.data.vertices:
            v.co = (R @ (Vector(v.co) - piv)) + piv
        o.data.update()
    return objs, dict(top=top, zb=zb, cy=cy, hz=hz)


def stain(ob, c, fn, blood=BLOOD, scale=1.0):
    """store the blood ZONE weight (smooth, 0..1 = 0..1.5) per corner in 'BloodMask'.R; the organic stain itself is
    evaluated per texel at bake time (T_<outfit>_<S>_Blood.png: R blood, G grime), so it is not limited to the vertex density"""
    me = ob.data
    V = np.array([v.co[:] for v in me.vertices])
    z = np.clip(np.array([fn(p) for p in V]) * scale / 1.5, 0, 1)
    li = np.array([l.vertex_index for l in me.loops])
    mk = np.zeros((len(me.loops), 4), np.float32)
    mk[:, 0] = z[li]
    mk[:, 3] = 1
    me.color_attributes.get("BloodMask").data.foreach_set("color", mk.ravel())


def blood_fn(c, chest=0.0, belly=0.0, hem=0.0, sleeves=0.0, back=0.0, legs=0.0, hem_z=0.0, seed=0):
    """a blood-soak amount: chest / belly splash, drips down from them, soaked hem, cuffs, back, shins"""
    cz = float(c.j["spine_04"][2])
    wz = float(c.j["spine_02"][2])
    cy = c.cy

    def fn(p):
        front = 1.0 if p[1] < cy else 0.35
        z = p[2]
        v = chest * math.exp(-(((z - cz) / 0.12) ** 2 + ((p[0] - 0.05) / 0.13) ** 2)) * front
        v += belly * math.exp(-(((z - wz) / 0.13) ** 2 + ((p[0] + 0.03) / 0.16) ** 2)) * front
        v += hem * float(smoothstep(hem_z + 0.12, hem_z - 0.01, z))
        v += back * math.exp(-(((z - cz) / 0.16) ** 2)) * (1.0 if p[1] > cy else 0.0)
        if abs(p[0]) > 0.17 and z > hem_z + 0.1 and sleeves > 0:
            lb = int(c.lab(p))
            if lb != 0:
                t = float(np.clip(c.arm_t(p, lb) / (c.arm_len + c.fore_len), 0, 1))
                v += sleeves * (0.2 + 0.8 * t)
        if legs > 0 and z < 0.45:
            v += legs * float(smoothstep(0.45, 0.05, z))
        return float(v)
    return fn


# ====================================================================================================================
# stage geo
# ====================================================================================================================
def stage_geo(outfit, sex):
    c = Ctx(sex)
    j = c.j
    pieces = []     # (low obj, hi obj or None)
    nz = float(c.neck[2])
    hem_z = c.crotch_z + 0.06
    waist_z = c.pelvis_z + 0.005
    tilt = 0.30
    foot_top = lambda y: 0.19
    boot_ef = ease_foot(sole=0.024, upper=0.016, toe=0.030, top_z=0.19)
    stains = []                                           # (obj, fn)

    def add(lo, hi=None):
        pieces.append((lo, hi))
        return lo

    if outfit == "security":
        belt_z = waist_z - 0.045
        vest_hem = waist_z + 0.015
        # ---- trousers: dark cargo, boots tucked under the hem
        ef = ease_legs(c, hip=0.024, thigh=0.046, knee=0.050, ankle=0.062, waist_z=waist_z, waist_extra=0.014, inner_k=0.42)
        th, tl, tbvh = make_trousers(c, "trousers", "trousers", 0.200, 0.200, waist_z, tilt, ef, 880, ragged=(0.0, 0.045), seed=5)
        add(tl, th)
        # ---- uniform shirt: long sleeves, loose, hem tucked at the belt, open collar
        ell = neck_ellipse(c, 0.030)
        ef = ease_top(c, 0.028, 0.034, 0.030, 0.030, belt_z, 0.0)
        sh_hem = belt_z - 0.025
        sh, sl, sbvh = make_top(c, "shirt", "shirt", sh_hem, c.arm_len + 0.95 * c.fore_len, ef, 640,
                                lambda t: sh_hem + 0.012 * (1 - math.cos(2 * t)) / 2, ell, vopen=(0.050, 0.55), seed=7)
        add(sl, sh)
        cv, cf = hang_collar(c, sbvh, ell, nz, gap_deg=30, stand=0.022, leaf=0.040, tip=0.030)
        add(new_mesh_obj("collar", cv, cf, "collar"))
        # ---- plate carrier vest: bulky, high neck, armholes, webbing bands
        ef = ease_top(c, 0.050, 0.020, 0.040, 0.040, vest_hem, 0.012, shoulder_k=0.18)
        wz = vest_hem + 0.06
        cz2 = vest_hem + 0.165
        bands = [(wz, wz + 0.035), (cz2, cz2 + 0.035)]
        torso_sel = lambda cen: abs(cen[0]) < 0.30
        planes = [((0, 0, z), (0, 0, 1), torso_sel) for b_ in bands for z in b_]

        def spred(cen):
            return any(a <= cen[2] <= b_ for a, b_ in bands) and abs(cen[0]) < 0.30
        vh, vl, vbvh = make_top(c, "vest", "vest", vest_hem, -0.01, ef, 560, lambda t: vest_hem, neck_ellipse(c, 0.050),
                                strips=dict(planes=planes, pred=spred), seed=9)
        add(vl, vh)
        # ---- boots
        for side in (1, -1):
            h_, l_, _ = make_shoe(c, "boot", "boots", side, foot_top, boot_ef, 230)
            add(l_, h_)
        # ---- duty belt + gear (on the farthest surface of shirt / trousers at belt height)
        shells = [sbvh, tbvh]
        add(make_belt(c, "belt", "belt", belt_z, tilt * 0.5, shells))
        yc = c.cy
        for nm, part, org, dr, sz, off, kw in (
                ("holster", "holster", (-0.60, yc - 0.01, belt_z - 0.085), (1, 0, 0), (0.060, 0.050, 0.170), 0.0, dict(taper=0.86, bevel=0.004)),
                ("grip", "holster", (-0.60, yc - 0.01, belt_z + 0.050), (1, 0, 0), (0.034, 0.040, 0.060), 0.010, {}),
                ("radio_pouch", "pouch", (0.60, yc - 0.01, belt_z - 0.045), (-1, 0, 0), (0.052, 0.046, 0.115), 0.0, dict(bevel=0.004)),
                ("cuff_pouch", "pouch", (0.02, yc + 0.6, belt_z - 0.000), (0, -1, 0), (0.085, 0.032, 0.060), 0.0, dict(bevel=0.003)),
                ("belt_mag_l", "pouch", (0.075, yc - 0.6, belt_z - 0.005), (0, 1, 0), (0.052, 0.036, 0.085), 0.0, dict(bevel=0.003)),
                ("belt_mag_r", "pouch", (0.140, yc - 0.55, belt_z - 0.005), (0, 1, 0), (0.052, 0.036, 0.085), 0.0, dict(bevel=0.003)),
                ("belt_mag_c", "pouch", (-0.050, yc - 0.6, belt_z - 0.005), (0, 1, 0), (0.052, 0.036, 0.085), 0.0, dict(bevel=0.003))):
            o = box_on(nm, part, shells, org, dr, sz, off=off, **kw)
            if o:
                add(o)
        # ---- cargo pockets + knee pads
        thy = float(j["thigh_l"][1])
        pz = c.pelvis_z - 0.30
        for sg in (1, -1):
            o = box_on("cargo_%d" % sg, "trousers", [tbvh], (sg * 0.7, thy, pz), (-sg, 0, 0), (0.150, 0.040, 0.165), bevel=0.003)
            if o:
                add(o)
            o = box_on("cargo_flap_%d" % sg, "trousers", [tbvh], (sg * 0.7, thy, pz + 0.085), (-sg, 0, 0), (0.158, 0.046, 0.040), bevel=0.0028)
            if o:
                add(o)
            kz = float(j["calf_l"][2]) + 0.005
            o = box_on("knee_%d" % sg, "pad", [tbvh], (sg * abs(float(j["calf_l"][0])), yc - 0.8, kz), (0, 1, 0), (0.105, 0.030, 0.130), bevel=0.006)
            if o:
                add(o)
        # ---- vest hardware: front/back plates, POLICE panels, mag pouches, radio
        cz_ = vest_hem + 0.30
        zc = float((vest_hem + nz) / 2 + 0.035)
        plate_bvh = {}
        for nm, sgn in (("front", -1), ("back", 1)):
            o = box_on("plate_" + nm, "plate", [vbvh], (0, yc + sgn * 0.8, zc), (0, -sgn, 0), (0.230, 0.028, 0.290), off=0.006, bevel=0.010)
            if o:
                add(o)
                plate_bvh[nm] = bvh_of(o)
        o = box_on("patch_front", "patch", [plate_bvh["front"]], (0.0, yc - 0.8, zc + 0.075), (0, 1, 0), (0.170, 0.004, 0.034), off=0.0)
        if o:
            add(o)
        o = box_on("patch_back", "patch", [plate_bvh["back"]], (0, yc + 0.8, zc + 0.03), (0, -1, 0), (0.200, 0.004, 0.085), off=0.0)
        if o:
            add(o)
        for k, x in enumerate((-0.080, 0.0, 0.080)):
            o = box_on("mag_%d" % k, "pouch", [vbvh], (x, yc - 0.8, zc - 0.205), (0, 1, 0), (0.068, 0.038, 0.095), off=0.002, bevel=0.003)
            if o:
                add(o)
        o = box_on("radio", "pouch", [vbvh], (0.150, yc - 0.8, zc + 0.075), (0, 1, 0), (0.052, 0.040, 0.100), off=0.0, bevel=0.004)
        if o:
            add(o)
        # ---- patch on the left sleeve
        o = box_on("sleeve_patch", "patch", [sbvh], (0.7, float(j["upperarm_l"][1]), float(j["upperarm_l"][2]) - 0.02), (-1, 0, 0), (0.070, 0.004, 0.075))
        if o:
            add(o)
        stains += [(sl, blood_fn(c, chest=0.55, belly=0.35, hem=0.3, sleeves=0.5, hem_z=sh_hem, seed=3)),
                   (tl, blood_fn(c, legs=0.5, seed=9)), (vl, blood_fn(c, chest=0.3, belly=0.2, hem=0.2, hem_z=vest_hem, seed=5))]
    elif outfit == "medical":
        # ---- scrub trousers: loose, wide, low waist, a ragged cuff
        ef = ease_legs(c, hip=0.024, thigh=0.040, knee=0.046, ankle=0.058, waist_z=waist_z, waist_extra=0.010, inner_k=0.45)
        th, tl, tbvh = make_trousers(c, "scrub_trousers", "scrubpants", 0.150, 0.135, waist_z, tilt, ef, 800, ragged=(0.035, 0.07), seed=6)
        add(tl, th)
        # ---- V-neck scrub top: short sleeves, side slits, free hem over the hips
        ell = neck_ellipse(c, 0.034)
        sc_hem = c.pelvis_z - 0.080
        ef = ease_top(c, 0.034, 0.040, 0.046, 0.056, sc_hem, 0.016)
        sh, sl, sbvh = make_top(c, "scrub_top", "scrub", sc_hem, 0.55 * c.arm_len, ef, 640,
                                lambda t: sc_hem + 0.055 * (1 - math.cos(2 * t)) / 2 + 0.012 * noise.noise(Vector((t * 1.9, 2.1, 0.4))),
                                ell, vopen=(0.135, 0.62), seed=8)
        add(sl, sh)
        o = box_on("chest_pocket", "pocket", [sbvh], (0.095, c.cy - 0.8, nz - 0.255), (0, 1, 0), (0.075, 0.006, 0.080), off=0.0)
        if o:
            add(o)
        for sg in (1, -1):
            o = box_on("hip_pocket_%d" % sg, "pocket", [sbvh], (sg * 0.115, c.cy - 0.8, sc_hem + 0.115), (0, 1, 0), (0.090, 0.007, 0.065), off=0.0)
            if o:
                add(o)
        # drawstring ends hanging from the waist
        for sg, dx in ((1, 0.020), (-1, -0.014)):
            o = box_on("drawstring_%d" % sg, "gownties", [tbvh], (dx, c.cy - 0.8, waist_z - 0.055), (0, 1, 0), (0.010, 0.004, 0.115 + 0.03 * sg), off=0.004, extra=(0, 0, -0.045))
            if o:
                add(o)
        # ---- clogs: low, open at the heel
        top_fn = lambda y: 0.058 if y < c.foot_y + 0.035 else 0.030
        ef_c = ease_foot(sole=0.028, upper=0.012, toe=0.030, top_z=0.06)
        for side in (1, -1):
            h_, l_, _ = make_shoe(c, "clog", "clog", side, top_fn, ef_c, 200)
            add(l_, h_)
        stains += [(sl, blood_fn(c, chest=0.95, belly=0.8, hem=0.6, sleeves=0.5, back=0.3, hem_z=sc_hem, seed=2)),
                   (tl, blood_fn(c, legs=0.75, hem=0.0, seed=4))]
    elif outfit == "medical_gown":
        # ---- patient gown: short sleeves, wide neck, open at the back, hangs to the knees; bare feet
        ell = neck_ellipse(c, 0.040)
        z0 = c.crotch_z + 0.115
        ef = ease_top(c, 0.036, 0.040, 0.050, 0.060, z0, 0.020)
        gap_x = 0.045

        def back_open(cen):
            return cen[1] > c.cy + 0.004 and abs(cen[0]) < gap_x and cen[2] < nz + 0.05
        sh, sl, sbvh = make_top(c, "gown_top", "gown", z0, 0.42 * c.arm_len, ef, 560, lambda t: z0, ell, vopen=(0.085, 0.80),
                                seed=11, extra_kill=back_open)
        add(sl, sh)
        zk = float(j["calf_l"][2])
        sk = make_gown_skirt(c, sh, z0, zk - 0.055, gap=0.28, ragged=0.04)
        add(sk)
        # neck + waist ties, hanging
        for nm, org, dr, sz, ex in (
                ("tie_neck_l", (0.056, c.cy + 0.8, nz - 0.040), (0, -1, 0), (0.014, 0.004, 0.160), (0.0, 0.0, -0.070)),
                ("tie_neck_r", (-0.056, c.cy + 0.8, nz - 0.040), (0, -1, 0), (0.014, 0.004, 0.130), (0.0, 0.0, -0.058)),
                ("tie_waist_l", (0.062, c.cy + 0.8, float(j["spine_02"][2]) - 0.010), (0, -1, 0), (0.014, 0.004, 0.230), (0.0, 0.0, -0.110)),
                ("tie_waist_r", (-0.062, c.cy + 0.8, float(j["spine_02"][2]) - 0.010), (0, -1, 0), (0.014, 0.004, 0.200), (0.0, 0.0, -0.095))):
            o = box_on(nm, "gownties", [sbvh], org, dr, sz, off=0.006, extra=ex)
            if o is None:      # the opening: no shell behind the tie, hang it free in the gap
                o = box_obj(nm, "gownties", (org[0], c.cy + 0.07, org[2] + ex[2]), (0, 1, 0), sz)
            add(o)
        stains += [(sl, blood_fn(c, chest=0.6, belly=0.9, hem=0.0, sleeves=0.35, back=0.7, hem_z=z0, seed=6)),
                   (sk, blood_fn(c, hem=1.0, hem_z=float(zk - 0.05), seed=7))]
    else:
        raise SystemExit("unknown outfit " + outfit)

    # ---- hi meshes get folds ------------------------------------------------------------------------------------------------
    for k, (lo, hi) in enumerate(pieces):
        if hi is not None:
            fold_detail(hi, amp=0.0006 if lo.name.split(".")[0] in ("boot_l", "boot_r", "clog_l", "clog_r") or "boot" in lo.name or "clog" in lo.name else 0.0022,
                        seed=k, heavy=(outfit == "security"))
    # ---- helmet (security), its own mesh set
    if outfit == "security":
        objs, hinfo = make_helmet(c)
        for o in objs:
            pieces.append((o, None))
    else:
        hinfo = {}
    # ---- tints + blood
    for lo, hi in pieces:
        tint_mesh(lo)
    for ob, fn in stains:
        stain(ob, c, fn)
    for lo, hi in pieces:
        lo.name = "L_" + lo.name
        if hi is not None:
            hi.name = "H_" + lo.name[2:]
    for o in list(bpy.data.objects):
        if not (o.name.startswith("L_") or o.name.startswith("H_")):
            bpy.data.objects.remove(o)
    tris = {o.name: tri_count(o.data) for o in bpy.data.objects if o.name.startswith("L_")}
    helm_names = ("L_helmet",)
    tot = sum(v for k, v in tris.items() if not k.startswith(helm_names))
    log("LOD0 tris per piece", tris, "outfit total (without helmet)", tot, "helmet", sum(v for k, v in tris.items() if k.startswith(helm_names)))
    scn = bpy.context.scene
    scn["meta"] = json.dumps(dict(sex=sex, outfit=outfit, hem_z=hem_z, waist_z=waist_z, crotch_z=c.crotch_z, tris=tot, helmet=hinfo))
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
    main = [o for o in objs if not o.name.startswith("L_helmet")]
    helm = [o for o in objs if o.name.startswith("L_helmet")]
    _prep_group(main, f"{outfit}_{sex}", sex, skin, rig, False)
    if helm:
        _prep_group(helm, f"{outfit}_helmet_{sex}", sex, skin, rig, True)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(WORK, f"{outfit}_{sex}_prep.blend"))
    log("SAVED prep")


def _prep_group(objs, tag, sex, skin, rig, head_only):
    only(objs)
    bpy.ops.object.join()
    po = bpy.context.view_layer.objects.active
    po.name = po.data.name = f"{tag}_LOD0"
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
    log(tag, "LOD0 tris", tri_count(me), "verts", n)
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
    if head_only and "head" not in po.vertex_groups:
        po.vertex_groups.new(name="head")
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
    names = [g.name for g in po.vertex_groups]
    hv = np.ones(n, bool) if head_only else np.zeros(n, bool)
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
        tgt = LOD_SHARE[li] * base if li < 3 else (min(480, 0.085 * base) if not head_only else 0.2 * base)
        o = po.copy()
        o.data = po.data.copy()
        o.name = o.data.name = f"{tag}_LOD{li}"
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
    return lods

# ====================================================================================================================
# stage bake: Normal (hi -> low), AO, Tear on UV1 (2K), master .blend, FBX LOD0-3
# ====================================================================================================================
NO_HI_PARTS = HAND_PARTS
FOLDER = {"security": "security", "medical": "medical", "medical_gown": "medical"}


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


def vnoise(P, f, seed=0):
    """3D value noise 0..1 at points P (N,3), frequency f (cycles per metre), smooth trilinear"""
    q = P * f
    i0 = np.floor(q).astype(np.int64)
    fr = q - i0
    fr = fr * fr * (3 - 2 * fr)
    out = np.zeros(len(P), np.float32)
    for dx in (0, 1):
        for dy in (0, 1):
            for dz in (0, 1):
                ix, iy, iz = i0[:, 0] + dx, i0[:, 1] + dy, i0[:, 2] + dz
                h = ((ix * 73856093) ^ (iy * 19349663) ^ (iz * 83492791) ^ (seed * 2654435761)) & 0xFFFF
                w = (fr[:, 0] if dx else 1 - fr[:, 0]) * (fr[:, 1] if dy else 1 - fr[:, 1]) * (fr[:, 2] if dz else 1 - fr[:, 2])
                out += (h / 65535.0).astype(np.float32) * w.astype(np.float32)
    return out


def bake_blood(me, uv1, prefix, seed):
    """T_*_Blood.png: R = blood (zone weight x per-texel organic noise, drips streak down), G = grime, A = coverage.
    Evaluated from the surface position of every texel, so the edges are crisp whatever the vertex density."""
    from PIL import Image, ImageFilter
    Vp = np.array([v.co[:] for v in me.vertices], np.float32)
    zone = np.zeros(len(me.loops), np.float32)
    me.color_attributes["BloodMask"].data.foreach_get("color", (arr := np.empty(len(me.loops) * 4, np.float32)))
    zone = arr.reshape(-1, 4)[:, 0] * 1.5
    pa = np.zeros(len(me.polygons), np.int32)
    me.attributes["part"].data.foreach_get("value", pa)
    hand = {PARTS[k][0] for k in HAND_PARTS}              # hand-built hardware (belt, pouches, plates, helmet ...) never gets blood
    for p in me.polygons:
        if int(pa[p.index]) in hand:
            zone[p.loop_start:p.loop_start + p.loop_total] = 0.0
    uvs_, cols_ = [], []
    for p in me.polygons:
        vi, li = list(p.vertices), list(p.loop_indices)
        for k in range(1, len(vi) - 1):
            idx = [0, k, k + 1]
            uvs_.append(tuple(np.array(uv1[li[q]].uv) for q in idx))
            cols_.append(tuple(np.concatenate([[zone[li[q]]], Vp[vi[q]]]) for q in idx))
    ras, cov = raster_uv(PX, uvs_, np.array(cols_, np.float32))
    ys, xs = np.nonzero(cov)
    P = ras[ys, xs, 1:4]
    z0 = ras[ys, xs, 0]
    n1 = 0.55 * vnoise(P, 9, seed) + 0.30 * vnoise(P, 19, seed + 1) + 0.15 * vnoise(P, 41, seed + 2)
    ps = P * np.array([46.0, 46.0, 4.5], np.float32)
    n2 = 0.6 * vnoise(ps / 9.0 * 1.0, 9.0, seed + 3) + 0.4 * vnoise(ps / 20.0, 20.0, seed + 4)       # streaks stretched along z (drips)
    val = z0 + 0.9 * (n1 - 0.5) + 0.5 * (n2 - 0.5) - 0.18
    m = np.clip((val - 0.26) / 0.16, 0, 1) * (z0 > 0.04) * 0.92
    g = np.clip((vnoise(P, 11, seed + 7) - 0.40) * 1.6, 0, 1) * 0.30 + 0.12 * vnoise(P, 70, seed + 9)
    out = np.zeros((PX, PX, 4), np.float32)
    out[ys, xs, 0] = m
    out[ys, xs, 1] = g
    out[ys, xs, 3] = 1
    img = Image.fromarray((np.clip(out[::-1], 0, 1) * 255 + 0.5).astype(np.uint8), "RGBA")
    r, gch, b, a = img.split()
    # grow the colour past the UV island borders (no dark seams under mip filtering)
    grown_r = r.filter(ImageFilter.MaxFilter(7))
    grown_g = gch.filter(ImageFilter.MaxFilter(7))
    covm = a.point(lambda v: 255 if v > 0 else 0)
    r2 = Image.composite(r, grown_r, covm)
    g2 = Image.composite(gch, grown_g, covm)
    Image.merge("RGBA", (r2, g2, b, Image.new("L", img.size, 255))).save(prefix + "_Blood.png")
    log("baked Blood: blood coverage %.1f%% of the used texels" % (100.0 * float((m > 0.5).mean())))


def stage_bake(outfit, sex):
    from pkit import RIGS
    out_dir = os.path.join(OUTA, FOLDER[outfit])
    os.makedirs(out_dir, exist_ok=True)
    bpy.ops.wm.open_mainfile(filepath=os.path.join(WORK, f"{outfit}_{sex}_prep.blend"))
    sc = bpy.context.scene
    rig = bpy.data.objects["root"]
    skin = [o for o in bpy.data.objects if o.name.endswith("_skin")][0]
    lods = [bpy.data.objects[f"{outfit}_{sex}_LOD{i}"] for i in range(4)]
    hlods = [bpy.data.objects[f"{outfit}_helmet_{sex}_LOD{i}"] for i in range(4)] if f"{outfit}_helmet_{sex}_LOD0" in bpy.data.objects else []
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
    hmat = bpy.data.materials.new(f"M_zombie_helmet_{outfit}_{sex}")
    hmat.use_nodes = True
    vcn = hmat.node_tree.nodes.new("ShaderNodeVertexColor")
    vcn.layer_name = "PartTint"
    hmat.node_tree.links.new(vcn.outputs["Color"], hmat.node_tree.nodes["Principled BSDF"].inputs["Base Color"])
    hmat.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.6
    for o in hlods:
        o.data.materials.clear()
        o.data.materials.append(hmat)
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
    bake_blood(me, uv1, prefix, 3 + 17 * (sex == "M") + 5 * len(outfit))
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
    for o in lods + hlods:
        o.data.uv_layers.active = o.data.uv_layers["UV0"]
    for h in his:
        bpy.data.objects.remove(h, do_unlink=True)
    bpy.data.objects.remove(skin, do_unlink=True)
    for o in list(bpy.data.objects):
        if o.type == "MESH" and o not in lods and o not in hlods:
            bpy.data.objects.remove(o, do_unlink=True)
    sc.render.engine = "BLENDER_EEVEE"
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(out_dir, f"{outfit}_{sex}_master.blend"), copy=True)
    grow = Matrix.Scale(100, 4)
    sc.unit_settings.scale_length = 0.01
    rig.data.transform(grow)
    # helmet static meshes (breakable: they come off the head as a prop): origin at the helmet's base centre, built from the skinned LODs
    hs = []
    if hlods:
        allv = np.array([v.co[:] for v in hlods[0].data.vertices])
        pivot = np.array([float(allv[:, 0].mean()), float((allv[:, 1].min() + allv[:, 1].max()) / 2), float(allv[:, 2].min() + 0.06)])
        for i, ho in enumerate(hlods):
            sm = ho.copy()
            sm.data = ho.data.copy()
            sm.name = sm.data.name = f"SM_ZombieHelmet_Security_{sex}_LOD{i}"
            bpy.context.scene.collection.objects.link(sm)
            sm.parent = None
            sm.vertex_groups.clear()
            for m_ in list(sm.modifiers):
                sm.modifiers.remove(m_)
            sm.data.transform(Matrix.Translation(-Vector(pivot)))
            hs.append(sm)
    for o in lods + hlods + hs:
        o.data.transform(grow)
        o.matrix_parent_inverse = Matrix.Identity(4)
    for i, ob in enumerate(lods + hlods):
        only([rig, ob])
        nm_ = ob.name.replace(f"{outfit}_helmet_{sex}", f"ZombieHelmet_Security_{sex}") if "helmet" in ob.name else ob.name.replace(f"{outfit}_{sex}", f"{outfit}_{sex}")
        bpy.ops.export_scene.fbx(filepath=os.path.join(out_dir, f"SKM_{nm_}.fbx"), use_selection=True,
                                 object_types={"ARMATURE", "MESH"}, add_leaf_bones=False, use_mesh_modifiers=False,
                                 mesh_smooth_type="FACE", bake_anim=False, apply_scale_options="FBX_SCALE_NONE")
    for sm in hs:
        only([sm])
        bpy.ops.export_scene.fbx(filepath=os.path.join(out_dir, sm.name + ".fbx"), use_selection=True,
                                 object_types={"MESH"}, add_leaf_bones=False, use_mesh_modifiers=False,
                                 mesh_smooth_type="FACE", bake_anim=False, apply_scale_options="FBX_SCALE_NONE")
    rep = dict(outfit=outfit, sex=sex, tris=[tri_count(o.data) for o in lods], verts=[len(o.data.vertices) for o in lods],
               helmet_tris=[tri_count(o.data) for o in hlods], helmet_pivot_m=[float(x) for x in pivot] if hlods else None,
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
    if "BloodMask" not in me.color_attributes:
        bmk = me.color_attributes.new("BloodMask", "BYTE_COLOR", "CORNER")
        bmk.data.foreach_set("color", np.tile(np.array([0, 0, 0, 1], np.float32), len(me.loops)))
    ca = me.color_attributes.get("PartTint") or me.color_attributes.new("PartTint", "BYTE_COLOR", "CORNER")
    col = np.zeros((len(me.loops), 4), np.float32)
    col[:, 3] = 1
    for p in me.polygons:
        t = tuple(x ** 2.2 for x in TINT_BY_ID.get(int(pa[p.index]), (0.5, 0.5, 0.5)))
        col[p.loop_start:p.loop_start + p.loop_total, :3] = t
    ca.data.foreach_set("color", col.ravel())


def tint_material(normal_img=None, blood_img=None):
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
    if blood_img is not None:
        uvb = nt.nodes.new("ShaderNodeUVMap")
        uvb.uv_map = "UV1"
        tb = nt.nodes.new("ShaderNodeTexImage")
        tb.image = blood_img
        sep = nt.nodes.new("ShaderNodeSeparateColor")
        mixb = nt.nodes.new("ShaderNodeMix")
        mixb.data_type = "RGBA"
        mixb.inputs[7].default_value = tuple(x ** 3.0 for x in BLOOD) + (1.0,)
        mixg = nt.nodes.new("ShaderNodeMix")
        mixg.data_type = "RGBA"
        mixg.inputs[7].default_value = (0.012, 0.010, 0.008, 1.0)
        nt.links.new(uvb.outputs["UV"], tb.inputs["Vector"])
        nt.links.new(tb.outputs["Color"], sep.inputs["Color"])
        nt.links.new(sep.outputs["Green"], mixg.inputs[0])                 # grime darkens the cloth
        nt.links.new(vc.outputs["Color"], mixg.inputs[6])
        nt.links.new(sep.outputs["Red"], mixb.inputs[0])                   # blood over it
        nt.links.new(mixg.outputs[2], mixb.inputs[6])
        nt.links.new(mixb.outputs[2], bs.inputs["Base Color"])
    bs.inputs["Roughness"].default_value = 0.85
    bs.inputs["Specular IOR Level"].default_value = 0.08                  # a dark red under a strong light went mauve from the white specular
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
    "head_f": ((-0.25, -0.95, 1.70), (0, 0, 1.64), 50),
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


def render_scene(sex, blend, prefix_names, tag, views, gaunt=False, res=(720, 1000), wire=False, normal_path=None, skin_rgb=(0.50, 0.40, 0.34)):
    """open the rig scene, add the body (plain fit mesh, optionally the P037 gaunt morph) and the garment objects named
    prefix_names from `blend`, render the views to WORK/pics_<tag>_<view>.png"""
    body = Body(sex)
    normal_img = None
    if normal_path:
        normal_img = bpy.data.images.load(normal_path, check_existing=True)
        normal_img.colorspace_settings.name = "Non-Color"
    for o in list(bpy.data.objects):
        o.hide_render = True
        o.hide_set(True)
    me_b = bpy.data.meshes.new("body_fit")
    V = body.fco.copy()
    if gaunt:
        d = np.load(os.path.join(ROOT, "assets", "zombies", "body", f"ZombieBody_{sex}.npz"), allow_pickle=True)
        V = V + d["gaunt"]                       # P037 gaunt morph (a delta) on the plain-proportion body; garments unchanged
    me_b.from_pydata([tuple(map(float, v)) for v in V], [], full_faces(sex))
    me_b.update()
    for p in me_b.polygons:
        p.use_smooth = True
    bo = bpy.data.objects.new("body_fit", me_b)
    bpy.context.collection.objects.link(bo)
    pkit.assign(bo, pkit.material("skin", skin_rgb, 0.6))
    with bpy.data.libraries.load(blend) as (src, dst):
        dst.objects = [n for n in src.objects if any(n.startswith(p) for p in prefix_names)]
    blood_img = None
    if normal_path and os.path.exists(normal_path.replace("_N.png", "_Blood.png")):
        blood_img = bpy.data.images.load(normal_path.replace("_N.png", "_Blood.png"), check_existing=True)
    mat = tint_material(normal_img, blood_img)
    mat_plain = bpy.data.materials.new("tint_plain")
    mat_plain.use_nodes = True
    nt_ = mat_plain.node_tree
    vcn = nt_.nodes.new("ShaderNodeVertexColor")
    vcn.layer_name = "PartTint"
    nt_.links.new(vcn.outputs["Color"], nt_.nodes["Principled BSDF"].inputs["Base Color"])
    nt_.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.6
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
        o.data.materials.append(mat_plain if "helmet" in o.name else mat)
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
    od = os.path.join(OUTA, FOLDER[outfit])
    master = os.path.join(od, f"{outfit}_{sex}_master.blend")
    nimg_path = os.path.join(od, f"T_{outfit}_{sex}_N.png")
    names = [f"{outfit}_{sex}_LOD", f"{outfit}_helmet_{sex}_LOD"]

    def one(tag, lod, views, **kw):
        return render_scene(sex, master, [n + str(lod) for n in names], f"{outfit}_{sex}_{tag}", views, normal_path=nimg_path, **kw)
    one("base", 0, ["front", "side", "back", "top_q", "legs", "head", "head_f", "q34"])
    bpy.ops.wm.open_mainfile(filepath=pkit.RIGS[sex])
    one("gaunt", 0, ["front", "top_q", "back", "q34"], gaunt=True)
    bpy.ops.wm.open_mainfile(filepath=pkit.RIGS[sex])
    one("wire", 0, ["front", "top_q"], wire=True)
    for i in range(4):
        bpy.ops.wm.open_mainfile(filepath=pkit.RIGS[sex])
        one(f"lod{i}", i, ["front"], res=(420, 600))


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
        s_ = min(CW / im.width, CH / im.height)
        im = im.resize((int(im.width * s_), int(im.height * s_)), Image.LANCZOS)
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
    ref2 = ref_cell(os.path.join(ROOT, "library", "references", "ref_model_garment_zombies.png"), (0, 0, 360, 203))
    cells = [pair("security", "base", "front"), pair("security", "base", "side"), pair("security", "base", "back"), ref1,
             pair("medical", "base", "front"), pair("medical", "base", "back"), pair("medical_gown", "base", "front"), pair("medical_gown", "base", "back")]
    titles = ["3 Security / police · F | M · front", "3 Security · side", "3 Security · back", "ref_body_zombie.jpg (body target, ordinary clothes)",
              "4 Hospital scrubs · F | M · front", "4 Scrubs · back", "4b Patient gown (open back) · front", "4b Gown · back (open)"]
    sheet(cells, titles, os.path.join(GATED, "outfits_3_4_4x2.png"), "P040 · zombie occupation outfits 3 security + 4 hospital, MetaHuman F | M (base body, rest pose, neutral colours, dried blood)")

    # ---- detail sheet: 25 m read test, helmet close, gaunt fits, LOD ladder
    def far_cell(outfit):
        c = Image.new("RGB", (CW, CH), (30, 32, 36))
        d = ImageDraw.Draw(c)
        d.text((10, 8), "25 m on a 1080p screen (60 deg fov): real size left, 4x right", fill=(220, 220, 225), font=fs)
        x0 = 20
        for k, sx in enumerate("FM"):
            f = os.path.join(WORK, f"pics_{outfit}_{sx}_base_front.png")
            if not os.path.exists(f):
                continue
            im = Image.open(f).convert("RGB")
            w = im.width
            im = im.crop((int(w * 0.10), 0, int(w * 0.90), im.height))
            sm = im.resize((int(im.width * 78 / im.height), 78), Image.LANCZOS)      # ~1.75 m at 25 m is ~ 70 px tall
            c.paste(sm, (x0 + k * 90, 60))
            big = sm.resize((sm.width * 4, sm.height * 4), Image.NEAREST)
            c.paste(big, (200 + k * 300, 60))
        # a street-ish mix: 3 sizes
        d.text((10, 420), "17 m / 25 m / 40 m (real pixel sizes)", fill=(180, 180, 185), font=fs)
        for k, hpx in enumerate((110, 78, 48)):
            f = os.path.join(WORK, f"pics_{outfit}_F_base_front.png")
            if os.path.exists(f):
                im = Image.open(f).convert("RGB")
                w = im.width
                im = im.crop((int(w * 0.10), 0, int(w * 0.90), im.height))
                sm = im.resize((int(im.width * hpx / im.height), hpx), Image.LANCZOS)
                c.paste(sm, (30 + k * 150, 460))
        return c

    def lods_cell(outfit):
        c = Image.new("RGB", (CW, CH), (20, 20, 22))
        d = ImageDraw.Draw(c)
        rep = json.load(open(os.path.join(OUTA, FOLDER[outfit], f"{outfit}_F_report.json")))
        repm = json.load(open(os.path.join(OUTA, FOLDER[outfit], f"{outfit}_M_report.json")))
        for i in range(4):
            f = os.path.join(WORK, f"pics_{outfit}_F_lod{i}_front.png")
            if os.path.exists(f):
                im = Image.open(f).convert("RGB")
                w = im.width
                im = im.crop((int(w * 0.14), 40, int(w * 0.86), 560)).resize((190, 330))
                x, y = (i % 4) * 200 + 5, 40
                c.paste(im, (x, y))
                d.text((x, y + 335), f"LOD{i} {rep['tris'][i]} tris", fill=(220, 220, 225), font=fs)
        d.text((10, 420), f"F LOD0..3: {rep['tris']}", fill=(220, 220, 225), font=fs)
        d.text((10, 450), f"M LOD0..3: {repm['tris']}", fill=(220, 220, 225), font=fs)
        if rep.get("helmet_tris"):
            d.text((10, 480), f"helmet F {rep['helmet_tris']}  M {repm['helmet_tris']}", fill=(220, 220, 225), font=fs)
        d.text((10, 510), "1 draw call, 1 material, UV0 tile + UV1 atlas (2K N/AO/Tear)", fill=(180, 180, 185), font=fs)
        d.text((10, 540), "TearZone RGBA: R left arm/leg, G right, B torso/hips, A edge wear", fill=(180, 180, 185), font=fs)
        wf = os.path.join(WORK, f"pics_{outfit}_F_wire_top_q.png")
        if os.path.exists(wf):
            im = Image.open(wf).convert("RGB")
            w = im.width
            im = im.crop((int(w * 0.1), 0, int(w * 0.9), im.height)).resize((400, 400))
            c.paste(im, (200, 580))
        return c
    cells = [far_cell("security"), pair("security", "base", "head_f", (0.12, 0.88)), pair("security", "gaunt", "front"), lods_cell("security"),
             far_cell("medical"), pair("medical", "gaunt", "top_q"), pair("medical_gown", "gaunt", "front"), lods_cell("medical")]
    titles = ["3 Security · distance read test", "3 Security · helmet close (visor flipped up)", "3 Security · on the P037 gaunt body", "3 Security · LODs, wire, notes",
              "4 Scrubs · distance read test", "4 Scrubs · gaunt, upper 3/4", "4b Gown · on the gaunt body", "4 Medical · LODs, wire, notes"]
    sheet(cells, titles, os.path.join(GATED, "outfits_3_4_detail_4x2.png"), "P040 · detail: distance read, helmet, fit on the gaunt morph, LOD ladder")


# ====================================================================================================================
# main
# ====================================================================================================================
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
    elif stage == "bake":
        stage_bake(args[1], args[2])
    elif stage == "view":      # quick look at a geo / prep blend: view OUTFIT SEX BLENDTAG PREFIX VIEWS
        outfit, sex, which, prefix = args[1:5]
        views = args[5].split(",")
        render_scene(sex, os.path.join(WORK, f"{outfit}_{sex}_{which}.blend"), prefix.split(","), f"{outfit}_{sex}_{which}", views)


if __name__ == "__main__":
    main()
