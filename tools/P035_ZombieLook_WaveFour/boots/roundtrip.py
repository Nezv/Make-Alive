"""Import the static bind FBXs into fresh scenes to verify bones, scale, maps and weights."""
from pathlib import Path
import bpy
root=Path(__file__).resolve().parents[3]
for name in ['Play','Near']:
 bpy.ops.wm.read_factory_settings(use_empty=True)
 bpy.ops.import_scene.fbx(filepath=str(root/'work/w4test/final'/(name+'.fbx')),use_image_search=False)
 ob=next(o for o in bpy.data.objects if o.type=='MESH')
 rig=ob.find_armature()
 print(name,len(rig.data.bones),ob.dimensions[:],len(ob.vertex_groups),[i.size[:] for i in bpy.data.images],flush=True)
 assert 1.72<ob.dimensions.z<1.76
 assert len(rig.data.bones)==53
 assert all(any(group.weight>.001 for group in v.groups) for v in ob.data.vertices)

