"""Evaluated skin + joints of every retargeted clip (clips.json), every frame, into work/gated/P337/dump (for audit.py
and sheet.py). Blender 5.3. Same idea as P321's dump.py, reading work/gated/P337/Retarget.blend.
python tools/night/turn.py -- <blender> -b --factory-startup --python-exit-code 1 --python tools/P337_ZombieAnim_WaveOne/dump.py
"""
import json
from pathlib import Path

import bpy
import numpy as np

root = Path(__file__).resolve().parents[2]
out = root / 'work/gated/P337'
tmp = out / 'dump'
tmp.mkdir(parents=True, exist_ok=True)
bpy.ops.wm.open_mainfile(filepath=str(out / 'Retarget.blend'))
scene = bpy.context.scene
rig = bpy.data.objects['Armature']
mesh = next(o for o in scene.objects if o.type == 'MESH')
graph = bpy.context.evaluated_depsgraph_get()
names = [b.name for b in rig.data.bones]
clips = json.loads((root / 'assets/zombies/anim/clips.json').read_text())
for clip in clips:
    act = bpy.data.actions.get(clip)
    if act is None:
        print('DUMP missing action', clip, flush=True)
        continue
    rig.animation_data.action = act
    if hasattr(rig.animation_data, 'action_slot') and getattr(act, 'slots', None):
        rig.animation_data.action_slot = act.slots[0]
    f0, f1 = int(round(act.frame_range[0])), int(round(act.frame_range[1]))
    seq, joints = [], []
    for f in range(f0, f1 + 1):
        scene.frame_set(f)
        p = np.empty((len(mesh.data.vertices), 3), 'f')
        mesh.evaluated_get(graph).data.vertices.foreach_get('co', p.ravel())
        seq.append(p)
        joints.append([list(rig.pose.bones[n].head) + list(rig.pose.bones[n].tail) + list(rig.pose.bones[n].matrix.to_quaternion()) for n in names])
    np.save(tmp / (clip + '.npy'), np.array(seq))
    np.save(tmp / (clip + '_joints.npy'), np.array(joints, 'f'))
    print('DUMP', clip, len(seq), 'frames', len(mesh.data.vertices), 'verts', flush=True)
(tmp / 'bones.json').write_text(json.dumps(dict(bones=names, parents=[b.parent.name if b.parent else '' for b in rig.data.bones], verts=len(mesh.data.vertices))))
print('DUMP COMPLETE', flush=True)
