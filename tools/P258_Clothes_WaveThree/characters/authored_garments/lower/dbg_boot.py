import sys, os, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy, numpy as np
import kit, lastfit, bootbuild
sex = kit.args()[0]
bpy.ops.wm.open_mainfile(filepath=kit.RIGS[sex])
sk = next(o for o in bpy.data.objects if o.type == 'MESH')
m = lastfit.measure(sk, 'l')
fr = m['frame']
L = lastfit.Last(m)
ob, stitch = bootbuild.assemble("boot_L", L)
bootbuild.shade(ob, 62)
print("tris", kit.tri_count(ob), kit.mesh_report(ob))
sk.data.materials.clear(); sk.data.materials.append(kit.make_mat("skin", (0.8, 0.6, 0.5), 0.6))
os.makedirs(kit.OUT_LIB + "/work", exist_ok=True)
tgt = fr.to_world(np.array([0.13, 0, 0.09]))
sc,cam = kit.setup_render((700, 700))
for name, az, el in (("f", 0, 10), ("s", -90, 5), ("b", 180, 8), ("t", -40, 28), ("top", -20, 70), ("bot", 0, -80)):
    kit.shoot(f"{kit.OUT_LIB}/work/dbg_boot_{sex}_{name}.png", tgt, az, el, 0.7, lens=70, show=[sk, ob], size=(700,700))
