"""Render a jacket stage blend with the inner layer for reference. Env: BLEND=<file> OBJ=<object name> VIEWS=front,q34 OUT=<prefix> [INNER=flannel,tee] [NOSKIN=1] [CAM=eye;target;lens]"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
import jkit
from jkit import *
sex = os.environ.get("SEX", "F")
res = tuple(int(x) for x in os.environ.get("RES", "800,900").split(","))
bpy.ops.wm.open_mainfile(filepath=os.environ["BLEND"])
studio(res)
ob = bpy.data.objects[os.environ.get("OBJ", "body")]
ob.data.materials.clear()
ob.data.materials.append(material("jk", (0.55, 0.50, 0.42), 0.8))
for o in list(bpy.data.objects):
    if o.name.endswith("_skin") and os.environ.get("NOSKIN"):
        bpy.data.objects.remove(o)
cols = {"flannel": (0.25, 0.30, 0.55), "tee": (0.8, 0.8, 0.8), "henley": (0.7, 0.3, 0.3), "jeans": (0.15, 0.2, 0.4)}
for nm in [x for x in os.environ.get("INNER", "").split(",") if x]:
    p = os.path.join(ROOT, "assets", "garments", "wave3", nm, f"{nm}_{sex}_master.blend") if nm != "jeans" else os.path.join(ROOT, "assets", "garments", "wave3", nm, f"{nm}_{sex}_master.blend")
    with bpy.data.libraries.load(p) as (s, d):
        d.objects = [o for o in s.objects if o.endswith("LOD0")]
    o = d.objects[0]
    o.parent = None
    bpy.context.collection.objects.link(o)
    o.data.materials.clear()
    o.data.materials.append(material("in_" + nm, cols[nm], 0.9))
if os.environ.get("CAM"):
    a, b, c = os.environ["CAM"].split(";")
    VIEWS["cam"] = (tuple(float(x) for x in a.split(",")), tuple(float(x) for x in b.split(",")), float(c))
for v in os.environ["VIEWS"].split(","):
    eye, tgt, lens = VIEWS[v]
    shoot(f'{os.path.abspath(os.environ["OUT"])}_{v}.png', eye, tgt, lens=lens)
