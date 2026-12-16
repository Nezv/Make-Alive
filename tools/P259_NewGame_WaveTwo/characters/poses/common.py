"""S119, inside Blender: what the three pose sets (firearm, melee, bare) share, so that their files look alike.

    import sys; sys.path.insert(0, <this folder>); import common
    arm, skin = common.open_rig("her")            # or "his"; the rest pose, facing the "front" view
    ... pose arm.pose.bones[...] (any way you like: rotation_quaternion / rotation_euler, pelvis location) ...
    entry = common.record(arm, id="rifle_low_ready", name="Rifle, low ready", story="...", refs=[urls], held=[...])
    common.preview(arm, skin, [held objects], "<out prefix>")        # one three-quarter picture, 700 px
    common.save("<poses_x.json>", "firearm", entries)

The skeleton is the survivors' (MetaHuman, Unreal mannequin bone names: pelvis, spine_01-05, neck_01/02, head,
clavicle_*, upperarm_*, lowerarm_*, hand_*, thumb_/index_/middle_/ring_/pinky_01-03_*, thigh_*, calf_*, foot_*, ball_*).
341 bones, of which only the ones in MAIN are posed and written: corrective and twist bones are driven by Unreal.
"""
import json
import math
import os
import sys
from pathlib import Path

import bpy
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "tools/P258_Clothes_WaveThree/characters/garments"))
import view  # noqa: E402

RIGS = {"her": "models/dice/her_rig.blend", "his": "models/dice_male/his_rig.blend"}
SIDES = ("l", "r")
FINGERS = ("thumb", "index", "middle", "ring", "pinky")
MAIN = (["pelvis", "spine_01", "spine_02", "spine_03", "spine_04", "spine_05", "neck_01", "neck_02", "head"]
        + [f"{b}_{s}" for s in SIDES for b in ("clavicle", "upperarm", "lowerarm", "hand", "thigh", "calf", "foot", "ball")]
        + [f"{f}_{n:02d}_{s}" for s in SIDES for f in FINGERS for n in (1, 2, 3)])


def open_rig(who="her"):
    """The rig of her or him in its rest pose: (armature object, the skin mesh)."""
    bpy.ops.wm.open_mainfile(filepath=str(ROOT / RIGS[who]))
    arm = next(o for o in bpy.data.objects if o.type == 'ARMATURE')
    skin = next(o for o in bpy.data.objects if o.type == 'MESH' and "skin" in o.name)
    rest(arm)
    add_head(arm)
    return arm, skin


def add_head(arm):
    """The rig has no head or neck mesh: a grey ovoid and a cylinder stand in for them (placed by place_head), so that where the head looks reads."""
    bpy.ops.mesh.primitive_uv_sphere_add(radius=1.0, segments=24, ring_count=16)
    bpy.context.active_object.name = "pose_head"
    bpy.ops.mesh.primitive_cylinder_add(radius=1.0, depth=1.0, vertices=16)
    bpy.context.active_object.name = "pose_neck"
    # which of the head bone's own axes points up when the rig stands at rest
    m = (arm.matrix_world @ arm.pose.bones["head"].matrix).to_3x3()
    arm["head_up"] = max(range(3), key=lambda i: abs(m.col[i].z))
    arm["head_up_sign"] = 1.0 if m.col[arm["head_up"]].z >= 0 else -1.0


def place_head(arm):
    """Put the ovoid on the posed head bone and the cylinder between the neck and the head."""
    from mathutils import Matrix
    bpy.context.view_layer.update()
    pb = arm.pose.bones["head"]
    M = arm.matrix_world @ pb.matrix
    up = int(arm["head_up"])
    axis = Vector((0, 0, 0))
    axis[up] = arm["head_up_sign"]
    centre = M.translation + M.to_3x3() @ (axis * 0.07)
    h = bpy.data.objects["pose_head"]
    size = [0.085, 0.105, 0.085]  # side, front-back, side; the up axis is the tall one
    size[up] = 0.118
    if up == 1:
        size = [0.085, 0.118, 0.105]
    h.scale = Vector(size)
    h.matrix_world = Matrix.Translation(centre) @ M.to_3x3().to_4x4() @ Matrix.Diagonal((*size, 1.0)).inverted() @ Matrix.Diagonal((*size, 1.0))
    h.matrix_world = Matrix.Translation(centre) @ M.to_3x3().to_4x4() @ Matrix.Diagonal((*size, 1.0))
    n0 = arm.matrix_world @ arm.pose.bones["neck_01"].head
    n1 = centre - (M.to_3x3() @ axis) * 0.03
    d = n1 - n0
    c = bpy.data.objects["pose_neck"]
    c.matrix_world = Matrix.Translation((n0 + n1) / 2) @ d.to_track_quat('Z', 'Y').to_matrix().to_4x4() @ Matrix.Diagonal((0.052, 0.052, d.length, 1.0))


def rest(arm):
    for pb in arm.pose.bones:
        pb.rotation_mode = 'QUATERNION'
        pb.rotation_quaternion = (1, 0, 0, 0)
        pb.location = (0, 0, 0)
        pb.scale = (1, 1, 1)
    bpy.context.view_layer.update()


def record(arm, id, name, story, refs=(), held=()):
    """What the armature stands like now, as one entry of the set.

    bones: per bone of MAIN, its rotation against the rest pose in the bone's own axes, quaternion (w, x, y, z)
           (Blender's `rotation_quaternion`), and for the pelvis also `loc` (metres, own axes).
    joints: per bone of MAIN, where its head and tail are, in metres in the rig's world frame (Blender: X right,
           Y forward-back, Z up; the same frame as the rest pose, so the feet are at about z 0).
    held:  [{item, bone, loc, rot}]: what is in a hand, where it sits against that bone (metres, quaternion w,x,y,z).
    """
    bpy.context.view_layer.update()
    bones, joints = {}, {}
    for nm in MAIN:
        pb = arm.pose.bones.get(nm)
        if pb is None:
            continue
        q = pb.matrix_basis.to_quaternion()
        bones[nm] = {"rot": [round(v, 5) for v in q]}
        if nm == "pelvis":
            bones[nm]["loc"] = [round(v, 5) for v in pb.matrix_basis.to_translation()]
        head, tail = arm.matrix_world @ pb.head, arm.matrix_world @ pb.tail
        joints[nm] = {"head": [round(v, 4) for v in head], "tail": [round(v, 4) for v in tail]}
    return {"id": id, "name": name, "story": story, "refs": list(refs), "bones": bones, "joints": joints, "held": list(held)}


def preview(arm, skin, extra, prefix, size=700, views=("three",)):
    """Pictures of the posed survivor (and what is in the hand) in grey."""
    view.color(skin, (0.62, 0.6, 0.58), 0.8)
    top = max((arm.matrix_world @ arm.pose.bones["head"].tail).z, 1.0)
    place_head(arm)
    stand = [bpy.data.objects[n] for n in ("pose_head", "pose_neck")]
    for o in stand:
        view.color(o, (0.62, 0.6, 0.58), 0.8)
    return view.shoot([skin] + stand + list(extra), prefix, views=views, size=size, focus=((0, 0, top / 2), top * 1.12))


def save(path, set_name, entries):
    doc = {"set": set_name, "skeleton": "MetaHuman / UE mannequin names, models/dice/her_rig.blend (his: his_rig.blend)",
           "convention": "bones[].rot = local rotation against the rest pose, quaternion w,x,y,z; joints in metres, Blender world "
                         "(X right, Z up); the same file is for her and for him (the rotations are body-independent, the joints are hers)",
           "poses": entries}
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(doc, indent=1))
    print("SAVED", path, len(entries), "poses")
