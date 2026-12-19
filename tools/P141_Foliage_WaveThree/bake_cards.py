"""Blender (background): the spruce card atlas (P325) from Epic's conifer twigs.

Epic's twigs (work/gated/P325/epic/, from tools/P141_Foliage_WaveThree/epic_twig.ps1) are laid along a stem into flat sprays,
and each spray is drawn straight down, orthographic, into one row of the atlas:

    assets/trees/cards/T_Spruce_Cards_CA.png   colour (sRGB) + mask in alpha
    assets/trees/cards/T_Spruce_Cards_N.png    tangent-space normal, OpenGL (+Y up the picture)
    assets/trees/cards/T_Spruce_Bark_C.png     Epic's conifer bark at 1024, for the trunk
    assets/trees/cards/cards.json              the rows: where each spray's stem starts and ends, in UV

    blender -b --factory-startup --python tools/P141_Foliage_WaveThree/bake_cards.py -- [--size 2048] [--samples 16]

Row r of N covers v in [r/N, (r+1)/N] (v = 0 at the top of the picture). The stem runs along +u from `base` to `tip`,
at the row's middle; the spray's width is the row's height. Transparent pixels carry the colour of the nearest needle
(mip maps of a masked texture otherwise grow dark edges).
"""
import json
import math
import random
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix, Vector

ROOT = Path(__file__).resolve().parents[2]
EPIC = ROOT / "work/gated/P325/epic"
OUT = ROOT / "assets/trees/cards"

# One row per spray. length, width in metres of the spray drawn; twigs: (mesh, weight).
SPRAYS = [
    {"id": "bough", "length": 1.20, "width": 0.62, "seed": 11, "spacing": 0.055, "angle": (34.0, 62.0), "scale": (1.12, 0.66),
     "twigs": (("Conifer_Twig_01", 0.7), ("Conifer_Twig_02", 0.3))},
    {"id": "frond", "length": 1.20, "width": 0.62, "seed": 23, "spacing": 0.050, "angle": (28.0, 50.0), "scale": (1.05, 0.62),
     "twigs": (("Conifer_Twig_02", 0.55), ("Conifer_Twig_01", 0.45))},
]
MARGIN = 0.02  # metres left empty at each end of a row


def args():
    a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    out = {"size": 2048, "samples": 16}
    for k, v in zip(a[::2], a[1::2]):
        out[k.lstrip("-")] = int(v)
    return out


def image(name):
    path = EPIC / f"{name}.tga"
    if not path.exists():
        raise SystemExit(f"no {path}: run tools\\P141_Foliage_WaveThree\\epic_twig.ps1 first")
    img = bpy.data.images.load(str(path), check_existing=True)
    return img


def pass_material(name, colour_img, normal_img, mode, alpha_img=None):
    """An emission-only material: mode 'colour' writes the albedo, 'normal' the world normal as 0.5 + 0.5 * n.
    alpha_img: the needle mask (alpha of the colour texture); None for bark (opaque)."""
    m = bpy.data.materials.new(f"{name}_{mode}")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    n = nt.nodes.new
    out = n("ShaderNodeOutputMaterial")
    uv = n("ShaderNodeUVMap")
    uv.uv_map = "UVmap_0"
    col = n("ShaderNodeTexImage")
    col.image = colour_img
    nt.links.new(uv.outputs["UV"], col.inputs["Vector"])
    emit = n("ShaderNodeEmission")
    if mode == "colour":
        nt.links.new(col.outputs["Color"], emit.inputs["Color"])
    else:
        nrm_tex = n("ShaderNodeTexImage")
        nrm_tex.image = normal_img
        nrm_tex.image.colorspace_settings.name = "Non-Color"
        nt.links.new(uv.outputs["UV"], nrm_tex.inputs["Vector"])
        nmap = n("ShaderNodeNormalMap")
        nmap.uv_map = "UVmap_0"
        nmap.inputs["Strength"].default_value = 1.0
        nt.links.new(nrm_tex.outputs["Color"], nmap.inputs["Color"])
        # a needle seen from below still faces the camera in the card: flip back faces
        geo = n("ShaderNodeNewGeometry")
        flip = n("ShaderNodeMath")
        flip.operation = "MULTIPLY_ADD"
        flip.inputs[1].default_value = -2.0
        flip.inputs[2].default_value = 1.0
        nt.links.new(geo.outputs["Backfacing"], flip.inputs[0])
        signed = n("ShaderNodeVectorMath")
        signed.operation = "SCALE"
        nt.links.new(nmap.outputs["Normal"], signed.inputs[0])
        nt.links.new(flip.outputs["Value"], signed.inputs["Scale"])
        half = n("ShaderNodeVectorMath")
        half.operation = "MULTIPLY_ADD"
        half.inputs[1].default_value = (0.5, 0.5, 0.5)
        half.inputs[2].default_value = (0.5, 0.5, 0.5)
        nt.links.new(signed.outputs["Vector"], half.inputs[0])
        nt.links.new(half.outputs["Vector"], emit.inputs["Color"])
    if alpha_img is None:
        nt.links.new(emit.outputs["Emission"], out.inputs["Surface"])
    else:
        mask = n("ShaderNodeMath")
        mask.operation = "GREATER_THAN"
        mask.inputs[1].default_value = 0.5
        nt.links.new(col.outputs["Alpha"], mask.inputs[0])
        clear = n("ShaderNodeBsdfTransparent")
        mix = n("ShaderNodeMixShader")
        nt.links.new(mask.outputs["Value"], mix.inputs["Fac"])
        nt.links.new(clear.outputs["BSDF"], mix.inputs[1])
        nt.links.new(emit.outputs["Emission"], mix.inputs[2])
        nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])
    return m


def load_twigs():
    """{name: mesh data} in metres, the twig growing along +Z from the origin."""
    twigs = {}
    for name in ("Conifer_Twig_01", "Conifer_Twig_02"):
        before = set(bpy.data.objects)
        bpy.ops.import_scene.fbx(filepath=str(EPIC / f"{name}.fbx"))
        made = [o for o in set(bpy.data.objects) - before if o.type == "MESH"]
        if len(made) != 1:
            raise SystemExit(f"{name}.fbx: expected one mesh, got {len(made)}")
        ob = made[0]
        ob.data.transform(Matrix.Diagonal((*ob.scale, 1.0)))  # the FBX is in cm with a 0.01 scale
        twigs[name] = ob.data
        for o in set(bpy.data.objects) - before:
            bpy.data.objects.remove(o)
    return twigs


def spray_objects(spec, twigs, row_y, collection):
    """The spray's twig objects in the scene, stem from (0, row_y) along +X. Returns the stem's start and end x."""
    rng = random.Random(spec["seed"])
    names = [t[0] for t in spec["twigs"]]
    weights = [t[1] for t in spec["twigs"]]
    length, x0 = spec["length"], MARGIN
    stem_end = x0 + length - 0.18  # the last twig carries on past the stem to the tip
    s_base, s_tip = spec["scale"]
    placed = []

    def place(name, at, heading, scale, roll):
        # twig axes: local Z (its length) -> heading in the picture, local X (its fan) -> across, local Y -> up
        d = Vector((math.cos(heading), math.sin(heading), 0.0))
        up = Vector((0.0, 0.0, 1.0))
        across = up.cross(d)
        basis = Matrix((across, up, d)).transposed().to_4x4()
        mat = Matrix.Translation(Vector((at[0], row_y + at[1], 0.0))) @ basis @ Matrix.Rotation(roll, 4, "Z") \
            @ Matrix.Diagonal((scale, scale, scale, 1.0))
        ob = bpy.data.objects.new(f"{spec['id']}_{len(placed)}", twigs[name])
        ob.matrix_world = mat
        collection.objects.link(ob)
        placed.append(ob)

    x, side = x0 + 0.04, 1
    while x < stem_end:
        t = (x - x0) / (stem_end - x0)
        scale = s_base + (s_tip - s_base) * t
        for angle in spec["angle"]:  # two twigs a node, one close to the stem and one wide: no gaps between them
            heading = math.radians(angle + rng.uniform(-8.0, 8.0)) * side
            place(rng.choices(names, weights)[0], (x, rng.uniform(-0.006, 0.006)), heading,
                  scale * rng.uniform(0.85, 1.1) * (0.85 if angle == spec["angle"][0] else 1.0),
                  math.radians(rng.uniform(-25.0, 25.0)))
        x += spec["spacing"] * rng.uniform(0.85, 1.15) * (0.75 + 0.25 * (1.0 - t))
        side = -side
    # the tip: two twigs straight on
    place(names[0], (stem_end - 0.02, 0.0), math.radians(rng.uniform(-6, 6)), s_tip * 0.95, math.radians(10))
    place(names[-1], (stem_end - 0.10, 0.0), math.radians(rng.uniform(-14, 14)), s_tip * 0.9, math.radians(-15))

    # the stem itself: a thin bark rod under the twigs
    bpy.ops.mesh.primitive_cone_add(vertices=8, radius1=0.006, radius2=0.002, depth=stem_end - x0,
                                        location=((x0 + stem_end) * 0.5, row_y, -0.01), rotation=(0.0, math.pi / 2, 0.0))
    rod = bpy.context.active_object
    rod.name = f"{spec['id']}_stem"
    for c in rod.users_collection:
        c.objects.unlink(rod)
    collection.objects.link(rod)
    placed.append(rod)
    return placed, x0, stem_end + 0.18


def set_materials(objects, mats):
    for ob in objects:
        me = ob.data
        if ob.name.endswith("_stem"):
            ob.data.materials.clear()
            ob.data.materials.append(mats["bark"])
            continue
        if len(me.materials) == 2:
            me.materials[0] = mats["needles"]
            me.materials[1] = mats["bark"]


def render(scene, path):
    scene.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)


def dilate(rgba, steps=64):
    """Colour of the nearest opaque pixel into the transparent ones (alpha unchanged)."""
    rgb, alpha = rgba[..., :3].copy(), rgba[..., 3]
    known = alpha > 0.5
    rgb[~known] = 0.0
    for _ in range(steps):
        if known.all():
            break
        acc = np.zeros_like(rgb)
        cnt = np.zeros(known.shape, np.float32)
        for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1), (-1, -1), (-1, 1), (1, -1), (1, 1)):
            k = np.roll(np.roll(known, dy, 0), dx, 1)
            acc += np.roll(np.roll(rgb, dy, 0), dx, 1) * k[..., None]
            cnt += k
        grow = (~known) & (cnt > 0)
        rgb[grow] = acc[grow] / cnt[grow][:, None]
        known = known | grow
    if not known.all():
        rgb[~known] = rgb[known].mean(axis=0)
    out = rgba.copy()
    out[..., :3] = rgb
    return out


def main():
    a = args()
    size = a["size"]
    OUT.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    twigs = load_twigs()

    ca, nt, bark_c = image("T_Conifer_Foliage_01_CA"), image("T_Conifer_Foliage_01_NT"), image("T_Conifer_Bark_01_C")
    nt.colorspace_settings.name = "Non-Color"
    bark_n = image("T_Conifer_Bark_01_NAH")
    bark_n.colorspace_settings.name = "Non-Color"
    passes = {mode: {"needles": pass_material("needles", ca, nt, mode, alpha_img=ca),
                     "bark": pass_material("bark", bark_c, bark_n, mode)} for mode in ("colour", "normal")}

    rows = len(SPRAYS)
    span = max(s["length"] for s in SPRAYS) + 2 * MARGIN
    row_h = span / rows  # a square atlas
    layout = []
    objects = []
    for r, spec in enumerate(SPRAYS):
        row_y = (rows - 1 - r + 0.5) * row_h  # row 0 at the top of the picture
        placed, base_x, tip_x = spray_objects(spec, twigs, row_y, scene.collection)
        objects += placed
        layout.append({"id": spec["id"], "row": r, "rows": rows,
                       "base_u": round(base_x / span, 4), "tip_u": round(min(tip_x, span) / span, 4),
                       "v0": round(r / rows, 4), "v1": round((r + 1) / rows, 4),
                       "length_m": round(min(tip_x, span) - base_x, 3), "width_m": row_h})

    cam_data = bpy.data.cameras.new("card_cam")
    cam_data.type = "ORTHO"
    cam_data.ortho_scale = span  # the wider side
    cam = bpy.data.objects.new("card_cam", cam_data)
    cam.location = (span * 0.5, rows * row_h * 0.5, 5.0)
    scene.collection.objects.link(cam)
    scene.camera = cam

    scene.render.engine = "CYCLES"
    scene.cycles.samples = a["samples"]
    scene.cycles.use_denoising = False
    scene.cycles.max_bounces = 0
    scene.cycles.transparent_max_bounces = 64
    scene.render.film_transparent = True
    scene.render.resolution_x = size
    scene.render.resolution_y = int(round(size * rows * row_h / span))
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "OPEN_EXR"
    scene.render.image_settings.color_depth = "32"
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "None"
    scene.display_settings.display_device = "sRGB"

    tmp = ROOT / "work/gated/P325/bake"
    tmp.mkdir(parents=True, exist_ok=True)
    results = {}
    for mode in ("colour", "normal"):
        set_materials(objects, passes[mode])
        exr = tmp / f"{mode}.exr"
        render(scene, exr)
        img = bpy.data.images.load(str(exr))
        w, h = img.size
        px = np.array(img.pixels[:], dtype=np.float32).reshape(h, w, 4)  # linear, bottom row first
        bpy.data.images.remove(img)
        if mode == "colour":
            rgb = np.clip(px[..., :3], 0.0, 1.0)
            px[..., :3] = np.where(rgb <= 0.0031308, rgb * 12.92, 1.055 * np.power(rgb, 1 / 2.4) - 0.055)  # to sRGB
        else:
            n = px[..., :3] * 2.0 - 1.0  # camera looks down -Z: picture right = +X, up = +Y, out of it = +Z
            n /= np.maximum(np.linalg.norm(n, axis=-1, keepdims=True), 1e-6)
            px[..., :3] = n * 0.5 + 0.5
        results[mode] = dilate(px)

    def save(name, rgba, alpha):
        img = bpy.data.images.new(name, size, results["colour"].shape[0], alpha=alpha)
        img.colorspace_settings.name = "Non-Color"  # the numbers are written as they are
        data = rgba.copy()
        if not alpha:
            data[..., 3] = 1.0
        img.pixels[:] = data.ravel()
        img.filepath_raw = str(OUT / name)
        img.file_format = "PNG"
        img.save()

    normal = results["normal"]
    normal[results["colour"][..., 3] <= 0.5, :3] = (0.5, 0.5, 1.0)  # flat outside the needles
    save("T_Spruce_Cards_CA.png", results["colour"], True)
    save("T_Spruce_Cards_N.png", normal, False)
    (OUT / "cards.json").write_text(json.dumps({"atlas": "T_Spruce_Cards", "size": [size, results["colour"].shape[0]],
                                                "sprays": layout}, indent=1) + "\n", encoding="utf-8")
    bark = image("T_Conifer_Bark_01_C")  # the trunk's texture, at a game size
    bark.scale(1024, 1024)
    bark.filepath_raw = str(OUT / "T_Spruce_Bark_C.png")
    bark.file_format = "PNG"
    bark.save()
    cover = float((results["colour"][..., 3] > 0.5).mean())
    print(f"CARDS baked: {rows} sprays, {size}x{results['colour'].shape[0]}, needles cover {cover:.0%} of the atlas", flush=True)


main()
