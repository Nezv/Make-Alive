"""Posing the built survivors as Unreal does (S063), inside Blender. Imported by check.py and shots.py.

The meshes are bound in the mannequin's stance with the mannequin's bone orientations and our joint places; an
animation turns each bone from that rest by what it turns it on the mannequin ("Skeleton" translation retargeting).
"""
import math

import bpy
import numpy as np
from mathutils import Matrix

CHAIN = {"pelvis": None, "spine_01": "pelvis", "spine_02": "spine_01", "spine_03": "spine_02",
         "spine_04": "spine_03", "spine_05": "spine_04", "neck_01": "spine_05", "neck_02": "neck_01",
         "head": "neck_02"}
for _s in "lr":
    CHAIN.update({f"clavicle_{_s}": "spine_05", f"upperarm_{_s}": f"clavicle_{_s}", f"lowerarm_{_s}": f"upperarm_{_s}",
                  f"hand_{_s}": f"lowerarm_{_s}", f"thigh_{_s}": "pelvis", f"calf_{_s}": f"thigh_{_s}",
                  f"foot_{_s}": f"calf_{_s}", f"ball_{_s}": f"foot_{_s}"})
BONES = list(CHAIN)


def animation(path):
    """Per frame: each bone's world turn from its rest, and how far the pelvis is from its rest (over its height)."""
    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=path)
    new = [o for o in bpy.data.objects if o not in before]
    arm = next(o for o in new if o.type == "ARMATURE")
    first, last = (int(v) for v in arm.animation_data.action.frame_range)
    world = arm.matrix_world.copy()
    rest = {b: (world @ arm.data.bones[b].matrix_local) for b in BONES}
    frames = []
    for f in range(first, last + 1):
        bpy.context.scene.frame_set(f)
        turn = {}
        for b in BONES:
            now = arm.matrix_world @ arm.pose.bones[b].matrix
            turn[b] = np.array((now.to_quaternion() @ rest[b].to_quaternion().inverted()).to_matrix())
        moved = (arm.matrix_world @ arm.pose.bones["pelvis"].matrix).translation - rest["pelvis"].translation
        frames.append((turn, np.array((0.0, 0.0, moved.z / rest["pelvis"].translation.z))))
    for o in new:
        bpy.data.objects.remove(o)
    return frames


def still():
    return {b: np.eye(3) for b in BONES}, np.zeros(3)


def look(yaw=0.0, pitch=0.0, roll=0.0, base=None):
    """The head turned, nodded or tipped (degrees), a third of it taken by the upper neck bone."""
    turn, moved = base or still()
    turn = dict(turn)
    for bone, share in (("neck_02", 0.35), ("head", 1.0)):
        m = (Matrix.Rotation(math.radians(yaw * share), 3, "Z") @ Matrix.Rotation(math.radians(pitch * share), 3, "X")
             @ Matrix.Rotation(math.radians(roll * share), 3, "Y"))
        turn[bone] = np.array(m) @ turn[bone]
    return turn, moved


class Posable:
    def __init__(self, objects, rig):
        self.parts = []
        self.joint = {b: np.array(rig.matrix_world @ rig.data.bones[b].head_local) for b in BONES}
        for o in objects:
            me = o.data
            keys = me.shape_keys
            co = np.empty(len(me.vertices) * 3, np.float64)
            co = np.array([v.co for v in me.vertices])
            normals = np.zeros_like(co)
            corner = np.array([c.vector for c in me.corner_normals])
            loops = np.array([lp.vertex_index for lp in me.loops])
            np.add.at(normals, loops, corner)
            normals /= np.maximum(np.linalg.norm(normals, axis=1, keepdims=True), 1e-9)
            names = [g.name for g in o.vertex_groups]
            W = np.zeros((len(co), len(BONES)))
            for v in me.vertices:
                for g in v.groups:
                    if names[g.group] in BONES:
                        W[v.index, BONES.index(names[g.group])] += g.weight
            W /= np.maximum(W.sum(1, keepdims=True), 1e-9)
            for m in list(o.modifiers):
                o.modifiers.remove(m)
            o.parent = None
            self.parts.append({"object": o, "co": co, "normals": normals, "W": W, "keys": keys})

    def skinned(self, pose):
        """Positions and normals of each part in this pose."""
        turn, moved = pose
        place = {}
        for b, parent in CHAIN.items():
            if parent is None:
                place[b] = self.joint[b] + moved * self.joint[b][2]
            else:
                place[b] = place[parent] + turn[parent] @ (self.joint[b] - self.joint[parent])
        out = []
        for p in self.parts:
            co, n = np.zeros_like(p["co"]), np.zeros_like(p["co"])
            for i, b in enumerate(BONES):
                rows = np.nonzero(p["W"][:, i])[0]
                if not len(rows):
                    continue
                w = p["W"][rows, i][:, None]
                co[rows] += w * (place[b] + (p["co"][rows] - self.joint[b]) @ turn[b].T)
                n[rows] += w * (p["normals"][rows] @ turn[b].T)
            n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
            out.append((co, n))
        return out, place

    def apply(self, pose):
        out, place = self.skinned(pose)
        for p, (co, n) in zip(self.parts, out):
            me = p["object"].data
            if me.shape_keys:
                p["object"].shape_key_clear()
            for v, c in zip(me.vertices, co):
                v.co = c
            me.update()
            me.normals_split_custom_set_from_vertices([tuple(x) for x in n])
        return place
