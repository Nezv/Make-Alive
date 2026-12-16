"""S104, in Blender: the built woman's FBX files (export_hero.py) into the two files her clothes are made from.

  blender -b --factory-startup --python tools/P258_Clothes_WaveThree/characters/dice/her_body.py -- <fbx folder> <out folder>

her.blend      one plain mesh, body and head, metres, facing -Y: what the garment solver measures and drapes over
her_rig.blend  the body on its skeleton with its weights: what the finished garments take their weights from
"""
import os
import sys

import bpy

src, out = sys.argv[sys.argv.index("--") + 1:][:2]
P = "his" if os.environ.get("DICE_WHO") == "male" else "her"  # S117: the man is his.blend, his_rig.blend
SEX = "male" if P == "his" else "female"


def bring(part):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=f"{src}/{part}.fbx")
    new = [o for o in bpy.data.objects if o not in before]
    rig = next(o for o in new if o.type == "ARMATURE")
    mesh = max((o for o in new if o.type == "MESH"), key=lambda o: len(o.data.vertices))
    return rig, mesh


bpy.ops.wm.read_factory_settings(use_empty=True)
rig, body = bring("body")
body.name = P + "_skin"
# The FBX hangs the skeleton under a node that shrinks centimetres to metres: take both out of it and make the metres real.
spare = [o for o in bpy.data.objects if o not in (rig, body)]
for obj in (body, rig):
    world = obj.matrix_world.copy()
    obj.parent = None
    obj.matrix_world = world
for obj in spare:
    bpy.data.objects.remove(obj)
for obj in bpy.data.objects:
    obj.select_set(True)
bpy.context.view_layer.objects.active = rig
bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
body.parent = rig
rig.name = "root"  # the armature object is the root bone in Unreal
tall = max((rig.matrix_world @ b.head_local).z for b in rig.data.bones)
if not 1.2 < tall < 2.0:
    raise RuntimeError("her skeleton is not in metres (top bone at %.2f)" % tall)
bpy.ops.wm.save_as_mainfile(filepath=f"{out}/{P}_rig.blend")

face_rig, face = bring("face")
verts, faces, uvs = [], [], []  # the boots cut their UVs from the skin's
for obj in (body, face):
    at = len(verts)
    world = obj.matrix_world
    verts += [tuple(world @ v.co) for v in obj.data.vertices]
    faces += [[at + i for i in p.vertices] for p in obj.data.polygons]
    layer = obj.data.uv_layers.active.data
    uvs += [tuple(layer[i].uv) for p in obj.data.polygons for i in p.loop_indices]
bpy.ops.wm.read_factory_settings(use_empty=True)
me = bpy.data.meshes.new(f"{SEX}_{P}")
me.from_pydata(verts, [], faces)
me.update()
me.uv_layers.new(name="UVMap").data.foreach_set("uv", [c for uv in uvs for c in uv])
whole = bpy.data.objects.new(f"{SEX}_{P}", me)
bpy.context.scene.collection.objects.link(whole)
bpy.ops.wm.save_as_mainfile(filepath=f"{out}/{P}.blend")
print("HER(%s) %d vertices, %.3f m tall" % (P, len(verts), max(v[2] for v in verts)))
