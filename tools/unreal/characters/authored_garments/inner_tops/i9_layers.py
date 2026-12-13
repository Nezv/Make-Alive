"""Layer fit in rest pose: does the garment sit inside the Wave 3 overcoat and over the jeans? Env: GARMENT, SEX. Writes <WORK>/layers_<G>_<SEX>.json."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy, numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
import ikit
from ikit import ROOT, WORK, G

sex = os.environ.get("SEX", "F")
bpy.ops.wm.open_mainfile(filepath=os.path.join(WORK, f"{G}_{sex}_prep.blend"))
me = bpy.data.objects[f"{G}_{sex}_LOD0"].data
V = np.array([v.co[:] for v in me.vertices])
N = np.array([v.normal[:] for v in me.vertices])
pa = me.attributes["part"].data
vpart = np.zeros(len(V), int)
for q in me.polygons:
    for vi in q.vertices:
        if pa[q.index].value != 0 or vpart[vi] == 0:
            vpart[vi] = pa[q.index].value


def other(name, obj):
    p = os.path.join(ROOT, "assets", "garments", "wave3", name, f"{name}_{sex}_master.blend")
    with bpy.data.libraries.load(p) as (src, dst):
        dst.objects = [obj]
    o = dst.objects[0]
    m = o.data
    mw = np.array(o.matrix_world)
    Vv = np.array([v.co[:] for v in m.vertices]) @ mw[:3, :3].T + mw[:3, 3]
    return BVHTree.FromPolygons([tuple(x) for x in Vv], [tuple(q.vertices) for q in m.polygons]), Vv


res = {}
coat, cv = other("overcoat", f"SKM_overcoat_{sex}_LOD0")
print("coat bounds", cv.min(0).round(2), cv.max(0).round(2))
hits, dmin = 0, 9.0
inside_gap = []
for i, (p, n) in enumerate(zip(V, N)):
    if vpart[i] == 6:
        continue
    h = coat.ray_cast(Vector(p), Vector(n), 0.25)
    if h[0] is None:
        continue
    hits += 1
    inside_gap.append(h[3])
inside_gap = np.array(inside_gap)
res["overcoat"] = {"rays_hit": int(hits), "min_gap_mm": round(float(inside_gap.min() * 1000), 1), "p2_gap_mm": round(float(np.percentile(inside_gap, 2) * 1000), 1),
                   "under_3mm": int((inside_gap < 0.003).sum()), "of": int(len(V))}
jeans, jv = other("jeans", f"SKM_jeans_{sex}_LOD0")
print("jeans bounds", jv.min(0).round(2), jv.max(0).round(2))
top = float(np.percentile(jv[:, 2], 99))
bad = tot = 0
mn = 9.0
for i, (p, n) in enumerate(zip(V, N)):
    if p[2] > top - 0.0 or p[2] < 0.7 or vpart[i] == 6:
        continue
    tot += 1
    h = jeans.ray_cast(Vector(p), Vector(-n), 0.06)       # inward: we should meet the jeans' outer face from outside
    if h[0] is None:
        continue
    if np.dot(np.array(h[1][:]), -n) > 0:                  # hit a back face first: the garment is inside the jeans
        bad += 1
    else:
        mn = min(mn, h[3])
res["jeans"] = {"jeans_top_z": round(top, 3), "garment_verts_over_jeans": tot, "inside_jeans": bad, "min_clear_mm": round(mn * 1000, 1) if mn < 9 else None}
json.dump(res, open(os.path.join(WORK, f"layers_{G}_{sex}.json"), "w"), indent=1)
print("LAYERS", G, sex, json.dumps(res))
