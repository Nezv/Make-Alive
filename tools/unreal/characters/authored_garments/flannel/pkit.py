"""S127 M2 Wave 3 Button Flannel (P160): shared kit (Blender only). Body loading, region cuts, render studio.

Units metres, body faces -Y, Z up, the character's left is +X. Run inside Blender with this folder on sys.path.
"""
import math
import os
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", "..", "..", ".."))
OUTA = os.path.join(ROOT, "assets", "garments", "wave3", "flannel")
OUTG = os.path.join(ROOT, "library", "gated", "S127", "flannel_work")
WORK = OUTG
for d in (OUTA, OUTG, WORK):
    os.makedirs(d, exist_ok=True)

PLAIN = {"F": os.path.join(ROOT, "models", "dice", "her.blend"), "M": os.path.join(ROOT, "models", "dice_male", "his.blend")}
RIGS = {"F": os.path.join(ROOT, "models", "dice", "her_rig.blend"), "M": os.path.join(ROOT, "models", "dice_male", "his_rig.blend")}
ARM_KEYS = ("upperarm", "lowerarm", "hand", "thumb", "index", "middle", "ring", "pinky", "wrist")


def smoothstep(a, b, x):
    t = np.clip((np.asarray(x, float) - a) / (b - a), 0.0, 1.0)
    return t * t * (3 - 2 * t)


class Body:
    """MetaHuman skin in rest pose + the neck of the head mesh. fco/ffaces: the fit body (skin points first, then head points)."""

    def __init__(self, sex, reopen=True):
        self.sex = sex
        if reopen:
            bpy.ops.wm.open_mainfile(filepath=RIGS[sex])
        self.skin = [o for o in bpy.data.objects if o.name.endswith("_skin")][0]
        self.rig = bpy.data.objects["root"]
        me = self.skin.data
        self.co = np.array([v.co[:] for v in me.vertices])
        self.n = len(self.co)
        names = {g.index: g.name for g in self.skin.vertex_groups}
        arm_w = np.zeros(self.n)
        tot = np.zeros(self.n)
        for v in me.vertices:
            for g in v.groups:
                tot[v.index] += g.weight
                if any(k in names[g.group] for k in ARM_KEYS):
                    arm_w[v.index] += g.weight
        share = arm_w / np.maximum(tot, 1e-9)
        self.arm_share = share
        self.arm_l = (share > 0.5) & (self.co[:, 0] > 0)
        self.arm_r = (share > 0.5) & (self.co[:, 0] < 0)
        self.torso = share <= 0.5
        bones = self.rig.data.bones
        self.j = {b.name: np.array(b.head_local[:]) for b in bones}
        self.jt = {b.name: np.array(b.tail_local[:]) for b in bones}
        self._plain()

    def _plain(self):
        with bpy.data.libraries.load(PLAIN[self.sex]) as (src, dst):
            dst.meshes = [m for m in src.meshes]
        mesh = max(dst.meshes, key=lambda m: len(m.vertices))
        V = np.empty(len(mesh.vertices) * 3)
        mesh.vertices.foreach_get("co", V)
        V = V.reshape(-1, 3)
        faces = [tuple(p.vertices) for p in mesh.polygons]
        for m in list(dst.meshes):
            bpy.data.meshes.remove(m)
        neck_top = self.j["neck_02"][2] + 0.03
        self.fco = V
        self.nf = len(V)
        self.ffaces = [f for f in faces if all(i < self.n or V[i, 2] < neck_top for i in f)]

    def bvh(self):
        return BVHTree.FromPolygons([tuple(c) for c in self.fco], self.ffaces)


def only(objs):
    for o in bpy.data.objects:
        o.select_set(False)
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[-1]


def new_obj(name, verts, faces, collection=None):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(map(float, v)) for v in verts], [], [tuple(map(int, f)) for f in faces])
    me.update()
    ob = bpy.data.objects.new(name, me)
    (collection or bpy.context.collection).objects.link(ob)
    return ob


def body_object(body, name="body_fit"):
    return new_obj(name, body.fco, body.ffaces)


# ---- looking ------------------------------------------------------------------------------------------------------------
def studio(res=(900, 900), engine="BLENDER_EEVEE"):
    sc = bpy.context.scene
    try:
        sc.render.engine = engine
    except TypeError:
        sc.render.engine = "BLENDER_EEVEE_NEXT"
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.film_transparent = False
    w = sc.world or bpy.data.worlds.new("w")
    sc.world = w
    w.use_nodes = True
    bg = w.node_tree.nodes.get("Background")
    bg.inputs[0].default_value = (0.045, 0.045, 0.05, 1)
    bg.inputs[1].default_value = 1.0
    for o in [o for o in bpy.data.objects if o.type == "LIGHT"]:
        bpy.data.objects.remove(o)
    for name, loc, energy, size in (("key", (-1.6, -2.2, 2.4), 450, 2.5), ("fill", (2.4, -1.4, 1.2), 160, 3.0), ("rim", (0.6, 2.4, 2.0), 380, 2.0)):
        ld = bpy.data.lights.new(name, "AREA")
        ld.energy = energy
        ld.size = size
        lo = bpy.data.objects.new(name, ld)
        bpy.context.collection.objects.link(lo)
        lo.location = loc
        lo.rotation_euler = (Vector((0, 0, 1.2)) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    return sc


def shoot(path, eye, target, lens=70, res=None):
    sc = bpy.context.scene
    cam = bpy.data.objects.get("cam")
    if cam is None:
        cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
        bpy.context.collection.objects.link(cam)
    sc.camera = cam
    cam.data.lens = lens
    cam.data.clip_start, cam.data.clip_end = 0.01, 30
    cam.location = Vector(eye)
    cam.rotation_euler = (Vector(target) - Vector(eye)).to_track_quat("-Z", "Y").to_euler()
    if res:
        sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.filepath = path
    sc.render.image_settings.file_format = "PNG"
    bpy.ops.render.render(write_still=True)


def material(name, rgb, rough=0.75):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*rgb, 1)
    b.inputs["Roughness"].default_value = rough
    return m


def assign(obj, mat):
    obj.data.materials.clear()
    obj.data.materials.append(mat)


VIEWS = {
    "front": ((0, -2.3, 1.2), (0, 0, 1.17), 85),
    "side": ((-2.3, 0, 1.2), (0, 0, 1.17), 85),
    "back": ((0, 2.3, 1.2), (0, 0, 1.17), 85),
    "q34": ((-1.5, -1.8, 1.4), (0, 0, 1.15), 85),
    "q34b": ((1.5, -1.8, 1.4), (0, 0, 1.15), 85),
    "torso": ((0, -1.7, 1.2), (0, 0, 1.17), 65),
    "collar": ((0.0, -0.62, 1.50), (0, -0.04, 1.375), 70),
    "collar_q": ((0.28, -0.50, 1.47), (0, -0.04, 1.385), 70),
    "collar_s": ((-0.5, -0.20, 1.46), (0, -0.03, 1.385), 70),
    "collar_b": ((0.2, 0.6, 1.55), (0, 0.0, 1.43), 70),
}


def wire(obj, on=True, color=(0.05, 0.05, 0.05)):
    for m in list(obj.modifiers):
        if m.name == "wf":
            obj.modifiers.remove(m)
    if on:
        m = obj.modifiers.new("wf", "WIREFRAME")
        m.thickness = 0.0007
        m.use_replace = False
        m.material_offset = 1


# ---- bmesh helpers ------------------------------------------------------------------------------------------------------
def boundary_loops(bm):
    """Ordered vertex lists of every boundary loop of a bmesh."""
    nxt = {}
    for e in bm.edges:
        if e.is_boundary:
            a, b = e.verts
            nxt.setdefault(a.index, []).append(b.index)
            nxt.setdefault(b.index, []).append(a.index)
    seen = set()
    loops = []
    for s in list(nxt):
        if s in seen:
            continue
        loop = [s]
        seen.add(s)
        cur = s
        prev = None
        while True:
            cand = [c for c in nxt[cur] if c != prev and c not in seen]
            if not cand:
                break
            prev, cur = cur, cand[0]
            loop.append(cur)
            seen.add(cur)
        loops.append(loop)
    return loops


def taubin(co, adj, fixed, iters=6, lam=0.5, mu=-0.53):
    """Taubin smoothing of (n,3) co with adjacency lists; `fixed` bool mask stays."""
    co = co.copy()
    for _ in range(iters):
        for f in (lam, mu):
            new = co.copy()
            for i, nb in enumerate(adj):
                if fixed[i] or not nb:
                    continue
                new[i] = co[i] + f * (co[nb].mean(0) - co[i])
            co = new
    return co


def vert_adj(bm):
    bm.verts.ensure_lookup_table()
    return [[e.other_vert(v).index for e in v.link_edges] for v in bm.verts]


# ---- flannel (P160) additions ---------------------------------------------------------------------------------------
TILE = 0.05          # UV0: one tile of the plaid image = 5 cm of cloth
N_TORSO = 19         # whole tiles round the body (so the back seam matches), R_ref = N*TILE/2pi
N_ARM = 6            # whole tiles round a sleeve
R_TORSO = N_TORSO * TILE / (2 * math.pi)
R_ARM = N_ARM * TILE / (2 * math.pi)


class ArmGeo:
    """The left arm's two bones as a path: t = distance from the shoulder joint along it (blended over the elbow),
    plus the roll angle round the path. Right-arm points are mirrored in x before the call (side=-1)."""

    def __init__(self, j):
        self.up = np.array(j["upperarm_l"], float)
        self.lo = np.array(j["lowerarm_l"], float)
        self.hand = np.array(j["hand_l"], float)
        self.ua = (self.lo - self.up)
        self.L1 = float(np.linalg.norm(self.ua))
        self.ua /= self.L1
        self.fa = (self.hand - self.lo)
        self.L2 = float(np.linalg.norm(self.fa))
        self.fa /= self.L2
        bis = self.ua + self.fa
        self.bis = bis / np.linalg.norm(bis)
        self.L = self.L1 + self.L2
        up_ref = np.array([0.0, 0.0, 1.0])
        self.e1 = up_ref - self.ua * (up_ref @ self.ua)
        self.e1 /= np.linalg.norm(self.e1)
        self.e2 = np.cross(self.ua, self.e1)

    def mir(self, P, side):
        P = np.asarray(P, float)
        return P * np.array([-1.0, 1.0, 1.0]) if side < 0 else P

    def param(self, P, side=1):
        """(t, rho, theta): t metres along the arm path from the shoulder joint, rho distance from the path, roll angle."""
        Q = self.mir(P, side)
        tu = (Q - self.up) @ self.ua
        tf = self.L1 + (Q - self.lo) @ self.fa
        w = smoothstep(-0.05, 0.05, (Q - self.lo) @ self.bis)
        t = (1 - w) * tu + w * tf
        cu = self.up + np.outer(tu, self.ua) if Q.ndim > 1 else self.up + tu * self.ua
        cf = self.lo + np.outer(tf - self.L1, self.fa) if Q.ndim > 1 else self.lo + (tf - self.L1) * self.fa
        w2 = w[:, None] if Q.ndim > 1 else w
        c = (1 - w2) * cu + w2 * cf
        rel = Q - c
        rho = np.linalg.norm(rel, axis=-1)
        # roll about the local axis: reference direction swung with the bend
        ax_ = (1 - w2) * self.ua + w2 * self.fa
        ax_ = ax_ / np.linalg.norm(ax_, axis=-1, keepdims=True)
        e1 = np.array([0.0, 0.0, 1.0]) - ax_ * ((ax_ @ np.array([0.0, 0.0, 1.0])) if Q.ndim == 1 else (ax_ @ np.array([0.0, 0.0, 1.0]))[:, None])
        e1 = e1 / np.linalg.norm(e1, axis=-1, keepdims=True)
        e2 = np.cross(ax_, e1)
        th = np.arctan2((rel * e2).sum(-1), (rel * e1).sum(-1))
        return t, rho, th
