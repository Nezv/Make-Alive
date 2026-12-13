"""P155 check: re-import every pilot FBX and measure bones, weights (<=4, sum 1), colour layer ranges, cm scale, triangle counts.
   blender -b --python tools/hair/verify_fbx.py   -> library/gated/S109/verify.json"""
import json
from pathlib import Path
import bpy
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
OUT = {}
for f in sorted((ROOT / "assets/hair/wave2/pilot").glob("*/SKM_Hair_*_LOD*.fbx")):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(f))
    ob = [o for o in bpy.data.objects if o.type == "MESH"][0]
    arm = [o for o in bpy.data.objects if o.type == "ARMATURE"][0]
    me = ob.data
    me.calc_loop_triangles()
    vg = {g.index: g.name for g in ob.vertex_groups}
    infl, bad_sum, used = [], 0, set()
    for v in me.vertices:
        ws = [(vg[g.group], g.weight) for g in v.groups if g.weight > 1e-5]
        infl.append(len(ws))
        used |= {n for n, _ in ws}
        if abs(sum(w for _, w in ws) - 1.0) > 1e-3:
            bad_sum += 1
    ca = me.color_attributes.get("Col") or me.color_attributes[0]
    arr = np.zeros(len(ca.data) * 4, dtype=np.float32)
    ca.data.foreach_get("color", arr)
    arr = arr.reshape(-1, 4)
    co = np.array([v.co[:] for v in me.vertices])
    out = dict(tris=len(me.loop_triangles), verts=len(me.vertices), max_influences=max(infl), bad_weight_sum=bad_sum,
               bones_in_skeleton=len(arm.data.bones), hair_bones=sorted(b.name for b in arm.data.bones if b.name.startswith("hair_")),
               weighted_bones=sorted(used), uv_layers=[u.name for u in me.uv_layers], colour_layers=[c.name for c in me.color_attributes],
               col_min=[round(float(x), 3) for x in arr.min(0)], col_max=[round(float(x), 3) for x in arr.max(0)],
               z_range_cm=[round(float(co[:, 2].min()), 1), round(float(co[:, 2].max()), 1)], materials=[m.name for m in me.materials],
               max_chain_depth=max(len(list(b.parent_recursive)) for b in arm.data.bones))
    OUT[f.parent.name + "/" + f.name] = out
    print("CHECK", f.name, json.dumps(out))
(ROOT / "library/gated/S109/verify.json").write_text(json.dumps(OUT, indent=1))
