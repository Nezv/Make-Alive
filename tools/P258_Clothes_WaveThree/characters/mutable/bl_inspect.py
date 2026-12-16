import bpy, sys
print("FILE", bpy.data.filepath, "unit", bpy.context.scene.unit_settings.scale_length)
for o in bpy.data.objects:
    if o.type == 'MESH':
        print("OBJ", o.name, len(o.data.polygons), "mats", [m.name if m else None for m in o.data.materials], "uv", [u.name for u in o.data.uv_layers], "attrs", [a.name for a in o.data.color_attributes], "parent", o.parent.name if o.parent else None, "hide", o.hide_get(), o.hide_viewport)
    elif o.type == 'ARMATURE':
        print("ARM", o.name, len(o.data.bones), tuple(round(x,3) for x in o.scale), tuple(round(x,3) for x in o.rotation_euler))
