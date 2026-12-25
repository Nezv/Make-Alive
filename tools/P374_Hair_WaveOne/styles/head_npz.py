"""Blender -b -P head_npz.py -- <in.blend|.fbx> <head object> <body object or -> <out.npz>
A head (and the body under it) as plain arrays for groom.py: metres, Z up, the face to -Y, UV map 0 per corner."""
import sys
import bpy
import numpy as np

src, head, body, out = sys.argv[sys.argv.index("--") + 1:]
if src.lower().endswith(".blend"):
    bpy.ops.wm.open_mainfile(filepath=src)
else:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=src)


def arrays(name, prefix):
    o = bpy.data.objects[name]
    me = o.data
    me.calc_loop_triangles()
    v = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get("co", v)
    m = np.array(o.matrix_world)
    v = v.reshape(-1, 3) @ m[:3, :3].T + m[:3, 3]
    n = len(me.loop_triangles)
    t = np.empty(n * 3, np.int32)
    me.loop_triangles.foreach_get("vertices", t)
    l = np.empty(n * 3, np.int32)
    me.loop_triangles.foreach_get("loops", l)
    mat = np.empty(n, np.int32)
    me.loop_triangles.foreach_get("material_index", mat)
    r = {"v": v.astype(np.float32), "t": t.reshape(-1, 3), "mat": mat,
         "names": np.array([x.name if x else "" for x in me.materials])}
    if me.uv_layers:
        uv = np.empty(len(me.loops) * 2, np.float32)
        me.uv_layers[0].data.foreach_get("uv", uv)
        r["uv"] = uv.reshape(-1, 2)[l].reshape(-1, 3, 2)
    return {prefix + k: a for k, a in r.items()}


data = arrays(head, "")
if body != "-":
    data |= arrays(body, "body_")
np.savez_compressed(out, **data)
for i, n in enumerate(data["names"]):
    s = data["v"][data["t"][data["mat"] == i].ravel()]
    if len(s):
        print("MAT", i, n, len(s) // 3, s.min(0).round(3), s.max(0).round(3))
