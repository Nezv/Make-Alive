"""Background Blender: dump a gear GLB's mesh to npz for analysis and the plain-Python checks (P336, Wave One).

  blender -b --factory-startup --python-exit-code 1 --python tools/P336_Gear_WaveOne/dump_npz.py -- <out_dir> <glb> [...]

<out_dir>/<stem>.npz: V (n,3 world metres, Blender axes), F (m,3 triangles), UV (m,3,2 per triangle corner),
mat (m,) material index, obj (object name), matnames (material names).
"""
import sys
from pathlib import Path

import bpy
import numpy as np

argv = sys.argv[sys.argv.index('--') + 1:]
out_dir, files = Path(argv[0]), argv[1:]
out_dir.mkdir(parents=True, exist_ok=True)
for f in files:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(f))
    obj = next(o for o in bpy.context.scene.objects if o.type == 'MESH')
    me = obj.data
    M = obj.matrix_world
    V = np.array([M @ v.co for v in me.vertices], np.float32)
    uv = me.uv_layers.active
    F, UV, MT = [], [], []
    for p in me.polygons:
        vs = list(p.vertices)
        ls = list(p.loop_indices)
        for k in range(1, len(vs) - 1):
            F.append((vs[0], vs[k], vs[k + 1]))
            tri = [ls[0], ls[k], ls[k + 1]]
            UV.append([uv.data[i].uv[:] for i in tri] if uv else [[0, 0]] * 3)
            MT.append(p.material_index)
    out = out_dir / f'{Path(f).stem}.npz'
    np.savez_compressed(out, V=V, F=np.array(F, np.int32), UV=np.array(UV, np.float32),
                        mat=np.array(MT, np.int32), obj=obj.name,
                        matnames=np.array([m.name if m else '' for m in me.materials]))
    print('DUMP', f, '->', out, len(V), 'verts', len(F), 'tris', flush=True)
print('DUMP done', flush=True)
