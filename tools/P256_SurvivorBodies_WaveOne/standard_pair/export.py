import bpy, numpy as np
for o in list(bpy.data.objects): bpy.data.objects.remove(o)
for n,name in (("body2","female_body_4900"),("body1","female_body_8800")):
    d=np.load(n+".npz",allow_pickle=True)
    me=bpy.data.meshes.new(name); me.from_pydata(d["V"].tolist(),[],[list(map(int,f)) for f in d["F"]]); me.update()
    o=bpy.data.objects.new(name,me); bpy.context.scene.collection.objects.link(o)
    bpy.ops.object.select_all(action="DESELECT"); o.select_set(True)
    bpy.ops.export_scene.gltf(filepath=name+".glb",use_selection=True)
    print("exported",name)
