"""Background Blender: dump a survivor rig (armature + skin) to npz for analysis (P336, Wave One).

  blender -b --factory-startup --python-exit-code 1 --python tools/P336_Gear_WaveOne/dump_rig.py -- <out_dir>

models/dice/her_rig.blend -> <out_dir>/rig_F.npz, models/dice_male/his_rig.blend -> rig_M.npz:
  V (n,3), F (m,3), W (n, g) float32 sparse-ish over groups, groups (g,), bones (b,), rest (b,4,4) bone rest matrices
  (armature space), heads (b,3) bone heads, parents (b,) index (-1 root).
"""
import sys
from pathlib import Path

import bpy
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
out_dir = Path(sys.argv[sys.argv.index('--') + 1])
out_dir.mkdir(parents=True, exist_ok=True)
for sex, path in (('F', 'models/dice/her_rig.blend'), ('M', 'models/dice_male/his_rig.blend')):
    bpy.ops.wm.open_mainfile(filepath=str(ROOT / path))
    rig = bpy.data.objects['root']
    skin = next(o for o in bpy.data.objects if o.type == 'MESH' and o.name.endswith('_skin'))
    me = skin.data
    V = np.array([v.co[:] for v in me.vertices], np.float32)
    F = []
    for p in me.polygons:
        vs = list(p.vertices)
        for k in range(1, len(vs) - 1):
            F.append((vs[0], vs[k], vs[k + 1]))
    groups = [g.name for g in skin.vertex_groups]
    W = np.zeros((len(V), len(groups)), np.float32)
    for v in me.vertices:
        for g in v.groups:
            W[v.index, g.group] = g.weight
    bones = [b.name for b in rig.data.bones]
    rest = np.array([np.array(b.matrix_local) for b in rig.data.bones], np.float32)
    heads = np.array([np.array(b.head_local) for b in rig.data.bones], np.float32)
    tails = np.array([np.array(b.tail_local) for b in rig.data.bones], np.float32)
    parents = np.array([bones.index(b.parent.name) if b.parent else -1 for b in rig.data.bones], np.int32)
    np.savez_compressed(out_dir / f'rig_{sex}.npz', V=V, F=np.array(F, np.int32), W=W, groups=np.array(groups),
                        bones=np.array(bones), rest=rest, heads=heads, tails=tails, parents=parents)
    print('DUMPRIG', sex, len(V), 'verts', len(F), 'tris', len(groups), 'groups', len(bones), 'bones; skin bbox',
          V.min(0).round(3), V.max(0).round(3), flush=True)
print('DUMPRIG done', flush=True)
