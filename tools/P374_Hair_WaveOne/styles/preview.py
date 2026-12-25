"""Blender -b -P preview.py -- <views> <tone> <head.npz> <groom.npz> <out.jpg> [<head> <groom> <out> ...]: a quick look while a style is being made
(Cycles, our own check; pictures for people come from Unreal)."""
import math
import sys

import bpy
import numpy as np

a = sys.argv[sys.argv.index("--") + 1:]
if len(a) > 5:                                                    # each groom from a clean scene, in this one Blender
    here = open(__file__).read()
    argv = sys.argv[:]
    for i in range(2, len(a), 3):
        sys.argv = argv[:argv.index("--") + 1] + a[:2] + a[i:i + 3]
        exec(compile(here, __file__, "exec"), {"__name__": "job", "__file__": __file__})
    sys.exit()
views, tone = a[0].split(","), float(a[1])
head, groom, out = a[2:5]
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
d = np.load(head)


def mesh(name, v, t, col, rough):
    m = bpy.data.meshes.new(name)
    m.from_pydata(v.tolist(), [], t.tolist())
    m.shade_smooth()
    o = bpy.data.objects.new(name, m)
    sc.collection.objects.link(o)
    k = bpy.data.materials.new(name)
    k.use_nodes = True
    b = k.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*col, 1)
    b.inputs["Roughness"].default_value = rough
    m.materials.append(k)


main = np.bincount(d["mat"]).argmax()
mesh("head", d["v"], d["t"][d["mat"] == main], (.55, .36, .27), .5)
if "body_v" in d:
    mesh("body", d["body_v"], d["body_t"], (.3, .3, .31), .8)
g = np.load(groom)
drawn = g["guide"] == 0
n = g["counts"][drawn]
P = int(n.sum())                                                  # the guides stand last
c = bpy.data.hair_curves.new("hair")
c.add_curves(n.tolist())
c.attributes["position"].data.foreach_set("vector", g["points"][:P].ravel())
r = c.attributes.get("radius") or c.attributes.new("radius", "FLOAT", "POINT")
r.data.foreach_set("value", (g["width"][:P] / 200).astype(np.float32))
o = bpy.data.objects.new("hair", c)
sc.collection.objects.link(o)
k = bpy.data.materials.new("hair")
k.use_nodes = True
t = k.node_tree
t.nodes.clear()
h = t.nodes.new("ShaderNodeBsdfHairPrincipled")
h.parametrization = "MELANIN"
h.inputs["Melanin"].default_value = tone
h.inputs["Melanin Redness"].default_value = .45
h.inputs["Roughness"].default_value = .28
h.inputs["Radial Roughness"].default_value = .4
h.inputs["Random Color"].default_value = .2
t.links.new(h.outputs[0], t.nodes.new("ShaderNodeOutputMaterial").inputs[0])
c.materials.append(k)

top = d["v"][d["t"][d["mat"] == main].ravel(), 2].max()
skull = d["v"][d["v"][:, 2] > top - .09][:, 1]
mid = np.array([0, (skull.min() + skull.max()) / 2, top - .125 - (.06 if n.size and g["points"][:P, 2].min() < top - .3 else 0)])
w = bpy.data.worlds.new("w")
sc.world = w
w.use_nodes = True
w.node_tree.nodes["Background"].inputs[0].default_value = (.32, .34, .37, 1)
for e, s, col, loc in ((14, .25, (1, .96, .9), (-.7, -1.0, .8)), (16, .3, (.85, .92, 1), (.9, .7, .7)), (4, .5, (1, 1, 1), (.9, -.9, .1))):
    l = bpy.data.lights.new("l", "AREA")
    l.energy, l.size, l.color = e, s, col
    q = bpy.data.objects.new("l", l)
    q.location = mid + np.array(loc)
    sc.collection.objects.link(q)
    v = -np.array(loc)
    q.rotation_euler = (math.acos(v[2] / np.linalg.norm(v)) - math.pi, 0, math.atan2(v[1], v[0]) - math.pi / 2)
    q.rotation_euler = __import__("mathutils").Vector(v).to_track_quat("-Z", "Y").to_euler()
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
sc.collection.objects.link(cam)
sc.camera = cam
cam.data.lens = 85
sc.render.engine = "CYCLES"
sc.cycles.samples = 48
sc.cycles.use_denoising = False
sc.cycles.max_bounces = 12
sc.cycles.transparent_max_bounces = 8
sc.cycles_curves.shape = "RIBBONS"
pr = bpy.context.preferences.addons["cycles"].preferences
for kind in ("OPTIX", "CUDA"):
    try:
        pr.compute_device_type = kind
        pr.get_devices()
        for x in pr.devices:
            x.use = x.type == kind
        sc.cycles.device = "GPU"
        break
    except Exception as e:
        print(e)
sc.view_settings.view_transform = "AgX"
W, H = (620, 700)
sc.render.resolution_x, sc.render.resolution_y = W, H
AZ = {"front": 0, "quarter": -38, "side": 90, "back": 180, "right": -90, "left3": 38, "top": 0, "close": -30}
from pathlib import Path
from mathutils import Vector
tiles = []
for v in views:
    az = math.radians(AZ[v])
    dist, look = (1.25 if g["points"][:P, 2].min() < top - .3 else .95), mid.copy()
    if v == "close":
        dist, look = .62, mid + np.array([0, 0, .06])
    loc = look + dist * np.array([math.sin(az), -math.cos(az), .08 if v != "top" else 1.6])
    cam.location = loc
    cam.rotation_euler = Vector(look - loc).to_track_quat("-Z", "Y").to_euler()
    f = f"{out}.{v}.png"
    sc.render.filepath = f
    bpy.ops.render.render(write_still=True)
    im = bpy.data.images.load(f)
    px = np.empty(W * H * 4, np.float32)
    im.pixels.foreach_get(px)
    tiles.append(px.reshape(H, W, 4)[::-1, :, :3])
    Path(f).unlink()
from PIL import Image
Image.fromarray((np.clip(np.hstack(tiles), 0, 1) * 255).astype(np.uint8)).save(out, quality=90)
print("PICTURE", out)
