import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kit, bpy, numpy as np, json
sex = os.environ.get("SEX","F"); OUT=os.environ["OUT"]; name=os.environ.get("NAME","polo"); stage=os.environ.get("STAGE","fin")
bpy.ops.wm.open_mainfile(filepath=f"{OUT}/{name}_{sex}_{stage}.blend")
body = kit.Body(sex, reopen=False)
ob = bpy.data.objects[name]
kit.studio((1000,1000))
kit.assign(body.skin, kit.material("skin",(0.45,0.33,0.27)))
mats = [kit.material("c0",(0.82,0.82,0.84),0.9)]
kit.assign(ob, mats[0])
ob.data.polygons.foreach_set("use_smooth",[True]*len(ob.data.polygons))
views = json.loads(os.environ.get("VIEWS",'{"front":[[0,-3.2,1.2],[0,0,1.2],85],"q":[[2.2,-2.4,1.5],[0,0,1.2],85]}'))
for nm,(eye,tgt,lens) in views.items():
    kit.shoot(f"{OUT}/v_{name}_{sex}_{nm}.png", eye, tgt, lens=lens, res=(1000,1000))
