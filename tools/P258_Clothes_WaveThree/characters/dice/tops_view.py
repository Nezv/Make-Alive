"""S118 tops v2: quick Blender pictures of a top (tops.py's .blend) on the body, over the jeans, to judge it without Unreal.

  blender -b --factory-startup --python tops_view.py -- <models/dice> <out folder> <name> [<name>...]   (DICE_WHO=male: his)

Out: <out>/<P>_<name>_<view>.png, views front, three, side, back (her rest pose), and `down`: the arms brought down by the
skeleton with the skin's weights carried onto the top (as dress.py does), to see what comes through when the arms come down.
"""
import math
import os
import sys

import bpy
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tops  # noqa: E402

argv = sys.argv[sys.argv.index("--") + 1:]
dice, out, names = argv[0], argv[1], argv[2:]
P = "his" if os.environ.get("DICE_WHO") == "male" else "her"
os.makedirs(out, exist_ok=True)


def render(scene, cam, target, off, path):
    cam.location = target + Vector(off)
    cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()
    scene.render.filepath = path
    bpy.ops.render.render(write_still=True)


for name in names:
    bpy.ops.wm.open_mainfile(filepath=f"{dice}/{P}_rig.blend")
    rig = bpy.data.objects["root"]
    skin = bpy.data.objects[P + "_skin"]
    scene = bpy.context.scene
    bottoms = tops.load_bottoms(dice, P)
    for b in [b for b in bottoms if b.name == "skirt"]:
        bpy.data.objects.remove(b)
    bottoms = [b for b in bpy.data.objects if b.name == "jeans2"]
    with bpy.data.libraries.load(f"{dice}/finished/{P}/{P}_{name}_top.blend") as (src, dst):
        dst.objects = [n for n in src.objects]
    top = dst.objects[0]
    scene.collection.objects.link(top)
    # the head, from the body file (body and head in one mesh)
    with bpy.data.libraries.load(f"{dice}/{P}.blend") as (src, dst):
        dst.meshes = list(src.meshes)
    whole = max(dst.meshes, key=lambda m: len(m.vertices))
    head = bpy.data.objects.new("head", whole)
    scene.collection.objects.link(head)
    count = len(skin.data.vertices)
    for v in whole.vertices[:count]:
        v.co.z -= 5.0  # the body is the rigged skin's; only the head of this one shows
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.render.resolution_x, scene.render.resolution_y = 420, 620
    sh = scene.display.shading
    sh.light, sh.color_type = "STUDIO", "OBJECT"
    sh.show_cavity, sh.cavity_type = True, "BOTH"
    sh.show_shadows = True
    skin.color = head.color = (0.80, 0.62, 0.52, 1.0)
    top.color = (0.78, 0.76, 0.72, 1.0) if name != "flannel2" else (0.55, 0.42, 0.30, 1.0)
    for b in bottoms:
        b.color = (0.22, 0.22, 0.24, 1.0)
    for o in scene.objects:
        o.hide_render = o.type == "MESH" and o not in (skin, top, head, *bottoms)
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    scene.collection.objects.link(cam)
    cam.data.lens = 50
    scene.camera = cam
    target = Vector((0.0, 0.0, 1.18 * max(v.co.z for v in skin.data.vertices) / 1.70))
    views = {"front": (0.0, -2.0, 0.08), "three": (1.25, -1.55, 0.12), "side": (2.0, 0.0, 0.06), "back": (-0.3, 2.0, 0.1)}
    for view, off in views.items():
        render(scene, cam, target, off, os.path.join(out, f"{P}_{name}_{view}.png"))
    # close to the neck: the collar, the placket, the neckline
    neck = Vector(rig.data.bones["neck_01"].head_local) + Vector((0, 0, -0.06))
    for view, off in {"neckfront": (0.0, -0.75, 0.12), "neckthree": (0.5, -0.55, 0.1), "neckback": (-0.1, 0.75, 0.12)}.items():
        render(scene, cam, neck, off, os.path.join(out, f"{P}_{name}_{view}.png"))
    for view, off in {"closefront": (0.0, -0.45, 0.06), "closethree": (0.32, -0.32, 0.07), "closeside": (0.48, 0.03, 0.05)}.items():
        render(scene, cam, neck + Vector((0, 0, -0.01)), off, os.path.join(out, f"{P}_{name}_{view}.png"))
    # the arms down: the skin's weights onto the top, both posed by the skeleton
    tops_obj = top
    tops_obj.vertex_groups.clear()
    for g in skin.vertex_groups:
        tops_obj.vertex_groups.new(name=g.name)
    m = tops_obj.modifiers.new("w", "DATA_TRANSFER")
    m.object, m.use_vert_data, m.data_types_verts, m.vert_mapping = skin, True, {"VGROUP_WEIGHTS"}, "POLYINTERP_NEAREST"
    for o in bpy.data.objects:
        o.select_set(o == tops_obj)
    bpy.context.view_layer.objects.active = tops_obj
    bpy.ops.object.datalayout_transfer(modifier=m.name)
    bpy.ops.object.modifier_apply(modifier=m.name)
    for o in (tops_obj, *bottoms):
        if not any(md.type == "ARMATURE" for md in o.modifiers):
            o.modifiers.new("rig", "ARMATURE").object = rig
    if not any(md.type == "ARMATURE" for md in skin.modifiers):
        skin.modifiers.new("rig", "ARMATURE").object = rig
    for s in ("l", "r"):
        pb = rig.pose.bones.get(f"upperarm_{s}")
        if pb:
            pb.rotation_mode = "XYZ"
            # down by the side: which axis turns it depends on the bone; try both and keep the one that lowers the elbow
            elbow = rig.pose.bones[f"lowerarm_{s}"]
            best = None
            for axis in range(3):
                for sign in (1, -1):
                    pb.rotation_euler = (0, 0, 0)
                    pb.rotation_euler[axis] = sign * math.radians(int(os.environ.get("TOPS_DOWN", "38")))
                    bpy.context.view_layer.update()
                    z = (rig.matrix_world @ elbow.head).z
                    x = abs((rig.matrix_world @ elbow.head).x)
                    if best is None or z + 0.3 * x < best[0]:
                        best = (z + 0.3 * x, axis, sign)
            pb.rotation_euler = (0, 0, 0)
            pb.rotation_euler[best[1]] = best[2] * math.radians(int(os.environ.get("TOPS_DOWN", "38")))
    bpy.context.view_layer.update()
    for view in ("front", "three", "back"):
        render(scene, cam, target, views[view], os.path.join(out, f"{P}_{name}_down_{view}.png"))
    print("VIEW", name, "done")
