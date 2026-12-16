import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, bpy
import okit, geo, build
sex = okit.args()[0]
body = okit.Body(sex)
fit = geo.Fit(body)
M = geo.Mesh3()
T = geo.Torso(fit, M, 1.0)
tree = T.surface_tree()
geo.lapel(M, fit, T, tree, "L")
geo.lapel(M, fit, T, tree, "R")
build.orient(M, fit, {})
ob = build.to_object(M, "dbg")
for nm, c in (("wool", (0.7,0.7,0.68)),("l",(0.5,0.5,0.5)),("b",(0.4,0.4,0.4)),("p",(0.1,0.1,0.1))):
    ob.data.materials.append(okit.make_mat(nm, c))
body.skin.hide_render = True
okit.setup_render((800, 800))
okit.shoot(os.path.join(okit.WORK, "dbg_lapel.png"), (0, 0, fit.z_neck-0.1), 15, 30, 0.9, 70)
okit.shoot(os.path.join(okit.WORK, "dbg_lapel2.png"), (0, 0, fit.z_neck-0.1), 90, 25, 0.9, 70)
for v in T.ids[-1][:3]: print(M.V[v])
