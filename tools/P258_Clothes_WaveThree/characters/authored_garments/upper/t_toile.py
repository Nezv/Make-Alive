import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kit, polo, bpy, numpy as np
sex = os.environ.get("SEX","F")
body = kit.Body(sex)
m = polo.measure(body)
print({k:(np.round(v,3) if not isinstance(v,float) else round(v,3)) for k,v in m.items()})
asm = polo.assemble(body, m)
ob, rep = polo.to_mesh(asm)
polo.relax_toile(body, ob)
if os.environ.get("SIM"):
    col = kit.collision_body(body)
    n = len(ob.data.vertices)
    V = np.array([v.co[:] for v in ob.data.vertices])
    pin = np.zeros(n)
    for i,v in enumerate(V):
        if v[2] > m["zN"]-0.068 and abs(v[0])<m["xS"]+0.01: pin[i]=1.0
    partv=np.zeros(n)
    partf=np.zeros(len(ob.data.polygons),int); ob.data.attributes["part"].data.foreach_get("value",partf)
    for p_,poly in zip(partf,ob.data.polygons):
        if p_ in (2,3):
            for vi in poly.vertices: pin[vi]=1.0
    kit.group(ob,"pin",1.0-pin)
    part=np.zeros(len(ob.data.polygons),int); ob.data.attributes["part"].data.foreach_get("value",part)
    sh=np.zeros(n)
    for p_,poly in zip(part,ob.data.polygons):
        for vi in poly.vertices:
            if p_==0: sh[vi]=max(sh[vi],1.0)
            elif p_==1: sh[vi]=max(sh[vi],0.6)
    for p_,poly in zip(part,ob.data.polygons):
        if p_ in (2,3):
            for vi in poly.vertices: sh[vi]=0.0
    kit.group(ob,"shrink",sh)
    kit.simulate(ob, frames=int(os.environ.get("SIM")), shrink="shrink", shrink_amount=float(os.environ.get("SHR","-0.07")), pin="pin", pin_stiff=1.0, bending=float(os.environ.get("BEND","0.8")), tension=20, compression=20, shear=15)
print("verts", len(ob.data.vertices), "faces", len(ob.data.polygons))
out = os.environ["OUT"]
kit.studio((1000,1000))
body.skin.data.materials.clear()
kit.assign(body.skin, kit.material("skin",(0.45,0.33,0.27)))
kit.assign(ob, kit.material("cloth",(0.8,0.8,0.82)))
ob.show_wire = True
for nm, eye in (("front",(0,-3.2,1.2)),("side",(3.2,0,1.2)),("q",(2.2,-2.4,1.5))):
    kit.shoot(f"{out}/toile_{nm}.png",eye,(0,0,1.2),lens=85)
