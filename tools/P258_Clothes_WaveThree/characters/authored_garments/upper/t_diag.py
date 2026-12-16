import bpy, bmesh, os, json, numpy as np
OUT=os.environ["OUT"]; sex=os.environ.get("SEX","F")
bpy.ops.wm.open_mainfile(filepath=f"{OUT}/polo_{sex}_sim.blend")
ob=bpy.data.objects["polo"]
bm=bmesh.new(); bm.from_mesh(ob.data)
bd=[e for e in bm.edges if e.is_boundary]
print("verts",len(bm.verts),"boundary edges",len(bd))
# cluster boundary edges by location
pts=np.array([(e.verts[0].co+e.verts[1].co)/2 for e in bd])
import collections
cells=collections.Counter(tuple(np.round(p/0.05).astype(int)) for p in pts)
for k,v in sorted(cells.items(), key=lambda kv:-kv[1])[:25]: print([round(x*0.05,2) for x in k],v)
m=json.loads(ob["measure"]); print({k:(round(v,3) if isinstance(v,float) else v) for k,v in m.items() if not isinstance(v,(list,dict))})
