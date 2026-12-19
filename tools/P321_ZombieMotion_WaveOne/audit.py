"""Check loop endpoints and get-up contact on all frames, using Blender's evaluated skin."""
from pathlib import Path
import bpy,numpy as np,json
root=Path(__file__).resolve().parents[2]
out=root/'work/gated/slow_walkers'
bpy.ops.wm.open_mainfile(filepath=str(out/'SlowWalker.blend'))
scene=bpy.context.scene
rig=bpy.data.objects['Armature']
mesh=next(o for o in scene.objects if o.type=='MESH')
graph=bpy.context.evaluated_depsgraph_get()
report={}
assert len(rig.data.bones)==53 and len(bpy.data.actions)==5
for action in bpy.data.actions:
 rig.animation_data.action=action
 seq=[]
 for t in range(1,int(action.frame_range.y)+1):
  scene.frame_set(t)
  points=np.empty((len(mesh.data.vertices),3),'f')
  mesh.evaluated_get(graph).data.vertices.foreach_get('co',points.ravel())
  seq.append(points)
 v=np.array(seq)
 low=v[:,:,2].min(1)
 loop=not action.name.startswith('Getting')
 assert np.isfinite(v).all() and low.min()>-1 and low.max()<1.5
 if loop: assert abs(v[-1]-v[0]).max()<.01
 report[action.name]=dict(fps=30,frames=len(v),seconds=(len(v)-1)/30,loop=loop,
    lowest_vertex_cm=[float(low.min()),float(low.max())],endpoint_error_cm=float(abs(v[-1]-v[0]).max()) if loop else None,
    max_frame_displacement_cm=float(np.linalg.norm(v[1:]-v[:-1],axis=2).max()))
 print('AUDIT',action.name,report[action.name],flush=True)
(root/'work/slowtest/animation_checks.json').write_text(json.dumps(report,indent=2))

