"""The standard survivors as Unreal skeletal meshes (S029), inside Blender:
    blender -b --factory-startup --python tools/unreal/survivors/rig.py -- <manny.fbx> <out folder>

In: the verified bodies (library/gated/S029/standard_pair/<sex>_smooth.glb), the baseline faces
(models/standard_face/baseline/<sex>_face.blend, never changed) and Unreal's mannequin exported by export_manny.py.
Out: SK_<sex>_body.fbx and SK_<sex>_head.fbx (head and body stay two models) on the mannequin's own bones, and
<sex>.blend with both for pictures.

Each body is bound where it stands, then moved into the mannequin's stance (arms out) with the bones keeping the
mannequin's own orientations and our lengths, so every Unreal animation plays on it without retargeting.
"""
import math
import os
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
MANNY, OUT = sys.argv[sys.argv.index("--") + 1:][:2]
os.makedirs(OUT, exist_ok=True)
BODY_TRIS, HEAD_TRIS = 8000, 8000

# Joints measured on each body as it stands (metres; +x is its left, -y its front). Left side; the right mirrors it.
JOINTS = {
    "male": {
        "pelvis": (0, 0.005, 0.915), "spine_01": (0, 0.005, 0.97), "spine_02": (0, 0.0, 1.045),
        "spine_03": (0, -0.005, 1.12), "spine_04": (0, 0.0, 1.21), "spine_05": (0, 0.025, 1.36),
        "neck_01": (0, 0.025, 1.50), "neck_02": (0, 0.015, 1.57), "head": (0, 0.008, 1.625),
        "clavicle": (0.016, 0.0, 1.43), "upperarm": (0.188, 0.028, 1.385), "lowerarm": (0.234, 0.050, 1.16),
        "hand": (0.262, 0.012, 0.975),
        "thigh": (0.095, 0.005, 0.89), "calf": (0.108, 0.012, 0.50), "foot": (0.118, 0.042, 0.095),
        "ball": (0.138, -0.085, 0.025),
    },
    "female": {
        "pelvis": (0, -0.018, 0.99), "spine_01": (0, -0.025, 1.04), "spine_02": (0, -0.040, 1.095),
        "spine_03": (0, -0.045, 1.15), "spine_04": (0, -0.040, 1.215), "spine_05": (0, -0.010, 1.31),
        "neck_01": (0, 0.0, 1.41), "neck_02": (0, -0.005, 1.465), "head": (0, -0.012, 1.505),
        "clavicle": (0.014, -0.02, 1.37), "upperarm": (0.130, 0.008, 1.345), "lowerarm": (0.194, 0.010, 1.14),
        "hand": (0.220, -0.008, 0.945),
        "thigh": (0.082, -0.018, 0.965), "calf": (0.074, -0.012, 0.545), "foot": (0.066, 0.004, 0.09),
        "ball": (0.075, -0.085, 0.022),
    },
}
# Where the face's file puts the head -> where it sits on this body's neck.
HEAD_AT = {"male": Vector((0, 0.012, 0.132)), "female": Vector((0, 0.008, 0.055))}
AIM = {"upperarm": "lowerarm", "lowerarm": "hand", "thigh": "calf", "calf": "foot"}  # limbs that change stance
DEFORM = ["pelvis", "spine_01", "spine_02", "spine_03", "spine_04", "spine_05", "neck_01", "neck_02", "head"] + [
    f"{n}_{s}" for s in "lr" for n in ("clavicle", "upperarm", "lowerarm", "hand", "thigh", "calf", "foot", "ball")]


def side_of(name):
    return (name[:-2], name[-1]) if name[-2:] in ("_l", "_r") else (name, "")


def joint(sex, name):
    stem, side = side_of(name)
    p = JOINTS[sex].get(stem)
    if p is None:
        return None
    return Vector((-p[0] if side == "r" else p[0], p[1], p[2]))


def only(objects):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objects:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objects[0]


def tris(me):
    return sum(len(p.vertices) - 2 for p in me.polygons)


def decimate(obj, target, symmetric):
    only([obj])
    m = obj.modifiers.new("d", "DECIMATE")
    m.ratio = min(1.0, target / tris(obj.data))
    m.use_symmetry = symmetric
    m.symmetry_axis = "X"
    bpy.ops.object.modifier_apply(modifier=m.name)


def smooth(obj, angle):
    obj.data.polygons.foreach_set("use_smooth", np.ones(len(obj.data.polygons), bool))
    obj.data.set_sharp_from_angle(angle=math.radians(angle))


def material(name, rgb):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (*rgb, 1)
    m.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.6
    m.diffuse_color = (*rgb, 1)
    return m


def load_body(sex):
    bpy.ops.import_scene.gltf(filepath=f"{ROOT}/library/gated/S029/standard_pair/{sex}_smooth.glb")
    obj = bpy.context.selected_objects[0]
    only([obj])
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    bm.to_mesh(obj.data)
    bm.free()
    if obj.data.has_custom_normals:
        bpy.ops.mesh.customdata_custom_splitnormals_clear()
    decimate(obj, BODY_TRIS, True)
    obj.name = obj.data.name = f"{sex}_body"
    obj.data.materials.clear()
    obj.data.materials.append(material("skin", (0.36, 0.30, 0.26)))
    smooth(obj, 55)
    return obj


def load_head(sex):
    """The face's head, simplified from its full surface, with the two eyes joined in. (Its variance sliders stay
    in the face's own file: a simplified mesh cannot carry them.)"""
    with bpy.data.libraries.load(f"{ROOT}/models/standard_face/baseline/{sex}_face.blend") as (src, dst):
        dst.objects = [f"face_{sex}_standard", f"face_{sex}_eye.L", f"face_{sex}_eye.R"]
    head, *eyes = dst.objects
    for o in dst.objects:
        bpy.context.scene.collection.objects.link(o)
    only([head])
    if head.data.shape_keys:
        head.shape_key_clear()
    for m in head.modifiers:
        m.levels = 2
    full = bpy.data.meshes.new_from_object(head.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    head.modifiers.clear()
    head.data = full
    decimate(head, HEAD_TRIS, True)
    head.data.materials[0] = material("skin", (0.36, 0.30, 0.26))
    head.data.materials[1] = material("lips", (0.33, 0.20, 0.18))
    white, iris = material("eye", (0.55, 0.53, 0.50)), material("iris", (0.05, 0.035, 0.025))
    for eye in eyes:
        eye.modifiers.clear()
        if eye.data.shape_keys:
            eye.shape_key_clear()
        only([eye])
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
        decimate(eye, 320, False)
        me = eye.data
        centre = sum((v.co for v in me.vertices), Vector()) / len(me.vertices)
        me.materials.clear()
        me.materials.append(white)
        me.materials.append(iris)
        for p in me.polygons:
            p.material_index = 1 if (p.center - centre).normalized().y < -0.88 else 0
    only([head, *eyes])
    bpy.ops.object.join()
    head.name = head.data.name = f"{sex}_head"
    smooth(head, 80)
    return head


def seat_head(sex, head, body):
    """The head onto the neck: its lowest rings drawn onto the body's neck, the body cut away above them."""
    at = HEAD_AT[sex]
    for v in head.data.vertices:
        v.co += at
    bm = bmesh.new()
    bm.from_mesh(head.data)
    # the neck's open edge: the largest-reaching boundary loop at the bottom
    low = min(v.co.z for v in bm.verts)
    rim = [v.co.copy() for v in bm.verts if v.is_boundary and v.co.z < low + 0.09 and abs(v.co.x) < 0.09]
    bm.free()
    tree = KDTree(len(rim))
    for i, co in enumerate(rim):
        tree.insert(co, i)
    tree.balance()
    surface = BVHTree.FromObject(body, bpy.context.evaluated_depsgraph_get())
    moves = {}
    for v in head.data.vertices:
        d = tree.find(v.co)[2]
        if d > 0.03:
            continue
        hit, normal, _, far = surface.find_nearest(v.co)
        if far > 0.045:
            continue
        w = 1.0 - d / 0.03
        moves[v.index] = (hit + normal * 0.0006 - v.co) * (w * w * (3 - 2 * w))
    for i, move in moves.items():
        head.data.vertices[i].co += move
    # even out the folds the pull leaves (the edge itself stays on the neck)
    around = {i: [] for i in moves}
    for e in head.data.edges:
        a, b = e.vertices
        if a in around:
            around[a].append(b)
        if b in around:
            around[b].append(a)
    for _ in range(6):
        new = {i: sum((head.data.vertices[j].co for j in n), Vector()) / len(n)
               for i, n in around.items() if n and tree.find(head.data.vertices[i].co)[2] > 0.004}
        for i, co in new.items():
            head.data.vertices[i].co = head.data.vertices[i].co.lerp(co, 0.5)
    head.data.update()
    # the edge shades as the body under it does, so no line shows
    normals = [v.normal.copy() for v in head.data.vertices]
    for v in head.data.vertices:
        d = tree.find(v.co)[2]
        if d < 0.022:
            hit, normal, _, far = surface.find_nearest(v.co)
            if far < 0.02:
                k = min(1.0, max(0.0, (0.022 - d) / 0.016))
                normals[v.index] = normals[v.index].lerp(normal, k).normalized()
    head.data.normals_split_custom_set_from_vertices(normals)
    # cut the body just above the neck's edge, along the same slant
    front = min(rim, key=lambda p: p.y)
    back = max(rim, key=lambda p: p.y)
    along = back - front
    normal = Vector((0, -along.z, along.y)).normalized()
    if normal.z < 0:
        normal.negate()
    bm = bmesh.new()
    bm.from_mesh(body.data)
    top = [f for f in bm.faces if all(abs(v.co.x) < 0.11 and v.co.z > front.z - 0.03 for v in f.verts)]
    geom = list({v for f in top for v in f.verts}) + list({e for f in top for e in f.edges}) + top
    bmesh.ops.bisect_plane(bm, geom=geom, plane_co=front + normal * 0.008, plane_no=normal, clear_outer=True)
    bm.to_mesh(body.data)
    # close the join: the body's cut edge goes just under the head's surface, its neighbours part of the way
    skin = BVHTree.FromObject(head, bpy.context.evaluated_depsgraph_get())
    cut = [v for v in bm.verts if v.is_boundary and abs(v.co.x) < 0.14 and v.co.z > front.z - 0.05]
    pulls = []
    for v in cut:
        hit, out, _, far = skin.find_nearest(v.co)
        pulls.append((v.co.copy(), hit - out * 0.0008 - v.co))
    reach = KDTree(len(pulls))
    for i, (co, _) in enumerate(pulls):
        reach.insert(co, i)
    reach.balance()
    for v in bm.verts:
        near, i, d = reach.find(v.co)
        if i is not None and d < 0.035:
            w = 1.0 - d / 0.035
            v.co += pulls[i][1] * (w * w * (3 - 2 * w))
    print("RIG", body.name, "neck join,", len(cut), "edge points, widest pull",
          round(max(p.length for _, p in pulls), 3), "m")
    bm.to_mesh(body.data)
    bm.free()


class Skeleton:
    """The mannequin, fitted: where each bone is on our body (q), where it goes in Unreal's stance (t), and the turn
    between them (turn)."""

    def __init__(self, sex):
        before = set(bpy.data.objects)
        bpy.ops.import_scene.fbx(filepath=MANNY)
        new = [o for o in bpy.data.objects if o not in before]
        self.rig = next(o for o in new if o.type == "ARMATURE")
        world = self.rig.matrix_world.copy()
        self.rig.parent = None
        self.rig.matrix_world = world
        only([self.rig])
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
        for o in new:
            if o != self.rig:
                bpy.data.objects.remove(o)
        self.rig.name = "root"  # the armature object is the root bone in Unreal
        bones = self.rig.data.bones
        manny = {b.name: b.head_local.copy() for b in bones}
        ours = {n: joint(sex, n) for n in manny}
        scale = JOINTS[sex]["pelvis"][2] / manny["pelvis"].z
        self.q, self.t, self.turn = {}, {}, {}
        for bone in bones:  # parents come first
            name, parent = bone.name, bone.parent.name if bone.parent else None
            stem, side = side_of(name)
            if parent is None:
                self.q[name] = ours[name] if ours[name] is not None else manny[name] * scale
                self.t[name] = self.q[name].copy()
                self.turn[name] = Matrix.Identity(3)
                continue
            turn = self.turn[parent]
            if ours[name] is not None:
                self.q[name] = ours[name]
            else:  # fingers, twist and helper bones ride with their parent
                self.q[name] = self.q[parent] + turn @ ((manny[name] - manny[parent]) * scale)
            self.t[name] = self.t[parent] + turn.inverted() @ (self.q[name] - self.q[parent])
            if stem in AIM:
                child = f"{AIM[stem]}_{side}"
                want = joint(sex, child) - self.q[name]
                have = manny[child] - manny[name]
                self.turn[name] = have.rotation_difference(want).to_matrix()
            elif stem in ("foot", "ball"):
                self.turn[name] = Matrix.Identity(3)
            else:
                self.turn[name] = turn
        # weapon and foot helpers sit on what they follow
        for helper, of in (("ik_foot_l", "foot_l"), ("ik_foot_r", "foot_r"), ("ik_hand_gun", "hand_r"),
                           ("ik_hand_r", "hand_r"), ("ik_hand_l", "hand_l")):
            if helper in self.t:
                self.t[helper] = self.t[of].copy()
        self.manny = manny

    def temporary(self, sex):
        """A plain armature through our joints, for Blender's automatic weights."""
        data = bpy.data.armatures.new("fit")
        obj = bpy.data.objects.new("fit", data)
        bpy.context.scene.collection.objects.link(obj)
        only([obj])
        bpy.ops.object.mode_set(mode="EDIT")
        ends = {"pelvis": "spine_01", "spine_01": "spine_02", "spine_02": "spine_03", "spine_03": "spine_04",
                "spine_04": "spine_05", "spine_05": "neck_01", "neck_01": "neck_02", "neck_02": "head",
                "clavicle": "upperarm", "upperarm": "lowerarm", "lowerarm": "hand", "thigh": "calf",
                "calf": "foot", "foot": "ball"}
        for name in DEFORM:
            stem, side = side_of(name)
            bone = data.edit_bones.new(name)
            bone.head = joint(sex, name)
            if stem in ends:
                bone.tail = joint(sex, ends[stem] + (f"_{side}" if side else ""))
            elif stem == "head":
                bone.tail = bone.head + Vector((0, 0, 0.18))
            elif stem == "hand":
                bone.tail = bone.head + (bone.head - joint(sex, f"lowerarm_{side}")).normalized() * 0.12
            else:  # ball
                bone.tail = bone.head + Vector((0, -0.07, 0))
        bpy.ops.object.mode_set(mode="OBJECT")
        return obj

    def settle(self, drop):
        """Moves the mannequin's bones to our lengths, orientations untouched."""
        only([self.rig])
        bpy.ops.object.mode_set(mode="EDIT")
        edit = self.rig.data.edit_bones
        for bone in edit:
            bone.use_connect = False
        for bone in edit:
            move = self.t[bone.name] - self.manny[bone.name]
            if bone.name not in ("ik_foot_root", "ik_hand_root", "interaction", "center_of_mass"):
                move.z -= drop
            else:
                move = Vector()
            bone.head += move
            bone.tail += move
        bpy.ops.object.mode_set(mode="OBJECT")


def auto_weights(obj, fit):
    only([obj, fit])
    bpy.context.view_layer.objects.active = fit
    bpy.ops.object.parent_set(type="ARMATURE_AUTO")
    obj.parent = None
    obj.modifiers.clear()
    names = [g.name for g in obj.vertex_groups]
    weights = []
    for v in obj.data.vertices:
        w = {names[g.group]: g.weight for g in v.groups if names[g.group] in DEFORM and g.weight > 0.001}
        best = sorted(w.items(), key=lambda kv: -kv[1])[:4]
        total = sum(x for _, x in best)
        weights.append({k: x / total for k, x in best} if total > 0 else None)
    # vertices the heat could not reach take their nearest solved neighbour's weights
    tree = KDTree(sum(w is not None for w in weights))
    for v in obj.data.vertices:
        if weights[v.index] is not None:
            tree.insert(v.co, v.index)
    tree.balance()
    lost = [i for i, w in enumerate(weights) if w is None]
    for i in lost:
        weights[i] = weights[tree.find(obj.data.vertices[i].co)[1]]
    print("RIG", obj.name, "unreached vertices", len(lost), "of", len(weights))
    return weights


def head_weights(head, body, body_weights, sex):
    """The neck's edge moves exactly as the body under it; the skull is rigid on the head bone."""
    tree = KDTree(len(body.data.vertices))
    for v in body.data.vertices:
        tree.insert(v.co, v.index)
    tree.balance()
    low = min(v.co.z for v in head.data.vertices)
    skull = JOINTS[sex]["head"][2]
    out = []
    for v in head.data.vertices:
        under = body_weights[tree.find(v.co)[1]]
        # 0 at the neck's slanted edge, 1 from the jaw up
        edge = low + max(0.0, min(1.0, (v.co.y + 0.05) / 0.09)) * 0.062
        k = max(0.0, min(1.0, (v.co.z - edge - 0.012) / max(0.02, skull - edge)))
        w = {n: x * (1 - k) for n, x in under.items()}
        w["head"] = w.get("head", 0) + k
        best = sorted(w.items(), key=lambda kv: -kv[1])[:4]
        total = sum(x for _, x in best)
        out.append({n: x / total for n, x in best if x > 0})
    return out


def restance(obj, weights, skeleton):
    """Into Unreal's stance, then bound to the mannequin's bones."""
    me = obj.data
    blocks = me.shape_keys.key_blocks if me.shape_keys else []
    sets = [[p.co for p in b.data] for b in blocks] or [[v.co for v in me.vertices]]
    for coords in sets:
        for i, co in enumerate(coords):
            moved = Vector()
            for name, w in weights[i].items():
                turn = skeleton.turn[name]
                moved += (skeleton.t[name] + turn.inverted() @ (co - skeleton.q[name])) * w
            co[:] = moved
    if blocks:
        for v, p in zip(me.vertices, blocks[0].data):
            v.co = p.co
    me.update()


def bind(obj, weights, rig):
    obj.vertex_groups.clear()
    groups = {}
    for i, w in enumerate(weights):
        for name, x in w.items():
            if name not in groups:
                groups[name] = obj.vertex_groups.new(name=name)
            groups[name].add([i], x, "REPLACE")
    obj.parent = rig
    obj.modifiers.new("rig", "ARMATURE").object = rig


def lower(obj, drop):
    for block in (obj.data.shape_keys.key_blocks if obj.data.shape_keys else []):
        for p in block.data:
            p.co.z -= drop
    for v in obj.data.vertices:
        v.co.z -= drop


def export(path, rig, mesh):
    """Unreal reads centimetres: the scene in 0.01 m units, everything 100 times larger, so the bones keep scale 1."""
    only([rig, mesh])
    bpy.ops.export_scene.fbx(filepath=path, use_selection=True, object_types={"ARMATURE", "MESH"},
                             add_leaf_bones=False, use_mesh_modifiers=False, mesh_smooth_type="FACE",
                             bake_anim=False, apply_scale_options="FBX_SCALE_NONE")


for sex in ("male", "female"):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    body = load_body(sex)
    head = load_head(sex)
    seat_head(sex, head, body)
    skeleton = Skeleton(sex)
    fit = skeleton.temporary(sex)
    body_w = auto_weights(body, fit)
    head_w = head_weights(head, body, body_w, sex)
    bpy.data.objects.remove(fit)
    restance(body, body_w, skeleton)
    restance(head, head_w, skeleton)
    drop = min(v.co.z for v in body.data.vertices)  # the soles on the ground
    lower(body, drop)
    lower(head, drop)
    skeleton.settle(drop)
    bind(body, body_w, skeleton.rig)
    bind(head, head_w, skeleton.rig)
    height = max(v.co.z for v in head.data.vertices)
    print(f"RIG {sex}: body {tris(body.data)} head {tris(head.data)} triangles, {height:.2f} m, "
          f"{len(skeleton.rig.data.bones)} bones, "
          f"{len(head.data.shape_keys.key_blocks) - 1 if head.data.shape_keys else 0} face sliders")
    bpy.ops.wm.save_as_mainfile(filepath=f"{OUT}/{sex}.blend")

    bpy.context.scene.unit_settings.scale_length = 0.01
    grow = Matrix.Scale(100, 4)
    skeleton.rig.data.transform(grow)
    for o in (body, head):
        o.data.transform(grow, shape_keys=True)
    export(f"{OUT}/SK_{sex}_body.fbx", skeleton.rig, body)
    export(f"{OUT}/SK_{sex}_head.fbx", skeleton.rig, head)
print("RIG done")
