"""Beanie look (Blender -b): the geo blend on the MetaHuman head (+ a hair proxy). Env: SEX, VIEWS, TAG, HAIR=1."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bmesh, bpy, numpy as np
from mathutils import Vector
import hkit
from hkit import WORK, G, material, shoot, studio, PLAIN

sex = os.environ.get("SEX", "F")
bpy.ops.wm.open_mainfile(filepath=PLAIN[sex])
head = max(bpy.data.objects, key=lambda o: len(o.data.vertices) if o.type == "MESH" else 0)
for o in bpy.data.objects:
    if o is not head and o.type == "MESH":
        o.hide_render = True
head.data.materials.clear()
head.data.materials.append(material("skinm", (0.55, 0.40, 0.33), 0.6))
with bpy.data.libraries.load(os.path.join(WORK, f"{G}_{sex}_geo.blend")) as (src, dst):
    dst.objects = ["garment"]
go = dst.objects[0]
bpy.context.scene.collection.objects.link(go)
meta = json.loads(go["meta"])
go.data.materials.clear()
go.data.materials.append(material("knit", (0.14, 0.14, 0.135), 0.95))
go.data.materials.append(material("rib", (0.11, 0.11, 0.105), 0.95))
studio((900, 1000))
bpy.context.scene.view_settings.view_transform = 'Standard'
bpy.context.scene.view_settings.exposure = -1.3
if os.environ.get("HAIR", "1") == "1":
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import hairproxy
    hairproxy.build(head, go, meta)
tag = os.environ.get("TAG", "b")
top = meta["head_top"]
cz = top - 0.08
V = {"front": ((0, -1.0, cz), (0, 0, cz), 85), "side": ((-1.0, -0.02, cz), (0, -0.02, cz), 85), "back": ((0, 1.0, cz), (0, 0, cz), 85),
     "q34": ((-0.7, -0.8, cz + 0.05), (0, -0.02, cz), 85), "q34b": ((0.7, -0.8, cz + 0.05), (0, -0.02, cz), 85), "top": ((0, -0.1, cz + 1.0), (0, -0.02, cz), 85),
     "backq": ((0.7, 0.8, cz + 0.05), (0, -0.02, cz), 85)}
for v in os.environ.get("VIEWS", "front,side").split(","):
    eye, tgt, lens = V[v]
    shoot(os.path.join(WORK, f"{tag}_{G}_{sex}_{v}.png"), eye, tgt, lens=lens)
print("DONE")
