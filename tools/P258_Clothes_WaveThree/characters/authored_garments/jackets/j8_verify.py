"""Flannel stage 8 (Blender -b): re-import each exported FBX and check it. Env: SEX, OUT. Writes <OUT>/verify_<SEX>.json."""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bmesh
import bpy
import numpy as np
from PIL import Image, ImageDraw

from jkit import OUTA, WORK, ANAME

sex = os.environ.get("SEX", "F")
OUT = WORK
res = {}
for i in range(4):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=os.path.join(OUTA, f"SKM_{ANAME}_{sex}_LOD{i}.fbx"))
    meshes = [o for o in bpy.data.objects if o.type == "MESH"]
    arms = [o for o in bpy.data.objects if o.type == "ARMATURE"]
    me = meshes[0].data
    tris = sum(len(p.vertices) - 2 for p in me.polygons)
    bm = bmesh.new()
    bm.from_mesh(me)
    openE = sum(1 for e in bm.edges if len(e.link_faces) == 1)
    nonman = sum(1 for e in bm.edges if len(e.link_faces) > 2)
    loose = sum(1 for v in bm.verts if not v.link_faces)
    zero = sum(1 for f in bm.faces if f.calc_area() < 1e-10)
    bm.free()
    r = {
        "tris": tris, "verts": len(me.vertices), "meshes": len(meshes), "armatures": len(arms),
        "bones": len(arms[0].data.bones) if arms else 0,
        "vertex_groups": len(meshes[0].vertex_groups), "uv_layers": [u.name for u in me.uv_layers],
        "color_attrs": [c.name for c in me.color_attributes], "materials": [m.name for m in me.materials],
        "open_edges": openE, "nonmanifold_edges": nonman, "loose_verts": loose, "zero_area_faces": zero,
        "size_cm": [round(x, 1) for x in meshes[0].dimensions],
    }
    if i == 0 and "UV1" in me.uv_layers:
        for nm in ("UV0", "UV1"):
            if nm not in me.uv_layers:
                continue
            uv = me.uv_layers[nm].data
            S = 1024
            im = Image.new("L", (S, S), 0)
            dr = ImageDraw.Draw(im)
            area = 0.0
            oob = 0
            for p in me.polygons:
                pts = [uv[li].uv for li in p.loop_indices]
                if nm == "UV1":
                    for u, v in pts:
                        if u < -1e-4 or u > 1 + 1e-4 or v < -1e-4 or v > 1 + 1e-4:
                            oob += 1
                    q = [(u * S, (1 - v) * S) for u, v in pts]
                    dr.polygon(q, fill=255)
                    for k in range(1, len(pts) - 1):
                        a, b, c = pts[0], pts[k], pts[k + 1]
                        area += abs((b[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (b[1] - a[1])) / 2
            if nm == "UV1":
                cov = (np.asarray(im) > 0).sum() / (S * S)
                r["uv1_area_sum"] = round(area, 4)
                r["uv1_covered"] = round(float(cov), 4)
                r["uv1_overlap_est"] = round(max(0.0, (area - cov) / max(area, 1e-9)), 4)
                r["uv1_out_of_0_1_loops"] = oob
    res[f"LOD{i}"] = r
json.dump(res, open(os.path.join(OUT, f"verify_{ANAME}_{sex}.json"), "w"), indent=1)
print("VERIFY", json.dumps(res))
