import bpy, numpy as np
from pathlib import Path
root=Path(__file__).resolve().parents[2]
out=root/'work/gated/slow_walkers'
bpy.ops.wm.open_mainfile(filepath=str(out/'SlowWalker.blend'))
scene=bpy.context.scene
rig=bpy.data.objects['Armature']
mesh=next(o for o in scene.objects if o.type=='MESH')
deps=bpy.context.evaluated_depsgraph_get()
for act in bpy.data.actions:
 rig.animation_data.action=act
 points=[]
 for frame in np.linspace(*act.frame_range,33):
  scene.frame_set(round(frame))
  p=np.empty((len(mesh.data.vertices),3),'f')
  mesh.evaluated_get(deps).data.vertices.foreach_get('co',p.ravel())
  points.append(p)
 v=np.array(points)
 np.save(root/('work/slowtest/'+act.name+'.npy'),v)
 print(act.name,'ground',v[:,:,2].min(1).round(1),'height',v[:,:,2].max(1)[::4].round(),'bounds',v.min((0,1)),v.max((0,1)),'seam',abs(v[-1]-v[0]).max(),flush=True)
me=mesh.data
me.calc_loop_triangles()
np.savez(root/'work/slowtest/geo.npz',f=[t.vertices[:] for t in me.loop_triangles],uv=np.array([d.uv[:] for d in me.uv_layers.active.data])[[list(t.loops) for t in me.loop_triangles]],mat=[t.material_index for t in me.loop_triangles])

