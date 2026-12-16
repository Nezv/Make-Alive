import sys, os, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy, numpy as np
import kit, lastfit
sex = kit.args()[0]
bpy.ops.wm.open_mainfile(filepath=kit.RIGS[sex])
sk = next(o for o in bpy.data.objects if o.type == 'MESH')
m = lastfit.measure(sk, 'l')
fr = m['frame']
print("FRAME O", fr.O, "f", fr.f, "len", m['length'])
print("LEG", {k: np.round(v, 3).tolist() for k, v in m['leg'].items()})
L = lastfit.Last(m)
J, N = 40, 24
pts, sp, T, Vd, frac = L.rings(J, N)
W = fr.to_world(pts)
J = pts.shape[0]
V = W.reshape(-1, 3)
F = kit.grid_faces(J, N)
ob = kit.mesh_from("upper_dbg", V, F)
mb = kit.make_mat("lea", (0.35, 0.2, 0.1), 0.5); ob.data.materials.append(mb)
sk.data.materials.clear(); sk.data.materials.append(kit.make_mat("skin", (0.8, 0.6, 0.5), 0.6))
for o in bpy.data.objects:
    if o.type=='MESH' and o not in (sk, ob): o.hide_render=True
os.makedirs(kit.OUT_LIB + "/work", exist_ok=True)
tgt = fr.to_world(np.array([0.13, 0, 0.09]))
sc,cam = kit.setup_render((700, 700))
for name, az, el in (("f", 0, 8), ("s", 90, 5), ("b", 180, 8), ("t", 35, 25)):
    kit.shoot(f"{kit.OUT_LIB}/work/dbg_last_{sex}_{name}.png", tgt, az+ (-7 if False else 0), el, 0.75, lens=70, show=[sk, ob], size=(700,700))
print("done")
