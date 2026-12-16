import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import okit, geo, build
sex = okit.args()[0]
body = okit.Body(sex)
for res in (1.0, 1.25, 1.4, 1.6):
    fit, M, T, sl = build.build_shell(body, res)
    build.orient(M, fit, sl)
    M2 = geo.solidify(M)
    tris = sum(len(f[0]) - 2 for f in M2.F)
    okit.log("res", res, "faces", len(M2.F), "tris", tris, "verts", len(M2.V))
