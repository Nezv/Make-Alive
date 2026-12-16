import bpy, numpy as np
from pathlib import Path
ROOT = Path(__file__).resolve().parents[4]
bpy.ops.wm.open_mainfile(filepath=str(ROOT/'assets/characters/zombie_face_ref/ZombieFaceRef.blend'))
me = bpy.data.objects['SKM_ZombieFaceRef'].data
co = np.array([v.co[:] for v in me.vertices])*1000
print("verts", len(co), "polys", len(me.polygons))
bad = []
for p in me.polygons:
    idx = list(p.vertices)
    pts = co[idx]
    cen = pts.mean(0)
    maxedge = max(np.linalg.norm(pts[i]-pts[(i+1) % len(pts)]) for i in range(len(pts)))
    if maxedge > 90:
        bad.append((maxedge, cen, idx))
bad.sort(reverse=True, key=lambda t: t[0])
print("long-edge polys:", len(bad))
for e, c, idx in bad[:25]:
    print(f"edge_mm={e:.0f} cen={[round(float(v)) for v in c]} idx={idx}")
    for i in idx:
        print("   ", i, [round(float(v)) for v in co[i]])
# boundary loops count via loose edges
nbound = 0
for ed in me.edges:
    pass
print("shape keys", [k.name for k in me.shape_keys.key_blocks])
print("color attrs", [a.name for a in me.color_attributes])
