"""S015 pictures, in Blender without a window: every building material on a cube and a small facade, and the
sector palettes as swatches. Blender's own render of the same patterns (Blender nodes, not the game's shader):
the game's look is judged on the shots (tools/shots/S015.gd).

    blender -b --factory-startup --python tools/buildings/material_sheet.py -- [--out DIR]

materials_walls.png, materials_roofs_metal_glass.png
                each kind (game/world/materials.gd KINDS) on a facade with a window and on a cube, labelled
palettes.png    each sector's palettes (homes, shops, brick, stone, trim, frames, roofs, metal)

The colours come from game/world/materials.gd's PALETTES (read from the file), so the sheet follows them.
"""
import math
import re
import sys
from pathlib import Path

import bpy
from mathutils import Vector

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
import kit_sheet as K  # noqa: E402  (scene reset, render)

OUT = ROOT / "library" / "gated" / "S015"
GD = ROOT / "game" / "world" / "materials.gd"
SECTORS = ["old_town", "centre", "modern", "suburb", "industrial"]


def palettes():
    """PALETTES from materials.gd: {sector: {family: [hex] or {res: [hex], com: [hex]}}}."""
    text = GD.read_text(encoding="utf-8")
    text = text[text.index("const PALETTES"):text.index("static var _cache")]
    out = {}
    for i, sector in enumerate(SECTORS):
        a = text.index('"%s": {' % sector)
        b = text.index('"%s": {' % SECTORS[i + 1]) if i + 1 < len(SECTORS) else len(text)
        block = text[a + len(sector) + 4:b]
        fams = {}
        for m in re.finditer(r'"(\w+)":\s*(\{[^}]*\}|\[[^\]]*\])', block):
            body = m.group(2)
            if body.startswith("{"):
                fams[m.group(1)] = {k: re.findall(r'"([0-9a-f]{6})"', v)
                                    for k, v in re.findall(r'"(res|com)":\s*\[([^\]]*)\]', body)}
            else:
                fams[m.group(1)] = re.findall(r'"([0-9a-f]{6})"', body)
        out[sector] = fams
    return out


def srgb(hexstr):
    c = [int(hexstr[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
    return tuple(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c) + (1.0,)


# kind: (label, sector, family, index, sub)
SHOWN = [
    ("plaster", "plaster, smooth", "centre", "plaster", 0, "res"),
    ("plaster_rough", "plaster, rough", "old_town", "plaster", 1, "res"),
    ("plaster_painted", "plaster, painted", "old_town", "plaster", 4, "res"),
    ("brick_running", "brick, running bond", "old_town", "brick", 0, None),
    ("brick_flemish", "brick, flemish bond", "old_town", "brick", 1, None),
    ("brick_english", "brick, english bond", "industrial", "brick", 0, None),
    ("ashlar", "stone, ashlar", "centre", "stone", 0, None),
    ("rubble", "stone, rubble", "old_town", "stone", 0, None),
    ("concrete", "concrete panels", "modern", "concrete", 0, None),
    ("concrete_board", "concrete, board-formed", "modern", "concrete", 1, None),
    ("siding", "wood siding", "suburb", "siding", 1, None),
    ("wood", "wood planks", "old_town", "floor", 0, None),
    ("wood_painted", "painted joinery", "old_town", "frame", 0, "res"),
    ("metal_painted", "painted metal", "old_town", "metal", 1, None),
    ("metal_bare", "bare metal", "centre", "metal", 0, None),
    ("sheet_corrugated", "corrugated sheet", "industrial", "sheet", 1, None),
    ("tiles_clay", "roof tiles, clay", "old_town", "tiles", 0, None),
    ("tiles_slate", "roof tiles, slate", "centre", "slate", 0, None),
    ("sheet_seam", "roof sheet, standing seam", "industrial", "sheet", 0, None),
    ("tar", "tar roof", "old_town", "tar", 0, None),
    ("paving", "paving (apron)", "centre", "ground", 0, None),
    ("plain", "interior wall, plain", "centre", "interior", 0, None),
    ("plain_floor", "interior floor, plain", "old_town", "floor", 1, None),
    ("glass", "window glass", None, None, 0, None),
]


class Nodes:
    def __init__(self, mat):
        self.nt = mat.node_tree
        self.nt.nodes.clear()
        self.out = self.n("ShaderNodeOutputMaterial")
        self.bsdf = self.n("ShaderNodeBsdfPrincipled")
        self.link(self.bsdf.outputs[0], self.out.inputs[0])

    def n(self, kind, **props):
        node = self.nt.nodes.new(kind)
        for k, v in props.items():
            setattr(node, k, v)
        return node

    def link(self, a, b):
        self.nt.links.new(a, b)

    def math(self, op, a, b=None):
        m = self.n("ShaderNodeMath", operation=op)
        for i, v in enumerate((a, b)):
            if v is None:
                continue
            if isinstance(v, (int, float)):
                m.inputs[i].default_value = v
            else:
                self.link(v, m.inputs[i])
        return m.outputs[0]

    def plane_uv(self):
        """The face's own frame: u along the face, v up it (x, y on a flat face), as in weather.gdshaderinc."""
        geo = self.n("ShaderNodeNewGeometry")
        sp = self.n("ShaderNodeSeparateXYZ")
        sn = self.n("ShaderNodeSeparateXYZ")
        self.link(geo.outputs["Position"], sp.inputs[0])
        self.link(geo.outputs["Normal"], sn.inputs[0])
        ax = self.math("ABSOLUTE", sn.outputs[0])
        ay = self.math("ABSOLUTE", sn.outputs[1])
        az = self.math("ABSOLUTE", sn.outputs[2])
        upright = self.math("SUBTRACT", 1.0, az)
        u_wall = self.math("ADD", self.math("MULTIPLY", sp.outputs[0], ay), self.math("MULTIPLY", sp.outputs[1], ax))
        u = self.mix(sp.outputs[0], u_wall, upright)
        v = self.mix(sp.outputs[1], sp.outputs[2], upright)
        c = self.n("ShaderNodeCombineXYZ")
        self.link(u, c.inputs[0])
        self.link(v, c.inputs[1])
        return c.outputs[0]

    def mix(self, a, b, t):
        # a + (b - a) * t
        return self.math("ADD", a, self.math("MULTIPLY", self.math("SUBTRACT", b, a), t))

    def bump(self, height, strength, distance=0.02):
        b = self.n("ShaderNodeBump")
        b.inputs["Strength"].default_value = strength
        b.inputs["Distance"].default_value = distance
        self.link(height, b.inputs["Height"])
        self.link(b.outputs[0], self.bsdf.inputs["Normal"])

    def noise(self, uv, scale, detail=4.0):
        t = self.n("ShaderNodeTexNoise")
        t.inputs["Scale"].default_value = scale
        t.inputs["Detail"].default_value = detail
        self.link(uv, t.inputs["Vector"])
        return t

    def brick(self, uv, w, h, mortar, c1, c2, mortar_c, offset=0.5, squash=1.0, squash_freq=2):
        """Blender's brick texture: rows `h` tall, bricks `w` long, every other row shifted by `offset`."""
        t = self.n("ShaderNodeTexBrick", offset=offset, squash=squash, squash_frequency=squash_freq)
        t.inputs["Scale"].default_value = 1.0
        t.inputs["Brick Width"].default_value = w
        t.inputs["Row Height"].default_value = h
        t.inputs["Mortar Size"].default_value = mortar
        t.inputs["Mortar Smooth"].default_value = 0.1
        t.inputs["Color1"].default_value = c1
        t.inputs["Color2"].default_value = c2
        t.inputs["Mortar"].default_value = mortar_c
        self.link(uv, t.inputs["Vector"])
        return t

    def color_times(self, color, factor_socket, lo, hi):
        """color * (lo + (hi - lo) * factor)."""
        f = self.math("ADD", lo, self.math("MULTIPLY", factor_socket, hi - lo))
        mx = self.n("ShaderNodeMix", data_type="RGBA", blend_type="MULTIPLY")
        mx.inputs[0].default_value = 1.0
        mx.inputs[6].default_value = color
        cmb = self.n("ShaderNodeCombineColor")
        for i in range(3):
            self.link(f, cmb.inputs[i])
        self.link(cmb.outputs[0], mx.inputs[7])
        return mx.outputs[2]


def darker(c, k):
    return (c[0] * k, c[1] * k, c[2] * k, 1.0)


def make_material(kind, color):
    mat = bpy.data.materials.new(kind)
    mat.use_nodes = True
    N = Nodes(mat)
    b = N.bsdf
    uv = N.plane_uv()
    rough = {"metal_bare": 0.35, "sheet_corrugated": 0.4, "sheet_seam": 0.35, "metal_painted": 0.45,
             "wood_painted": 0.55, "tiles_slate": 0.55, "plaster_painted": 0.72}.get(kind, 0.88)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = 0.9 if kind in ("metal_bare", "sheet_corrugated", "sheet_seam") else 0.0
    if kind == "glass":
        b.inputs["Base Color"].default_value = (0.62, 0.7, 0.72, 1)
        b.inputs["Roughness"].default_value = 0.04
        b.inputs["Alpha"].default_value = 0.3   # see-through, as the game's glass (no refraction)
        b.inputs["IOR"].default_value = 1.45
        for prop, value in (("surface_render_method", "BLENDED"), ("blend_method", "BLEND")):
            if hasattr(mat, prop):
                try:
                    setattr(mat, prop, value)
                except (TypeError, AttributeError):
                    pass
        return mat
    if kind.startswith("brick"):
        t = N.brick(uv, 0.225, 0.075, 0.01, color, darker(color, 0.78), (0.62, 0.58, 0.52, 1),
                    squash=0.5 if kind == "brick_english" else 1.0,
                    offset=0.25 if kind == "brick_flemish" else 0.5)
        N.link(t.outputs["Color"], b.inputs["Base Color"])
        N.bump(t.outputs["Fac"], 0.6, 0.01)
    elif kind in ("ashlar", "concrete", "concrete_board", "paving", "tiles_slate", "tiles_clay"):
        w, h, m = {"ashlar": (0.8, 0.38, 0.012), "concrete": (2.4, 1.2, 0.01), "concrete_board": (2.4, 0.15, 0.004),
                   "paving": (0.96, 0.48, 0.01), "tiles_slate": (0.3, 0.2, 0.008),
                   "tiles_clay": (0.22, 0.3, 0.01)}[kind]
        t = N.brick(uv, w, h, m, color, darker(color, 0.85), darker(color, 0.6),
                    offset=0.0 if kind.startswith("concrete") else 0.5)
        nz = N.noise(uv, 9.0)
        col = N.color_times(color, nz.outputs["Fac"], 0.85, 1.1)
        mx = N.n("ShaderNodeMix", data_type="RGBA", blend_type="MULTIPLY")
        mx.inputs[0].default_value = 1.0
        N.link(t.outputs["Color"], mx.inputs[6])
        N.link(col, mx.inputs[7])
        N.link(mx.outputs[2], b.inputs["Base Color"])
        h_sock = t.outputs["Fac"]
        if kind == "tiles_clay":
            wave = N.n("ShaderNodeTexWave", wave_type="BANDS", bands_direction="X")
            wave.inputs["Scale"].default_value = 2 * math.pi / (10 * 0.22)  # Blender bands: period 2pi / (10 scale)
            N.link(uv, wave.inputs["Vector"])
            h_sock = N.math("ADD", t.outputs["Fac"], N.math("MULTIPLY", wave.outputs["Fac"], 1.5))
        N.bump(h_sock, 0.7, 0.02)
    elif kind == "rubble":
        v = N.n("ShaderNodeTexVoronoi", feature="DISTANCE_TO_EDGE")
        v.inputs["Scale"].default_value = 3.2
        N.link(uv, v.inputs["Vector"])
        ramp = N.n("ShaderNodeValToRGB")
        ramp.color_ramp.elements[0].position = 0.04
        ramp.color_ramp.elements[0].color = (0.45, 0.43, 0.4, 1)
        ramp.color_ramp.elements[1].position = 0.09
        ramp.color_ramp.elements[1].color = color
        N.link(v.outputs["Distance"], ramp.inputs[0])
        N.link(ramp.outputs[0], b.inputs["Base Color"])
        N.bump(N.math("MINIMUM", N.math("MULTIPLY", v.outputs["Distance"], 6.0), 1.0), 0.8, 0.03)
    elif kind in ("wood", "siding", "sheet_corrugated", "sheet_seam"):
        direction, period = {"wood": ("X", 0.12), "siding": ("Y", 0.18), "sheet_corrugated": ("X", 0.076),
                             "sheet_seam": ("X", 0.5)}[kind]
        wave = N.n("ShaderNodeTexWave", wave_type="BANDS", bands_direction=direction,
                   wave_profile="SAW" if kind in ("wood", "siding") else "SIN")
        wave.inputs["Scale"].default_value = 2 * math.pi / (10 * period)
        N.link(uv, wave.inputs["Vector"])
        nz = N.noise(uv, 25.0 if kind == "wood" else 6.0)
        grain = N.math("MULTIPLY", nz.outputs["Fac"], N.math("ADD", 0.6, N.math("MULTIPLY", wave.outputs["Fac"], 0.5)))
        N.link(N.color_times(color, grain, 0.7, 1.4), b.inputs["Base Color"])
        N.bump(wave.outputs["Fac"], 0.5 if kind.startswith("sheet") else 0.4, 0.015)
    elif kind == "tar":
        nz = N.noise(uv, 1.0)
        wn = N.n("ShaderNodeTexWhiteNoise", noise_dimensions="2D")
        N.link(uv, wn.inputs["Vector"])
        mapping = N.n("ShaderNodeVectorMath", operation="SCALE")
        mapping.inputs[3].default_value = 70.0
        N.link(uv, mapping.inputs[0])
        N.link(mapping.outputs[0], wn.inputs["Vector"])
        f = N.math("MULTIPLY", nz.outputs["Fac"], wn.outputs["Value"])
        N.link(N.color_times(color, f, 0.75, 1.6), b.inputs["Base Color"])
        N.bump(wn.outputs["Value"], 0.25, 0.005)
    else:  # plaster, painted wood and metal, plain
        scale, strength = {"plaster_rough": (38.0, 0.5), "plaster": (14.0, 0.25), "plaster_painted": (10.0, 0.15),
                           "metal_bare": (3.0, 0.05), "metal_painted": (7.0, 0.05)}.get(kind, (8.0, 0.08))
        nz = N.noise(uv, scale)
        big = N.noise(uv, 1.2)
        N.link(N.color_times(color, big.outputs["Fac"], 0.9, 1.06), b.inputs["Base Color"])
        N.bump(nz.outputs["Fac"], strength, 0.01)
    return mat


def box(name, x0, x1, y0, y1, z0, z1, mat):
    verts = [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0),
             (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]
    faces = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    mesh.materials.append(mat)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def text(body, x, y, z, size, mat, upright=True):
    curve = bpy.data.curves.new("t", "FONT")
    curve.body = body
    curve.align_x, curve.align_y = "CENTER", "TOP"
    curve.size = size
    curve.materials.append(mat)
    obj = bpy.data.objects.new("t", curve)
    obj.location = (x, y, z)
    obj.rotation_euler = (math.radians(90) if upright else 0.0, 0, 0)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def emission(name, color, strength=1.0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    e = nt.nodes.new("ShaderNodeEmission")
    e.inputs["Color"].default_value = color
    e.inputs["Strength"].default_value = strength
    nt.links.new(e.outputs[0], out.inputs[0])
    return mat


def cell(kind, label, color, ox, oy, glass, trim, back, ink):
    """A facade 2.2 x 2.8 m with a window (and a sill), and a 0.9 m cube in front of it."""
    mat = make_material(kind, color)
    w, h, t = 2.2, 2.8, 0.25
    wx0, wx1, wz0, wz1 = 0.65, 1.55, 1.0, 2.3
    pieces = [(0, wx0, 0, h), (wx1, w, 0, h), (wx0, wx1, 0, wz0), (wx0, wx1, wz1, h)]
    for i, (a, b, c, d) in enumerate(pieces):
        box(f"{kind}_f{i}", ox + a, ox + b, oy, oy + t, c, d, mat)
    box(f"{kind}_glass", ox + wx0, ox + wx1, oy + 0.12, oy + 0.14, wz0, wz1, glass if kind != "glass" else mat)
    box(f"{kind}_back", ox + wx0 - 0.1, ox + wx1 + 0.1, oy + 0.3, oy + 0.32, wz0 - 0.1, wz1 + 0.05, back)
    box(f"{kind}_sill", ox + wx0 - 0.08, ox + wx1 + 0.08, oy - 0.06, oy + 0.12, wz0 - 0.06, wz0, trim)
    box(f"{kind}_cube", ox + 1.4, ox + 2.3, oy - 1.3, oy - 0.4, 0.0, 0.9, mat)
    text(label, ox + 1.1, oy - 1.5, 0.0, 0.26, ink, upright=False)


def materials_sheet(pal, items, path):
    K.reset()
    scene = bpy.context.scene
    scene.render.film_transparent = False
    scene.world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.6, 0.66, 0.75, 1.0)
    scene.world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.8
    glass = make_material("glass", (0, 0, 0, 1))
    trim = make_material("plaster_painted", srgb(pal["old_town"]["trim"][0]))
    ink = emission("ink", (0.9, 0.9, 0.9, 1.0))
    back = emission("back", (0.02, 0.02, 0.025, 1.0))
    floor = emission("floor", (0.1, 0.1, 0.11, 1.0), 1.0)
    cols, dx, dy = 4, 3.4, 5.0
    rows = math.ceil(len(items) / cols)
    for i, (kind, label, sector, fam, idx, sub) in enumerate(items):
        col = srgb("808080")
        if sector:
            lst = pal[sector][fam]
            if isinstance(lst, dict):
                lst = lst[sub or "res"]
            col = srgb(lst[idx % len(lst)])
        cell(kind, label, col, (i % cols) * dx, (rows - 1 - i // cols) * dy, glass, trim, back, ink)
    box("floor", -2, cols * dx + 1, -3, rows * dy + 2, -0.1, -0.02, floor)
    cam = scene.camera
    cam.data.type = "ORTHO"
    centre = Vector(((cols * dx) / 2 - 0.3, (rows * dy) / 2 - 2.8, 0.8))
    direction = Vector((0.0, -1.0, 1.15)).normalized()
    cam.location = centre + direction * 60
    cam.rotation_euler = (-direction).to_track_quat("-Z", "Y").to_euler()
    cam.data.ortho_scale = cols * dx * 1.16
    K.render(path, (1600, 1200))


def palettes_sheet(pal):
    K.reset()
    scene = bpy.context.scene
    scene.render.film_transparent = False
    scene.world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.05, 0.05, 0.055, 1.0)
    ink = emission("ink", (0.85, 0.85, 0.85, 1.0))
    groups = [("homes", "plaster", "res"), ("shops", "plaster", "com"), ("brick", "brick", None),
              ("stone", "stone", None), ("trim", "trim", None), ("frames", "frame", "res"),
              ("tiles", "tiles", None), ("slate", "slate", None), ("metal", "metal", None)]
    sw, gap = 0.5, 0.35
    y = 0.0
    for sector in SECTORS:
        x = 2.6
        text(sector.replace("_", " "), 1.1, 0, -y - 0.15, 0.32, ink)
        for name, fam, sub in groups:
            lst = pal[sector].get(fam, [])
            if isinstance(lst, dict):
                lst = lst.get(sub, [])
            if not lst:
                continue
            x0 = x
            for hx in lst:
                m = emission("sw", srgb(hx), 1.0)
                box("sw", x, x + sw, 0, 0.01, -y - 0.6, -y, m)
                x += sw + 0.04
            text(name, (x0 + x) / 2, 0, -y - 0.68, 0.16, ink)
            x += gap
        y += 1.25
    cam = scene.camera
    cam.data.type = "ORTHO"
    width = 29.0
    cam.location = (width / 2, -30, -y / 2 + 0.2)
    cam.rotation_euler = (math.radians(90), 0, 0)
    cam.data.ortho_scale = width
    K.render(OUT / "palettes.png", (1600, int(1600 * (y + 0.6) / width)))


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    global OUT
    if "--out" in argv:
        OUT = Path(argv[argv.index("--out") + 1])
    OUT.mkdir(parents=True, exist_ok=True)
    pal = palettes()
    half = (len(SHOWN) + 1) // 2
    materials_sheet(pal, SHOWN[:half], OUT / "materials_walls.png")
    materials_sheet(pal, SHOWN[half:], OUT / "materials_roofs_metal_glass.png")
    palettes_sheet(pal)


main()
