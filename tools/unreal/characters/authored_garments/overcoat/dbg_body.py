import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import okit
sex = okit.args()[0]
b = okit.Body(sex)
print("PLAINBBOX", b.fco.min(0).round(3), b.fco.max(0).round(3), len(b.fco))
for z in np.arange(0.45, 1.62, 0.05):
    t = b.slice(z, b.torso)
    pl = b.slice(z, None, 0.006, b.fco)
    al = b.slice(z, b.arm_l)
    s = f"Z{z:.2f} torso "
    if len(t): s += f"x[{t[:,0].min():.3f},{t[:,0].max():.3f}] y[{t[:,1].min():.3f},{t[:,1].max():.3f}] n{len(t)}"
    if len(pl) and z>1.35: s += f" | plain x[{pl[:,0].min():.3f},{pl[:,0].max():.3f}] y[{pl[:,1].min():.3f},{pl[:,1].max():.3f}]"
    if len(al): s += f" | armL x[{al[:,0].min():.3f},{al[:,0].max():.3f}] y[{al[:,1].min():.3f},{al[:,1].max():.3f}]"
    print(s)
print("TORSO top", b.co[b.torso][:,2].max())
