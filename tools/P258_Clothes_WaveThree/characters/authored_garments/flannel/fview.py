"""Render named views of a .blend: BLEND=<file> VIEWS=front,side OUT=<prefix> [BODY=1] [RES=800,900] [CAM=eye;target;lens]"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
import pkit
from pkit import *
res = tuple(int(x) for x in os.environ.get("RES", "800,900").split(","))
bpy.ops.wm.open_mainfile(filepath=os.environ["BLEND"])
for o in list(bpy.data.objects):
    if o.name.endswith("_skin") and not os.environ.get("BODY"):
        bpy.data.objects.remove(o)
studio(res)
cloth = material("cloth", (0.62, 0.64, 0.68), 0.7)
for o in bpy.data.objects:
    if o.type == "MESH" and not o.name.startswith("body"):
        if len(o.data.materials) == 0:
            o.data.materials.append(cloth)
        if o.name.endswith("_LOD1") or o.name.endswith("_LOD2") or o.name.endswith("_LOD3"):
            o.hide_render = True
if os.environ.get("CAM"):
    a, b, c = os.environ["CAM"].split(";")
    VIEWS["cam"] = (tuple(float(x) for x in a.split(",")), tuple(float(x) for x in b.split(",")), float(c))
for v in os.environ["VIEWS"].split(","):
    eye, tgt, lens = VIEWS[v]
    shoot(f'{os.path.abspath(os.environ["OUT"])}_{v}.png', eye, tgt, lens=lens)
