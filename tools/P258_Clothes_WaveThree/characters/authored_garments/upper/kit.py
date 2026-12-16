"""S127 M1, upper garments: shared kit (Blender only). Body analysis, flat panels, draping, details, bake, export.

Run inside Blender: `import kit` after putting this folder on sys.path. Units are metres, body faces -Y, Z up, her left is +X.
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
sys.path.insert(0, os.path.join(HERE, "..", "..", "garments"))  # panels.py: read-only, for the triangulator

PLAIN = {"F": os.path.join(ROOT, "models", "dice", "her.blend"), "M": os.path.join(ROOT, "models", "dice_male", "his.blend")}
RIGS = {"F": os.path.join(ROOT, "models", "dice", "her_rig.blend"), "M": os.path.join(ROOT, "models", "dice_male", "his_rig.blend")}

ARM_KEYS = ("upperarm", "lowerarm", "hand", "thumb", "index", "middle", "ring", "pinky", "wrist")


def smoothstep(a, b, x):
    t = np.clip((np.asarray(x, float) - a) / (b - a), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def lerp(a, b, t):
    return a + (b - a) * t


# ---- the body ---------------------------------------------------------------------------------------------------------------
class Body:
    """The MetaHuman's skin in rest pose, with the pieces the garments need: torso and arm sub-meshes (for placing), the key joints."""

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
        self.arm_l = (share > 0.5) & (self.co[:, 0] > 0)
        self.arm_r = (share > 0.5) & (self.co[:, 0] < 0)
        self.torso = share <= 0.5
        bones = self.rig.data.bones
        self.j = {b.name: np.array(b.head_local[:]) for b in bones}
        self.j_tail = {b.name: np.array(b.tail_local[:]) for b in bones}
        self.top = self.co[:, 2].max()
        self._plain()
        self.bvh_all = self._bvh(np.ones(self.nf, bool))
        self.bvh_torso = self._bvh(np.concatenate([self.torso, np.ones(self.nf - self.n, bool)]))

    def _plain(self):
        """her.blend: the body's points (the skin's order) then the head's. The head's neck, up to the chin, is what the collar sits on."""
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

    def _bvh(self, mask):
        polys = [f for f in self.ffaces if all(mask[i] for i in f)]
        return BVHTree.FromPolygons([tuple(c) for c in self.fco], polys)

    def torso_sil(self, z):
        """Half width (max |x|) of the torso at height z, and the y range there."""
        sel = self.co[self.torso & (abs(self.co[:, 2] - z) < 0.006)]
        if len(sel) == 0:
            return 0.0, 0.0, 0.0
        return float(abs(sel[:, 0]).max()), float(sel[:, 1].min()), float(sel[:, 1].max())

    def hit_front(self, x, z, back=False, bvh=None):
        """Ray along +Y (or -Y for the back) at (x, z) against the torso: (point, normal) or None."""
        bvh = bvh or self.bvh_torso
        o = Vector((x, 5.0 if back else -5.0, z))
        d = Vector((0, -1.0 if back else 1.0, 0))
        loc, nrm, idx, dist = bvh.ray_cast(o, d)
        return (loc, nrm) if loc is not None else None


def only(objs):
    for o in bpy.data.objects:
        o.select_set(False)
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[-1]


# ---- looking ----------------------------------------------------------------------------------------------------------------
def studio(res=(900, 900), engine="BLENDER_EEVEE"):
    sc = bpy.context.scene
    sc.render.engine = engine
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.film_transparent = False
    w = bpy.data.worlds.new("w") if not sc.world else sc.world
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
        d = Vector((0, 0, 1.2)) - Vector(loc)
        lo.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    return sc


def shoot(path, eye, target, lens=70, objs=None, hide=(), res=None, ortho=None):
    sc = bpy.context.scene
    cam = bpy.data.objects.get("cam")
    if cam is None:
        cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
        bpy.context.collection.objects.link(cam)
    sc.camera = cam
    cam.data.lens = lens
    cam.data.clip_start, cam.data.clip_end = 0.02, 30
    cam.location = Vector(eye)
    cam.rotation_euler = (Vector(target) - Vector(eye)).to_track_quat("-Z", "Y").to_euler()
    if ortho:
        cam.data.type = "ORTHO"
        cam.data.ortho_scale = ortho
    else:
        cam.data.type = "PERSP"
    if res:
        sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.filepath = path
    sc.render.image_settings.file_format = "PNG"
    bpy.ops.render.render(write_still=True)


def material(name, rgb, rough=0.8, sheen=0.0):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*rgb, 1)
    b.inputs["Roughness"].default_value = rough
    return m


def assign(obj, mat):
    obj.data.materials.clear()
    obj.data.materials.append(mat)


# ---- flat panels ------------------------------------------------------------------------------------------------------------
import panels as _panels  # noqa: E402  (garments/panels.py: Panel, Edge, triangulate, resample, catmull)


def curve(pts, step=0.01):
    return _panels.catmull(np.asarray(pts, float), step)


class PanelSet:
    """Flat panels (2D outlines in the body's x,z), their seams and, after `place`, their 3D positions.

    Each panel is a ring of named edges. A vertex of the set is (panel, local index); `rep` after `weld` maps it to its welded id."""

    def __init__(self, h):
        self.h = h
        self.pan = {}       # name -> dict(panel, uv (n,2), tris (m,3), edges {name: [ids]}, base int)
        self.n = 0
        self.seams = []     # (edge a, edge b)

    def add(self, name, edges, seam_counts=None):
        """edges: list of (edge name, polyline (k,2)); in ring order."""
        p = _panels.Panel(name, [], {}, {})
        for en, pts in edges:
            p.edges.append(_panels.Edge(f"{name}.{en}", pts, p))
        uv, tris, eidx = _panels.triangulate(p, self.h, seam_counts or {})
        base = self.n
        self.pan[name] = dict(panel=p, uv=uv, tris=tris + base, edges={k: [i + base for i in v] for k, v in eidx.items()}, base=base)
        self.n += len(uv)

    def edge(self, full):
        pn = full.split(".")[0]
        return self.pan[pn]["edges"][full]

    def sew(self, a, b):
        self.seams.append((a, b))


# ---- the toile: panels placed round the body, seams welded, triangles made quads -----------------------------------------------
class Union:
    def __init__(self, n):
        self.p = list(range(n))

    def find(self, a):
        while self.p[a] != a:
            self.p[a] = self.p[self.p[a]]
            a = self.p[a]
        return a

    def join(self, a, b):
        a, b = self.find(a), self.find(b)
        if a != b:
            self.p[max(a, b)] = min(a, b)


def tri_to_quads(ps):
    """Every panel's triangles into three quads each (every edge cut in half). Returns per-panel final vertices:
    flat (n,2), quads, and `final_edge`: {edge name: [final ids]} in the same order as the triangle edges."""
    out = {}
    nid = 0
    for name, d in ps.pan.items():
        base = d["base"]
        uv = d["uv"]
        tris = d["tris"] - base
        flat = [tuple(p) for p in uv]
        mid = {}

        def midpoint(a, b):
            k = (a, b) if a < b else (b, a)
            if k not in mid:
                mid[k] = len(flat)
                flat.append(tuple((np.array(flat[a]) + np.array(flat[b])) / 2))
            return mid[k]
        quads = []
        for a, b, c in tris:
            ab, bc, ca = midpoint(a, b), midpoint(b, c), midpoint(c, a)
            g = len(flat)
            flat.append(tuple((np.array(flat[a]) + np.array(flat[b]) + np.array(flat[c])) / 3))
            quads += [(a, ab, g, ca), (b, bc, g, ab), (c, ca, g, bc)]
        edges = {}
        for en, ids in d["edges"].items():
            lst = []
            loc = [i - base for i in ids]
            for a, b in zip(loc[:-1], loc[1:]):
                lst += [a, midpoint(a, b)]
            lst.append(loc[-1])
            edges[en] = lst
        out[name] = dict(flat=np.array(flat), quads=quads, edges=edges, base=nid)
        nid += len(flat)
    return out, nid


# ---- cloth simulation ---------------------------------------------------------------------------------------------------------
def collision_body(body, name="body_col"):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in body.fco], [], body.ffaces)
    me.update()
    ob = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(ob)
    col = ob.modifiers.new("col", "COLLISION")
    col.settings.thickness_outer = 0.004
    col.settings.thickness_inner = 0.002
    col.settings.cloth_friction = 4.0
    col.settings.use_culling = False
    ob.hide_render = True
    return ob


def group(ob, name, weights):
    vg = ob.vertex_groups.get(name) or ob.vertex_groups.new(name=name)
    for i, w in enumerate(weights):
        if w > 0:
            vg.add([i], float(w), "REPLACE")
    return vg


def simulate(ob, frames=70, mass=0.25, tension=12, compression=12, shear=10, bending=0.35, damping=6.0, quality=8, pin="pin",
             shrink=None, shrink_amount=0.0, self_collision=False, gravity=9.81, pin_stiff=1.0, col_dist=0.004, air=1.0, bend_damp=0.5):
    sc = bpy.context.scene
    sc.frame_start = 1
    sc.frame_end = frames
    sc.frame_set(1)
    cl = ob.modifiers.new("cloth", "CLOTH")
    s = cl.settings
    s.quality = quality
    s.mass = mass
    s.tension_stiffness = tension
    s.compression_stiffness = compression
    s.shear_stiffness = shear
    s.bending_stiffness = bending
    s.tension_damping = damping
    s.compression_damping = damping
    s.shear_damping = damping
    s.bending_damping = bend_damp
    s.air_damping = air
    if pin:
        s.vertex_group_mass = pin
        s.pin_stiffness = pin_stiff
    if shrink:
        s.vertex_group_shrink = shrink
        s.shrink_min = shrink_amount
    c = cl.collision_settings
    c.use_collision = True
    c.distance_min = col_dist
    c.collision_quality = 4
    c.use_self_collision = self_collision
    if self_collision:
        c.self_distance_min = 0.003
        c.self_friction = 5
        c.self_collision_quality = 3
    sc.use_gravity = True
    sc.gravity = (0, 0, -gravity)
    for f in range(1, frames + 1):
        sc.frame_set(f)
    dg = bpy.context.evaluated_depsgraph_get()
    ev = ob.evaluated_get(dg)
    V = np.array([v.co[:] for v in ev.data.vertices])
    ob.modifiers.remove(cl)
    for i, v in enumerate(ob.data.vertices):
        v.co = V[i]
    ob.data.update()
    sc.frame_set(1)
    return V
