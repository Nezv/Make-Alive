"""Check unintended jaw-driven displacement on the final LOD, in millimetres."""
from pathlib import Path
import bpy
import numpy as np
import json

root = Path(__file__).resolve().parents[4]
bpy.ops.wm.open_mainfile(filepath=str(root/'assets/characters/body_wave2/ZombieGrey_LOD0.blend'))
obj = bpy.data.objects['SKM_W2_ZombieGrey']
keys = obj.data.shape_keys.key_blocks
opened,closed = [np.array([v.co[:] for v in keys[name].data])*1000 for name in ('Basis','CloseJaw')]
x,y,z = opened.T
delta = np.linalg.norm(opened-closed,axis=1)
masks = {'vault':z>1750,'eye_and_brow':(z>1704)&(z<1745)&(y<-75),
         'ears':(abs(x)>70)&(abs(y)<45)&(z>1665)&(z<1750),
         'shoulders':(abs(x)>120)&(z>1300)&(z<1550),
         'lower_neck':(abs(x)<55)&(z>1460)&(z<1510),
         'jaw':(abs(x)<32)&(y<-65)&(z>1540)&(z<1600)}
report = {k:dict(n=int(mask.sum()),max_mm=round(float(delta[mask].max()),4)) for k,mask in masks.items()}
print(report)
assert np.isfinite(delta).all() and report['jaw']['max_mm']>30
assert all(v['max_mm']<1 for k,v in report.items() if k!='jaw')
(root/'library/gated/characters/body_wave2/grey/jaw_check.json').write_text(json.dumps(report,indent=2))
