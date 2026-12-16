"""Layer gate in rest pose (Blender -b): how clear is the jacket's LOD0 of the Wave 3 tee, henley, flannel and straight jeans?
Both directions: jacket vertex -> nearest inner surface, and inner vertex -> nearest jacket surface (with a sign: beneath the cloth, or poking through it).
Env: JACKET, SEX. Writes <WORK>/layers_<ANAME>_<SEX>.json"""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy, numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
import jkit
from jkit import ROOT, WORK, ANAME, INNER

sex = os.environ.get("SEX", "F")
bpy.ops.wm.open_mainfile(filepath=os.path.join(WORK, f"{ANAME}_{sex}_prep.blend"))
me = bpy.data.objects[f"{ANAME}_{sex}_LOD0"].data
V = np.array([v.co[:] for v in me.vertices])
pa = me.attributes["part"].data
vpart = np.zeros(len(V), int)
for q in me.polygons:
    for vi in q.vertices:
        if pa[q.index].value != 0 or vpart[vi] == 0:
            vpart[vi] = pa[q.index].value
tri = [tuple(q.vertices) for q in me.polygons]
jb = BVHTree.FromPolygons([tuple(v) for v in V], tri)
res = {}
want = 0.014
for nm in INNER:
    p = os.path.join(ROOT, "assets", "garments", "wave3", nm, f"{nm}_{sex}_master.blend")
    with bpy.data.libraries.load(p) as (src, dst):
        dst.objects = [o for o in src.objects if o.endswith("LOD0")]
    o = dst.objects[0]
    W = np.array([v.co[:] for v in o.data.vertices])
    ib = BVHTree.FromPolygons([tuple(v) for v in W], [tuple(q.vertices) for q in o.data.polygons])
    hard = vpart == 7
    d1 = np.full(len(V), 9.0)
    for i, p_ in enumerate(V):
        loc, nrm, _, dist = ib.find_nearest(Vector(p_), 0.2)
        if loc is not None:
            d1[i] = dist
    d1c = d1[~hard]
    d2, s2 = np.full(len(W), 9.0), np.zeros(len(W))
    for i, p_ in enumerate(W):
        loc, nrm, _, dist = jb.find_nearest(Vector(p_), 0.2)
        if loc is not None:
            d2[i] = dist
            s2[i] = np.dot(np.array((Vector(p_) - loc)[:]), np.array(nrm[:]))
    near = d2 < 0.2
    thru = int(((d2 < want) & (s2 > 0)).sum())       # inner vertex on the outer side of a jacket face and close: poking through
    under = int(((d2 < want) & (s2 <= 0)).sum())     # beneath the cloth but closer than 14 mm
    res[nm] = {
        "jacket_to_inner_min_mm": round(float(d1c.min() * 1000), 1), "jacket_verts_under_14mm": int((d1c < want).sum()), "jacket_verts_within_20cm": int((d1c < 0.2).sum()),
        "inner_to_jacket_min_mm": round(float(d2.min() * 1000), 1), "inner_verts_under_14mm_beneath": under, "inner_verts_poking_through": thru,
        "inner_verts_checked": int(near.sum()),
    }
    # of the jacket vertices within 40 mm of this layer: the gap's spread (what the cloth looks like over it)
    cl = d1c[d1c < 0.04]
    if len(cl):
        res[nm]["gap_p5_p50_p95_mm"] = [round(float(np.percentile(cl, q) * 1000), 1) for q in (5, 50, 95)]
    bpy.data.objects.remove(o)
json.dump(res, open(os.path.join(WORK, f"layers_{ANAME}_{sex}.json"), "w"), indent=1)
print("LAYERS", ANAME, sex, json.dumps(res))
