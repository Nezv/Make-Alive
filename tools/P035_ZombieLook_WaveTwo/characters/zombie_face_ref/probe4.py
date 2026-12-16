import bpy, numpy as np
from pathlib import Path
ROOT = Path(__file__).resolve().parents[4]
bpy.ops.wm.open_mainfile(filepath=str(ROOT/'assets/characters/body_wave2/ZombieGrey.blend'))
me = bpy.data.objects['SKM_W2_ZombieGrey'].data
kb = me.shape_keys.key_blocks
basis = np.array([v.co[:] for v in kb[0].data], dtype=np.float64)*1000
x,y,z = basis.T; a,s = np.abs(x), np.sign(x)
def ramp(aa,bb,xx):
    t=np.clip((xx-aa)/(bb-aa),0,1); return t*t*(3-2*t)
band=(z>1680)&(z<1720)&(y>-90)&(y<30)
print("BEFORE max|x|", float(np.abs(x[band]).max()))
static=np.zeros_like(basis); dx,dy,dz=static.T
dx -= s*5.0*ramp(45,80,a)*ramp(1590,1660,z)
print("static dx at band max:", float(np.abs(static[band,0]).max()))
new = basis+static
print("AFTER max|x|", float(np.abs(new[band,0]).max()))
i = int(np.argmax(np.where(band, np.abs(x), 0)))
print("idx", i, "basis", basis[i], "static", static[i], "a,z", a[i], z[i],
      "rampA", ramp(45,80,a[i:i+1]), "rampZ", ramp(1590,1660,z[i:i+1]))
