"""P005 (Blender -b): re-exports one Wave 3 garment's four LOD FBXs from its master .blend with ONE material slot ("cloth"),
so every garment is one section per LOD in Mutable (the slots 2-4 of the wave 3 FBXs are each another draw call).
Same export call and centimetre scaling as the garments' own scripts. Output: library/gated/characters/M1_pilot/fbx/SKM_<g>_<S>_LOD<n>.fbx
  blender -b assets/garments/wave3/<g>/<g>_<S>_master.blend --python bl_merge_slots.py -- <g> <S>"""
import os
import re
import sys

import bpy
from mathutils import Matrix

g, sex = sys.argv[sys.argv.index("--") + 1:][:2]
OUT = r"C:\Users\Nez\Desktop\GitHub\Make Alive\library\gated\characters\M1_pilot\fbx"
os.makedirs(OUT, exist_ok=True)
rig = [o for o in bpy.data.objects if o.type == 'ARMATURE'][0]
lods = {}
for o in bpy.data.objects:
    m = re.fullmatch(r"(?:SKM_)?%s_%s_LOD(\d)" % (g, sex), o.name)
    if m and o.type == 'MESH':
        lods[int(m.group(1))] = o
assert sorted(lods) == [0, 1, 2, 3], lods
cloth = bpy.data.materials.new("cloth")
report = []
for i, o in sorted(lods.items()):
    before = len(o.data.materials)
    o.data.materials.clear()
    o.data.materials.append(cloth)
    for p in o.data.polygons:
        p.material_index = 0
    report.append((i, before, len(o.data.polygons)))
grow = Matrix.Scale(100, 4)
bpy.context.scene.unit_settings.scale_length = 0.01
rig.data.transform(grow)
for o in lods.values():
    o.data.transform(grow)
    o.matrix_parent_inverse = Matrix.Identity(4)
for i, o in sorted(lods.items()):
    for ob in bpy.data.objects:
        ob.select_set(False)
    rig.select_set(True); o.select_set(True)
    bpy.context.view_layer.objects.active = o
    bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, "SKM_%s_%s_LOD%d.fbx" % (g, sex, i)), use_selection=True, object_types={"ARMATURE", "MESH"},
                             add_leaf_bones=False, use_mesh_modifiers=False, mesh_smooth_type="FACE", bake_anim=False,
                             apply_scale_options="FBX_SCALE_NONE", colors_type='LINEAR')
print("MERGED", g, sex, report)
