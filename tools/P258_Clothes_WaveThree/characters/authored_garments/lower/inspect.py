import bpy, sys
from mathutils import Vector
print("FILE", bpy.data.filepath)
print("UNITS", bpy.context.scene.unit_settings.scale_length)
for o in bpy.data.objects:
    d = ""
    if o.type == 'MESH':
        me = o.data
        bb = [o.matrix_world @ Vector(c) for c in o.bound_box]
        mn = Vector((min(v[i] for v in bb) for i in range(3))); mx = Vector((max(v[i] for v in bb) for i in range(3)))
        d = f"verts={len(me.vertices)} tris={sum(len(p.vertices)-2 for p in me.polygons)} vg={len(o.vertex_groups)} mods={[m.type for m in o.modifiers]} bb={tuple(round(x,3) for x in mn)}..{tuple(round(x,3) for x in mx)} par={o.parent.name if o.parent else None}"
    elif o.type=='ARMATURE':
        d = f"bones={len(o.data.bones)} loc={tuple(o.location)} scale={tuple(o.scale)} rot={tuple(o.rotation_euler)}"
    print("OBJ", o.type, o.name, d)
arm = [o for o in bpy.data.objects if o.type=='ARMATURE']
if arm:
    print("BONES", [b.name for b in arm[0].data.bones])
