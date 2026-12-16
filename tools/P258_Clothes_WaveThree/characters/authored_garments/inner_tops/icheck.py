"""Clearance of the geo against the skin in rest pose. Env: GARMENT, SEX."""
import os, sys, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy, numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
import ikit
from ikit import WORK, G, Body
sex = os.environ.get("SEX", "F")
body = Body(sex)
sk = body.skin
bv = body.bvh()
with bpy.data.libraries.load(os.path.join(WORK, f"{G}_{sex}_geo.blend")) as (src, dst):
    dst.objects = ["garment"]
go = dst.objects[0]
me = go.data
me.calc_normals_split() if hasattr(me, "calc_normals_split") else None
d = []
for v in me.vertices:
    loc, nrm, idx, dist = bv.find_nearest(v.co)
    s = np.dot(np.array((v.co - loc)[:]), np.array(nrm[:]))
    d.append(dist if s > 0 else -dist)
d = np.array(d)
P = np.array([v.co[:] for v in me.vertices])
print("CLEAR min mm", d.min() * 1000, "p1", np.percentile(d, 1) * 1000, "verts<1mm", int((d < 0.001).sum()), "inside", int((d < 0).sum()))

pa = me.attributes["part"].data
vpart = np.zeros(len(P), int)
for q in me.polygons:
    for vi in q.vertices:
        if pa[q.index].value != 0 or vpart[vi] == 0:
            vpart[vi] = pa[q.index].value
for pid in range(7):
    m = vpart == pid
    if m.any():
        print("part", pid, "n", int(m.sum()), "min_mm", round(d[m].min() * 1000, 2), "inside", int((d[m] < 0).sum()), "<1mm", int((d[m] < 0.001).sum()))
bad = np.nonzero((d < -0.0005) & (vpart == 0))[0]
print("jersey inside:", len(bad))
for i in bad[:20]:
    print("  bad", i, P[i].round(3), round(d[i] * 1000, 2))

bs = BVHTree.FromPolygons([tuple(v.co) for v in sk.data.vertices], [tuple(q.vertices) for q in sk.data.polygons])
ds = []
for v in me.vertices:
    loc, nrm, idx, dist = bs.find_nearest(v.co)
    ds.append(dist if np.dot(np.array((v.co - loc)[:]), np.array(nrm[:])) > 0 else -dist)
ds = np.array(ds)
for pid in (2, 3, 4, 5):
    m = vpart == pid
    print("vs rig skin: part", pid, "min_mm", round(ds[m].min() * 1000, 2), "inside", int((ds[m] < 0).sum()))
m = (vpart == 5) & (d < -0.003)
for i in np.nonzero(m)[0][:12]:
    print("  p5", i, P[i].round(3), round(d[i] * 1000, 1), round(ds[i] * 1000, 1))
m = vpart == 0
print("jersey vs rig skin min_mm", round(ds[m].min() * 1000, 2), "inside", int((ds[m] < 0.0005).sum()))
# skin vertices poking out through the garment: raycast from each skin vertex outward along its normal to the garment
gb = BVHTree.FromPolygons([tuple(v.co) for v in me.vertices], [tuple(q.vertices) for q in me.polygons])
SV = np.array([v.co[:] for v in sk.data.vertices]); SN = np.array([v.normal[:] for v in sk.data.vertices])
pk = []
for i in range(len(SV)):
    if SV[i][2] < 0.85: continue
    loc, nrm, idx, dist = gb.find_nearest(Vector(SV[i]), 0.02)
    if loc is not None and np.dot(np.array((Vector(SV[i]) - loc)[:]), np.array(nrm[:])) > 0 and dist < 0.02:
        pk.append((i, SV[i].round(3), round(dist * 1000, 2)))
print("skin verts outside garment surface:", len(pk))
for x in pk[:15]: print("  poke", x)
for i in np.nonzero(m & (ds < 0.0005))[0][:25]:
    print("  jin", i, P[i].round(3), round(ds[i] * 1000, 1), "vs fit", round(d[i] * 1000, 1))
q = [x for x in pk if x[1][2] > 1.2 and x[1][0] < 0.3 and abs(x[1][0]) > 0.1]
print("poke upper:", len(q))
for x in q[:15]: print("  pu", x)
