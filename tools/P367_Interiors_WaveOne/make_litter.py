"""P367: the low-poly litter models, one glb each in assets/litter/, painted from atlas.png (litter_atlas.py).

    & (& tools\\blender.ps1) -b -P tools\\P367_Interiors_WaveOne\\make_litter.py [-- --sheet work\\gated\\P367\\litter.png]

Metres, z up, standing on z = 0 with the origin under the middle. No collision. Triangles: a few for flat things, at
most about 200 for the rest. The names are the ones DefaultGame.ini's litter table uses
([/Script/MakeAlive.MACityLitterSettings]).
"""
import math
import random
import sys
from pathlib import Path

import bpy
import bmesh
from mathutils import Matrix, Vector, noise

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "assets" / "litter"
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.dont_write_bytecode = True
N = 8


def cells():
    text = (Path(__file__).resolve().parent / "litter_atlas.py").read_text(encoding="utf-8")
    block = text.split("CELLS = [", 1)[1].split("]", 1)[0]
    return [w.strip().strip('"') for w in block.split(",") if w.strip()]


CELLS = cells()
RNG = random.Random(367)


def uv_rect(name, inset=0.03):
    i = CELLS.index(name)
    cx, cy = i % N, i // N
    u0, u1 = (cx + inset) / N, (cx + 1 - inset) / N
    v1, v0 = 1.0 - (cy + inset) / N, 1.0 - (cy + 1 - inset) / N  # Blender's v runs up, the picture's rows down
    return u0, v0, u1, v1


class Model:
    def __init__(self, name):
        self.name = name
        self.bm = bmesh.new()
        self.uv = self.bm.loops.layers.uv.new("UVMap")

    def face(self, pts, cell, uvs=None):
        """uvs: (s, t) in 0..1 inside the cell for each corner; default: projected on the face's own plane."""
        verts = [self.bm.verts.new(p) for p in pts]
        f = self.bm.faces.new(verts)
        if uvs is None:
            f.normal_update()
            n = f.normal
            a = n.orthogonal().normalized()
            if abs(n.z) < 0.9:
                a = Vector((0, 0, 1)).cross(n).normalized()
            else:
                a = Vector((1, 0, 0))
            b = n.cross(a).normalized()
            xy = [(Vector(p).dot(a), Vector(p).dot(b)) for p in pts]
            x0, x1 = min(p[0] for p in xy), max(p[0] for p in xy)
            y0, y1 = min(p[1] for p in xy), max(p[1] for p in xy)
            uvs = [((x - x0) / max(x1 - x0, 1e-6), (y - y0) / max(y1 - y0, 1e-6)) for x, y in xy]
        u0, v0, u1, v1 = uv_rect(cell)
        for loop, (s, t) in zip(f.loops, uvs):
            loop[self.uv].uv = (u0 + (u1 - u0) * s, v0 + (v1 - v0) * t)
        return f

    def box(self, lo, hi, cell, top=None, mat=None, jitter=0.0):
        x0, y0, z0 = lo
        x1, y1, z1 = hi
        c = [Vector(p) for p in ((x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0),
                                 (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1))]
        if jitter:
            c = [p + Vector((RNG.uniform(-jitter, jitter), RNG.uniform(-jitter, jitter),
                             RNG.uniform(-jitter, jitter) if p.z > z0 else 0)) for p in c]
        if mat:
            c = [mat @ p for p in c]
        for idx, name in (((0, 3, 2, 1), cell), ((4, 5, 6, 7), top or cell), ((0, 1, 5, 4), cell),
                          ((1, 2, 6, 5), cell), ((2, 3, 7, 6), cell), ((3, 0, 4, 7), cell)):
            self.face([c[i] for i in idx], name)

    def tube(self, sections, sides, cell, cap_cell=None, mat=None):
        """sections: (z, radius) from the bottom up."""
        mat = mat or Matrix.Identity(4)
        rings = [[mat @ Vector((r * math.cos(2 * math.pi * i / sides), r * math.sin(2 * math.pi * i / sides), z))
                  for i in range(sides)] for z, r in sections]
        z0, z1 = sections[0][0], sections[-1][0]
        for k in range(len(rings) - 1):
            ta, tb = (sections[k][0] - z0) / (z1 - z0), (sections[k + 1][0] - z0) / (z1 - z0)
            for i in range(sides):
                j = (i + 1) % sides
                self.face([rings[k][i], rings[k][j], rings[k + 1][j], rings[k + 1][i]], cell,
                          [(i / sides, ta), ((i + 1) / sides, ta), ((i + 1) / sides, tb), (i / sides, tb)])
        cap = cap_cell or cell
        self.face(list(reversed(rings[0])), cap)
        self.face(rings[-1], cap)

    def sheet(self, w, d, cell, nx=1, ny=1, height=None, uv_turn=False):
        """A horizontal grid; height(u, v) lifts it."""
        def point(i, j):
            u, v = i / nx, j / ny
            z = height(u, v) if height else 0.0
            return Vector(((u - 0.5) * w, (v - 0.5) * d, z + 0.004))

        for j in range(ny):
            for i in range(nx):
                corners = [(i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)]
                self.face([point(a, b) for a, b in corners], cell,
                          [((b / ny, a / nx) if uv_turn else (a / nx, b / ny)) for a, b in corners])

    def export(self):
        me = bpy.data.meshes.new(self.name)
        bmesh.ops.remove_doubles(self.bm, verts=self.bm.verts, dist=1e-5)
        self.bm.normal_update()
        self.bm.to_mesh(me)
        self.bm.free()
        mat = bpy.data.materials.get("litter") or bpy.data.materials.new("litter")
        me.materials.append(mat)
        ob = bpy.data.objects.new(self.name, me)
        bpy.context.scene.collection.objects.link(ob)
        bpy.ops.object.select_all(action="DESELECT")
        ob.select_set(True)
        bpy.context.view_layer.objects.active = ob
        bpy.ops.export_scene.gltf(filepath=str(OUT / f"{self.name}.glb"), use_selection=True, export_format="GLB",
                                  export_materials="NONE", export_yup=True)
        tris = sum(len(p.vertices) - 2 for p in me.polygons)
        return ob, tris


def lumpy(u, v, amp, seed, edge=True):
    n = noise.noise(Vector((u * 3.1 + seed, v * 3.1, seed * 0.37)))
    fall = min(1.0, 4 * min(u, 1 - u, v, 1 - v) + (0.0 if edge else 1.0))
    return max(0.0, (n + 0.45) * amp * fall)


def models():
    out = []

    def add(m):
        out.append(m)

    # paper and pictures
    for name, cell, w, d, curl in (("paper_a", "paper_text", 0.21, 0.297, 0.012), ("paper_b", "paper_form", 0.21, 0.297, 0.03),
                                   ("paper_c", "paper_lined", 0.19, 0.26, 0.006), ("receipt", "receipt", 0.075, 0.24, 0.02),
                                   ("photo_a", "photo_land", 0.15, 0.10, 0.004), ("photo_b", "photo_room", 0.10, 0.14, 0.006)):
        m = Model(name)
        m.sheet(w, d, cell, 2, 3, lambda u, v, c=curl: c * ((u - 0.5) ** 2 * 2 + max(0.0, v - 0.7) * 1.4))
        add(m)
    for name, cell in (("folder_a", "folder_manila"), ("folder_b", "folder_blue")):
        m = Model(name)
        m.sheet(0.32, 0.24, cell, 1, 1)
        m.sheet(0.31, 0.23, cell, 2, 1, lambda u, v: 0.006 + 0.05 * max(0.0, u - 0.45))
        add(m)
    # cans (standing and lying: the placement turns some over)
    for name, cell in (("can_a", "can_red"), ("can_b", "can_blue"), ("can_c", "can_green")):
        m = Model(name)
        m.tube([(0.0, 0.031), (0.006, 0.034), (0.11, 0.034), (0.116, 0.031)], 10, cell, "can_top")
        add(m)
    m = Model("can_lying")
    m.tube([(-0.058, 0.031), (-0.05, 0.034), (0.05, 0.034), (0.058, 0.031)], 10, "can_green",
           "can_top", Matrix.Translation((0, 0, 0.034)) @ Matrix.Rotation(math.pi / 2, 4, "Y"))
    add(m)
    for name, cell in (("bottle_a", "bottle_green"), ("bottle_b", "bottle_brown"), ("bottle_c", "bottle_water")):
        m = Model(name)
        m.tube([(-0.12, 0.033), (-0.11, 0.037), (0.04, 0.037), (0.085, 0.013), (0.125, 0.013)], 8, cell, "cap",
               Matrix.Translation((0, 0, 0.037)) @ Matrix.Rotation(math.pi / 2, 4, "Y"))
        add(m)
    # packets: a puffed pillow bag, flat at the sealed ends
    for k, (name, cell) in enumerate((("packet_a", "packet_red"), ("packet_b", "packet_yellow"), ("packet_c", "packet_blue"))):
        m = Model(name)
        m.sheet(0.20, 0.14, cell, 5, 4, lambda u, v, k=k: 0.035 * math.sin(math.pi * u) ** 0.6 * math.sin(math.pi * v) ** 0.5
                + 0.012 * noise.noise(Vector((u * 5 + k, v * 5, 0))) * math.sin(math.pi * u))
        add(m)
    for name, cell, w, d, h, jit in (("box_flat", "cardboard", 0.34, 0.24, 0.025, 0.01), ("box_crushed", "cardboard", 0.22, 0.18, 0.09, 0.035),
                                     ("cereal", "cereal_box", 0.20, 0.29, 0.06, 0.006), ("medbox", "medbox", 0.12, 0.07, 0.045, 0.003),
                                     ("medbox_b", "medbox", 0.24, 0.17, 0.10, 0.008)):
        m = Model(name)
        m.box((-w / 2, -d / 2, 0), (w / 2, d / 2, h), cell, jitter=jit)
        add(m)
    for name, cell in (("book_a", "book_red"), ("book_b", "book_blue")):
        m = Model(name)
        m.box((-0.077, -0.112, 0.004), (0.072, 0.112, 0.033), "book_pages")
        m.box((-0.082, -0.117, 0.0), (0.078, 0.117, 0.004), cell)
        m.box((-0.082, -0.117, 0.033), (0.078, 0.117, 0.037), cell)
        m.box((-0.082, -0.117, 0.004), (-0.077, 0.117, 0.033), cell)
        add(m)
    m = Model("book_open")
    m.sheet(0.33, 0.23, "book_red", 1, 1)
    m.sheet(0.31, 0.215, "book_pages", 8, 1, lambda u, v: 0.004 + 0.022 * math.sin(math.pi * abs(u - 0.5) * 2) ** 0.7 * (1 - abs(u - 0.5)))
    add(m)
    # dishes
    m = Model("plate")
    m.tube([(0.0, 0.075), (0.008, 0.095), (0.022, 0.13), (0.026, 0.128)], 12, "plate")
    add(m)
    m = Model("plate_broken")
    for k in range(5):
        a0, a1 = k * 1.26, k * 1.26 + 1.0
        off = Vector((RNG.uniform(-0.06, 0.06), RNG.uniform(-0.06, 0.06), 0))
        p = [Vector((0, 0, 0.005)), Vector((0.11 * math.cos(a0), 0.11 * math.sin(a0), 0.016)),
             Vector((0.12 * math.cos(a1), 0.12 * math.sin(a1), 0.012))]
        m.face([q + off for q in p], "plate")
    add(m)
    m = Model("mug")
    m.tube([(0.0, 0.036), (0.004, 0.04), (0.095, 0.042)], 10, "mug")
    for i, (x, z) in enumerate(((0.04, 0.075), (0.066, 0.062), (0.066, 0.038), (0.04, 0.025))):
        if i:
            px, pz = ((0.04, 0.075), (0.066, 0.062), (0.066, 0.038), (0.04, 0.025))[i - 1]
            m.face([(px, -0.006, pz), (x, -0.006, z), (x, 0.006, z), (px, 0.006, pz)], "mug")
    add(m)
    # toys
    m = Model("toy_block")
    m.box((-0.035, -0.035, 0.0), (0.035, 0.035, 0.07), "toy_red", top="toy_yellow")
    m.box((0.05, -0.02, 0.0), (0.115, 0.045, 0.065), "toy_yellow", top="toy_red", mat=Matrix.Rotation(0.4, 4, "Z"))
    add(m)

    def ball(m, centre, radius, cell, sub=2):
        bm = bmesh.new()
        bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=radius)
        for f in bm.faces:
            pts = [v.co + Vector(centre) for v in f.verts]
            uvs = []
            for v in f.verts:
                d = v.co.normalized()
                uvs.append((0.5 + math.atan2(d.y, d.x) / (2 * math.pi) * 0.9, 0.5 + d.z * 0.48))
            m.face(pts, cell, uvs)
        bm.free()

    m = Model("ball")
    ball(m, (0, 0, 0.09), 0.09, "ball")
    add(m)
    m = Model("teddy")  # sitting
    ball(m, (0, 0, 0.085), 0.085, "toy_fur")
    ball(m, (0, 0.005, 0.215), 0.062, "toy_fur")
    for x in (-1, 1):
        ball(m, (x * 0.052, 0.0, 0.272), 0.024, "toy_fur", 1)
        ball(m, (x * 0.092, -0.02, 0.12), 0.034, "toy_fur", 1)
        ball(m, (x * 0.06, -0.085, 0.035), 0.037, "toy_fur", 1)
    add(m)
    # clothes and bedding: rumpled heaps and shirts lying flat
    for k, (name, cell, w, d, h) in enumerate((("heap_a", "cloth_denim", 0.55, 0.42, 0.11), ("heap_b", "cloth_check", 0.45, 0.45, 0.09),
                                               ("heap_c", "cloth_olive", 0.60, 0.38, 0.08), ("heap_d", "cloth_white", 0.90, 0.70, 0.13))):
        m = Model(name)
        seed = 4.7 + k * 9.3

        def h_of(u, v, seed=seed, h=h):
            r = math.hypot((u - 0.5) * 2, (v - 0.5) * 2)
            fold = abs(noise.noise(Vector((u * 7 + seed, v * 7, seed))))
            return max(0.0, 1 - r * r) * h * (0.45 + 1.1 * fold)

        nx = ny = 9
        pts = {}
        for j in range(ny + 1):
            for i in range(nx + 1):
                u, v = i / nx, j / ny
                edge = i in (0, nx) or j in (0, ny)
                wob = 0.82 + 0.45 * noise.noise(Vector((u * 4 + seed, v * 4, 0)))
                x, y = (u - 0.5) * w, (v - 0.5) * d
                if edge:
                    x, y = x * wob, y * wob
                pts[i, j] = Vector((x + 0.02 * noise.noise(Vector((u * 9, v * 9, seed))), y, h_of(u, v) + 0.006))
        for j in range(ny):
            for i in range(nx):
                q = [(i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)]
                m.face([pts[p] for p in q], cell, [(a / nx, b / ny) for a, b in q])
        add(m)
    for name, cell in (("shirt_a", "cloth_grey"), ("shirt_b", "cloth_white"), ("trousers", "cloth_denim")):
        m = Model(name)
        if name == "trousers":
            outline = [(-0.19, 0.46), (0.19, 0.46), (0.24, -0.46), (0.07, -0.48), (0.01, 0.12), (-0.09, -0.46), (-0.28, -0.40)]
        else:
            outline = [(-0.10, 0.34), (0.10, 0.34), (0.25, 0.28), (0.46, 0.06), (0.36, -0.02), (0.23, 0.12),
                       (0.24, -0.34), (-0.22, -0.36), (-0.23, 0.12), (-0.38, 0.02), (-0.45, 0.14), (-0.25, 0.29)]
        verts = [Vector((x * 0.9, y * 0.9, 0.008 + 0.02 * abs(noise.noise(Vector((x * 9, y * 9, len(name))))))) for x, y in outline]
        xs, ys = [p.x for p in verts], [p.y for p in verts]
        m.face(verts, cell, [((p.x - min(xs)) / (max(xs) - min(xs)), (p.y - min(ys)) / (max(ys) - min(ys))) for p in verts])
        add(m)
    m = Model("pillow")
    for side, lift in ((1, 0.13), (-1, 0.0)):
        nx = ny = 6
        for j in range(ny):
            for i in range(nx):
                q = [(i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)]
                if side < 0:
                    q = list(reversed(q))
                pts = []
                for a, b in q:
                    u, v = a / nx, b / ny
                    puff = math.sin(math.pi * u) ** 0.5 * math.sin(math.pi * v) ** 0.5
                    pts.append(Vector(((u - 0.5) * 0.55 * (0.94 + 0.06 * abs(v - 0.5) * 2), (v - 0.5) * 0.4, 0.02 + side * 0.065 * puff + 0.005)))
                m.face(pts, "pillow", [(a / nx, b / ny) for a, b in q])
    add(m)
    # medical
    m = Model("bandage")
    m.tube([(-0.035, 0.03), (0.035, 0.03)], 10, "bandage", "bandage",
           Matrix.Translation((0, 0, 0.03)) @ Matrix.Rotation(math.pi / 2, 4, "X"))
    m.sheet(0.06, 0.30, "bandage", 1, 5, lambda u, v: 0.008 * abs(noise.noise(Vector((v * 6, u, 3)))))
    add(m)
    m = Model("glove")
    pts = [(-0.04, -0.11), (0.035, -0.11), (0.045, -0.02), (0.085, 0.02), (0.07, 0.045), (0.035, 0.02), (0.035, 0.10),
           (0.015, 0.105), (0.008, 0.045), (-0.002, 0.115), (-0.022, 0.112), (-0.022, 0.045), (-0.035, 0.095), (-0.055, 0.085),
           (-0.05, 0.0)]
    m.face([Vector((x, y, 0.006)) for x, y in pts], "glove")
    add(m)
    # wreckage
    for name, cell, count, size in (("rubble", "plaster", 9, 0.07), ("splinters", "wood", 6, 0.28), ("glass", "glass", 10, 0.06)):
        m = Model(name)
        for _ in range(count):
            at = Vector((RNG.uniform(-0.2, 0.2), RNG.uniform(-0.2, 0.2), 0))
            turn = Matrix.Translation(at) @ Matrix.Rotation(RNG.uniform(0, 6.3), 4, "Z")
            if name == "rubble":
                s = size * RNG.uniform(0.35, 1.0)
                m.box((-s / 2, -s / 3, 0), (s / 2, s / 3, s * 0.45), cell, mat=turn, jitter=s * 0.22)
            elif name == "splinters":
                s = size * RNG.uniform(0.4, 1.0)
                w = RNG.uniform(0.012, 0.035)
                m.face([turn @ Vector(p) for p in ((-s / 2, -w, 0.004), (s / 2, -w * 0.2, 0.012), (s * 0.3, w, 0.018), (-s / 2, w * 0.4, 0.006))], cell)
            else:
                s = size * RNG.uniform(0.3, 1.0)
                m.face([turn @ Vector(p) for p in ((0, 0, 0.004), (s, s * 0.1, 0.007), (s * 0.35, s * 0.6, 0.005))], cell)
        add(m)
    return out


def render_sheet(objects, path):
    scene = bpy.context.scene
    img = bpy.data.images.load(str(OUT / "atlas.png"))
    mat = bpy.data.materials["litter"]
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    tex = nodes.new("ShaderNodeTexImage")
    tex.image = img
    bsdf = nodes["Principled BSDF"]
    mat.node_tree.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    mat.node_tree.links.new(tex.outputs["Alpha"], bsdf.inputs["Alpha"])
    cols = 8
    for i, ob in enumerate(objects):
        ob.location = ((i % cols) * 0.8, -(i // cols) * 0.8, 0)
        label = bpy.data.curves.new(ob.name, "FONT")
        label.body = ob.name
        label.size = 0.07
        label.align_x = "CENTER"
        t = bpy.data.objects.new(ob.name + "_t", label)
        t.location = ((i % cols) * 0.8, -(i // cols) * 0.8 - 0.36, 0)
        scene.collection.objects.link(t)
    rows = (len(objects) + cols - 1) // cols
    cam = bpy.data.cameras.new("c")
    cam.type = "ORTHO"
    cam.ortho_scale = cols * 0.8 + 0.2
    c = bpy.data.objects.new("c", cam)
    c.location = ((cols - 1) * 0.4, -(rows - 1) * 0.4 - 4.0, 5.0)
    c.rotation_euler = (math.radians(38), 0, 0)
    scene.collection.objects.link(c)
    scene.camera = c
    sun = bpy.data.objects.new("s", bpy.data.lights.new("s", "SUN"))
    sun.data.energy = 3.0
    sun.rotation_euler = (math.radians(35), math.radians(25), 0)
    scene.collection.objects.link(sun)
    world = bpy.data.worlds.new("w")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs[0].default_value = (0.18, 0.18, 0.19, 1)
    scene.world = world
    scene.render.engine = "BLENDER_EEVEE_NEXT" if "BLENDER_EEVEE_NEXT" in [
        e.identifier for e in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items] else "BLENDER_EEVEE"
    scene.render.resolution_x = 1920
    scene.render.resolution_y = int(1920 * (rows * 0.8) / (cols * 0.8 + 0.2))
    scene.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    bpy.ops.wm.read_factory_settings(use_empty=True)
    OUT.mkdir(parents=True, exist_ok=True)
    objects, lines = [], []
    for m in models():
        ob, tris = m.export()
        objects.append(ob)
        lines.append((ob.name, tris))
    print("LITTER", len(objects), "models, triangles:", ", ".join(f"{n} {t}" for n, t in lines))
    if "--sheet" in argv:
        render_sheet(objects, Path(argv[argv.index("--sheet") + 1]).resolve())


main()
