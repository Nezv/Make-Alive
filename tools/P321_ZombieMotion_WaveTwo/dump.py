"""Evaluated skin of every crawler clip, every frame, into work/crawltest (for audit.py and preview.py). Blender 5.3."""
import bpy, numpy as np, json
from pathlib import Path
root = Path(__file__).resolve().parents[2]
out = root / 'work/gated/crawler_motion'
tmp = root / 'work/crawltest'
tmp.mkdir(parents=True, exist_ok=True)
bpy.ops.wm.open_mainfile(filepath=str(out / 'Crawler.blend'))
scene = bpy.context.scene
rig = bpy.data.objects['Armature']
mesh = next(o for o in scene.objects if o.type == 'MESH')
graph = bpy.context.evaluated_depsgraph_get()
names = [b.name for b in rig.data.bones]
for act in bpy.data.actions:
    rig.animation_data.action = act
    seq, joints = [], []
    for f in range(int(act.frame_range[0]), int(act.frame_range[1]) + 1):
        scene.frame_set(f)
        p = np.empty((len(mesh.data.vertices), 3), 'f')
        mesh.evaluated_get(graph).data.vertices.foreach_get('co', p.ravel())
        seq.append(p)
        joints.append([list(rig.pose.bones[n].head) + list(rig.pose.bones[n].tail) + list(rig.pose.bones[n].matrix.to_quaternion()) for n in names])
    np.save(tmp / (act.name + '.npy'), np.array(seq))
    np.save(tmp / (act.name + '_joints.npy'), np.array(joints, 'f'))
    print('DUMP', act.name, len(seq), flush=True)
me = mesh.data
me.calc_loop_triangles()
groups = {g.index: g.name for g in mesh.vertex_groups}
w = np.zeros((len(me.vertices), len(names)), 'f')
for v in me.vertices:
    for g in v.groups:
        if groups.get(g.group) in names:
            w[v.index, names.index(groups[g.group])] = g.weight
np.savez(tmp / 'geo.npz', f=[t.vertices[:] for t in me.loop_triangles],
         uv=np.array([d.uv[:] for d in me.uv_layers.active.data])[[list(t.loops) for t in me.loop_triangles]],
         mat=[t.material_index for t in me.loop_triangles], weights=w, bones=names,
         parents=[b.parent.name if b.parent else '' for b in rig.data.bones])
print('DUMP COMPLETE', flush=True)
