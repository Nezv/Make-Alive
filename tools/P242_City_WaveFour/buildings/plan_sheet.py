"""The S007 sheets: 30 lots on five streets, from above and as plain boxes. Blender, no window, Workbench.

    blender -b --factory-startup --python-exit-code 1 --python tools/P242_City_WaveFour/buildings/plan_sheet.py -- [--seed 535] [--out DIR]

Writes plan_sheet.png (top down: lot, footprint, core, street edges, labels) and massing.png (the same
streets as extruded footprints, three-quarter view) to work/gated/buildings/S007/.
"""
import argparse
import math
import sys
from pathlib import Path

import bpy
from mathutils import Euler, Vector

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import spec as S  # noqa: E402

# Six lots per street, chosen so every use and every size shows.
STREETS = {
    "centre": (("mixed", 3), ("commercial", 5), ("commercial", 4), ("mixed", 2), ("residential", 5), ("commercial", 3)),
    "modern": (("residential", 4), ("mixed", 4), ("residential", 3), ("commercial", 5), ("residential", 2), ("mixed", 4)),
    "industrial": (("commercial", 2), ("commercial", 1), ("mixed", 3), ("commercial", 3), ("residential", 4), ("commercial", 2)),
    "old_town": (("mixed", 3), ("residential", 2), ("mixed", 3), ("commercial", 3), ("mixed", 1), ("residential", 4)),
    "suburb": (("residential", 1), ("residential", 2), ("residential", 1), ("mixed", 2), ("residential", 1), ("commercial", 1)),
}
ROWS = (("old_town", "suburb"), ("industrial",), ("modern",), ("centre",))  # front row first
SIDE_ROAD = 7.0
FRONT_ROAD = 11.0
BOX = 0.93  # the massing view's clay


def layout(seed):
    """[(sector, block)] placed in the world, streets in rows with the tall ones at the back."""
    placed, y = [], 0.0
    for r, row in enumerate(ROWS):
        blocks = [(name, S.make_block(seed * 10 + 10 * r + k, 6, sector=name,
                                      mix=[{"use": u, "size": n} for u, n in STREETS[name]]))
                  for k, name in enumerate(row)]
        widths = [sum(s["lot"]["w"] for s in b) + 2 * SIDE_ROAD for _, b in blocks]
        x = -(sum(widths) + 3.0 * (len(blocks) - 1)) / 2
        for (name, block), width in zip(blocks, widths):
            for s in block:
                s["placement"]["x"] += x + SIDE_ROAD
                s["placement"]["y"] = y + FRONT_ROAD
            placed.append((name, block))
            x += width + 3.0
        y += FRONT_ROAD + max(s["lot"]["d"] for _, b in blocks for s in b) + 4.0
    return placed


# ---------------------------------------------------------------- drawing

def linear(v):
    return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4


def grey(v):
    name = f"g{int(v * 100):02d}"
    mat = bpy.data.materials.get(name)
    if mat is None:
        mat = bpy.data.materials.new(name)
        mat.diffuse_color = (linear(v), linear(v), linear(v), 1.0)
        mat.roughness = 0.9
    return mat


def mesh(name, verts, faces, v):
    data = bpy.data.meshes.new(name)
    data.from_pydata(verts, [], faces)
    data.materials.append(grey(v))
    obj = bpy.data.objects.new(name, data)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def flat(pts, z, v):
    return mesh("flat", [(x, y, z) for x, y in pts], [list(range(len(pts)))], v)


def rect(x0, y0, x1, y1, z, v):
    return flat([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], z, v)


def line(a, b, width, z, v, ends=True):
    dx, dy = b[0] - a[0], b[1] - a[1]
    n = math.hypot(dx, dy)
    ux, uy = dx / n, dy / n
    e = width / 2 if ends else 0.0
    px, py = -uy * width / 2, ux * width / 2
    a2, b2 = (a[0] - ux * e, a[1] - uy * e), (b[0] + ux * e, b[1] + uy * e)
    flat([(a2[0] - px, a2[1] - py), (b2[0] - px, b2[1] - py), (b2[0] + px, b2[1] + py), (a2[0] + px, a2[1] + py)], z, v)


def outline(pts, width, z, v):
    for i in range(len(pts)):
        line(pts[i], pts[(i + 1) % len(pts)], width, z, v)


def dashed(pts, width, z, v):
    for i in range(len(pts)):
        a, b = pts[i], pts[(i + 1) % len(pts)]
        n = max(1, int(math.dist(a, b) / 1.4))
        for k in range(n):
            p = [a[j] + (b[j] - a[j]) * (k + 0.15) / n for j in (0, 1)]
            q = [a[j] + (b[j] - a[j]) * (k + 0.75) / n for j in (0, 1)]
            line(p, q, width, z, v, ends=False)


def text(body, x, y, size, z=0.4, v=0.05, align="CENTER", fit=None):
    curve = bpy.data.curves.new("label", "FONT")
    curve.body = body
    curve.size = size
    curve.align_x = align
    curve.align_y = "TOP"
    curve.space_line = 1.05
    curve.materials.append(grey(v))
    obj = bpy.data.objects.new("label", curve)
    obj.location = (x, y, z)
    bpy.context.scene.collection.objects.link(obj)
    if fit:
        bpy.context.view_layer.update()
        wide = obj.dimensions.x
        if wide > fit:
            curve.size = size * fit / wide
    return obj


def prism(poly, z0, z1, v, name="box"):
    n = len(poly)
    verts = [(x, y, z0) for x, y in poly] + [(x, y, z1) for x, y in poly]
    faces = [list(range(n - 1, -1, -1)), list(range(n, 2 * n))]
    faces += [[i, (i + 1) % n, (i + 1) % n + n, i + n] for i in range(n)]
    return mesh(name, verts, faces, v)


def lot_rect(s):
    return S.world_points(s, [(0, 0), (s["lot"]["w"], 0), (s["lot"]["w"], s["lot"]["d"]), (0, s["lot"]["d"])])


def ground(placed, plan):
    """Roads, lots and pavement aprons, shared by both views."""
    for name, block in placed:
        x0 = block[0]["placement"]["x"]
        x1 = block[-1]["placement"]["x"] + block[-1]["lot"]["w"]
        y0 = block[0]["placement"]["y"]
        deep = max(s["lot"]["d"] for s in block)
        road = 0.80 if plan else 0.76
        rect(x0 - SIDE_ROAD, y0 - FRONT_ROAD, x1 + SIDE_ROAD, y0, -0.02, road)
        rect(x0 - SIDE_ROAD, y0, x0, y0 + deep, -0.02, road)
        rect(x1, y0, x1 + SIDE_ROAD, y0 + deep, -0.02, road)
        for s in block:
            lot, apron = s["lot"], s["lot"]["apron"]
            flat(lot_rect(s), 0.0, 0.93)
            ox, oy = s["placement"]["x"], s["placement"]["y"]
            strips = [(ox, oy, ox + lot["w"], oy + apron)]
            if "left" in lot["street_sides"]:
                strips.append((ox, oy + apron, ox + apron, oy + lot["d"]))
            if "right" in lot["street_sides"]:
                strips.append((ox + lot["w"] - apron, oy + apron, ox + lot["w"], oy + lot["d"]))
            for a, b, c, d in strips:
                rect(a, b, c, d, 0.01, 0.87 if plan else 0.86)


def draw_plan(placed):
    ground(placed, plan=True)
    number = 0
    for name, block in placed:
        for s in block:
            number += 1
            outline(lot_rect(s), 0.22, 0.03, 0.38)
            foot = S.world_footprint(s)
            flat(foot, 0.05, 0.64)
            outline(foot, 0.22, 0.07, 0.22)
            c = s["core"]
            core = S.world_points(s, S.rect_points(c["x"], c["y"], c["w"], c["d"]))
            flat(core, 0.09, 0.30)
            line(core[0], core[2], 0.18, 0.10, 0.80, ends=False)
            line(core[1], core[3], 0.18, 0.10, 0.80, ends=False)
            if "penthouse" in s["roof"]:
                dashed(S.world_points(s, s["roof"]["penthouse"]["footprint"]), 0.3, 0.12, 0.98)
            for i in s["street_edges"]:
                line(foot[i], foot[(i + 1) % len(foot)], 0.95, 0.14, 0.0)
            w = s["lot"]["w"]
            x, y = s["placement"]["x"] + w / 2, s["placement"]["y"]
            text(f"{number}  {s['sector'].replace('_', ' ')}\n{s['use']}\nsize {s['size']} · {s['floors']} fl",
                 x, y - 0.8, 2.5, fit=w - 0.8)


def draw_legend(x, y):
    text("S007 · 30 lots", x, y, 6.0, align="LEFT")
    text("five streets of six, corner lots at both ends\n(top down, one scale; the street is below each row)",
         x, y - 8.0, 2.6, align="LEFT")
    y -= 19.0
    for label, kind in (("lot", "lot"), ("pavement apron", "apron"), ("building footprint", "foot"),
                        ("wall on a street", "street"), ("stair core", "core"), ("tower penthouse", "pent")):
        if kind == "lot":
            rect(x, y - 3, x + 6, y, 0.02, 0.93)
            outline([(x, y - 3), (x + 6, y - 3), (x + 6, y), (x, y)], 0.22, 0.03, 0.38)
        elif kind == "apron":
            rect(x, y - 3, x + 6, y, 0.02, 0.87)
        elif kind == "foot":
            rect(x, y - 3, x + 6, y, 0.02, 0.64)
            outline([(x, y - 3), (x + 6, y - 3), (x + 6, y), (x, y)], 0.22, 0.03, 0.22)
        elif kind == "street":
            line((x, y - 1.5), (x + 6, y - 1.5), 0.95, 0.05, 0.0, ends=False)
        elif kind == "core":
            rect(x + 1.5, y - 3.4, x + 4.5, y + 0.4, 0.02, 0.30)
            line((x + 1.5, y - 3.4), (x + 4.5, y + 0.4), 0.18, 0.03, 0.80, ends=False)
            line((x + 1.5, y + 0.4), (x + 4.5, y - 3.4), 0.18, 0.03, 0.80, ends=False)
        else:
            rect(x, y - 3, x + 6, y, 0.02, 0.64)
            dashed([(x + 0.6, y - 2.4), (x + 5.4, y - 2.4), (x + 5.4, y - 0.6), (x + 0.6, y - 0.6)], 0.3, 0.05, 0.98)
        text(label, x + 8.5, y - 0.3, 2.9, align="LEFT")
        y -= 6.0
    line((x, y - 4), (x + 20, y - 4), 0.5, 0.03, 0.1, ends=False)
    text("20 m", x + 10, y - 5.0, 2.9)


def hip(x0, y0, x1, y1, z, pitch, eave):
    x0, y0, x1, y1 = x0 - eave, y0 - eave, x1 + eave, y1 + eave
    w, d = x1 - x0, y1 - y0
    run = min(w, d) / 2
    top = z + math.tan(math.radians(pitch)) * run
    if w >= d:
        ridge = [(x0 + run, y0 + d / 2, top), (x1 - run, y0 + d / 2, top)]
        faces = [[0, 1, 5, 4], [1, 2, 5], [2, 3, 4, 5], [3, 0, 4]]
    else:
        ridge = [(x0 + w / 2, y0 + run, top), (x0 + w / 2, y1 - run, top)]
        faces = [[0, 1, 4], [1, 2, 5, 4], [2, 3, 5], [3, 0, 4, 5]]
    base = [(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)]
    mesh("hip", base + ridge, faces + [[3, 2, 1, 0]], 0.82)


def draw_massing(placed):
    ground(placed, plan=False)
    # one pale ground under everything, so the uneven lot depths leave no holes
    lots = [p for _, block in placed for s in block for p in lot_rect(s)]
    rect(min(p[0] for p in lots) - SIDE_ROAD - 4.0, min(p[1] for p in lots) - FRONT_ROAD - 4.0,
         max(p[0] for p in lots) + SIDE_ROAD + 4.0, max(p[1] for p in lots) + 6.0, -0.08, 0.90)
    for name, block in placed:
        for s in block:
            foot = S.world_footprint(s)
            top, roof = S.height(s), s["roof"]
            prism(foot, 0.0, top, BOX)
            if roof["kind"] == "hip":
                ox, oy = s["placement"]["x"], s["placement"]["y"]
                pts = s["footprint"]
                if s["shape"] == "L":
                    # one hip per wing: cut the L along its notch
                    xs, ys = sorted({p[0] for p in pts}), sorted({p[1] for p in pts})
                    back_full = [p for p in pts if p[1] == ys[-1]]
                    bx0, bx1 = min(p[0] for p in back_full), max(p[0] for p in back_full)
                    parts = [(xs[0], ys[0], xs[-1], ys[1]), (bx0, ys[0] + (ys[1] - ys[0]) / 2, bx1, ys[-1])]
                else:
                    parts = [(min(p[0] for p in pts), min(p[1] for p in pts),
                              max(p[0] for p in pts), max(p[1] for p in pts))]
                for a, b, c, d in parts:
                    hip(ox + a, oy + b, ox + c, oy + d, top, roof["pitch"], roof["eave"])
            else:
                t = 0.3
                for a, b in S.edges_of(foot):
                    nx, ny = S.outward(a, b)
                    prism([a, b, (b[0] - nx * t, b[1] - ny * t), (a[0] - nx * t, a[1] - ny * t)][::-1],
                          top, top + roof["parapet_h"], BOX, "parapet")
                if "penthouse" in roof:
                    prism(S.world_points(s, roof["penthouse"]["footprint"]), top, top + roof["penthouse"]["h"], BOX)


# ---------------------------------------------------------------- scene and cameras

def fresh_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.render.resolution_x, scene.render.resolution_y = 1600, 1200
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.view_transform = "Standard"
    scene.display.render_aa = "16"
    world = bpy.data.worlds.new("sheet")
    world.color = (linear(0.97),) * 3
    scene.world = world
    shading = scene.display.shading
    shading.color_type = "MATERIAL"
    return scene


def bounds_points():
    bpy.context.view_layer.update()
    return [obj.matrix_world @ Vector(c) for obj in bpy.context.scene.collection.objects
            if obj.type in {"MESH", "FONT"} for c in obj.bound_box]


def street_names(placed, rotation):
    """Each name at the near left end of its street, facing the camera and in front of everything."""
    turn = Euler(rotation).to_matrix()
    toward = turn @ Vector((0.0, 0.0, 1.0))
    for name, block in placed:
        first = block[0]["placement"]
        at = Vector((first["x"] - SIDE_ROAD, first["y"] - FRONT_ROAD, 0.0)) + toward * 200.0
        label = text(name.replace("_", " "), 0.0, 0.0, 6.5, v=0.10, align="LEFT")
        label.rotation_euler = rotation
        label.location = at + turn @ Vector((0.0, -1.0, 0.0))
        # a white plate behind, so the name reads over a dark wall; neither casts a shadow
        bpy.context.view_layer.update()
        wide = label.dimensions.x
        plate = rect(-1.5, -9.2, wide + 1.5, 0.2, 0.0, 0.99)
        plate.rotation_euler = rotation
        plate.location = label.location - toward
        label.display.show_shadows = False
        plate.display.show_shadows = False


def camera(rotation, margin=1.02):
    """An orthographic camera that frames everything in the scene."""
    scene = bpy.context.scene
    turn = Euler(rotation).to_matrix()
    local = [turn.transposed() @ p for p in bounds_points()]
    lo = [min(p[i] for p in local) for i in range(3)]
    hi = [max(p[i] for p in local) for i in range(3)]
    data = bpy.data.cameras.new("cam")
    data.type = "ORTHO"
    data.sensor_fit = "HORIZONTAL"
    aspect = scene.render.resolution_x / scene.render.resolution_y
    data.ortho_scale = max(hi[0] - lo[0], (hi[1] - lo[1]) * aspect) * margin
    data.clip_end = 5000.0
    cam = bpy.data.objects.new("cam", data)
    cam.rotation_euler = rotation
    cam.location = turn @ Vector(((lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, hi[2] + 500.0))
    scene.collection.objects.link(cam)
    scene.camera = cam
    return data.ortho_scale


def render(path):
    bpy.context.scene.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)
    print("wrote", path)


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=535)
    ap.add_argument("--out", default=str(HERE.parents[2] / "work" / "gated" / "buildings" / "S007"))
    args = ap.parse_args(argv)
    out = Path(args.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    placed = layout(args.seed)

    scene = fresh_scene()
    scene.display.shading.light = "FLAT"
    draw_plan(placed)
    right = max(b[-1]["placement"]["x"] + b[-1]["lot"]["w"] for _, b in placed) + SIDE_ROAD
    high = max(s["placement"]["y"] + s["lot"]["d"] for _, b in placed for s in b)
    draw_legend(right + 6.0, high)
    camera((0.0, 0.0, 0.0))
    render(out / "plan_sheet.png")

    scene = fresh_scene()
    shading = scene.display.shading
    shading.light = "STUDIO"
    shading.show_shadows = True
    shading.shadow_intensity = 0.28
    shading.show_cavity = True
    shading.cavity_type = "BOTH"
    shading.show_object_outline = False
    scene.display.light_direction = (-0.35, 0.45, 0.82)
    scene.view_settings.exposure = 0.9
    draw_massing(placed)
    view = (math.radians(52.0), 0.0, math.radians(26.0))
    street_names(placed, view)
    camera(view)
    render(out / "massing.png")

    n = 0
    for name, block in placed:
        for s in block:
            n += 1
            print(f"{n:>2} {S.describe(s)}")


main()
