"""P163: ankle close-ups of a garment+shoes from three sides, for my own fit checks.  blender -b --python render_hem.py -- <cargo|leggings|skirt> <F|M> <boots|sneakers> <tag>"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, "..", "lower"))
import bpy
import kit
A = kit.args(); KIND, SEX, SHOES, TAG = A[0], A[1], A[2], A[3]
D = {"skirt": "leggings_skirt", "cargo": "cargo_trousers", "leggings": "leggings_skirt"}[KIND]
bpy.ops.wm.open_mainfile(filepath=os.path.join(kit.OUT_ASSETS, D, f"{KIND}_{SEX}_master.blend"))
rig = next(o for o in bpy.data.objects if o.type == 'ARMATURE')
lod = next(o for o in bpy.data.objects if o.name == f"SKM_{KIND}_{SEX}_LOD0")
sk = next(o for o in bpy.data.objects if o.type == 'MESH' and not o.name.startswith(("SKM_", KIND + "_")))
for o in bpy.data.objects:
    if o.name.startswith("SKM_") and o is not lod: o.hide_render = True
show = [lod, sk]
p = os.path.join(kit.OUT_ASSETS, SHOES, f"{SHOES}_{SEX}_master.blend")
with bpy.data.libraries.load(p) as (src, dst):
    dst.objects = [n for n in src.objects if n == f"SKM_{SHOES}_{SEX}_LOD0"]
for ob in dst.objects:
    bpy.context.scene.collection.objects.link(ob); ob.parent = rig
    ob.matrix_parent_inverse = ob.matrix_parent_inverse.__class__.Identity(4)
    if not any(m.type == 'ARMATURE' for m in ob.modifiers): ob.modifiers.new("rig", "ARMATURE").object = rig
    show.append(ob)
kit.setup_render((800, 800))
out = os.path.join(kit.ROOT, "library", "gated", "S127", "work")
for n, az in (("a", 90), ("b", 150), ("c", 215)):
    kit.shoot(os.path.join(out, f"hem_{KIND}_{SEX}_{TAG}_{n}.png"), (0.1, 0.0, 0.12), az, 10, 0.75, lens=70, show=show, size=(800, 800))
