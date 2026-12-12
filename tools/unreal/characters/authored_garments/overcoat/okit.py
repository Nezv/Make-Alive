"""S127 M1 overcoat: shared Blender helpers (body analysis, render, weights, bake, export). Metres, Z up, the body faces -Y, her left is +X.

Run inside Blender (`blender -b -P script.py -- args`). Own copy of what the polo/lower kits do: this folder depends on no other thread's files.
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
RIGS = {"F": os.path.join(ROOT, "models", "dice", "her_rig.blend"), "M": os.path.join(ROOT, "models", "dice_male", "his_rig.blend")}
PLAIN = {"F": os.path.join(ROOT, "models", "dice", "her.blend"), "M": os.path.join(ROOT, "models", "dice_male", "his.blend")}
OUT_ASSETS = os.path.join(ROOT, "assets", "garments", "wave3", "overcoat")
OUT_LIB = os.path.join(ROOT, "library", "gated", "characters", "M1_overcoat")
WORK = os.path.join(OUT_LIB, "work")
ARM_KEYS = ("upperarm", "lowerarm", "hand", "thumb", "index", "middle", "ring", "pinky", "wrist")


def args():
    return sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []


def log(*a):
    print("[coat]", *a, flush=True)


def smoothstep(a, b, x):
    t = np.clip((np.asarray(x, float) - a) / (b - a), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def unit(v):
    v = np.asarray(v, float)
    return v / max(np.linalg.norm(v), 1e-12)


def only(objs):
    for o in bpy.data.objects:
        o.select_set(False)
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[-1]


class Body:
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
        self.j = {b.name: np.array(b.head_local[:]) for b in self.rig.data.bones}
        self.jt = {b.name: np.array(b.tail_local[:]) for b in self.rig.data.bones}
        self._plain()

    def _plain(self):
        with bpy.data.libraries.load(PLAIN[self.sex]) as (src, dst):
            dst.meshes = [m for m in src.meshes]
        mesh = max(dst.meshes, key=lambda m: len(m.vertices))
        V = np.empty(len(mesh.vertices) * 3)
        mesh.vertices.foreach_get("co", V)
        self.fco = V.reshape(-1, 3)
        self.ffaces = [tuple(p.vertices) for p in mesh.polygons]
        for m in list(dst.meshes):
            bpy.data.meshes.remove(m)
        self.bvh = BVHTree.FromPolygons([tuple(c) for c in self.fco], self.ffaces)

    def slice(self, z, mask=None, tol=0.006, src=None):
        P = self.co if src is None else src
        m = (abs(P[:, 2] - z) < tol)
        if mask is not None:
            m &= mask
        return P[m]


# ---- rendering -----------------------------------------------------------------------------------------------------------------
def setup_render(size=(700, 900), engine='BLENDER_EEVEE'):
    sc = bpy.context.scene
    sc.render.engine = engine
    sc.render.resolution_x, sc.render.resolution_y = size
    sc.render.image_settings.file_format = 'PNG'
    sc.render.film_transparent = False
    w = sc.world or bpy.data.worlds.new("w")
    sc.world = w
    w.use_nodes = True
    n = w.node_tree.nodes.get("Background")
    n.inputs[0].default_value = (0.42, 0.43, 0.46, 1)
    n.inputs[1].default_value = 0.5
    try:
        sc.view_settings.view_transform = 'Standard'
    except Exception:
        pass
    for nm, rot, e, col in (("k", (52, 0, 35), 1.6, (1.0, 0.97, 0.93)), ("f", (72, 0, -65), 0.7, (0.85, 0.9, 1.0)),
                            ("r", (62, 0, 165), 1.0, (1, 1, 1)), ("b", (-40, 0, 20), 0.5, (1, 1, 1))):
        L = bpy.data.objects.get("L" + nm)
        if L is None:
            ld = bpy.data.lights.new("L" + nm, 'SUN')
            L = bpy.data.objects.new("L" + nm, ld)
            sc.collection.objects.link(L)
        L.data.energy = e
        L.data.color = col
        L.rotation_euler = [math.radians(a) for a in rot]
    cam = bpy.data.objects.get("coatcam")
    if cam is None:
        cam = bpy.data.objects.new("coatcam", bpy.data.cameras.new("coatcam"))
        sc.collection.objects.link(cam)
    sc.camera = cam
    return sc, cam


def shoot(path, target, azimuth, elevation, dist, lens=70.0, size=None, show=None, ortho=None):
    """azimuth 0 = from the front (-Y), 90 = from her left (+X)."""
    sc, cam = setup_render(size or (sc_size()))
    if size:
        sc.render.resolution_x, sc.render.resolution_y = size
    cam.data.type = 'PERSP' if ortho is None else 'ORTHO'
    cam.data.lens = lens
    if ortho:
        cam.data.ortho_scale = ortho
    cam.data.clip_start, cam.data.clip_end = 0.02, 40
    a, e = math.radians(azimuth), math.radians(elevation)
    t = Vector(target)
    pos = t + Vector((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e))) * dist
    cam.location = pos
    cam.rotation_euler = (t - pos).to_track_quat('-Z', 'Y').to_euler()
    if show is not None:
        for o in bpy.data.objects:
            if o.type == 'MESH':
                o.hide_render = o not in show
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)
    return path


def sc_size():
    sc = bpy.context.scene
    return sc.render.resolution_x, sc.render.resolution_y


def make_mat(name, rgb, rough=0.8, metal=0.0):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes.get("Principled BSDF")
    b.inputs["Base Color"].default_value = (*rgb, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    return m
