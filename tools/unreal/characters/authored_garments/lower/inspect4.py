import bpy, numpy as np
sk=[o for o in bpy.data.objects if o.type=='MESH'][0]
v=np.array([sk.matrix_world@x.co for x in sk.data.vertices])
print("RES", sk.name, len(v), v.min(0).round(3), v.max(0).round(3), "mods", [m.type for m in sk.modifiers])
np.save(bpy.path.abspath("//../../library/gated/characters/M1_garments_lower/work/body_"+sk.name+".npy"), v)
