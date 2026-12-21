"""Quick diagnostic: rest-pose and walker-clip lowest mesh vertex, and where the source's feet sit (for tuning)."""
import sys
from pathlib import Path

import bpy
import numpy as np

root = Path(__file__).resolve().parents[2]
bpy.ops.wm.open_mainfile(filepath=str(root / 'work/gated/slow_walkers/SlowWalker.blend'))
scene = bpy.context.scene
rig = bpy.data.objects['Armature']
mesh = next(o for o in scene.objects if o.type == 'MESH')
graph = bpy.context.evaluated_depsgraph_get()


def stats(label):
    scene.frame_set(scene.frame_current)
    bpy.context.view_layer.update()
    ev = mesh.evaluated_get(graph)
    p = np.empty((len(ev.data.vertices), 3), 'f')
    ev.data.vertices.foreach_get('co', p.ravel())
    lo = p[p[:, 2].argmin()]
    def bh(n):
        return rig.pose.bones[n].head[:]
    print('%-16s minz=%7.2f at (%.1f,%.1f)  foot_l=%.1f ball_l=%.1f foot_r=%.1f ball_r=%.1f pelvis=%.1f' % (
        label, p[:, 2].min(), lo[0], lo[1], bh('foot_l')[2], bh('ball_l')[2], bh('foot_r')[2], bh('ball_r')[2], bh('pelvis')[2]), flush=True)


rig.animation_data.action = None
for pb in rig.pose.bones:
    pb.matrix_basis.identity()
stats('rest')
for name in ('Idle', 'Roaming'):
    act = bpy.data.actions[name]
    rig.animation_data.action = act
    if hasattr(rig.animation_data, 'action_slot') and getattr(act, 'slots', None):
        rig.animation_data.action_slot = act.slots[0]
    for f in (1, 10, 20):
        scene.frame_set(f)
        stats('%s f%d' % (name, f))

# groups owning the lowest vertices in rest
print('vertex groups of lowest 12 rest verts:')
counts = {}
for v in mesh.data.vertices:
    pass
