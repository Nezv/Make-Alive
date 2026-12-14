"""Verify ZombieFaceRef.blend: counts, shape keys, caps. Writes gated verify.json.
Run: blender -b --factory-startup --python-exit-code 1 --python verify.py"""
import json
from pathlib import Path
import bmesh
import bpy
import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
GATE = ROOT / 'library/gated/characters/zombie_face_ref'
bpy.ops.wm.open_mainfile(filepath=str(ROOT / 'assets/characters/zombie_face_ref/ZombieFaceRef.blend'))

report = {"objects": {}}
total = 0
for o in bpy.data.objects:
    if o.type != 'MESH':
        continue
    tris = sum(len(p.vertices) - 2 for p in o.data.polygons)
    total += tris
    entry = {"tris": tris, "verts": len(o.data.vertices)}
    if o.data.shape_keys:
        entry["shape_keys"] = [k.name for k in o.data.shape_keys.key_blocks]
        if 'CloseJaw' in o.data.shape_keys.key_blocks:
            b0 = np.array([v.co[:] for v in o.data.shape_keys.key_blocks[0].data])
            b1 = np.array([v.co[:] for v in o.data.shape_keys.key_blocks['CloseJaw'].data])
            entry["closejaw_max_delta_mm"] = round(float(np.abs(b1 - b0).max()) * 1000, 2)
    bm = bmesh.new(); bm.from_mesh(o.data)
    entry["boundary_edges"] = sum(1 for e in bm.edges if len(e.link_faces) == 1)
    entry["nonmanifold_edges"] = sum(1 for e in bm.edges if len(e.link_faces) != 2)
    bm.free()
    report["objects"][o.name] = entry
report["total_tris"] = total
main = report["objects"]["SKM_ZombieFaceRef"]
report["main_in_50_70k"] = 50_000 <= main["tris"] <= 70_000
report["closejaw_present"] = "CloseJaw" in main.get("shape_keys", [])
report["main_capped"] = main["boundary_edges"] == 0
(GATE / 'verify.json').write_text(json.dumps(report, indent=1))
print(json.dumps(report, indent=1))
