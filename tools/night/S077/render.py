"""Pictures of the S077 rifles inside Blender, without a window.

    blender -b --factory-startup --python tools/night/S077/render.py -- stills [--only ak47]
    blender -b --factory-startup --python tools/night/S077/render.py -- turn

Into renders/night/S077/. stills: per gun old (wave one, built from tools/guns/ with its own materials) and new
(the exported .glb) from the side and three-quarter front, the light copy, the magazine out and action back, and
the view down the sights. turn: the turntable's frames, the three new guns."""
import math
import sys
from pathlib import Path

import bpy
from mathutils import Matrix, Vector

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE))
sys.path.insert(1, str(ROOT / "tools" / "guns"))
import ar_models  # noqa: E402
import build  # noqa: E402  (this folder's: first on the path)

OUT = ROOT / "renders" / "night" / "S077"
MODELS = ROOT / "models" / "night" / "S077"
FRAMES = 36
# how the game moves them (game/guns/guns.gd TUNING and gun_model.gd's defaults), game axes
MAG_OUT = {"type95": (0, -0.3, 0.04), "ak47": (0, -0.3, -0.06), "asval": (0, -0.28, -0.04)}
TRAVEL = {"type95": 0.07, "ak47": 0.08, "asval": 0.07}


def old_gun(name):
    """Wave one, as it was rendered for its own sheet."""
    import importlib.util

    def load(mod):
        spec = importlib.util.spec_from_file_location("w1_" + mod, ROOT / "tools" / "guns" / f"{mod}.py")
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
        return m

    kit, mats, models = load("kit"), load("materials"), load("models")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    g = dict(zip(models.NAMES, models.BUILDERS))[name]()
    objs = kit.build(g, bpy.context.scene.collection, mats.make())
    for o in objs:
        if o.type == "MESH":
            col = o.data.color_attributes
            col.active_color = col["Col"]
            col.render_color_index = col.active_color_index
    return objs


def new_gun(path, keep=False):
    """A .glb as exported, wearing the flat slot materials."""
    if not keep:
        bpy.ops.wm.read_factory_settings(use_empty=True)
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(path))
    objs = [o for o in bpy.data.objects if o not in before]
    mats = build.materials()
    for o in objs:
        if o.type != "MESH":
            continue
        for i, m in enumerate(o.data.materials):
            o.data.materials[i] = mats[m.name.split(".")[0]]
        if o.data.color_attributes:
            name = o.data.color_attributes[0].name
            for m in o.data.materials:
                for n in m.node_tree.nodes:
                    if n.bl_idname == "ShaderNodeVertexColor":
                        n.layer_name = name
    return objs


def bounds(objs):
    bpy.context.view_layer.update()
    pts = [o.matrix_world @ v.co for o in objs if o.type == "MESH" for v in o.data.vertices]
    return (Vector([min(p[i] for p in pts) for i in range(3)]), Vector([max(p[i] for p in pts) for i in range(3)]))


def look(o, target):
    o.rotation_euler = (target - o.location).to_track_quat("-Z", "Y").to_euler()


def light(kind, loc, energy, size, target, spec=1.0):
    d = bpy.data.lights.new("l", kind)
    d.energy = energy
    d.specular_factor = spec
    if kind == "AREA":
        d.size = size
    o = bpy.data.objects.new("l", d)
    o.location = loc
    bpy.context.scene.collection.objects.link(o)
    look(o, target)
    return o


def studio(floor_z, c, floor=True):
    sc = bpy.context.scene
    w = bpy.data.worlds.new("w")
    sc.world = w
    w.use_nodes = True
    bg = w.node_tree.nodes["Background"]
    bg.inputs["Color"].default_value = (0.2, 0.205, 0.215, 1)
    bg.inputs["Strength"].default_value = 1.0
    if floor:
        bpy.ops.mesh.primitive_plane_add(size=40, location=(0, 0, floor_z))
        m = bpy.data.materials.new("backdrop")
        m.use_nodes = True
        b = m.node_tree.nodes["Principled BSDF"]
        b.inputs["Base Color"].default_value = (0.16, 0.162, 0.168, 1)
        b.inputs["Roughness"].default_value = 0.92
        bpy.context.object.data.materials.append(m)
    light("AREA", c + Vector((0.7, 0.5, 1.0)), 20, 0.6, c)
    light("AREA", c + Vector((-0.5, -0.8, 0.7)), 22, 0.4, c)
    light("AREA", c + Vector((1.2, -0.7, 0.1)), 7, 1.4, c, 0.15)
    light("SUN", c + Vector((0, 0, 2)), 0.9, 0, c + Vector((-0.5, 0.2, -1.0))).data.angle = math.radians(6)
    sc.render.engine = "BLENDER_EEVEE"
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = "AgX - Medium High Contrast"
    sc.eevee.taa_render_samples = 48
    if hasattr(sc.eevee, "use_raytracing"):
        sc.eevee.use_raytracing = True


def camera(loc, target, lens=85.0):
    d = bpy.data.cameras.new("cam")
    d.lens = lens
    d.clip_start = 0.01
    o = bpy.data.objects.new("cam", d)
    o.location = loc
    bpy.context.scene.collection.objects.link(o)
    look(o, target)
    bpy.context.scene.camera = o
    return o


def render(path, w, h):
    sc = bpy.context.scene
    sc.render.resolution_x, sc.render.resolution_y = w, h
    sc.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)


def frame(c, span, yaw, pitch, lens=85.0):
    """A camera on the gun's right, turned towards the muzzle by yaw, raised by pitch; span: width to fit."""
    d = span * 0.53 / math.tan(math.atan(18.0 / lens))
    v = Vector((math.cos(yaw) * math.cos(pitch), math.sin(yaw) * math.cos(pitch), math.sin(pitch)))
    return camera(c + v * d, c, lens)


def two_views(objs, stem, span):
    lo, hi = bounds(objs)
    c = (lo + hi) / 2
    studio(lo.z - 0.003, c)
    for suffix, yaw, pitch in (("side", 0.0, 4.0), ("34", 40.0, 18.0)):
        cam = frame(c, span, math.radians(yaw), math.radians(pitch))
        render(OUT / f"{stem}_{suffix}.png", 960, 480)
        bpy.data.objects.remove(cam)


def stills(only):
    for name in ar_models.NAMES:
        if only and name not in only:
            continue
        # one span for old and new, so the change of length shows
        span = max(1.06 if name == "ak47" else 0.0, ar_models.LENGTHS[name] + 0.06)
        two_views(old_gun(name), f"{name}_old", span)
        two_views(new_gun(MODELS / f"{name}.glb"), f"{name}_new", span)
        # the light copy
        objs = new_gun(MODELS / f"{name}_light.glb")
        lo, hi = bounds(objs)
        c = (lo + hi) / 2
        studio(lo.z - 0.003, c)
        frame(c, span, math.radians(40), math.radians(18))
        render(OUT / f"{name}_light.png", 960, 480)
        # taken apart: magazine out (partway) and action back, seen from the right and above
        objs = new_gun(MODELS / f"{name}.glb")
        for o in objs:
            base = o.name.split(".")[0]
            if base == "mag":
                x, y, z = MAG_OUT[name]
                o.location += Vector((x, -z, y)) * 0.4
            elif base == "action":
                o.location += Vector((0, -TRAVEL[name], 0))
        lo, hi = bounds(objs)
        c = (lo + hi) / 2
        studio(lo.z - 0.003, c)
        frame(c, max(span, (hi.z - lo.z) * 2.5), math.radians(24), math.radians(22))
        render(OUT / f"{name}_apart.png", 960, 480)
        # down the sights: the eye on the sight line behind the rear sight
        objs = new_gun(MODELS / f"{name}.glb")
        at = {o.name.split(".")[0]: o.matrix_world.translation.copy() for o in objs if o.type == "EMPTY"}
        eye = at["sight"] + Vector((0, -0.22, 0))
        studio(-1.0, at["sight"], floor=False)
        camera(eye, eye + Vector((0, 1, 0)), 70)
        render(OUT / f"{name}_sights.png", 480, 360)
        print(f"rendered {name}", flush=True)


def turn():
    """The three new guns one above another, each turning about its own upright axis."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    pivots = []
    for k, name in enumerate(("ak47", "type95", "asval")):
        objs = new_gun(MODELS / f"{name}.glb", keep=True)
        lo, hi = bounds(objs)
        c = (lo + hi) / 2
        p = bpy.data.objects.new("pivot", None)
        bpy.context.scene.collection.objects.link(p)
        p.location = Vector((0, 0, (1 - k) * 0.37))
        for o in objs:
            if o.parent is None:
                o.parent = p
                o.matrix_parent_inverse = Matrix.Translation(-c)
        pivots.append(p)
    c = Vector((0, 0, 0))
    studio(-0.62, c)
    d = 1.20 * 0.53 / math.tan(math.atan(18.0 / 85.0))
    camera(Vector((math.cos(math.radians(12)) * d, 0, math.sin(math.radians(12)) * d)), c, 85)
    bpy.context.scene.eevee.taa_render_samples = 24
    for f in range(FRAMES):
        for p in pivots:
            p.rotation_euler = (0, 0, 2 * math.pi * f / FRAMES)
        render(OUT / "turn" / f"{f:03d}.png", 720, 660)
    print("rendered turntable", flush=True)


def main():
    a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    (OUT / "turn").mkdir(parents=True, exist_ok=True)
    if a and a[0] == "turn":
        turn()
    else:
        stills(a[a.index("--only") + 1].split(",") if "--only" in a else None)


if __name__ == "__main__":
    main()
