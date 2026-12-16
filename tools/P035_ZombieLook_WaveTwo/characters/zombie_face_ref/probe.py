import bpy, numpy as np
from pathlib import Path
root = Path(__file__).resolve().parents[4]
bpy.ops.wm.open_mainfile(filepath=str(root/'assets/characters/body_wave2/ZombieGrey.blend'))
print("OBJECTS", [(o.name,o.type) for o in bpy.data.objects])
obj = bpy.data.objects.get('SKM_W2_ZombieGrey')
print("OBJ", obj, obj.data.name if obj else None)
me = obj.data
print("verts", len(me.vertices), "polys", len(me.polygons), "mats", [m.name if m else None for m in me.materials])
print("uv", [l.name for l in me.uv_layers])
print("shape_keys", [k.name for k in me.shape_keys.key_blocks] if me.shape_keys else None)
print("vgroups", [g.name for g in obj.vertex_groups][:60])
print("attrs", [(a.name,a.domain,a.data_type) for a in me.attributes])
co = np.array([v.co[:] for v in me.vertices], dtype=np.float32)
print("bbox min", co.min(0), "max", co.max(0))
# head region stats (metres, facing -Y presumably)
mm = co*1000
head = (mm[:,2]>1500)&(mm[:,2]<1900)&(np.abs(mm[:,0])<130)&(mm[:,1]>-160)&(mm[:,1]<120)
h = mm[head]
print("head verts", head.sum(), "min", h.min(0), "max", h.max(0))
# frontmost per z band
for zlo,zhi in [(1750,1850),(1680,1750),(1620,1680),(1580,1620),(1530,1580)]:
    m = head & (mm[:,2]>=zlo)&(mm[:,2]<zhi)
    sub = mm[m]
    if len(sub):
        print(f"z {zlo}-{zhi}: n={len(sub)} frontYmin={sub[:,1].min():.1f} x_range={sub[:,0].min():.1f}..{sub[:,0].max():.1f} y_at_frontmost={sub[sub[:,1].argmin()]}")
# islands via loose parts approx: use mesh separate? just vertex counts by connected comp through edges using scipy? skip
# teeth/eye candidates: vertices very front in mouth/eye bands
for label, zlo,zhi in [("eye",1700,1750),("nose",1650,1700),("mouth_upper",1600,1650),("mouth_lower",1540,1600),("chin",1500,1560)]:
    m = (mm[:,2]>=zlo)&(mm[:,2]<zhi)&(mm[:,1]<-60)
    sub = mm[m]
    idx = np.flatnonzero(m)
    if len(sub):
        order = np.argsort(sub[:,1])[:5]
        print(label, "frontmost5", [(int(idx[i]), [round(float(v),1) for v in sub[i]]) for i in order])
# head group weights
if 'head' in obj.vertex_groups:
    gi = obj.vertex_groups['head'].index
    w = np.zeros(len(me.vertices), np.float32)
    for v in me.vertices:
        for g in v.groups:
            if g.group==gi: w[v.index]=g.weight
    print("headgroup >0.5", (w>0.5).sum(), "z range", mm[w>0.5][:,2].min(), mm[w>0.5][:,2].max())
