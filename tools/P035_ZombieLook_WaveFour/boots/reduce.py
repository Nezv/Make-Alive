from pathlib import Path
import bpy,bmesh,numpy as np
root=Path(__file__).resolve().parents[3]
temp=root/'work/w4test'
temp.mkdir(exist_ok=True)
bpy.ops.wm.open_mainfile(filepath=str(root/'work/gated/zombie_w4/cache/prep.blend'))
ob=bpy.data.objects['work']
bpy.context.view_layer.objects.active=ob
bpy.ops.object.select_all(action='DESELECT')
ob.select_set(True)
bpy.data.objects.remove(bpy.data.objects['high'],do_unlink=True)
co=np.array([v.co[:] for v in ob.data.vertices])
np.save(temp/'coords.npy',co)
print('bounds',co.min(0),co.max(0),flush=True)
for z in np.arange(0,1.13,.05):
 print(round(z,2),end=' ')
 for s in (-1,1):
  a=co[(abs(co[:,2]-z)<.01)&(s*co[:,0]>0)]
  if len(a):
   for i in np.split(a[np.argsort(a[:,0])], np.where(np.diff(np.sort(a[:,0]))>.012)[0]+1):
    if len(i)>10: print((1000*i.min(0)[:2]).round().astype(int),(1000*i.max(0)[:2]).round().astype(int),end=' ')
 print(flush=True)
for size,target in [('Near',67000),('Play',23500)]:
 o=ob.copy()
 o.data=ob.data.copy()
 bpy.context.collection.objects.link(o)
 bpy.context.view_layer.objects.active=o
 ob.select_set(False)
 o.select_set(True)
 o.data.uv_layers.remove(o.data.uv_layers[0])
 vg=o.vertex_groups.new(name='Detail')
 vg.add(list(range(len(co))),1.0,'REPLACE')
 vg.add(np.where((co[:,2]>.84)&(co[:,1]<-.163)|(abs(co[:,0])>.25)&(co[:,2]<.53))[0].tolist(),.40,'REPLACE')
 m=o.modifiers.new('Protect face and fingers','DECIMATE')
 m.vertex_group=vg.name
 m.vertex_group_factor=.17
 m.ratio=target/len(o.data.polygons)
 bpy.ops.object.modifier_apply(modifier=m.name)
 o.vertex_groups.clear()
 if o.data.has_custom_normals: bpy.ops.mesh.customdata_custom_splitnormals_clear()
 bm=bmesh.new()
 bm.from_mesh(o.data)
 print(size,len(bm.faces),'edges',sum(e.is_boundary for e in bm.edges),sum(not e.is_manifold for e in bm.edges),flush=True)
 bm.free()
 o.data.uv_layers.new()
 bpy.ops.object.mode_set(mode='EDIT')
 bpy.ops.mesh.select_all(action='SELECT')
 bpy.ops.uv.smart_project(angle_limit=1.12,island_margin=.0025,margin_method='FRACTION',rotate_method='AXIS_ALIGNED',area_weight=.3)
 bpy.ops.object.mode_set(mode='OBJECT')
 me=o.data
 np.savez(temp/(size+'.npz'),v=[v.co[:] for v in me.vertices],f=[p.vertices[:] for p in me.polygons],uv=[d.uv[:] for d in me.uv_layers.active.data],n=[v.normal[:] for v in me.vertices])
 bpy.data.objects.remove(o,do_unlink=True)
 print('ready',size,flush=True)


