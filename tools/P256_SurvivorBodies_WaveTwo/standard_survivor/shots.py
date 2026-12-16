"""Pictures of a standard survivor (build.py's blend), standing as built. Blender, no window.

    blender -b --factory-startup --python-exit-code 1 --python tools/P256_SurvivorBodies_WaveTwo/standard_survivor/shots.py
            -- <sex>.blend <out prefix> <shot>...

A shot is level:view:frame[:wire]: level 0, 1 or 2 (the detail levels); view front, side, back, quarter or degrees
turned from the front (a turntable's frames: 000, 015, ...); frame
body (S063's: 1.95 m tall, centred 0.93 m up), head or neck; wire draws the mesh's edges over it.
One <prefix>_<level>_<view>_<frame>[_wire].png each, and a MARKS line (crown, chin) per shot for the sheets.
"""
import math
import sys

import bpy
import numpy as np
from mathutils import Vector

blend, out, *shots = sys.argv[sys.argv.index("--") + 1:]
bpy.ops.wm.open_mainfile(filepath=blend)
body = next(o for o in bpy.data.objects if o.type == "MESH" and o.modifiers and o.modifiers[0].type == "MULTIRES")
mod = body.modifiers[0]

scene = bpy.context.scene
scene.render.engine = "BLENDER_WORKBENCH"
shading = scene.display.shading
shading.light, shading.color_type = "STUDIO", "MATERIAL"
scene.world = scene.world or bpy.data.worlds.new("w")
scene.world.color = (0.012, 0.012, 0.012)
scene.display.render_aa = "16"
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
scene.collection.objects.link(cam)
scene.camera = cam
cam.data.type = "ORTHO"
ink = bpy.data.materials.new("wire")
ink.diffuse_color = (0.02, 0.02, 0.02, 1)

VIEWS = {"front": 0, "side": -90, "back": 180, "quarter": -40}


def surface(level):
    mod.levels = mod.render_levels = level
    bpy.context.view_layer.update()
    me = bpy.data.meshes.new_from_object(body.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    co = np.zeros(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get("co", co)
    return me, co.reshape(-1, 3)


wire = None
for shot in shots:
    level, view, frame, *extra = shot.split(":")
    me, co = surface(int(level))
    crown = co[:, 2].max()
    middle = co[(np.abs(co[:, 0]) < 0.008) & (co[:, 2] > crown - 0.30)]
    chin = middle[middle[:, 1] < middle[:, 1].min() + 0.05][:, 2].min()
    if wire:
        bpy.data.objects.remove(wire)
        wire = None
    if extra == ["wire"]:
        wire = bpy.data.objects.new("wire", me)
        scene.collection.objects.link(wire)
        w = wire.modifiers.new("wire", "WIREFRAME")
        w.thickness, w.use_replace, w.use_even_offset = 0.00035, True, False
        wire.data.materials.clear()
        wire.data.materials.append(ink)
    head = crown - chin
    height, z, rx, ry = {"body": (1.95, 0.93, 560, 1000), "head": (head * 1.45, crown - head * 0.55, 700, 700),
                         "neck": (head * 1.25, chin - head * 0.15, 700, 700)}[frame]
    a = math.radians(VIEWS[view] if view in VIEWS else -float(view))
    direction = Vector((math.sin(a), -math.cos(a), 0))
    y = 0.0 if frame == "body" else float(co[co[:, 2] > chin][:, 1].mean())
    cam.location = Vector((0, y, z)) + direction * 4
    cam.rotation_euler = (-direction).to_track_quat("-Z", "Y").to_euler()
    cam.data.ortho_scale = height * max(1.0, rx / ry)
    scene.render.resolution_x, scene.render.resolution_y = rx, ry
    scene.render.filepath = f"{out}_{shot.replace(':', '_')}.png"
    print("MARKS", shot, f"{crown:.4f} {chin:.4f} {z:.4f} {height:.4f}", flush=True)
    bpy.ops.render.render(write_still=True)
print("SHOTS done")
