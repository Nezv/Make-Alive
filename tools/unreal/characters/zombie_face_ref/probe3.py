import bpy, numpy as np
from pathlib import Path
ROOT = Path(__file__).resolve().parents[4]
bpy.ops.wm.open_mainfile(filepath=str(ROOT/'assets/characters/zombie_face_ref/ZombieFaceRef.blend'))
me = bpy.data.objects['SKM_ZombieFaceRef'].data
kb = me.shape_keys.key_blocks
for name in ('Basis','CloseJaw'):
    pts = np.array([v.co[:] for v in kb[name].data])*1000
    x,y,z = pts.T
    band = (z>1680)&(z<1720)&(y>-90)&(y<30)
    print(name, "side max|x| band:", round(float(np.abs(x[band]).max()),1),
          "front bizygo:", round(float(2*np.abs(x[(z>1660)&(z<1720)&(y>-90)&(y<-25)]).max()),1))
    # verts near ear canal target, sorted by dist
    t = np.array([84.,10,1705])
    d = np.linalg.norm(pts-t,axis=1)
    idx = np.argsort(d)[:4]
    print("  nearest ear canal:", [([round(float(v),1) for v in pts[i]], round(float(d[i]),1)) for i in idx])
