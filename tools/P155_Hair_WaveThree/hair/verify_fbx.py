"""P155 check: re-import every pilot FBX and measure bones, weights (<=4, sum 1), colour layer ranges, cm scale, triangle counts.
   blender -b --python tools/P155_Hair_WaveThree/hair/verify_fbx.py   -> work/gated/S109/verify.json"""
import json
import sys
from pathlib import Path
import bpy
import numpy as np

ROOT = Path(__file__).resolve().parents[3]
OUT = {}
sculpt = "--sculpt" in sys.argv
reference = "--reference" in sys.argv
source = ROOT / "assets/hair" / ("sculpt" if sculpt else "wave2/pilot")
if reference:
    source = ROOT / "assets/hair/reference"
fbx_files = sorted(source.glob("*/SKM_Hair_*_LOD*.fbx"))
if reference:
    # Include canonical buzz_F / buzz_M from assets/hair/sculpt without duplicating FBXs on disk.
    for buzz_fbx in sorted((ROOT / "assets/hair/sculpt").glob("*/SKM_Hair_buzz_*_LOD*.fbx")):
        if not (source / buzz_fbx.parent.name / buzz_fbx.name).exists():
            fbx_files.append(buzz_fbx)
for f in fbx_files:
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
    if reference and f.stem.endswith("LOD0"):
        # Rest heads, FBX cm. Sample the central eye openings from the front.
        z0 = 168.0 if f.parent.name=="M" else 158.7
        from mathutils.bvhtree import BVHTree
        tree = BVHTree.FromPolygons(co.tolist(), [tuple(t.vertices) for t in me.loop_triangles])
        out["eye_hits"] = sum(
            tree.ray_cast((s*x,-25,z),(0,1,0),16)[0] is not None
            for s in (-1,1) for x in (2.4,2.8,3.2,3.6,4.0) for z in (z0-.3,z0,z0+.3))
    print("CHECK", f.name, json.dumps(out))
report = ROOT / "work/gated/S109" / ("sculpt/verify.json" if sculpt else "verify.json")
if reference:
    report = ROOT / "work/gated/S109/reference/verify.json"
report.write_text(json.dumps(OUT, indent=1))
if sculpt or reference:
    styles = {"F": ("buzz","crop","bob","pixie","blunt","wave"), "M": ("buzz",)}
    if reference:
        styles = {"F": "spirals loose side_pony round_bob wolf straight short braids twin_tails buzz".split()}
        styles["M"] = "quiff ember side_sweep curtains razor_shag mullet topknot half_tail tide locs buzz".split()
    expected = {f"{sex}/SKM_Hair_{cut}_{sex}_LOD{lod}.fbx"
                for sex, cuts in styles.items() for cut in cuts for lod in range(4)}
    assert not expected.difference(OUT), expected.difference(OUT)
    for name, data in OUT.items():
        if reference:
            assert data["tris"] <= [12000 if name.startswith("M/") else 15000,4800,1900,400][int(name[-5])], name
        assert data["bad_weight_sum"] == 0 and data["max_influences"] <= 4, name
        assert len(data["hair_bones"]) == 12, name
        assert len(data["uv_layers"]) == 2 and "Col" in data["colour_layers"], name
