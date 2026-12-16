"""Pictures of bodies and garments without a window (Blender, inside `blender -b`).

    shoot(objs, out_prefix, views=("front","side","back","three"), size=700, engine='BLENDER_EEVEE', focus=None)

`objs`: Blender objects to draw (everything else is hidden). `focus`: (centre xyz, height m) to frame, default the
bounding box of `objs`. Returns the list of written files.
"""
import math
import bpy
from mathutils import Vector

VIEWS = {
    "front": (0.0, 0.0), "side": (90.0, 0.0), "back": (180.0, 0.0), "three": (35.0, 8.0),
    "three_b": (145.0, 8.0), "top": (0.0, 80.0),
}


def _bbox(objs):
    pts = [o.matrix_world @ Vector(c) for o in objs for c in o.bound_box]
    lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    return lo, hi


def setup_scene(size=700, engine='BLENDER_EEVEE', bg=(0.18, 0.18, 0.2)):
    sc = bpy.context.scene
    sc.render.engine = engine
    sc.render.resolution_x = sc.render.resolution_y = size
    sc.render.image_settings.file_format = 'PNG'
    sc.render.film_transparent = False
    w = bpy.data.worlds.new("w") if not sc.world else sc.world
    sc.world = w
    w.use_nodes = True
    n = w.node_tree.nodes.get("Background")
    n.inputs[0].default_value = (*bg, 1)
    n.inputs[1].default_value = 0.8
    try:
        sc.view_settings.view_transform = 'Standard'
    except Exception:
        pass
    return sc


def color(obj, rgb, rough=0.7):
    m = bpy.data.materials.new("c_" + obj.name)
    m.use_nodes = True
    b = m.node_tree.nodes.get("Principled BSDF")
    b.inputs["Base Color"].default_value = (*rgb, 1)
    b.inputs["Roughness"].default_value = rough
    obj.data.materials.clear()
    obj.data.materials.append(m)
    for p in obj.data.polygons:
        p.use_smooth = True


def shoot(objs, out_prefix, views=("front", "side", "back", "three"), size=700, focus=None, engine='BLENDER_EEVEE',
          lights=True):
    sc = setup_scene(size, engine)
    for o in bpy.data.objects:
        if o.type in ('MESH', 'CURVE'):
            o.hide_render = o not in objs
    lo, hi = _bbox(objs)
    c = (lo + hi) / 2
    h = max(hi.z - lo.z, (hi.x - lo.x), 0.3) * 1.12
    if focus:
        c, h = Vector(focus[0]), focus[1]
    cam = bpy.data.objects.get("viewcam")
    if cam is None:
        cd = bpy.data.cameras.new("viewcam")
        cam = bpy.data.objects.new("viewcam", cd)
        sc.collection.objects.link(cam)
    cam.data.type = 'ORTHO'
    cam.data.ortho_scale = h
    sc.camera = cam
    if lights:
        for nm, rot, e in (("k", (50, 0, 30), 3.0), ("f", (70, 0, -60), 1.2), ("r", (60, 0, 160), 1.5)):
            L = bpy.data.objects.get("L" + nm)
            if L is None:
                ld = bpy.data.lights.new("L" + nm, 'SUN')
                L = bpy.data.objects.new("L" + nm, ld)
                sc.collection.objects.link(L)
            L.data.energy = e
            L.rotation_euler = [math.radians(a) for a in rot]
    files = []
    for v in views:
        az, el = VIEWS[v]
        d = 6.0
        a, e = math.radians(az), math.radians(el)
        # the body faces -Y: the front view looks from -Y toward +Y
        pos = c + Vector((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e))) * d
        cam.location = pos
        direction = c - pos
        cam.rotation_euler = direction.to_track_quat('-Z', 'Y').to_euler()
        cam.data.clip_end = 50
        sc.render.filepath = f"{out_prefix}_{v}.png"
        bpy.ops.render.render(write_still=True)
        files.append(sc.render.filepath)
    return files
