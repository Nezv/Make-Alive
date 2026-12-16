"""Pictures of survivors posed as in the game (S063), inside Blender:
    blender -b --factory-startup --python tools/P256_SurvivorBodies_WaveOne/body_head/shots.py -- <survivor.blend> <anim folder> <out prefix> <shot>...

A shot is pose:view:frame, e.g. rest:side:neck or walk12:front:body. Poses: rest (as bound), stand, walk<n>, idle<n>, left (head turned
70), up and down (raised 40, lowered 30), tilt (30). Views: side, front, back, quarter. Frames: neck (close), bust, body.
One <prefix>_<pose>_<view>_<frame>.png each; the ortho height of a frame is printed for the sheets.
"""
import math
import os
import re
import sys

import bpy
import numpy as np
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pose  # noqa: E402

LEAN = {"neck_01": 11.5, "neck_02": 11.5, "head": 14.0}  # as build.py


def stand(survivor):
    """Standing as in the game: wave two is bound leaning back by LEAN, wave one as it stands."""
    turn, moved = pose.still()
    for bone, degrees in (LEAN if survivor else {}).items():
        a = math.radians(degrees)
        turn[bone] = np.array(((1, 0, 0), (0, math.cos(a), -math.sin(a)), (0, math.sin(a), math.cos(a))))
    return turn, moved

blend, anims, out, *shots = sys.argv[sys.argv.index("--") + 1:]
bpy.ops.wm.open_mainfile(filepath=blend)
rig = next(o for o in bpy.data.objects if o.type == "ARMATURE")
meshes = [o for o in bpy.data.objects if o.type == "MESH" and o.name.endswith(("_body", "_head"))]
meshes.sort(key=lambda o: o.name.endswith("_head"))
clips = {n: pose.animation(f"{anims}/{n}.fbx") for n in ("walk", "idle")}
man = pose.Posable(meshes, rig)
rig.hide_render = True
neck = man.joint["neck_01"][2]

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

VIEWS = {"front": 0, "side": -90, "back": 180, "quarter": -40}
FRAMES = {"neck": (0.36, neck + 0.045, 700, 700), "bust": (0.62, neck + 0.0, 700, 700),
          "body": (1.95, 0.93, 560, 1000)}
EXTRA = {"left": dict(yaw=70), "up": dict(pitch=-40), "down": dict(pitch=30), "tilt": dict(roll=30)}


def posed(name):
    m = re.match(r"(walk|idle)(\d+)$", name)
    if m:
        frames = clips[m[1]]
        return frames[int(m[2]) % len(frames)]
    if name == "rest":
        return pose.still()
    base = stand("ring" in meshes[0])
    return pose.look(base=base, **EXTRA[name]) if name in EXTRA else base


last = None
for shot in shots:
    name, view, frame = shot.split(":")
    if name != last:
        place = man.apply(posed(name))
        last = name
    height, z, w, h = FRAMES[frame]
    a = math.radians(VIEWS[view])
    direction = Vector((math.sin(a), -math.cos(a), 0))
    centre = Vector((0, place["neck_01"][1], z)) if frame != "body" else Vector((0, 0, z))
    cam.location = centre + direction * 4
    cam.rotation_euler = (-direction).to_track_quat("-Z", "Y").to_euler()
    cam.data.ortho_scale = height * max(1.0, w / h)
    scene.render.resolution_x, scene.render.resolution_y = w, h
    scene.render.filepath = f"{out}_{name}_{view}_{frame}.png"
    head = next(o for o in meshes if o.name.endswith("_head")).data
    co = np.array([v.co for v in head.vertices])
    crown = co[:, 2].max()
    middle = co[(np.abs(co[:, 0]) < 0.008) & (co[:, 2] > crown - 0.30)]
    chin = middle[middle[:, 1] < middle[:, 1].min() + 0.05][:, 2].min()
    n, h_j = place["neck_01"], place["head"]
    print("MARKS", name, view, frame, " ".join(f"{v:.4f}" for v in (crown, chin, n[1], n[2], h_j[1], h_j[2],
                                                                    centre.y, centre.z)))
    bpy.ops.render.render(write_still=True)
print("SHOTS done")
