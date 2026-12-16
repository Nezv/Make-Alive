import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kit, polo, bpy, numpy as np
body = kit.Body(os.environ.get("SEX","F"))
m = polo.measure(body)
asm = polo.assemble(body, m)
ob, rep = polo.to_mesh(asm)
polo.relax_toile(body, ob)
col = kit.collision_body(body)
V0 = np.array([v.co[:] for v in ob.data.vertices])
# initial distance to body
d = []
for v in V0:
    q, nq, _, _ = body.bvh_all.find_nearest(Vector(v)) if False else (None,None,None,None)
from mathutils import Vector
dd=[]
for v in V0:
    q,nq,_,dist = body.bvh_all.find_nearest(Vector(v))
    dd.append((Vector(v)-q).dot(nq))
dd=np.array(dd); print("initial signed dist min", dd.min().round(4), "n<0.004", (dd<0.004).sum())
sc = bpy.context.scene
sc.frame_start=1; sc.frame_end=40
sc.frame_set(1)
cl = ob.modifiers.new("cloth","CLOTH")
s=cl.settings; s.quality=8; s.mass=0.3; s.tension_stiffness=15; s.compression_stiffness=15; s.shear_stiffness=5; s.bending_stiffness=0.5
cl.collision_settings.distance_min=0.004; cl.collision_settings.use_self_collision=False
print("time_scale", s.time_scale, "fps", sc.render.fps)
prev=V0
for f in range(2,12):
    sc.frame_set(f)
    ev = ob.evaluated_get(bpy.context.evaluated_depsgraph_get())
    V = np.array([v.co[:] for v in ev.data.vertices])
    dv = np.linalg.norm(V-prev,axis=1)
    i = dv.argmax()
    print("f",f,"max move",dv.max().round(4),"at",V[i].round(3),"mean",dv.mean().round(4))
    prev=V
