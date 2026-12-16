import bpy, numpy as np, bmesh
from pathlib import Path
ROOT = Path(__file__).resolve().parents[4]
bpy.ops.wm.open_mainfile(filepath=str(ROOT/'assets/characters/body_wave2/ZombieGrey.blend'))
obj = bpy.data.objects['SKM_W2_ZombieGrey']; me = obj.data
kb = me.shape_keys.key_blocks

def nose_tip_y(src_pts):
    x,y,z = src_pts.T
    m = (np.abs(x)<12)&(z>1630)&(z<1720)
    return float(y[m].min())

basis = np.array([v.co[:] for v in kb[0].data], dtype=np.float64)*1000
print("stage0 template nose_tip_y", nose_tip_y(basis))
basis2 = basis.copy(); basis2[:,1] -= 12.0
kb[0].data.foreach_set('co', (basis2/1000).astype('f').ravel())
me.update()
print("stage1 after foreach_set keyblock", nose_tip_y(np.array([v.co[:] for v in kb[0].data])*1000))
print("stage1 after foreach_set meshverts", nose_tip_y(np.array([v.co[:] for v in me.vertices])*1000))
obj.shape_key_clear(); me.update()
print("stage2 after shape_key_clear meshverts", nose_tip_y(np.array([v.co[:] for v in me.vertices])*1000))
bm = bmesh.new(); bm.from_mesh(me); bm.to_mesh(me); bm.free(); me.update()
print("stage3 after bmesh roundtrip", nose_tip_y(np.array([v.co[:] for v in me.vertices])*1000))
print("shape_keys now", me.shape_keys)
