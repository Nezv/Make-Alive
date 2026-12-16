"""The S010 proof pictures, at work/gated/buildings/S010/.

    python tools/P242_City_WaveFour/buildings/interior_sheet.py              plans and cutaway renders of the three fixtures
    python tools/P242_City_WaveFour/buildings/interior_sheet.py --plans      only the floor plans (plain Python with Pillow)
    python tools/P242_City_WaveFour/buildings/interior_sheet.py --renders    only the renders (starts Blender in the background)
    ... --seeds 7,20                                      generated buildings (spec.py) instead of the fixtures

Openings come from openings.py when it is there, else from stub.py. The renders put a plain outer wall with the
openings cut out round the interior (render only; the real shell is exterior.py's).
"""
import argparse
import math
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
ROOT = HERE.parent.parent.parent
OUT = ROOT / "work" / "gated" / "buildings" / "S010"

import interior as I  # noqa: E402
import stub  # noqa: E402


def openings_for(spec):
    try:
        from openings import plan_openings
    except ImportError:
        return stub.stub_openings(spec), "stub.py"
    return plan_openings(spec), "openings.py"


def specs_for(seeds):
    if not seeds:
        return stub.fixtures()
    from spec import make_spec
    return [make_spec(int(s)) for s in seeds.split(",")]


# ---------------------------------------------------------------- floor plans

KIND_NAME = {"office_open": "open office", "back_room": "back room", "stair": "stairs"}
TINT = {"stair": (214, 205, 188), "corridor": (232, 226, 214), "hall": (232, 226, 214), "living": (246, 243, 236),
        "bedroom": (240, 240, 244), "kitchen": (238, 244, 238), "bathroom": (226, 238, 244),
        "storage": (234, 231, 227), "shop": (246, 240, 232), "back_room": (240, 234, 226),
        "office_open": (244, 244, 240), "office": (238, 238, 232), "meeting": (240, 236, 244)}


def font(size, bold=False):
    from PIL import ImageFont
    for name in (("arialbd.ttf" if bold else "arial.ttf"), "DejaVuSans.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default()


def label_spot(shell, room):
    """A point well inside the room: the middle of its biggest rectangle."""
    best = max(room["rects"], key=lambda r: min(r[2] - r[0], r[3] - r[1]) * 3 + (r[2] - r[0]) * (r[3] - r[1]) * 0.1)
    return ((best[0] + best[2]) / 2, (best[1] + best[3]) / 2), best[2] - best[0]


def draw_floor(spec, shell, graph, openings, level, scale):
    from PIL import Image, ImageDraw
    xs, ys = [p[0] for p in spec["footprint"]], [p[1] for p in spec["footprint"]]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    pad = 26
    w, h = int((x1 - x0) * scale) + 2 * pad, int((y1 - y0) * scale) + 2 * pad + 30
    img = Image.new("RGB", (w, h), (255, 255, 255))
    d = ImageDraw.Draw(img)

    def px(p):
        return (pad + (p[0] - x0) * scale, pad + 30 + (y1 - p[1]) * scale)

    def rect(r, **kw):
        a, b = px((r[0], r[1])), px((r[2], r[3]))
        d.rectangle((a[0], b[1], b[0], a[1]), **kw)

    top = spec["floors"]
    name = "roof (stair only)" if level == top else ("ground floor" if level == 0 else f"floor {level}")
    d.text((pad, 8), name, font=font(17, True), fill=(0, 0, 0))
    d.polygon([px(p) for p in spec["footprint"]], fill=(92, 88, 84))
    d.polygon([px(p) for p in shell.poly], fill=(255, 255, 255) if level < top else (222, 222, 222))
    rooms = [r for r in graph["rooms"] if r["floor"] == level]
    for room in rooms:
        for r in room["rects"]:
            for poly in shell.pieces(tuple(r)):
                d.polygon([px(p) for p in poly], fill=TINT.get(room["kind"], (240, 240, 240)))
    # stairs
    if level <= top:
        st = graph["stair"]
        k = 1 if st["axis"] == "y" else 0
        o = 1 - k
        width = st["zone"][o + 2] - st["zone"][o]
        f = st["floors"][min(level, top - 1)]
        for lane, count in ((0, f["up"]), (1, f["risers"] - f["up"])):
            w0, w1 = (0.0, st["lane"]) if lane == 0 else (width - st["lane"], width)
            for i in range(count):
                s = st["landing"] + i * f["going"]
                r = I.stair_local(st, s, s + 0.001, w0, w1)
                a, b = px((r[0], r[1])), px((r[2], r[3]))
                d.line((a, (b[0], a[1])) if k == 1 else (a, (a[0], b[1])), fill=(120, 108, 92), width=1)
        up = I.stair_local(st, st["landing"], st["length"] - 0.35, st["lane"] / 2 - 0.01, st["lane"] / 2 + 0.01)
        c = ((up[0] + up[2]) / 2, (up[1] + up[3]) / 2)
        if level < top:
            d.text(px(c), "up", font=font(12), fill=(90, 70, 40), anchor="mm")
    if level < top:
        for wall in graph["walls"][level]:
            for poly in shell.pieces(tuple(wall)):
                d.polygon([px(p) for p in poly], fill=(52, 50, 48))
    # doorways
    for door in (x for x in graph["doors"] if x["floor"] == level):
        c, u, half, t = door["c"], door["u"], door["hole_w"] / 2, door["t"] / 2 + 0.01
        gap = (c - t, u - half, c + t, u + half) if door["axis"] == "x" else (u - half, c - t, u + half, c + t)
        rect(gap, fill=(255, 255, 255))
        for end in (u - half, u + half):
            a, b = ((c - t, end), (c + t, end)) if door["axis"] == "x" else ((end, c - t), (end, c + t))
            d.line((px(a), px(b)), fill=(176, 108, 40), width=3)
    # openings in the outer wall
    for op in openings:
        if op["floor"] != level:
            continue
        a, along, n = I.opening_frame(spec, op)
        pts = [(a[0] + along[0] * u + n[0] * v, a[1] + along[1] * u + n[1] * v)
               for u, v in ((op["u"], 0), (op["u"] + op["w"], 0), (op["u"] + op["w"], spec["wall_t"]),
                            (op["u"], spec["wall_t"]))]
        colour = {"window": (130, 184, 220), "door": (200, 120, 40), "shopfront": (80, 160, 170),
                  "garage": (150, 130, 100), "balcony_door": (110, 150, 210)}.get(op["kind"], (170, 170, 170))
        d.polygon([px(p) for p in pts], fill=colour)
    # labels
    for room in rooms:
        spot, room_w = label_spot(shell, room)
        small = room["area"] < 7 or room_w < 2.2
        text = KIND_NAME.get(room["kind"], room["kind"])
        if room["unit"] and level < top and room["kind"] not in ("stair", "corridor"):
            text += f" · {room['unit']}" if len({r['unit'] for r in rooms if r['unit']}) > 1 else ""
        d.text(px((spot[0], spot[1] + 0.2)), text, font=font(10 if small else 13, True), fill=(20, 20, 20), anchor="mm")
        d.text(px((spot[0], spot[1] - 0.3)), f"{room['area']:.0f} m²", font=font(9 if small else 11),
               fill=(70, 70, 70), anchor="mm")
    if level == 0:
        d.text((w / 2, h - 12), "street", font=font(12), fill=(90, 90, 90), anchor="mm")
    return img


def plan_sheet(spec, source):
    from PIL import Image, ImageDraw
    openings, _ = openings_for(spec)
    graph = I.plan_rooms(spec, openings)
    shell = I.Shell(spec["footprint"], spec["wall_t"])
    xs, ys = [p[0] for p in spec["footprint"]], [p[1] for p in spec["footprint"]]
    wide = max(xs) - min(xs)
    scale = max(24, min(52, int(620 / wide)))
    # floors with the same plan are drawn once
    groups = []
    for level in range(spec["floors"] + 1):
        shape = (level == 0, level == spec["floors"],
                 tuple((r["kind"], tuple(map(tuple, r["rects"]))) for r in graph["rooms"] if r["floor"] == level),
                 tuple((o["kind"], o["edge"], round(o["u"], 2)) for o in openings if o["floor"] == level))
        if groups and groups[-1][0] == shape:
            groups[-1][1].append(level)
        else:
            groups.append((shape, [level]))
    panels = []
    for _, levels in groups:
        img = draw_floor(spec, shell, graph, openings, levels[0], scale)
        if len(levels) > 1:
            d = ImageDraw.Draw(img)
            d.rectangle((0, 0, img.width, 30), fill=(255, 255, 255))
            d.text((26, 8), f"floors {levels[0]} to {levels[-1]} (the same)", font=font(17, True), fill=(0, 0, 0))
        panels.append(img)
    cols = min(len(panels), 3 if wide < 20 else 2)
    pw, ph = max(p.width for p in panels), max(p.height for p in panels)
    rows = math.ceil(len(panels) / cols)
    sheet = Image.new("RGB", (cols * pw, rows * ph + 44), (255, 255, 255))
    d = ImageDraw.Draw(sheet)
    d.text((26, 14), f"{spec['id']}: {spec['use']}, size {spec['size']}, {spec['floors']} floors, "
                     f"{spec['sector']}   (openings: {source}; brown ticks = open doorways, blue = windows)",
           font=font(16, True), fill=(0, 0, 0))
    for i, p in enumerate(panels):
        sheet.paste(p, ((i % cols) * pw, 44 + (i // cols) * ph))
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / f"plans_{spec['id']}.png"
    sheet.save(path)
    print("wrote", path)


# ---------------------------------------------------------------- renders (inside Blender)

def shell_walls(spec, openings, collection, show, cut_height=None):
    """A plain outer wall with the openings cut out. show(edge, floor) says which pieces to make."""
    from interior import Mesh, floor_base
    t = spec["wall_t"]
    outer = [tuple(p) for p in spec["footprint"]]
    inner = I.inset(outer, t)
    mesh = Mesh()
    for e, (a, b) in enumerate(I.edges_of(outer)):
        ia, ib = inner[e], inner[(e + 1) % len(inner)]
        n = math.dist(a, b)
        d = ((b[0] - a[0]) / n, (b[1] - a[1]) / n)
        nin = (-d[1], d[0])
        for level in range(spec["floors"]):
            if not show(e, level):
                continue
            z0, z1 = floor_base(spec, level), floor_base(spec, level + 1)
            if level == 0:
                z0 -= 0.2
            if cut_height is not None and level == cut_height[0]:
                z1 = z0 + cut_height[1]
            holes = [(o["u"], o["u"] + o["w"], floor_base(spec, level) + o["sill"],
                      floor_base(spec, level) + o["sill"] + o["h"])
                     for o in openings if o["edge"] == e and o["floor"] == level]
            us = sorted({0.0, n, *[v for h in holes for v in h[:2]]})
            zs = sorted({z0, z1, *[min(max(v, z0), z1) for h in holes for v in h[2:]]})
            for i in range(len(us) - 1):
                for j in range(len(zs) - 1):
                    um, zm = (us[i] + us[i + 1]) / 2, (zs[j] + zs[j + 1]) / 2
                    if zs[j + 1] - zs[j] < 1e-3 or any(h[0] < um < h[1] and h[2] < zm < h[3] for h in holes):
                        continue
                    pts = []
                    for u in (us[i], us[i + 1]):
                        out = (a[0] + d[0] * u, a[1] + d[1] * u)
                        back = (out[0] + nin[0] * t, out[1] + nin[1] * t)
                        if u <= 1e-6:
                            back = ia
                        elif u >= n - 1e-6:
                            back = ib
                        pts.append((out, back))
                    loop = [pts[0][0], pts[1][0], pts[1][1], pts[0][1]]
                    mesh.solid([(x, y, zs[j]) for x, y in loop], [(x, y, zs[j + 1]) for x, y in loop], "wall")
    mesh.make(f"{spec['id']}_sheet_shell", collection)


def ground_plate(collection, z):
    from interior import Mesh
    m = Mesh()
    m.solid([(x, y, z - 0.4) for x, y in I.box_points((-300, -300, 300, 300))],
            [(x, y, z) for x, y in I.box_points((-300, -300, 300, 300))], "pavement")
    m.make("sheet_ground_0", collection)


def render(spec, openings, view):
    """view: 'cut' (front wall and roof off), 'floor' (one floor sliced open) or 'stair' (the core alone).

    The light and the clay are S011's rig (render.py), so these sit beside its pictures.
    """
    import bpy
    import render as rig
    bpy.ops.wm.read_factory_settings(use_empty=True)
    rig.engine(40)
    portrait = spec["floors"] > 7 and view == "cut"
    size = (1000, 1400) if portrait else (1500, 1150)
    if view == "stair":
        size = (900, 1200)
    col = bpy.data.collections.new(spec["id"])
    bpy.context.scene.collection.children.link(col)
    graph = I.build_interior(spec, openings, col)
    front = set(spec["street_edges"][:1])
    top = spec["floors"] - 1
    focus = min(1 if spec["floors"] < 4 else 2, top)

    def level_of(name):
        return int(name.rsplit("_", 1)[1])

    if view == "cut":
        # roof off, and the front wall above the ground floor
        bpy.data.objects.remove(bpy.data.objects[f"{spec['id']}_int_floor_{spec['floors']}"])
        shell_walls(spec, openings, col, lambda e, k: not (e in front and k >= 1))
        azimuth, elevation = -24, 27
    elif view == "floor":
        cut = 1.5
        base = I.floor_base(spec, focus)
        for ob in list(col.objects):
            level = level_of(ob.name)
            if level > focus:
                bpy.data.objects.remove(ob)
            elif level == focus and not ob.name.split("_int_")[1].startswith("floor"):
                lower(ob, base + cut)
        shell_walls(spec, openings, col, lambda e, k: k <= focus, cut_height=(focus, cut))
        for ob in list(col.objects):
            if ob.name.endswith("_sheet_shell"):
                section_top(ob, base + cut)
        azimuth, elevation = -20, 58
    else:
        for ob in list(col.objects):
            if "_int_stair_" not in ob.name and "_int_rail_" not in ob.name:
                bpy.data.objects.remove(ob)
        # the core's walls on the far sides only, so the flights can be seen
        core = graph["stair"]["core"]
        m = I.Mesh()
        top_z = I.floor_base(spec, spec["floors"])
        m.box((core[0], core[3], core[2], core[3] + 0.1), -0.2, top_z, "interior_wall")
        for level in range(spec["floors"] + 1):
            z = I.floor_base(spec, level)
            st = graph["stair"]
            r = I.stair_local(st, 0.0, st["landing"], 0.0, st["zone"][3 if st["axis"] == "x" else 2]
                              - st["zone"][1 if st["axis"] == "x" else 0])
            m.box(r, z - 0.2, z, "floor")
        m.make(f"{spec['id']}_sheet_core_0", col)
        azimuth, elevation = -62, 20
    rig.clay_materials()
    points = rig.bounds(list(col.objects))
    ground = bpy.data.collections.new("ground")
    bpy.context.scene.collection.children.link(ground)
    ground_plate(ground, -0.23)
    rig.clay_materials()
    lights = rig.Lights(sky=0.45, key=2.1, key_dir=(-0.55, -0.55, 0.62), dome=0.9, ao=1.2)
    cam = rig.camera(size, lens=120)
    rig.aim(cam, points, azimuth=azimuth, elevation=elevation, margin=0.04)
    OUT.mkdir(parents=True, exist_ok=True)
    rig.shoot(OUT / f"{view}_{spec['id']}.png")
    lights.remove()
    print("wrote", OUT / f"{view}_{spec['id']}.png")


def section_slot(me):
    """The index of the dark 'section' material a cut face is painted with."""
    import bpy
    names = [m.name for m in me.materials]
    if "section" not in names:
        mat = bpy.data.materials.get("section") or bpy.data.materials.new("section")
        me.materials.append(mat)
        names.append("section")
    return names.index("section")


def section_top(ob, z):
    """Paint the faces lying at height z as cut faces."""
    slot = section_slot(ob.data)
    for poly in ob.data.polygons:
        if poly.normal.z > 0.9 and abs(poly.center.z - z) < 1e-3:
            poly.material_index = slot


def lower(ob, z_max):
    """Slice an object: cut it at z_max, cap it and paint the cap dark."""
    import bmesh
    from mathutils import Vector
    slot = section_slot(ob.data)
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    geom = bm.verts[:] + bm.edges[:] + bm.faces[:]
    up = Vector((0, 0, 1))
    res = bmesh.ops.bisect_plane(bm, geom=geom, plane_co=Vector((0, 0, z_max)), plane_no=up, clear_outer=True,
                                 dist=1e-5)
    edges = [e for e in res["geom_cut"] if isinstance(e, bmesh.types.BMEdge) and e.is_valid and e.is_boundary]
    if edges:
        filled = bmesh.ops.triangle_fill(bm, edges=edges, use_beauty=True, use_dissolve=False, normal=up)
        for face in filled["geom"]:
            if isinstance(face, bmesh.types.BMFace):
                face.material_index = slot
    bm.to_mesh(ob.data)
    bm.free()


def mesh_report(spec, openings):
    """Zero-area faces and open edges in what build_interior makes."""
    import bmesh
    import bpy
    bpy.ops.wm.read_factory_settings(use_empty=True)
    col = bpy.data.collections.new(spec["id"])
    bpy.context.scene.collection.children.link(col)
    I.build_interior(spec, openings, col)
    flat = open_edges = inward = faces = 0
    worst = {}
    for ob in col.objects:
        bm = bmesh.new()
        bm.from_mesh(ob.data)
        zero = sum(1 for f in bm.faces if f.calc_area() < 1e-6)
        edge = sum(1 for e in bm.edges if len(e.link_faces) < 2)
        flat += zero
        open_edges += edge
        faces += len(bm.faces)
        if bm.calc_volume(signed=True) < 0:
            inward += 1
        if zero or edge:
            worst[ob.name] = (zero, edge)
        bm.free()
    print(f"{spec['id']}: {len(col.objects)} objects, {faces} faces, {flat} zero-area faces, {open_edges} open edges, "
          f"{inward} inside-out objects {dict(list(worst.items())[:6]) if worst else ''}")


# ---------------------------------------------------------------- entry points

def run_blender(extra):
    sys.path.insert(0, str(ROOT / "tools"))
    import exe_paths
    cmd = [exe_paths.blender(), "-b", "--factory-startup", "--python", str(Path(__file__).resolve()), "--", *extra]
    done = subprocess.run(cmd, capture_output=True, text=True, errors="replace")
    keep = [line for line in (done.stdout + done.stderr).splitlines()
            if line.startswith(("wrote", "fx_", "b", "Traceback", "  File", "Error")) or "Error" in line]
    print("\n".join(keep))
    if done.returncode or any("Traceback" in line for line in keep):
        sys.exit("Blender run failed")


def main(argv):
    ap = argparse.ArgumentParser(description="S010 interior proof pictures")
    ap.add_argument("--plans", action="store_true")
    ap.add_argument("--renders", action="store_true")
    ap.add_argument("--meshes", action="store_true", help="only report on the meshes")
    ap.add_argument("--seeds", help="comma list of generated seeds instead of the fixtures")
    ap.add_argument("--views", default="cut,floor,stair")
    a = ap.parse_args(argv)
    specs = specs_for(a.seeds)
    try:
        import bpy  # noqa: F401
    except ImportError:
        both = not (a.plans or a.renders or a.meshes)
        if a.plans or both:
            for s in specs:
                plan_sheet(s, openings_for(s)[1])
        if a.renders or a.meshes or both:
            extra = [x for x in argv if x != "--plans"]
            run_blender(extra)
        return
    sys.dont_write_bytecode = True
    for s in specs:
        openings, _ = openings_for(s)
        mesh_report(s, openings)
        if a.meshes:
            continue
        views = a.views.split(",")
        for view in views:
            if view == "stair" and s is not specs[min(1, len(specs) - 1)]:
                continue
            render(s, openings, view)


if __name__ == "__main__":
    main(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:])
