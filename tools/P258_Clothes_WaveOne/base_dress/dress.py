"""The Blender base woman (models/base/female_realistic.blend, as it is) wearing the wardrobe's clothes and hair.
Inside Blender, no window, run ON the base file:

    blender -b models/base/female_realistic.blend --factory-startup --python-exit-code 1 ^
        --python tools/P258_Clothes_WaveOne/base_dress/dress.py -- [upper=jacket] [bottom=leggings] [hair=long] [out=<folder>]
        [views=front,quarter,side,back] [bust=1]

What it does (nothing of the base is changed; the file is not saved):
1. the body without its head (level 1, cut across the neck) is the surface the garments are measured on;
2. S065's garment builder lofts the chosen upper and bottom on it, with the joints measured on THIS body (JOINTS);
3. the standard head (S069) is snapped onto the base's own head, and S066's hair is placed through it and laid
   over the body and the upper;
4. pictures: grey clay, the garments' own greys, the hair's colour.
"""
import importlib.util
import math
import os
import sys

import bpy
import bmesh
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
WARD = os.path.dirname(HERE)
ROOT = os.path.dirname(os.path.dirname(WARD))
HAIR = os.path.join(ROOT, "tools", "P155_Hair_WaveOne")
for p in (os.path.join(HAIR, "head"), os.path.join(HAIR, "S066"), os.path.join(WARD, "S065")):
    sys.path.insert(0, p)
import body as B  # noqa: E402  (S065's)
import hair  # noqa: E402
import head_standard as hs  # noqa: E402

spec = importlib.util.spec_from_file_location("s065_build", os.path.join(WARD, "S065", "build.py"))
s065 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(s065)

args = dict(a.split("=", 1) for a in sys.argv[sys.argv.index("--") + 1:]) if "--" in sys.argv else {}
UPPER, BOTTOM, HAIR = args.get("upper", "jacket"), args.get("bottom", "leggings"), args.get("hair", "long")
OUT = os.path.abspath(args.get("out", os.path.join(ROOT, "work", "gated", "S098", "dressed")))
VIEWS = args.get("views", "front,quarter,side,back").split(",")
BASE_HEAD = os.path.join(ROOT, "assets", "bodies", "female_face.blend")
CUT = 1.42                       # the neck is cut across here (the face file's neck starts at 1.339)

# The base's joints, measured on it (A pose, arms 22 degrees from vertical). Arm: shape.py's measure of this same
# file. Torso: the wardrobe's own proportions along crotch to neck, set on this body's crotch (0.76) and collar
# pit (1.35). Knee and ankle: the base's.
JOINTS = {
    "pelvis": (0, -0.01, 0.82), "spine_02": (0, -0.03, 0.958), "spine_04": (0, -0.03, 1.114),
    "spine_05": (0, -0.01, 1.239), "neck_01": (0, 0.0, 1.37),
    "upperarm": (0.165, 0.0, 1.31), "lowerarm": (0.240, 0.025, 1.075), "hand": (0.343, -0.027, 0.865),
    "calf": (0.07, -0.01, 0.455), "foot": (0.066, 0.004, 0.08),
}
B.rig_numbers = lambda sex="female": (JOINTS, (0.0, 0.0, 0.0))


def label_arms(self):
    """S065's version walls the trunk off from the arms only near the shoulder, which suits arms that hang against
    the body. This body's arms are held out: the wall is the trunk's own side at each height (its outline, found by
    slicing), and at the shoulders, where the arms and trunk are one outline, S065's shoulder line."""
    v, t = self.v, self.t
    zs = np.arange(0.5, self.top + 0.02, 0.01)
    ext = []
    for z in zs:
        loops = B.slice_loops(v, t, np.array((0, 0, z)), np.array((0.0, 0, 1)))
        mid = [l for l in loops if l[:, 0].min() < 0 < l[:, 0].max()]
        legs = [l for l in loops if abs(l[:, 0].mean()) < 0.25]          # below the crotch: the legs' own outlines
        ext.append(self.shoulder_x if mid and len(loops) <= len(mid)
                   else max(l[:, 0].max() for l in (mid or legs)) if (mid or legs) else 9.0)
    ext = np.array(ext)
    around = [[] for _ in v]
    for a, b, c in t:
        around[a] += (b, c)
        around[b] += (a, c)
        around[c] += (a, b)
    wall = np.abs(v[:, 0]) <= np.interp(v[:, 2], zs, ext) + 0.002
    arm = np.zeros(len(v), bool)
    for side in (1, -1):
        hand = self.j["hand"] * np.array((side, 1, 1))
        start = int(np.argmin(np.linalg.norm(v - hand, axis=1)))
        stack, arm[start] = [start], True
        while stack:
            a = stack.pop()
            for b in around[a]:
                if not arm[b] and not wall[b] and v[b, 0] * side > 0:
                    arm[b] = True
                    stack.append(b)
    self.is_arm = arm
    faces = arm[t].sum(axis=1)
    self.torso_t = t[faces < 2]
    self.arm_t = t[faces >= 2]
    self.torso = B.Surface(v, self.torso_t)
    self.arms = B.Surface(v, self.arm_t)
    print("ARMS: %d of %d points, %d of %d triangles" % (arm.sum(), len(v), len(self.arm_t), len(t)))


B.Body._label_arms = label_arms

base = bpy.data.objects["GEO-body_female_realistic"]
eyes = [o for o in bpy.data.objects if o.name.startswith("GEO-body_female_realistic.eye")]
mod = base.modifiers[0]


def evaluated(level):
    mod.levels = level
    bpy.context.view_layer.update()
    ev = base.evaluated_get(bpy.context.evaluated_depsgraph_get())
    return ev, ev.to_mesh()


def mesh_data(obj):
    me = obj.data
    me.calc_loop_triangles()
    m = np.array(obj.matrix_world)
    v = np.array([q.co for q in me.vertices], float) @ m[:3, :3].T + m[:3, 3]
    return v, np.array([tuple(t.vertices) for t in me.loop_triangles])


# ---- 1. the body without its head -------------------------------------------------------------------------------
ev, me = evaluated(1)
bm = bmesh.new()
bm.from_mesh(me)
bmesh.ops.bisect_plane(bm, geom=list(bm.verts) + list(bm.edges) + list(bm.faces), plane_co=(0, 0, CUT),
                       plane_no=(0, 0, 1), clear_outer=True)
bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
cut_me = bpy.data.meshes.new("body_nohead")
bm.to_mesh(cut_me)
bm.free()
ev.to_mesh_clear()
cut_obj = bpy.data.objects.new("body_nohead", cut_me)
bpy.context.scene.collection.objects.link(cut_obj)
os.makedirs(OUT, exist_ok=True)
os.makedirs(os.path.join(ROOT, "models", "wardrobe", "base"), exist_ok=True)
glb = os.path.join(ROOT, "models", "wardrobe", "base", "body_nohead.glb")
bpy.ops.object.select_all(action="DESELECT")
cut_obj.select_set(True)
bpy.context.view_layer.objects.active = cut_obj
bpy.ops.export_scene.gltf(filepath=glb, use_selection=True, export_format="GLB")
bpy.data.objects.remove(cut_obj)
B.BODY_GLB = glb

# ---- 2. the garments ----------------------------------------------------------------------------------------------
body = B.Body()
print("BODY top %.3f crotch %.3f knee %.3f ankle %.3f neck_rx %.3f" % (body.top, body.crotch, body.knee, body.ankle,
                                                                       body.neck_rx))
from bottoms import BOTTOMS  # noqa: E402  (S065's)
from uppers import UPPERS  # noqa: E402
# S065's own build() fits every upper over ALL five bottoms (the skirt, the cargo pockets...) so any pair works;
# here the one outfit is what is worn, so the upper is fitted over this bottom only.
bottom, cover = BOTTOMS[BOTTOM](body)
bottom.orient(body.whole)
upper = UPPERS[UPPER](body, [bottom])
upper[0].orient(body.whole)
made = {"bottom_" + BOTTOM: (bottom, cover), "upper_" + UPPER: upper}
cloth = {}
for name, (mesh, _) in made.items():
    cloth[name] = s065.to_object(mesh, name)
    print("GARMENT", name, mesh.triangles(), "triangles")
bpy.context.view_layer.update()

# ---- 3. the hair, through the head standard, on the base's own head ---------------------------------------------
std = hs.standard("female")
head0 = hs.load("female", "baseline", at=(0, 0, 0), path=BASE_HEAD)
ev, _ = evaluated(2)
tree = BVHTree.FromObject(ev, bpy.context.evaluated_depsgraph_get())
snapped = np.array([tree.find_nearest(Vector(p))[0] for p in head0.v], float)
moved = np.linalg.norm(snapped - head0.v, axis=1)
print("HEAD snapped: mean %.4f, 95%% %.4f, max %.4f m" % (moved.mean(), np.percentile(moved, 95), moved.max()))
head = hs.Head("female", snapped, head0.tris, np.eye(4), {n: s.patch for n, s in std.surfaces.items()})
for o in [head0.obj, *head0.eyes]:
    data = o.data
    bpy.data.objects.remove(o)
    if data.users == 0:
        bpy.data.meshes.remove(data)
bv, bt = body.v, body.t
obstacles = [(bv, bt, False)]
for name, obj in cloth.items():
    if name.startswith("upper_"):
        obstacles.append((*mesh_data(obj), True))
obstacle = hair.Obstacle(obstacles)
if HAIR == "flow":                  # grown on this head and let fall over this body (flow_hair.py)
    sys.path.insert(0, HERE)
    import flow_hair  # noqa: E402
    piece, placed = flow_hair.build(head, obstacle, seed=int(args.get("seed", 3)))
else:                               # S066's tables, built on the standard head and placed through it
    piece = hair.Builder().build(HAIR)
    placed = head.put(piece.bound)
points = obstacle.drape(piece, placed)
hair_obj = hair.make_object("hair_" + HAIR, piece, points)
print("HAIR", HAIR, piece.triangles, "triangles")

# ---- 4. pictures --------------------------------------------------------------------------------------------------
ev, _ = evaluated(2)
mod.render_levels = 2
skin = hair.material("clay_skin", (0.46, 0.38, 0.33), 0.62)
base.data.materials.clear()
base.data.materials.append(skin)
white = hair.material("eye_white", (0.55, 0.53, 0.5), 0.3)
iris = hair.material("eye_iris", (0.05, 0.04, 0.03), 0.3)
for eye in eyes:
    me2 = eye.data
    centre = sum((v.co for v in me2.vertices), Vector()) / len(me2.vertices)
    me2.materials.clear()
    me2.materials.append(white)
    me2.materials.append(iris)
    for p in me2.polygons:
        p.material_index = 1 if (p.center - centre).normalized().y < -0.88 else 0

sc = bpy.context.scene
world = bpy.data.worlds.new("w")
sc.world = world
world.use_nodes = True
world.node_tree.nodes["Background"].inputs[0].default_value = (0.215, 0.215, 0.22, 1)
for direction, energy in (((-0.55, -1, 0.8), 2.6), ((1, -0.35, 0.25), 0.9), ((0.5, 1, 0.55), 2.4),
                          ((-1, 0.5, 0.2), 0.8)):
    light = bpy.data.lights.new("s", "SUN")
    light.energy, light.angle = energy, 0.3
    o = bpy.data.objects.new("s", light)
    o.rotation_euler = Vector(direction).to_track_quat("Z", "Y").to_euler()
    sc.collection.objects.link(o)
camera = bpy.data.objects.new("c", bpy.data.cameras.new("c"))
sc.collection.objects.link(camera)
sc.camera = camera
camera.data.type = "ORTHO"
sc.render.engine = "CYCLES"
sc.cycles.samples = 24
sc.cycles.use_denoising = True
sc.view_settings.view_transform = "Standard"
try:
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = "OPTIX"
    prefs.get_devices()
    for device in prefs.devices:
        device.use = True
    sc.cycles.device = "GPU"
except Exception as error:
    print("CPU render:", error)

TURN = {"front": 0, "quarter": 35, "side": 90, "back": 180, "backq": 145}
FRAMES = {"full": (-0.03, 1.74, 1.00, 800), "bust": (1.00, 1.74, 0.72, 800), "head": (1.34, 1.72, 0.40, 640)}
frames = ["full"] + (["bust"] if args.get("bust") else []) + (["head"] if args.get("head") else [])
for frame in frames:
    z0, z1, wide, px = FRAMES[frame]
    for view in VIEWS:
        a = math.radians(TURN[view])
        camera.location = Vector((0, 0, (z0 + z1) / 2)) + Vector((math.sin(a), -math.cos(a), 0)) * 8
        camera.rotation_euler = (math.pi / 2, 0, a)
        camera.data.ortho_scale = max(wide, z1 - z0)
        sc.render.resolution_x, sc.render.resolution_y = px, int(px * (z1 - z0) / wide)
        sc.render.filepath = os.path.join(OUT, f"{frame}_{view}.png")
        bpy.ops.render.render(write_still=True)
print("DONE", OUT)
