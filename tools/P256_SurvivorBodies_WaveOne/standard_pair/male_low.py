import bpy, numpy as np
d=np.load("male_std.npz")
me=bpy.data.meshes.new("m"); me.from_pydata(d["verts"].tolist(),[],d["tris"].tolist()); me.update()
o=bpy.data.objects.new("m",me); bpy.context.scene.collection.objects.link(o)
m=o.modifiers.new("d","DECIMATE"); m.ratio=4900/len(d["tris"]); m.use_symmetry=True; m.symmetry_axis="X"
me=bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get()))
me.calc_loop_triangles()
np.savez_compressed("male_low.npz",verts=np.array([v.co for v in me.vertices]),tris=np.array([t.vertices[:] for t in me.loop_triangles]))
print("male low",len(me.loop_triangles))
