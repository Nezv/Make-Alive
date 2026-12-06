import bpy, numpy as np, math, sys
out=sys.argv[sys.argv.index("--")+1]
def go(name,V,F,sharp):
    for o in list(bpy.data.objects): bpy.data.objects.remove(o)
    me=bpy.data.meshes.new(name); me.from_pydata(V.tolist(),[],F); me.update()
    me.polygons.foreach_set("use_smooth",np.ones(len(me.polygons),bool)); me.set_sharp_from_angle(angle=math.radians(sharp))
    o=bpy.data.objects.new(name,me); bpy.context.scene.collection.objects.link(o); o.select_set(True)
    bpy.ops.export_scene.gltf(filepath=out+"/"+name+".glb",use_selection=True)
    print("exported",name,sum(len(f)-2 for f in F))
d=np.load("male_std.npz"); go("male_smooth",d["verts"],d["tris"].tolist(),float(d["sharp"]))
d=np.load("std0.npz",allow_pickle=True); go("female_smooth",d["V"],[list(map(int,f)) for f in d["F"]],50)
