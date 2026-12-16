import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kit, bpy, numpy as np
b = kit.Body(os.environ.get("SEX","F"))
h = b.fco[b.n:]
print("head verts", len(h), "z", h[:,2].min(), h[:,2].max())
for z in np.arange(h[:,2].min(), 1.62, 0.015):
    s = h[abs(h[:,2]-z)<0.0075]
    if len(s): print("Zh%.3f"%z, "n",len(s),"x",s[:,0].min().round(3),s[:,0].max().round(3),"y",s[:,1].min().round(3),s[:,1].max().round(3))
