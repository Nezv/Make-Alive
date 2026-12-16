"""The clay rig and the gated sheet (S011).

In Blender (called by build.py): render_all(...) makes the pictures in the style of the three references.
    aerial    the whole block from above at three quarters, white neighbours round it
    feature   one building in clay among white ones, as references 2 and 3 show theirs (like_ref2, like_ref3)
    object    a corner block of walk-ups on black (reference 1)
    street    from the road at eye height, 1.7 m
    cutaway   three buildings with the roof and the front wall taken off
    catalogue every building of the block on its own

With plain python (needs Pillow): python render.py --compose <dir> puts the references beside them in
sheet.png and lays the catalogue out with its labels.
"""
import json
import math
import random
import sys
from pathlib import Path

try:
    import bmesh
    import bpy
    from mathutils import Matrix, Vector
except ImportError:  # compose mode, outside Blender
    bpy = None

ROOT = Path(__file__).resolve().parents[3]
REFS = [ROOT / "library" / "references" / f"ref_quality_building_model_{n}.png" for n in (1, 2, 3)]

# Clay: one material look, told apart only by how light it is. slot: (grey, roughness)
CLAY = {
    "wall": (0.50, 0.85), "wall_alt": (0.40, 0.85), "trim": (0.64, 0.80), "frame": (0.56, 0.65),
    "glass": (0.11, 0.12), "roof": (0.36, 0.90), "metal": (0.27, 0.50), "ground": (0.56, 0.90),
    "interior_wall": (0.66, 0.90), "floor": (0.48, 0.85),
    "white": (0.80, 0.90), "white_glass": (0.42, 0.30), "road": (0.36, 0.95), "paint": (0.75, 0.9),
    "pavement": (0.68, 0.95), "section": (0.10, 0.9), "base": (0.80, 0.95),
}
SKY = (0.80, 0.85, 0.93)
ENGINE_SAMPLES = 48


# ================================================================ rig

def mat(name: str):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    return m


def clay_materials():
    for name, (grey, rough) in CLAY.items():
        m = mat(name)
        m.use_nodes = True
        nodes = m.node_tree.nodes
        bsdf = next((n for n in nodes if n.type == "BSDF_PRINCIPLED"), None)
        out = next((n for n in nodes if n.type == "OUTPUT_MATERIAL"), None)
        if bsdf is None:
            nodes.clear()
            bsdf = nodes.new("ShaderNodeBsdfPrincipled")
            out = nodes.new("ShaderNodeOutputMaterial")
        for link in list(bsdf.inputs["Base Color"].links):
            m.node_tree.links.remove(link)
        m.node_tree.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
        bsdf.inputs["Base Color"].default_value = (grey, grey, grey, 1.0)
        bsdf.inputs["Roughness"].default_value = rough
        bsdf.inputs["Metallic"].default_value = 0.0
        bsdf.inputs["Alpha"].default_value = 1.0
        bsdf.inputs["Emission Strength"].default_value = 0.0
        m.diffuse_color = (grey, grey, grey, 1.0)


def _set(obj, name, value):
    try:
        setattr(obj, name, value)
    except (AttributeError, TypeError, ValueError):
        print("rig: no setting", name)


def engine(samples=ENGINE_SAMPLES):
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_EEVEE"
    ee = sc.eevee
    for name, value in (("taa_render_samples", samples), ("use_shadows", True), ("use_raytracing", True),
                        ("ray_tracing_method", "SCREEN"), ("use_fast_gi", True),
                        ("fast_gi_method", "GLOBAL_ILLUMINATION"), ("fast_gi_resolution", "2"),
                        ("fast_gi_ray_count", 3), ("fast_gi_step_count", 12), ("fast_gi_quality", 0.5),
                        ("shadow_ray_count", 2), ("shadow_step_count", 8), ("shadow_pool_size", "1024")):
        _set(ee, name, value)
    _set(sc.view_settings, "view_transform", "Standard")
    sc.view_settings.exposure = 0.0
    sc.view_settings.gamma = 1.0
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGBA"
    sc.render.resolution_percentage = 100


def world(strength, colour=SKY):
    sc = bpy.context.scene
    w = bpy.data.worlds.get("clay_sky") or bpy.data.worlds.new("clay_sky")
    sc.world = w
    w.use_nodes = True
    bg = next(n for n in w.node_tree.nodes if n.type == "BACKGROUND")
    bg.inputs["Color"].default_value = (*colour, 1.0)
    bg.inputs["Strength"].default_value = strength


def sun(name, toward, energy, angle, colour=(1.0, 0.96, 0.90)):
    """A sun that shines from the direction `toward`."""
    light = bpy.data.lights.new(name, "SUN")
    light.energy = energy
    light.angle = math.radians(angle)
    light.color = colour
    _set(light, "use_shadow_jitter", True)
    _set(light, "shadow_maximum_resolution", 0.02)
    _set(light, "shadow_cascade_max_distance", 600.0)
    obj = bpy.data.objects.new(name, light)
    bpy.context.scene.collection.objects.link(obj)
    obj.rotation_euler = Vector(toward).normalized().to_track_quat("Z", "Y").to_euler()
    return obj


class Lights:
    """sky: uniform dome; key: the sun; dome: wide soft suns round the sky, which give the occlusion."""

    def __init__(self, sky, key, key_dir, key_angle=14.0, dome=0.0, dome_count=6, key_colour=(1.0, 0.95, 0.88),
                 ao=2.5):
        world(sky)
        self.objs = [sun("key", key_dir, key, key_angle, key_colour)]
        for i in range(dome_count if dome else 0):
            a = 2 * math.pi * (i + 0.5) / dome_count
            self.objs.append(sun(f"dome{i}", (math.cos(a) * 0.8, math.sin(a) * 0.8, 0.9), dome / dome_count,
                                 60.0, (0.86, 0.90, 1.0)))
        self.objs.append(sun("top", (0.05, -0.05, 1.0), dome * 0.35, 90.0, (0.90, 0.93, 1.0)))
        _set(bpy.context.scene.eevee, "fast_gi_distance", ao)

    def remove(self):
        for obj in self.objs:
            data = obj.data
            bpy.data.objects.remove(obj)
            bpy.data.lights.remove(data)


def camera(res, lens=100.0):
    sc = bpy.context.scene
    data = bpy.data.cameras.new("cam")
    data.lens = lens
    data.clip_start = 0.3 if lens < 60 else 8.0  # far views need the depth precision
    data.clip_end = 2000.0
    obj = bpy.data.objects.new("cam", data)
    sc.collection.objects.link(obj)
    sc.camera = obj
    sc.render.resolution_x, sc.render.resolution_y = res
    return obj


def _view_axes(azimuth, elevation):
    """azimuth 0: from the street in front (-y); positive: swung to the +x side."""
    a, e = math.radians(azimuth), math.radians(elevation)
    offset = Vector((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e)))
    forward = -offset
    right = forward.cross(Vector((0, 0, 1))).normalized()
    up = right.cross(forward).normalized()
    return offset, forward, right, up


def aim(cam, points, azimuth, elevation, margin=0.04):
    """Place the camera so that every point is in the picture, centred."""
    res = bpy.context.scene.render
    w, h = res.resolution_x, res.resolution_y
    half = 18.0 / cam.data.lens
    tx = half if w >= h else half * w / h
    ty = half * h / w if w >= h else half
    tx, ty = tx * (1 - margin), ty * (1 - margin)
    offset, forward, right, up = _view_axes(azimuth, elevation)
    target = sum(points, Vector()) / len(points)
    dist = 10.0
    for _ in range(12):
        rel = [(p - target) for p in points]
        xyz = [(q.dot(right), q.dot(up), q.dot(forward)) for q in rel]
        dist = max(max(abs(x) / tx - z, abs(y) / ty - z) for x, y, z in xyz)
        xs = [x / ((dist + z) * tx) for x, y, z in xyz]
        ys = [y / ((dist + z) * ty) for x, y, z in xyz]
        target += right * ((max(xs) + min(xs)) / 2 * tx * dist) + up * ((max(ys) + min(ys)) / 2 * ty * dist)
    cam.location = target + offset * dist
    cam.rotation_euler = forward.to_track_quat("-Z", "Y").to_euler()


def shoot(path: Path, transparent=False):
    sc = bpy.context.scene
    sc.render.film_transparent = transparent
    sc.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)
    print("RENDERED", path.name)


# ================================================================ geometry helpers

class Batch:
    """Boxes and faces collected per material, made into one object each."""

    def __init__(self, name, collection):
        self.name, self.col, self.data = name, collection, {}

    def face(self, material, pts):
        verts, faces = self.data.setdefault(material, ([], []))
        n = len(verts)
        verts.extend(tuple(p) for p in pts)
        faces.append(list(range(n, n + len(pts))))

    def box(self, material, x0, y0, z0, x1, y1, z1):
        p = [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0),
             (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]
        for f in ((0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)):
            self.face(material, [p[i] for i in f])

    def finish(self):
        for material, (verts, faces) in self.data.items():
            mesh = bpy.data.meshes.new(f"{self.name}_{material}")
            mesh.from_pydata(verts, [], faces)
            mesh.update()
            mesh.materials.append(mat(material))
            self.col.objects.link(bpy.data.objects.new(f"{self.name}_{material}", mesh))
        self.data = {}


def scene_collection(name):
    col = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(col)
    return col


def drop_collection(col):
    for obj in list(col.all_objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    bpy.data.collections.remove(col)


def objects_of(building):
    return [o for objs in building["objects"].values() for o in objs]


def bounds(objs):
    """Corner points (world) of every mesh's box."""
    pts = []
    for o in objs:
        if o.type in ("MESH", "CURVE", "FONT"):
            pts += [o.matrix_world @ Vector(c) for c in o.bound_box]
    return pts


def box_points(pts):
    lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    return lo, hi, [Vector((x, y, z)) for x in (lo.x, hi.x) for y in (lo.y, hi.y) for z in (lo.z, hi.z)]


def lot_rect(spec):
    p, lot = spec["placement"], spec["lot"]
    c, s = math.cos(math.radians(p["rot"])), math.sin(math.radians(p["rot"]))
    pts = [(p["x"] + x * c - y * s, p["y"] + x * s + y * c) for x, y in
           ((0, 0), (lot["w"], 0), (lot["w"], lot["d"]), (0, lot["d"]))]
    xs, ys = [q[0] for q in pts], [q[1] for q in pts]
    return min(xs), min(ys), max(xs), max(ys)


def hide(objs, hidden):
    for o in objs:
        o.hide_render = hidden


# ================================================================ the surroundings

def neighbour(batch, rng, x0, y0, x1, y1, h, z):
    """A white block with a window grid, a parapet and things on the roof."""
    batch.box("white", x0, y0, z, x1, y1, z + h)
    floor_h, bay = rng.uniform(3.0, 3.4), rng.uniform(2.1, 3.0)
    floors = max(1, int((h - 0.8) // floor_h))
    win_w, win_h = bay * rng.uniform(0.4, 0.6), floor_h * rng.uniform(0.45, 0.62)
    banded = rng.random() < 0.2
    for side, (ax, ay, dx, dy, length, nx, ny) in enumerate((
            (x0, y0, 1, 0, x1 - x0, 0, -1), (x1, y0, 0, 1, y1 - y0, 1, 0),
            (x1, y1, -1, 0, x1 - x0, 0, 1), (x0, y1, 0, -1, y1 - y0, -1, 0))):
        bays = max(1, int((length - 1.0) // bay))
        start = (length - bays * bay) / 2

        def at(u, v, out):
            return (ax + dx * u + nx * out, ay + dy * u + ny * out, z + v)

        for k in range(floors):
            v0 = k * floor_h + (floor_h - win_h) / 2
            spans = [(start + 0.2, start + bays * bay - 0.2)] if banded else \
                [(start + i * bay + (bay - win_w) / 2, start + i * bay + (bay + win_w) / 2) for i in range(bays)]
            for u0, u1 in spans:
                batch.face("white_glass", [at(u0, v0, 0.05), at(u1, v0, 0.05), at(u1, v0 + win_h, 0.05),
                                           at(u0, v0 + win_h, 0.05)])
                for a0, a1, b0, b1 in ((u0 - 0.08, u1 + 0.08, v0 - 0.1, v0), (u0 - 0.08, u1 + 0.08, v0 + win_h, v0 + win_h + 0.12)):
                    lo, hi = at(a0, b0, 0.0), at(a1, b1, 0.14)
                    batch.box("white", min(lo[0], hi[0]), min(lo[1], hi[1]), lo[2], max(lo[0], hi[0]),
                              max(lo[1], hi[1]), hi[2])
        # a cornice line
        lo, hi = at(-0.15, h - 0.35, 0.0), at(length + 0.15, h - 0.15, 0.2)
        batch.box("white", min(lo[0], hi[0]), min(lo[1], hi[1]), lo[2], max(lo[0], hi[0]), max(lo[1], hi[1]), hi[2])
    top, t = z + h, 0.25
    for a in ((x0, y0, x1, y0 + t), (x0, y1 - t, x1, y1), (x0, y0 + t, x0 + t, y1 - t), (x1 - t, y0 + t, x1, y1 - t)):
        batch.box("white", a[0], a[1], top, a[2], a[3], top + 0.7)
    for _ in range(rng.randint(2, 7)):
        w, d, hh = rng.uniform(0.6, 3.0), rng.uniform(0.6, 3.0), rng.uniform(0.3, 1.0)
        if x1 - x0 > w + 1.4 and y1 - y0 > d + 1.4:
            px, py = rng.uniform(x0 + 0.6, x1 - w - 0.6), rng.uniform(y0 + 0.6, y1 - d - 0.6)
            batch.box("white", px, py, top, px + w, py + d, top + (hh if w < 2.2 else 2.4))


def _tree_mesh(rng, name):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=7, radius1=0.14, radius2=0.08, depth=2.4,
                          matrix=Matrix.Translation((0, 0, 1.2)))
    # a few limbs, then many small tufts round them: the frosted trees of references 2 and 3
    limbs = [Vector((0, 0, 4.3))]
    for k in range(6):
        a = k * math.tau / 6 + rng.uniform(-0.4, 0.4)
        end = Vector((math.cos(a) * rng.uniform(0.7, 1.4), math.sin(a) * rng.uniform(0.7, 1.4), rng.uniform(2.6, 3.9)))
        limbs.append(end)
    for end in limbs:
        start = Vector((0, 0, rng.uniform(1.7, 2.4)))
        turn = (end - start).to_track_quat("Z", "Y").to_matrix().to_4x4()
        bmesh.ops.create_cone(bm, cap_ends=False, segments=4, radius1=0.05, radius2=0.015,
                              depth=(end - start).length, matrix=Matrix.Translation((start + end) / 2) @ turn)
    for _ in range(230):
        end = rng.choice(limbs)
        centre = end + Vector((rng.gauss(0, 0.36), rng.gauss(0, 0.36), rng.gauss(0, 0.3)))
        res = bmesh.ops.create_icosphere(bm, subdivisions=1, radius=rng.uniform(0.07, 0.17),
                                         matrix=Matrix.Translation(centre))
        for v in res["verts"]:
            v.co += Vector((rng.uniform(-.04, .04), rng.uniform(-.04, .04), rng.uniform(-.04, .04)))
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    mesh.materials.append(mat("white"))
    return mesh


def _beveled_box(bm, size, centre, bevel):
    res = bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Translation(centre) @ Matrix.Diagonal((*size, 1.0)))
    edges = list({e for v in res["verts"] for e in v.link_edges})
    bmesh.ops.bevel(bm, geom=edges, offset=bevel, segments=2, affect="EDGES", profile=0.6)


def _car_mesh(name, length, cabin):
    bm = bmesh.new()
    _beveled_box(bm, (length, 1.8, 0.62), (0, 0, 0.62), 0.2)
    _beveled_box(bm, (length * cabin, 1.65, 0.55), (-length * 0.08, 0, 1.14), 0.24)
    for sx in (-1, 1):
        for sy in (-1, 1):
            bmesh.ops.create_cone(bm, cap_ends=True, segments=14, radius1=0.34, radius2=0.34, depth=0.25,
                                  matrix=Matrix.Translation((sx * length * 0.32, sy * 0.82, 0.34))
                                  @ Matrix.Rotation(math.pi / 2, 4, "X"))
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    mesh.materials.append(mat("white"))
    return mesh


def _person_mesh(name):
    bm = bmesh.new()
    for sx in (-0.1, 0.1):
        bmesh.ops.create_cone(bm, cap_ends=True, segments=8, radius1=0.08, radius2=0.1, depth=0.85,
                              matrix=Matrix.Translation((sx, 0, 0.425)))
    bmesh.ops.create_cone(bm, cap_ends=True, segments=10, radius1=0.17, radius2=0.22, depth=0.68,
                          matrix=Matrix.Translation((0, 0, 1.18)) @ Matrix.Diagonal((1.0, 0.62, 1.0, 1.0)))
    bmesh.ops.create_icosphere(bm, subdivisions=2, radius=0.12, matrix=Matrix.Translation((0, 0, 1.68)))
    for sx in (-1, 1):
        bmesh.ops.create_cone(bm, cap_ends=True, segments=7, radius1=0.04, radius2=0.055, depth=0.66,
                              matrix=Matrix.Translation((sx * 0.29, 0, 1.13)) @ Matrix.Rotation(-sx * 0.13, 4, "Y"))
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    mesh.materials.append(mat("frame"))
    return mesh


class Street:
    """Ground, roads and white neighbours round the block, from where the lots are."""

    def __init__(self, buildings, seed, neighbours=True, keep_clear=None):
        self.keep_clear = keep_clear  # (x, y, radius): no trees or people there, for a camera
        self.rects = []
        self.col = scene_collection("context")
        rng = random.Random(f"context:{seed}")
        rects = [lot_rect(b["spec"]) for b in buildings]
        self.x0, self.y0 = min(r[0] for r in rects), min(r[1] for r in rects)
        self.x1, self.y1 = max(r[2] for r in rects), max(r[3] for r in rects)
        fronts = sorted({round(r[1], 2) for r in rects})
        low = min([p.z for b in buildings for p in bounds(b["objects"]["props"])] or [0.0])
        self.z = min(0.0, max(-0.6, low))
        z = self.z
        batch = Batch("ctx", self.col)
        far = 700.0
        batch.face("base", [(-far, -far, z - 0.012), (far, -far, z - 0.012), (far, far, z - 0.012), (-far, far, z - 0.012)])
        gap = 9.0
        xl, xr = self.x0 - gap, self.x1 + gap
        yf, yb = self.y0 - gap, self.y1 + gap
        # streets along the rows and round the block
        self.roads_y = []
        for front in fronts:
            behind = [r[3] for r in rects if r[1] < front - 0.1]
            near = max(behind) + 1.4 if behind else yf + 1.4
            self.roads_y.append((max(near, front - 7.6), front - 0.25))
        self.roads_y.append((self.y1 + 1.4, yb - 0.4))
        for a, b in self.roads_y:
            self._road(batch, -250, a, 250, b, along_x=True)
        for a, b in ((xl + 0.4, self.x0 - 1.4), (self.x1 + 1.4, xr - 0.4)):
            self._road(batch, a, -250, b, 250, along_x=False)
        self.rects = rects
        if neighbours:
            self._neighbours(batch, rng, xl, xr, yf, yb)
        squares = self._squares(batch, fronts)
        batch.finish()
        self._dressing(rng, xl, xr, squares)

    def _squares(self, batch, fronts):
        """The open ends of the shorter streets: a paved square, to be planted."""
        out = []
        for front in fronts:
            row = [r for r in self.rects if abs(r[1] - front) < 0.1]
            depth = max(r[3] for r in row) - front
            for a, b in ((self.x0, min(r[0] for r in row)), (max(r[2] for r in row), self.x1)):
                if b - a > 5.0:
                    batch.box("pavement", a + 0.5, front, self.z - 0.005, b - 0.5, front + depth, min(0.0, self.z + 0.1))
                    out.append((a + 2.0, front + 2.0, b - 2.0, front + depth - 2.0))
        return out

    def _road(self, batch, x0, y0, x1, y1, along_x):
        z = self.z - 0.008 + (0.0 if along_x else 0.001)
        batch.face("road", [(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)])
        length = (x1 - x0) if along_x else (y1 - y0)
        mid = (y0 + y1) / 2 if along_x else (x0 + x1) / 2
        u = 0.0
        while u < length:
            if along_x:
                batch.face("paint", [(x0 + u, mid - 0.07, z + .002), (x0 + u + 1.8, mid - 0.07, z + .002),
                                     (x0 + u + 1.8, mid + 0.07, z + .002), (x0 + u, mid + 0.07, z + .002)])
            else:
                batch.face("paint", [(mid - 0.07, y0 + u, z + .003), (mid + 0.07, y0 + u, z + .003),
                                     (mid + 0.07, y0 + u + 1.8, z + .003), (mid - 0.07, y0 + u + 1.8, z + .003)])
            u += 5.0

    def _neighbours(self, batch, rng, xl, xr, yf, yb):
        def row(x_from, x_to, y_from, depth, heights, tall=0.0):
            x = x_from
            while x < x_to - 8:
                w = min(rng.uniform(11, 24), x_to - x)
                h = rng.uniform(*heights)
                if rng.random() < tall:
                    w, h = rng.uniform(12, 17), rng.uniform(36, 60)
                d = rng.uniform(*depth)
                batch.box("pavement", x - 0.6, y_from - 0.6, self.z - 0.01, x + w + 0.6, y_from + d + 1.4, self.z + 0.12)
                neighbour(batch, rng, x + 0.9, y_from + 1.0, x + w - 0.9, y_from + d, h, self.z + 0.12)
                x += w + (7.0 if rng.random() < 0.18 else 0.4)

        # behind
        y = yb
        for k in range(4):
            row(xl - 90, xr + 90, y, (13, 18), (8, 24) if k == 0 else (7, 28), tall=0.06 if k == 0 else 0.16)
            y += 32
        # in front, kept low so the block stays in sight
        y = yf - 17
        for k in range(3):
            row(xl - 80, xr + 80, y, (11, 13), (4.0, 7.5))
            y -= 24
        # both sides
        for x_from, x_to in ((xl - 90, xl), (xr, xr + 90)):
            y = yf + 0.5
            while y < yb - 14:
                row(x_from, x_to, y, (13, 19), (6, 17))
                y += 25

    def _dressing(self, rng, xl, xr, squares):
        trees = [_tree_mesh(rng, f"tree{i}") for i in range(4)]
        cars = [_car_mesh("car0", 4.4, 0.55), _car_mesh("car1", 3.9, 0.68), _car_mesh("car2", 5.2, 0.45)]
        person = _person_mesh("person")

        def put(mesh, x, y, z, rot=0.0, scale=1.0):
            if self.keep_clear and mesh not in cars:
                cx, cy, radius = self.keep_clear
                if math.hypot(x - cx, y - cy) < radius:
                    return
            obj = bpy.data.objects.new(f"ctx_{mesh.name}", mesh)
            obj.location, obj.rotation_euler, obj.scale = (x, y, z), (0, 0, rot), (scale,) * 3
            self.col.objects.link(obj)

        for a, b in self.roads_y:
            x = xl - 70
            while x < xr + 70:
                x += rng.uniform(7, 16)
                outside = x < self.x0 - 1.5 or x > self.x1 + 1.5
                if rng.random() < 0.4:
                    put(rng.choice(cars), x, rng.choice((a + 1.3, b - 1.3)), self.z - 0.008, rng.choice((0.0, math.pi)))
                if outside and rng.random() < 0.8:
                    put(rng.choice(trees), x + 3, b + 0.2, self.z, rng.uniform(0, 6), rng.uniform(0.8, 1.25))
        for side in (self.x0 - 0.8, self.x1 + 0.8):
            y = self.y0 - 40
            while y < self.y1 + 40:
                y += rng.uniform(5, 9)
                put(rng.choice(trees), side, y, self.z, rng.uniform(0, 6), rng.uniform(0.75, 1.15))
        for _ in range(40):
            a, b = rng.choice(self.roads_y)
            put(person, rng.uniform(self.x0, self.x1), b + rng.uniform(0.5, 1.3), 0.0, rng.uniform(0, 6),
                rng.uniform(0.94, 1.05))
        for x0, y0, x1, y1 in squares:
            for _ in range(int((x1 - x0) * (y1 - y0) / 28)):
                put(rng.choice(trees), rng.uniform(x0, x1), rng.uniform(y0, y1), 0.0, rng.uniform(0, 6),
                    rng.uniform(0.8, 1.3))
            for _ in range(3):
                put(person, rng.uniform(x0, x1), rng.uniform(y0, y1), 0.0, rng.uniform(0, 6))

    def remove(self):
        drop_collection(self.col)


# ================================================================ the views

KEY_DIR = (0.55, -0.50, 0.66)


def view_aerial(buildings, out, seed):
    street = Street(buildings, seed)
    lights = Lights(sky=0.55, key=2.3, key_dir=KEY_DIR, dome=1.1, ao=3.0)
    cam = camera((1600, 1200), lens=135)
    objs = [o for b in buildings for o in objects_of(b)]
    lo, hi, _ = box_points(bounds(objs))
    pts = []
    for b in buildings:
        pts += box_points(bounds(objects_of(b)))[2]
    aim(cam, pts, azimuth=-30, elevation=36, margin=-0.02)
    shoot(out / "aerial.png")
    bpy.data.objects.remove(cam)
    lights.remove()
    street.remove()


def _whiten(objs):
    """Turn buildings into white neighbours for one picture; returns what puts them back."""
    changed = []
    for obj in objs:
        for slot in obj.material_slots:
            name = slot.material.name if slot.material else "wall"
            changed.append((slot, slot.link, slot.material if slot.link == "OBJECT" else None))
            slot.link = "OBJECT"
            slot.material = mat("white_glass" if name == "glass" else "white")

    def back():
        for slot, link, own in changed:
            if link == "OBJECT":
                slot.material = own
            else:
                slot.material = None
                slot.link = link

    return back


def view_feature(buildings, out, seed, name, wants, res, azimuth, elevation, room):
    """One building of the block in clay, everything round it white: how references 2 and 3 show theirs.
    wants: tests on a spec, the first that any building passes wins."""
    chosen = None
    for want in wants:
        fits = [b for b in buildings if want(b["spec"])]
        if fits:
            chosen = max(fits, key=lambda b: b["spec"]["floors"])
            break
    chosen = chosen or max(buildings, key=lambda b: b["spec"]["floors"])
    street = Street(buildings, seed)
    back = _whiten([o for b in buildings if b is not chosen for o in objects_of(b)])
    lights = Lights(sky=0.55, key=2.3, key_dir=KEY_DIR, dome=1.1, ao=3.0)
    cam = camera(res, lens=120)
    lo, hi, _ = box_points(bounds(objects_of(chosen)))
    wide = (hi.x - lo.x) * room[0]
    deep = (hi.y - lo.y) * room[0]
    pts = [Vector((x, y, z)) for x in (lo.x - wide, hi.x + wide) for y in (lo.y - deep, hi.y + deep) for z in (0.0,)]
    pts += box_points(bounds(objects_of(chosen)))[2]
    pts.append(Vector(((lo.x + hi.x) / 2, (lo.y + hi.y) / 2, hi.z * (1 + room[1]))))
    aim(cam, pts, azimuth=azimuth, elevation=elevation, margin=0.0)
    shoot(out / f"{name}.png")
    bpy.data.objects.remove(cam)
    lights.remove()
    back()
    street.remove()


def view_object(buildings, trio, out, seed):
    group = trio or buildings[:3]
    others = [o for b in buildings + trio if b not in group for o in objects_of(b)]
    hide(others, True)
    hide([o for b in group for o in objects_of(b)], False)
    col = scene_collection("slab")
    rects = [lot_rect(b["spec"]) for b in group]
    batch = Batch("slab", col)
    low = min([p.z for b in group for p in bounds(b["objects"]["props"])] or [0.0])
    batch.box("ground", min(r[0] for r in rects) - 0.6, min(r[1] for r in rects) - 0.8, min(low, 0.0) - 0.45,
              max(r[2] for r in rects) + 0.6, max(r[3] for r in rects) + 0.6, min(low, 0.0) - 0.004)
    batch.finish()
    lights = Lights(sky=0.28, key=3.2, key_dir=(-0.75, -0.35, 0.55), key_angle=9.0, dome=0.55,
                    key_colour=(1.0, 0.92, 0.82), ao=2.0)
    cam = camera((1600, 1200), lens=110)
    pts = bounds([o for b in group for o in objects_of(b)]) + bounds(list(col.objects))
    aim(cam, pts, azimuth=34, elevation=24, margin=0.05)
    shoot(out / "object.png", transparent=True)
    bpy.data.objects.remove(cam)
    lights.remove()
    drop_collection(col)
    hide(others, False)
    hide([o for b in trio for o in objects_of(b)], True)


def view_street(buildings, out, seed):
    rows = {}
    for b in buildings:
        rows.setdefault(round(b["spec"]["placement"]["y"], 1), []).append(b)
    ys = sorted(rows)
    row_y = ys[1] if len(ys) > 1 else ys[0]
    row = sorted(rows[row_y], key=lambda b: b["spec"]["placement"]["x"])
    x0 = lot_rect(row[0]["spec"])[0]
    eye = Vector((x0 - 5.0, row_y - 6.4, 1.7))  # a person standing in the road
    street = Street(buildings, seed, keep_clear=(eye.x + 4.0, eye.y, 11.0))
    lights = Lights(sky=0.7, key=2.0, key_dir=(-0.45, -0.60, 0.62), dome=1.1, ao=2.0)
    cam = camera((1600, 1100), lens=21)
    target = Vector((eye.x + 20.0, row_y + 5.0, 1.7))  # level, so uprights stay upright
    cam.location = eye
    cam.rotation_euler = (target - eye).to_track_quat("-Z", "Y").to_euler()
    cam.data.shift_y = 0.23
    shoot(out / "street.png")
    bpy.data.objects.remove(cam)
    lights.remove()
    street.remove()


def _pick_for_cutaway(buildings):
    def first(*wants):
        for sector, use, size in wants:
            for b in buildings:
                s = b["spec"]
                if (sector in (None, s["sector"])) and (use in (None, s["use"])) and (size in (None, s["size"])):
                    return b
        return None

    picked = [first(("suburb", "mixed", 2), (None, None, 2), (None, None, 1)),
              first(("old_town", "residential", 3), (None, "mixed", 3), (None, None, 3)),
              first(("modern", "residential", 4), (None, "residential", 4), (None, None, 4))]
    picked = list(dict.fromkeys([b["spec"]["id"] for b in picked if b]))
    chosen = [b for i in picked for b in buildings if b["spec"]["id"] == i]
    return chosen or buildings[:3]


def _sliced(building, col, shift):
    """Copies of the building with the front and the roof cut away; the cut faces are dark."""
    spec = building["spec"]
    front = min(p[1] for p in spec["footprint"])
    back = max(p[1] for p in spec["footprint"])
    cut_y = front + min(0.22 * (back - front), spec["wall_t"] + 2.2)
    cut_z = spec["ground_h"] + (spec["floors"] - 1) * spec["floor_h"] - 0.45
    to_lot = building["root"].matrix_world.inverted()
    depsgraph = bpy.context.evaluated_depsgraph_get()
    made = []
    for role, objs in building["objects"].items():
        if role == "props":
            continue  # the pavement and its furniture would only hide the rooms
        for obj in objs:
            if obj.type != "MESH":
                continue
            mesh = bpy.data.meshes.new_from_object(obj.evaluated_get(depsgraph), depsgraph=depsgraph)
            mesh.transform(to_lot @ obj.matrix_world)
            materials = [s.material for s in obj.material_slots] or [mat("wall")]
            mesh.materials.clear()
            for m in materials:
                mesh.materials.append(m)
            mesh.materials.append(mat("section"))
            bm = bmesh.new()
            bm.from_mesh(mesh)
            for co, normal in (((0, cut_y, 0), (0, -1, 0)), ((0, 0, cut_z), (0, 0, 1))):
                geom = bm.verts[:] + bm.edges[:] + bm.faces[:]
                res = bmesh.ops.bisect_plane(bm, geom=geom, plane_co=co, plane_no=normal, clear_outer=True,
                                             dist=1e-5)
                cut = [e for e in res["geom_cut"] if isinstance(e, bmesh.types.BMEdge) and e.is_valid
                       and e.is_boundary]
                if cut:
                    filled = bmesh.ops.triangle_fill(bm, edges=cut, use_beauty=True, use_dissolve=False,
                                                     normal=normal)
                    for face in filled["geom"]:
                        if isinstance(face, bmesh.types.BMFace):
                            face.material_index = len(materials)
            empty = not bm.faces
            bm.to_mesh(mesh)
            bm.free()
            if empty:
                bpy.data.meshes.remove(mesh)
                continue
            mesh.transform(Matrix.Translation(shift))
            copy = bpy.data.objects.new("cut_" + obj.name, mesh)
            col.objects.link(copy)
            made.append(copy)
    return made


def view_cutaway(buildings, trio, out, seed):
    chosen = _pick_for_cutaway(buildings)
    everything = [o for b in buildings + trio for o in objects_of(b)]
    col = scene_collection("cutaway")
    x, made = 0.0, []
    for b in chosen:
        foot = b["spec"]["footprint"]
        left, right = min(p[0] for p in foot), max(p[0] for p in foot)
        front = min(p[1] for p in foot)
        made += _sliced(b, col, Vector((x - left, -front, 0.0)))
        x += right - left + 4.0
    bpy.context.view_layer.update()
    hide(everything, True)
    batch = Batch("cutbase", col)
    low = min([p.z for p in bounds(made)] or [0.0])
    batch.face("pavement", [(-400, -400, low - 0.01), (400, -400, low - 0.01), (400, 400, low - 0.01),
                            (-400, 400, low - 0.01)])
    batch.finish()
    lights = Lights(sky=0.45, key=1.9, key_dir=(-0.35, -0.75, 0.55), dome=0.9, ao=1.2)
    cam = camera((1600, 1000), lens=120)
    aim(cam, bounds(made), azimuth=-18, elevation=24, margin=0.03)
    shoot(out / "cutaway.png")
    bpy.data.objects.remove(cam)
    lights.remove()
    drop_collection(col)
    hide(everything, False)
    hide([o for b in trio for o in objects_of(b)], True)


def view_catalogue(buildings, trio, out, seed):
    everything = [o for b in buildings + trio for o in objects_of(b)]
    col = scene_collection("plinth")
    batch = Batch("plinth", col)
    low = min([p.z for b in buildings for p in bounds(b["objects"]["props"])] or [0.0])
    z = min(low, 0.0) - 0.01
    batch.face("base", [(-900, -900, z), (900, -900, z), (900, 900, z), (-900, 900, z)])
    batch.finish()
    lights = Lights(sky=0.6, key=2.2, key_dir=KEY_DIR, dome=1.1, ao=2.0)
    cam = camera((480, 600), lens=90)
    folder = out / "tiles"
    folder.mkdir(exist_ok=True)
    for old in folder.glob("*.png"):
        old.unlink()
    index = []
    for i, b in enumerate(buildings):
        s = b["spec"]
        hide(everything, True)
        hide(objects_of(b), False)
        side = 34 if s.get("corner") == "right" else -34
        # framed on the building itself, with a little of its pavement
        body = [o for role, objs in b["objects"].items() if role != "props" for o in objs]
        lo, hi, _ = box_points(bounds(body))
        grow = 1.5
        corners = [Vector((x, y, zz)) for x in (lo.x - grow, hi.x + grow) for y in (lo.y - grow, hi.y + grow)
                   for zz in (0.0,)] + box_points(bounds(body))[2]
        aim(cam, corners, azimuth=side, elevation=24, margin=0.04)
        name = f"{i:02d}_{s['id']}.png"
        shoot(folder / name)
        height = s["ground_h"] + (s["floors"] - 1) * s["floor_h"]
        index.append({"file": name, "id": s["id"], "title": f"{s['sector'].replace('_', ' ')} · {s['use']} · size {s['size']}",
                      "sub": f"{s['id']}  {s['floors']} floors  {height:.0f} m  {s.get('shape', '')}  {s['roof']['kind']}  "
                             f"{b['info']['triangles'] // 1000}k tris"})
    (folder / "tiles.json").write_text(json.dumps(index, indent=1), encoding="utf-8")
    bpy.data.objects.remove(cam)
    lights.remove()
    drop_collection(col)
    hide(everything, False)
    hide([o for b in trio for o in objects_of(b)], True)


def render_all(buildings, trio, out: Path, views, seed, what):
    clay_materials()
    engine()
    trio_objs = [o for b in trio for o in objects_of(b)]
    hide(trio_objs, True)
    bpy.context.view_layer.update()
    if "aerial" in views:
        view_aerial(buildings, out, seed)
    if "feature" in views:
        view_feature(buildings, out, seed, "like_ref2",
                     (lambda s: s["sector"] == "modern" and s["use"] == "residential" and s["size"] == 4,
                      lambda s: s["sector"] == "modern" and s["size"] == 4, lambda s: s["size"] == 4),
                     (960, 1200), -34, 38, (0.55, 0.45))
        view_feature(buildings, out, seed, "like_ref3",  # reference 3 is glass over a brick base
                     (lambda s: s["size"] == 5 and s.get("style", {}).get("wall") == "curtain",
                      lambda s: s.get("style", {}).get("wall") == "curtain", lambda s: s["size"] == 5),
                     (800, 1200), -36, 34, (0.45, 0.25))
    if "street" in views:
        view_street(buildings, out, seed)
    if "object" in views:
        view_object(buildings, trio, out, seed)
    if "cutaway" in views:
        view_cutaway(buildings, trio, out, seed)
    if "catalogue" in views:
        engine(24)
        view_catalogue(buildings, trio, out, seed)
    (out / "render.json").write_text(json.dumps({"seed": seed, "what": what, "buildings": len(buildings)}),
                                     encoding="utf-8")


# ================================================================ the sheet (plain python, Pillow)

def compose(out: Path):
    from PIL import Image, ImageDraw, ImageFont

    def font(size, bold=False):
        for name in (("arialbd.ttf" if bold else "arial.ttf"), "DejaVuSans.ttf"):
            try:
                return ImageFont.truetype(name, size)
            except OSError:
                pass
        return ImageFont.load_default()

    def flat(path, back=(0, 0, 0)):
        image = Image.open(path).convert("RGBA")
        under = Image.new("RGBA", image.size, (*back, 255))
        under.alpha_composite(image)
        return under.convert("RGB")

    info = json.loads((out / "render.json").read_text(encoding="utf-8")) if (out / "render.json").exists() else {}
    if (out / "object.png").exists():
        flat(out / "object.png").save(out / "object.png")

    index_file = out / "tiles" / "tiles.json"
    catalogue = None
    if index_file.exists():
        tiles = json.loads(index_file.read_text(encoding="utf-8"))
        cols = min(5, len(tiles))
        rows = math.ceil(len(tiles) / cols)
        tw, th, cap = 480, 600, 62
        catalogue = Image.new("RGB", (cols * tw + (cols + 1) * 8, rows * (th + cap) + (rows + 1) * 8), (28, 28, 30))
        draw = ImageDraw.Draw(catalogue)
        for i, tile in enumerate(tiles):
            x, y = 8 + (i % cols) * (tw + 8), 8 + (i // cols) * (th + cap + 8)
            catalogue.paste(flat(out / "tiles" / tile["file"]), (x, y))
            draw.text((x + 8, y + th + 6), tile["title"], font=font(24, True), fill=(245, 245, 245))
            draw.text((x + 8, y + th + 36), tile["sub"], font=font(17), fill=(185, 185, 190))
        catalogue.save(out / "catalogue.png")

    # each reference beside our picture of the same kind, at the same height; then the block and the street
    pairs = [("Reference 1", REFS[0], "object.png", "Ours: old-town corner block, size 3"),
             ("Reference 2", REFS[1], "like_ref2.png", "Ours: a modern block of the street, neighbours white"),
             ("Reference 3", REFS[2], "like_ref3.png", "Ours: the centre tower, neighbours white")]
    wide = [("aerial.png", "The 15 buildings on one block layout: every sector and use, sizes 1 to 5"),
            ("street.png", "From the street, eye height 1.7 m"),
            ("cutaway.png", "Cutaway: front and roof off")]
    sheet_w, pad, head, row_h = 2400, 16, 48, 1000
    pairs = [p for p in pairs if (out / p[2]).exists()]
    wide = [w for w in wide if (out / w[0]).exists()]

    def scaled(image, w, h):
        k = min(w / image.width, h / image.height)
        return image.resize((round(image.width * k), round(image.height * k)), Image.LANCZOS)

    blocks = []  # (label, label colour, image, label2, image2)
    for ref_name, ref, ours, ours_name in pairs:
        left, right = flat(ref), flat(out / ours)
        # one height for the two, as large as the width allows
        height = min(row_h, (sheet_w - 3 * pad) / (left.width / left.height + right.width / right.height))
        blocks.append([(ref_name, (255, 210, 140), scaled(left, sheet_w, height)),
                       (ours_name, (245, 245, 245), scaled(right, sheet_w, height))])
    for name, label in wide:
        blocks.append([(label, (245, 245, 245), scaled(flat(out / name), sheet_w - 2 * pad, 1650))])
    if blocks:
        tall = [max(item[2].height for item in block) for block in blocks]
        sheet = Image.new("RGB", (sheet_w, head + sum(t + head + pad for t in tall)), (28, 28, 30))
        draw = ImageDraw.Draw(sheet)
        draw.text((pad, 10), f"S011  ·  procedural buildings, clay  ·  seed {info.get('seed', '?')}  ·  "
                             f"{info.get('buildings', '?')} buildings", font=font(30, True), fill=(255, 255, 255))
        y = head
        for block, height in zip(blocks, tall):
            width = sum(item[2].width for item in block) + pad * (len(block) - 1)
            x = (sheet_w - width) // 2
            for label, colour, image in block:
                draw.text((x, y + 12), label, font=font(26, True), fill=colour)
                sheet.paste(image, (x, y + head))
                x += image.width + pad
            y += height + head + pad
        sheet.save(out / "sheet.png")
    print("COMPOSED", out)


if __name__ == "__main__" and "--compose" in sys.argv:
    compose(Path(sys.argv[sys.argv.index("--compose") + 1]))
