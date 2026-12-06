import bpy, numpy as np, sys
blend, out = sys.argv[sys.argv.index("--")+1:]
for o in list(bpy.data.objects): bpy.data.objects.remove(o)
with bpy.data.libraries.load(blend, link=False) as (s, d):
    d.objects = ["GEO-body_female_stylized"]
o = d.objects[0]; bpy.context.scene.collection.objects.link(o); o.location=(0,0,0)
me = o.data
print("mods", [m.type for m in o.modifiers], "v", len(me.vertices), "f", len(me.polygons))
V = np.array([v.co for v in me.vertices], float)
F = [list(p.vertices) for p in me.polygons]
np.savez_compressed(out, V=V, F=np.array(F, dtype=object), allow_pickle=True)
bpy.ops.wm.save_as_mainfile  # nothing saved to the bundle
