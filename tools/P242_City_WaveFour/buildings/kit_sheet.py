"""S008 pictures, in Blender without a window.

    blender -b --factory-startup --python tools/P242_City_WaveFour/buildings/kit_sheet.py -- [--only kit,facades] [--out DIR]

kit_sheet.png    every window and door family on a piece of wall, labelled
kit_windows.png  the window families, closer
kit_doors.png    the door families, closer
facades.png      the three fixtures with their openings on a plain wall
"""
import math
import shutil
import sys
import tempfile
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import openings as O  # noqa: E402
import stub  # noqa: E402

OUT = HERE.parents[2] / "work" / "gated" / "buildings" / "S008"
TMP = Path(tempfile.mkdtemp(prefix="s008_"))
BACK = (0.075, 0.075, 0.08)

KIT_SIZES = {                      # w, h of each family as the sheet shows it
    "sash_1x1": (1.05, 1.65), "sash_2x2": (1.0, 1.7), "casement": (1.25, 1.4), "arched": (1.1, 1.85),
    "segmental": (1.1, 1.7), "pivot": (1.6, 1.45), "ribbon": (2.8, 1.25), "curtain": (1.5, 3.15),
    "shuttered": (0.95, 1.5), "barred": (1.0, 1.2), "industrial_grid": (2.4, 2.0), "bathroom": (0.65, 0.65),
    "display": (2.2, 2.2), "vent_louvre": (0.75, 0.45),
    "panel_single": (1.3, 2.55), "panel_double": (1.8, 2.5), "shop_glazed": (1.35, 2.55), "service": (1.27, 2.3),
    "stoop": (1.75, 2.45), "recessed_steps": (2.2, 2.85), "portal": (1.8, 2.75), "lobby": (3.0, 2.9),
    "shopfront_transom": (3.4, 2.95), "roll_shutter": (2.6, 2.7), "garage": (2.75, 2.55), "french": (1.7, 2.45),
}
LABELS = {
    "sash_1x1": "sash 1 over 1", "sash_2x2": "sash 2 over 2", "casement": "casement", "arched": "arched",
    "segmental": "segmental lintel", "pivot": "pivot", "ribbon": "ribbon", "curtain": "curtain wall",
    "shuttered": "shuttered", "barred": "barred", "industrial_grid": "steel grid", "bathroom": "bathroom",
    "display": "shop display", "vent_louvre": "louvred vent",
    "panel_single": "panelled single", "panel_double": "panelled double", "shop_glazed": "glazed shop door",
    "service": "service door", "stoop": "house door, stoop", "recessed_steps": "recessed, steps",
    "portal": "recessed portal", "lobby": "lobby doors", "shopfront_transom": "shopfront, transom",
    "roll_shutter": "roll shutter, half", "garage": "garage", "french": "balcony French",
}


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    for engine in ("BLENDER_EEVEE", "BLENDER_EEVEE_NEXT", "BLENDER_WORKBENCH"):
        try:
            scene.render.engine = engine
            break
        except TypeError:
            continue
    if hasattr(scene, "eevee"):
        ee = scene.eevee
        for name, value in (("taa_render_samples", 48), ("use_shadows", True), ("use_raytracing", True),
                            ("use_fast_gi", True), ("fast_gi_method", "AMBIENT_OCCLUSION_ONLY"),
                            ("fast_gi_distance", 0.8), ("shadow_ray_count", 2), ("shadow_step_count", 8)):
            if hasattr(ee, name):
                try:
                    setattr(ee, name, value)
                except (TypeError, AttributeError):
                    pass
    scene.view_settings.view_transform = "Standard"
    scene.render.film_transparent = True
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    world = bpy.data.worlds.new("sky")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes["Background"]
    bg.inputs["Color"].default_value = (0.78, 0.82, 0.9, 1.0)
    bg.inputs["Strength"].default_value = 0.55
    sun = bpy.data.lights.new("sun", "SUN")
    sun.energy = 2.6
    sun.angle = math.radians(4)
    sun.color = (1.0, 0.95, 0.87)
    lamp = bpy.data.objects.new("sun", sun)
    scene.collection.objects.link(lamp)
    lamp.rotation_euler = Vector((-0.50, -0.62, 0.60)).to_track_quat("Z", "Y").to_euler()
    cam = bpy.data.cameras.new("cam")
    cam.type = "ORTHO"
    cam.clip_end = 600
    camera = bpy.data.objects.new("cam", cam)
    scene.collection.objects.link(camera)
    scene.camera = camera
    return scene


def clay():
    """The clay look; glass a shade darker so panes and glazing bars read."""
    for mat in bpy.data.materials:
        if mat.name == "glass":
            colour, rough = (0.17, 0.18, 0.19, 1.0), 0.25
        elif mat.name == "label":
            continue
        else:
            colour, rough = O.CLAY, 0.85
        bsdf = mat.node_tree.nodes.get("Principled BSDF")
        if bsdf:
            bsdf.inputs["Base Color"].default_value = colour
            bsdf.inputs["Roughness"].default_value = rough
        mat.diffuse_color = colour


def mesh_object(name, verts, faces, mat, collection):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    mesh.materials.append(O._material(mat))
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    collection.objects.link(obj)
    return obj


def wall_with_holes(name, length, z_top, thick, holes, collection, back_ends=None):
    """A wall along +x from 0 to length, outer face at y=0, with real holes (u0, u1, z0, z1)."""
    xs = sorted({0.0, length} | {round(v, 4) for h in holes for v in h[:2]})
    zs = sorted({0.0, z_top} | {round(v, 4) for h in holes for v in h[2:]})
    nx, nz = len(xs) - 1, len(zs) - 1

    def solid(i, j):
        if not (0 <= i < nx and 0 <= j < nz):
            return False
        cx, cz = (xs[i] + xs[i + 1]) / 2, (zs[j] + zs[j + 1]) / 2
        return not any(h[0] < cx < h[1] and h[2] < cz < h[3] for h in holes)

    verts, index, faces = [], {}, []

    def v(i, j, back):
        x = xs[i]
        if back and back_ends and i in (0, nx):
            x = back_ends[0] if i == 0 else back_ends[1]
        key = (i, j, back)
        if key not in index:
            index[key] = len(verts)
            verts.append((x, thick if back else 0.0, zs[j]))
        return index[key]

    for i in range(nx):
        for j in range(nz):
            if not solid(i, j):
                continue
            faces.append([v(i, j, 0), v(i + 1, j, 0), v(i + 1, j + 1, 0), v(i, j + 1, 0)])
            faces.append([v(i, j, 1), v(i, j + 1, 1), v(i + 1, j + 1, 1), v(i + 1, j, 1)])
            if not solid(i - 1, j) and not (back_ends and i == 0):
                faces.append([v(i, j, 0), v(i, j + 1, 0), v(i, j + 1, 1), v(i, j, 1)])
            if not solid(i + 1, j) and not (back_ends and i == nx - 1):
                faces.append([v(i + 1, j, 0), v(i + 1, j, 1), v(i + 1, j + 1, 1), v(i + 1, j + 1, 0)])
            if not solid(i, j - 1):
                faces.append([v(i, j, 0), v(i, j, 1), v(i + 1, j, 1), v(i + 1, j, 0)])
            if not solid(i, j + 1):
                faces.append([v(i, j + 1, 0), v(i + 1, j + 1, 0), v(i + 1, j + 1, 1), v(i, j + 1, 1)])
    return mesh_object(name, verts, faces, "wall", collection)


def box(name, x0, x1, y0, y1, z0, z1, mat, collection):
    verts = [(x, y, z) for z in (z0, z1) for y in (y0, y1) for x in (x0, x1)]
    faces = [[0, 2, 3, 1], [4, 5, 7, 6], [0, 1, 5, 4], [2, 6, 7, 3], [0, 4, 6, 2], [1, 3, 7, 5]]
    return mesh_object(name, verts, faces, mat, collection)


def aim(points, size, yaw, pitch, band=0.0):
    """Points the ortho camera so all points fit; band keeps a share of the height free at the bottom.
    Returns the width and height of the view in metres."""
    camera = bpy.context.scene.camera
    ya, pa = math.radians(yaw), math.radians(pitch)
    towards = Vector((math.sin(ya) * math.cos(pa), -math.cos(ya) * math.cos(pa), math.sin(pa)))
    quat = towards.to_track_quat("Z", "Y")
    right, up = quat @ Vector((1, 0, 0)), quat @ Vector((0, 1, 0))
    rs, us = [right.dot(p) for p in points], [up.dot(p) for p in points]
    width, height = max(rs) - min(rs), (max(us) - min(us)) / (1.0 - band)
    aspect = size[0] / size[1]
    view_w = max(width, height * aspect)
    view_h = view_w / aspect
    centre = Vector((0, 0, 0))
    for p in points:
        centre += Vector(p)
    centre /= len(points)
    centre += right * ((max(rs) + min(rs)) / 2 - right.dot(centre))
    wanted_up = (max(us) + min(us)) / 2 - band * view_h / 2
    centre += up * (wanted_up - up.dot(centre))
    camera.rotation_euler = quat.to_euler()
    camera.location = centre + towards * 150
    camera.data.ortho_scale = max(view_w, view_h)
    return view_w, view_h


def label(text, view_w, view_h, band):
    """A dark strip with the family's name, fixed to the camera."""
    scene = bpy.context.scene
    mat = bpy.data.materials.get("label")
    if mat is None:
        mat = bpy.data.materials.new("label")
        mat.use_nodes = True
        nodes = mat.node_tree.nodes
        nodes.clear()
        out = nodes.new("ShaderNodeOutputMaterial")
        emit = nodes.new("ShaderNodeEmission")
        emit.inputs["Color"].default_value = (0.9, 0.9, 0.9, 1)
        mat.node_tree.links.new(emit.outputs[0], out.inputs[0])
    dark = bpy.data.materials.new("label")
    dark.use_nodes = True
    nodes = dark.node_tree.nodes
    nodes.clear()
    out = nodes.new("ShaderNodeOutputMaterial")
    emit = nodes.new("ShaderNodeEmission")
    emit.inputs["Color"].default_value = (0.012, 0.012, 0.014, 1)
    dark.node_tree.links.new(emit.outputs[0], out.inputs[0])

    strip_h = band * view_h
    y = -view_h / 2 + strip_h / 2
    verts = [(-view_w, y - strip_h / 2, 0), (view_w, y - strip_h / 2, 0),
             (view_w, y + strip_h / 2, 0), (-view_w, y + strip_h / 2, 0)]
    mesh = bpy.data.meshes.new("strip")
    mesh.from_pydata(verts, [], [[0, 1, 2, 3]])
    mesh.materials.append(dark)
    strip = bpy.data.objects.new("strip", mesh)
    curve = bpy.data.curves.new("name", "FONT")
    curve.body = text
    curve.align_x, curve.align_y = "CENTER", "CENTER"
    curve.size = min(strip_h * 0.62, view_w * 0.92 / max(1, len(text)) / 0.52)
    curve.materials.append(mat)
    words = bpy.data.objects.new("name", curve)
    for obj, z, off in ((strip, -2.01, 0.0), (words, -2.0, y)):
        scene.collection.objects.link(obj)
        obj.parent = scene.camera
        obj.location = (0, off, z)
        obj.visible_shadow = False


def render(path, size):
    scene = bpy.context.scene
    scene.render.resolution_x, scene.render.resolution_y = size
    scene.render.resolution_percentage = 100
    scene.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)


def compose(path, size, tiles):
    """tiles: (png, x, y from the top-left). Writes one picture."""
    width, height = size
    canvas = np.zeros((height, width, 4), dtype=np.float32)
    canvas[..., :3] = BACK
    canvas[..., 3] = 1.0
    for png, x, y in tiles:
        image = bpy.data.images.load(str(png))
        w, h = image.size
        pixels = np.empty(w * h * 4, dtype=np.float32)
        image.pixels.foreach_get(pixels)
        pixels = pixels.reshape(h, w, 4)[::-1]
        alpha = pixels[..., 3:4]
        region = canvas[y:y + h, x:x + w, :3]
        canvas[y:y + h, x:x + w, :3] = pixels[..., :3] * alpha + region * (1 - alpha)
        bpy.data.images.remove(image)
    out = bpy.data.images.new("sheet", width, height, alpha=True)
    out.pixels.foreach_set(np.ascontiguousarray(canvas[::-1]).ravel())
    out.filepath_raw = str(path)
    out.file_format = "PNG"
    out.save()
    print("wrote", path)


def kit_tile(family, size, path, number):
    reset()
    scene = bpy.context.scene
    w, h = KIT_SIZES[family]
    sill = O.FAMILIES[family].get("sill", 0.0)
    if family == "curtain":
        sill = 0.05
    side, below, above = O.trim_of(family, w, sill)
    wall_t = 0.35
    margin = 3.0
    length = w + 2 * margin
    spec = {"id": "kit", "seed": 1, "footprint": [[0, 0], [length, 0], [length, 6], [0, 6]], "wall_t": wall_t,
            "ground_h": 6.0, "floor_h": 3.0, "floors": 1}
    opening = {"id": family, "kind": O.kind_of(family), "edge": 0, "floor": 0, "u": margin, "sill": sill,
               "w": w, "h": h, "style": family, "variant": 1 if family in ("casement", "pivot") else 0}
    wall_with_holes("wall", length, 6.0, wall_t, [(margin, margin + w, sill, sill + h)], scene.collection)
    box("pavement", -6, length + 6, -9.0, 0.0, -0.12, 0.0, "ground", scene.collection)
    box("floor", 0, length, 0.0, 4.0, -0.12, 0.0, "floor", scene.collection)
    box("back", 0, length, 4.0, 4.2, 0.0, 6.0, "interior_wall", scene.collection)
    O.build_opening(opening, spec, scene.collection)
    clay()
    low = 0.0 if family in O.DOORS else sill - below - 0.22
    high = sill + h + above + 0.2
    x0, x1 = margin - side - 0.22, margin + w + side + 0.22
    front = -0.6 if family in O.DOORS else -0.1
    points = [(x, y, z) for x in (x0, x1) for y in (front, 0.0) for z in (low, high)]
    band = 0.09
    view_w, view_h = aim(points, size, yaw=24, pitch=11, band=band)
    label(f"{number}  {LABELS[family]}", view_w, view_h, band)
    render(path, size)


def sheet(name, families, columns, tile):
    rows = math.ceil(len(families) / columns)
    tiles = []
    numbers = {f: i + 1 for i, f in enumerate(list(O.WINDOWS) + list(O.DOORS))}
    for i, family in enumerate(families):
        png = TMP / f"{name}_{family}.png"
        kit_tile(family, (tile[0] - 4, tile[1] - 4), png, numbers[family])
        tiles.append((png, i % columns * tile[0] + 2, i // columns * tile[1] + 2))
    reset()
    compose(OUT / f"{name}.png", (columns * tile[0], rows * tile[1]), tiles)


def inner_ring(spec):
    """The footprint offset inwards by the wall's thickness, point for point."""
    pts, t = spec["footprint"], spec["wall_t"]
    out = []
    for i in range(len(pts)):
        _, d0, n0, _ = O.edge_frame(spec, i - 1 if i else len(pts) - 1)
        a, d1, n1, _ = O.edge_frame(spec, i)
        denom = 1.0 + n0[0] * n1[0] + n0[1] * n1[1]
        out.append((a[0] + (n0[0] + n1[0]) * t / denom, a[1] + (n0[1] + n1[1]) * t / denom))
    return out


def plain_building(spec, collection):
    found = O.plan_openings(spec)
    top = O.floor_base(spec, spec["floors"] - 1) + spec["floor_h" if spec["floors"] > 1 else "ground_h"]
    ring = inner_ring(spec)
    for e in range(len(spec["footprint"])):
        a, d, n, length = O.edge_frame(spec, e)
        holes = []
        for o in found:
            if o["edge"] == e:
                z = O.floor_base(spec, o["floor"]) + o["sill"]
                holes.append((o["u"], o["u"] + o["w"], z, z + o["h"]))
        ends = []
        for k, q in ((e, ring[e]), (e + 1, ring[(e + 1) % len(ring)])):
            ends.append((q[0] - a[0]) * d[0] + (q[1] - a[1]) * d[1])
        wall = wall_with_holes(f"{spec['id']}_wall{e}", length, top, spec["wall_t"], holes, collection,
                               back_ends=ends)
        wall.location = (a[0], a[1], 0.0)
        wall.rotation_euler = (0, 0, math.atan2(d[1], d[0]))
    for k in range(spec["floors"] + 1):          # floor slabs and the roof, so no daylight shows through
        z = top if k == spec["floors"] else O.floor_base(spec, k)
        n = len(ring)
        verts = [(x, y, z - 0.2) for x, y in ring] + [(x, y, z) for x, y in ring]
        faces = [list(range(n - 1, -1, -1)), list(range(n, 2 * n))]
        faces += [[i, (i + 1) % n, (i + 1) % n + n, i + n] for i in range(n)]
        mesh_object(f"{spec['id']}_slab{k}", verts, faces, "floor", collection)
    core = spec["core"]
    box(f"{spec['id']}_core", core["x"], core["x"] + core["w"], core["y"], core["y"] + core["d"], 0, top - 0.21,
        "interior_wall", collection)
    for o in found:
        O.build_opening(o, spec, collection)
    return found, top


def facade_tile(spec, size, path):
    reset()
    scene = bpy.context.scene
    found, top = plain_building(spec, scene.collection)
    lot = spec["lot"]
    box("ground", -1.0, lot["w"] + 1.0, -0.5, lot["d"] + 1.0, -0.3, -0.001, "ground", scene.collection)
    clay()
    pts = spec["footprint"]
    points = [(x, y, z) for x, y in pts for z in (-0.1, top + 0.3)]
    band = 0.045
    view_w, view_h = aim([(p[0], p[1], p[2]) for p in points], size, yaw=33, pitch=13, band=band)
    scene.camera.data.ortho_scale *= 1.05
    names = {"fx_small": "house, suburb, size 1", "fx_walkup": "shops and flats, old town, size 3",
             "fx_tower": "office tower, centre, size 5"}
    label(f"{names.get(spec['id'], spec['id'])}  ({len(found)} openings)", view_w * 1.05, view_h * 1.05, band)
    render(path, size)


def facades():
    by_id = {s["id"]: s for s in stub.fixtures()}
    layout = [("fx_small", (900, 460), (0, 0)), ("fx_walkup", (900, 740), (0, 460)),
              ("fx_tower", (700, 1200), (900, 0))]
    tiles = []
    for name, size, (x, y) in layout:
        png = TMP / f"{name}.png"
        facade_tile(by_id[name], (size[0] - 4, size[1] - 4), png)
        tiles.append((png, x + 2, y + 2))
    reset()
    compose(OUT / "facades.png", (1600, 1200), tiles)


def main():
    global OUT
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    only = {"kit", "facades"}
    if "--only" in argv:
        only = set(argv[argv.index("--only") + 1].split(","))
    if "--out" in argv:
        OUT = Path(argv[argv.index("--out") + 1]).resolve()
    OUT.mkdir(parents=True, exist_ok=True)
    windows, doors = list(O.WINDOWS), list(O.DOORS)
    if "kit" in only:
        sheet("kit_sheet", windows + doors, 7, (228, 300))
    if "kit" in only or "close" in only:
        sheet("kit_windows", windows, 5, (320, 400))
        sheet("kit_doors", doors, 4, (400, 400))
    if "facades" in only:
        facades()
    shutil.rmtree(TMP, ignore_errors=True)       # the single tiles


if __name__ == "__main__":
    main()
