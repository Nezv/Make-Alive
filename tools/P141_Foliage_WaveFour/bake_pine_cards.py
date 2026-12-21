"""Blender (background): the pine card atlas (P335) from Poly Haven's pine_tree_01 (CC0).

Poly Haven's blend carries seven small needle twigs (`pine_tree_01_twig_*_LOD2`, 0.4-0.85 m, 200-250 tris each, each
with its own part of the 4K twig texture). They are laid along a stem into two flat sprays, and each spray is drawn
straight down, orthographic, into one row of the atlas:

    assets/trees/cards/T_Pine_Cards_CA.png   colour (sRGB) + mask in alpha
    assets/trees/cards/T_Pine_Cards_N.png    tangent-space normal, OpenGL (+Y up the picture)
    assets/trees/cards/T_Pine_Bark_C.png     the pack's bark at 1024, for the trunk
    assets/trees/cards/cards_pine.json       the rows: where each spray's stem starts and ends, in UV

    blender -b --factory-startup --python tools/P141_Foliage_WaveFour/bake_pine_cards.py -- [--size 2048] [--samples 16]
                                                                                       [--probe]

Row r of N covers v in [r/N, (r+1)/N] (v = 0 at the top of the picture). The stem runs along +u from `base` to `tip`,
at the row's middle; the spray's width is the row's height. Transparent pixels carry the colour of the nearest needle
(mip maps of a masked texture otherwise grow dark edges). Same conventions as tools/P141_Foliage_WaveThree/bake_cards.py
(the spruce atlas), so tools/P141_Foliage_WaveThree/import_cards.py's material recipe applies unchanged.

--probe renders the first twig alone (top and side) into work/gated/P335/bake/, to check the stem's direction.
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
SRC = ROOT / "work/gated/P335/src"
BLEND = SRC / "pine_tree_01_4k.blend"
OUT = ROOT / "assets/trees/cards"
TMP = ROOT / "work/gated/P335/bake"

# One row per spray. length/width in metres of the spray drawn; nodes branchlet pairs along the stem; angle the
# branchlets' pitch off the stem (deg, at the base); spread is the extra sideways jitter (m); scale the twig's size
# from the stem's base to its tip; twigs: which of the seven shoots to use.
SPRAYS = [
    {"id": "bough", "length": 1.20, "width": 0.62, "seed": 11, "nodes": 12, "spread": 0.010, "angle": 44.0,
     "scale": (0.74, 0.56), "twigs": ("a", "b", "c", "g")},
    {"id": "frond", "length": 1.20, "width": 0.62, "seed": 23, "nodes": 9, "spread": 0.022, "angle": 34.0,
     "scale": (0.66, 0.48), "twigs": ("c", "f", "g", "b")},
]
MARGIN = 0.02  # metres left empty at each end of a row
TWIG_PREFIX = "pine_tree_01_twig_"


def args():
    a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    out = {"size": 2048, "samples": 16, "probe": "--probe" in a}
    for k, v in zip(a[::2], a[1::2]):
        if k in ("--size", "--samples"):
            out[k.lstrip("-")] = int(v)
    return out


def load_twigs():
    """({letter: mesh data}, {name: mesh data}) for the seven LOD2 twigs and the branch pieces, in metres, with the
    twig's stem along +X from the origin and its thin end (the tip) at +X. The blend's other objects (the 4-7M triangle
    trees) are dropped as soon as it is open."""
    bpy.ops.wm.open_mainfile(filepath=str(BLEND))
    keep = {o.name: o.data for o in bpy.data.objects if o.type == "MESH"
            and ((o.name.startswith(TWIG_PREFIX) and o.name.endswith("_LOD2"))
                 or o.name.startswith("pine_tree_01_branch_"))}
    if len(keep) < 4:
        raise SystemExit(f"expected the seven {TWIG_PREFIX}*_LOD2 meshes, got {sorted(keep)}")
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob, do_unlink=True)
    keep_ids = {id(me) for me in keep.values()}
    for me in list(bpy.data.meshes):
        if me.users == 0 and id(me) not in keep_ids:
            bpy.data.meshes.remove(me)
    for me in keep.values():
        me.use_fake_user = True

    twigs, extras = {}, {}
    for name, me in keep.items():
        if name.startswith("pine_tree_01_branch_"):
            extras[name[len("pine_tree_01_"):]] = me
            continue
        letter = name[len(TWIG_PREFIX):-len("_LOD2")]
        cs = [v.co.copy() for v in me.vertices]
        # the stem's axis: the principal horizontal direction of the twig
        mx = sum((c.x for c in cs), 0.0) / len(cs)
        my = sum((c.y for c in cs), 0.0) / len(cs)
        sxx = sum((c.x - mx) ** 2 for c in cs)
        syy = sum((c.y - my) ** 2 for c in cs)
        sxy = sum((c.x - mx) * (c.y - my) for c in cs)
        ang = 0.5 * math.atan2(2.0 * sxy, sxx - syy)  # long axis, in the XY plane
        axis = Vector((math.cos(ang), math.sin(ang), 0.0))
        across = Vector((-axis.y, axis.x, 0.0))
        # which way the twig narrows: that end is the tip
        bands = {}
        for c in cs:
            bands.setdefault(round(c.dot(axis), 1), []).append(c.dot(across))
        ts = sorted(bands)
        lo_w = max(bands[ts[0]]) - min(bands[ts[0]]) if len(ts) > 2 else 0.0
        hi_w = max(bands[ts[-1]]) - min(bands[ts[-1]]) if len(ts) > 2 else 0.0
        if lo_w < hi_w:  # narrow at the low end: run the stem the other way
            axis, across = -axis, -across
        # rotate the long axis onto +X and the twig's droop (its +Z) onto +Z, then drop the stem onto z = 0
        basis = Matrix((axis, across, Vector((0.0, 0.0, 1.0)))).to_4x4()
        me.transform(basis)
        me.transform(Matrix.Translation((0.0, 0.0, -max(v.co.z for v in me.vertices))))  # stem to z = 0, needles hang below
        twigs[letter] = me
    return twigs, extras


def twig_length(me):
    """How far a twig runs along its own +X (its stem's axis)."""
    return max(v.co.x for v in me.vertices) - min(v.co.x for v in me.vertices)


def pass_material(name, colour_img, normal_img, mode, alpha_img=None):
    """An emission-only material: mode 'colour' writes the albedo, 'normal' the world normal as 0.5 + 0.5 * n.
    alpha_img: the needle mask; None for bark (opaque)."""
    m = bpy.data.materials.new(f"{name}_{mode}")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    n = nt.nodes.new
    out = n("ShaderNodeOutputMaterial")
    uv = n("ShaderNodeUVMap")
    uv.uv_map = "UVMap"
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
        nmap.uv_map = "UVMap"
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
        alpha_tex = n("ShaderNodeTexImage")
        alpha_tex.image = alpha_img
        alpha_tex.image.colorspace_settings.name = "Non-Color"
        nt.links.new(uv.outputs["UV"], alpha_tex.inputs["Vector"])
        nt.links.new(alpha_tex.outputs["Color"], mask.inputs[0])
        clear = n("ShaderNodeBsdfTransparent")
        mix = n("ShaderNodeMixShader")
        nt.links.new(mask.outputs["Value"], mix.inputs["Fac"])
        nt.links.new(clear.outputs["BSDF"], mix.inputs[1])
        nt.links.new(emit.outputs["Emission"], mix.inputs[2])
        nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])
    return m


def spray_objects(spec, twigs, row_y, collection):
    """The spray's twig objects in the scene: a stem from (MARGIN, row_y) along +X with a pair of branchlets at each
    node, their needle ends fanning forward. Returns the objects, the stem's start and its end x."""
    rng = random.Random(spec["seed"])
    x0, length = MARGIN, spec["length"]
    stem_end = x0 + length - 0.10
    placed = []

    def shoot(letter, base, heading, sc):
        me = twigs[letter]
        ob = bpy.data.objects.new(f"{spec['id']}_{len(placed)}", me)
        ob.matrix_world = Matrix.Translation(base) @ Matrix.Rotation(heading, 4, "Z") \
            @ Matrix.Diagonal((sc, sc, sc, 1.0))
        collection.objects.link(ob)
        placed.append(ob)

    for i in range(spec["nodes"]):
        t = i / max(1, spec["nodes"] - 1)
        x = x0 + 0.03 + t * (stem_end - x0 - 0.05)
        for side in (-1.0, 1.0):
            letter = spec["twigs"][rng.randrange(len(spec["twigs"]))]
            sc = (spec["scale"][0] + (spec["scale"][1] - spec["scale"][0]) * t) * rng.uniform(0.88, 1.08)
            heading = math.radians((spec["angle"] * (1.0 - 0.30 * t)) * side + rng.uniform(-7.0, 7.0))
            d = Vector((math.cos(heading), math.sin(heading), 0.0))
            base = Vector((x, row_y + rng.uniform(-1.0, 1.0) * spec["spread"], rng.uniform(-0.012, 0.012))) \
                - d * (0.40 * twig_length(twigs[letter]) * sc)
            shoot(letter, base, heading, sc)
    # the leader: one shoot straight on at the tip
    letter = spec["twigs"][rng.randrange(len(spec["twigs"]))]
    sc = spec["scale"][1] * 0.95
    shoot(letter, Vector((stem_end - 0.02, row_y, 0.0)) - Vector((0.40 * twig_length(twigs[letter]) * sc, 0.0, 0.0)),
          0.0, sc)

    # the stem itself: a thin bark rod under the twigs, running to the spray's tip
    bpy.ops.mesh.primitive_cone_add(vertices=8, radius1=0.011, radius2=0.003, depth=stem_end - x0 + 0.12,
                                    location=((x0 + stem_end) * 0.5, row_y, -0.014), rotation=(0.0, math.pi / 2, 0.0))
    rod = bpy.context.active_object
    rod.name = f"{spec['id']}_stem"
    for c in rod.users_collection:
        c.objects.unlink(rod)
    collection.objects.link(rod)
    placed.append(rod)
    return placed, x0, stem_end + 0.12


def set_materials(objects, mats):
    for ob in objects:
        me = ob.data
        if ob.name.endswith("_stem"):
            me.materials.clear()
            me.materials.append(mats["bark"])
            continue
        if not me.materials or me.materials[0] is None:
            me.materials.append(mats["needles"])
        else:
            me.materials[0] = mats["needles"]
        if len(me.materials) > 1:
            me.materials[1] = mats["bark"]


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
    TMP.mkdir(parents=True, exist_ok=True)
    OUT.mkdir(parents=True, exist_ok=True)
    twigs, extras = load_twigs()
    print(f"CARDS twigs {sorted(twigs)} extras {sorted(extras)}", flush=True)

    for c in list(bpy.data.collections):  # the blend's own empty collections
        bpy.data.collections.remove(c)
    scene = bpy.context.scene
    for ob in list(scene.objects):
        bpy.data.objects.remove(ob, do_unlink=True)
    colour = bpy.data.images.load(str(SRC / "textures/pine_tree_01_twig_diff_4k.png"))
    alpha = bpy.data.images.load(str(SRC / "textures/pine_tree_01_twig_alpha_4k.png"))
    normal = bpy.data.images.load(str(SRC / "textures/pine_tree_01_twig_nor_gl_4k.png"))
    normal.colorspace_settings.name = "Non-Color"
    alpha.colorspace_settings.name = "Non-Color"
    bark_c = bpy.data.images.load(str(SRC / "textures/pine_tree_01_bark_diff_4k.png"))
    bark_n = bpy.data.images.load(str(SRC / "textures/pine_tree_01_bark_nor_gl_4k.png"))
    bark_n.colorspace_settings.name = "Non-Color"
    passes = {mode: {"needles": pass_material("needles", colour, normal, mode, alpha_img=alpha),
                     "bark": pass_material("bark", bark_c, bark_n, mode)} for mode in ("colour", "normal")}

    if a["probe"]:
        # a 3x3 grid of the twigs and the branch pieces, seen from straight above, in their own orientation
        grid = [(f"twig_{k}", twigs[k]) for k in sorted(twigs)] + [(n, m) for n, m in sorted(extras.items())]
        for i, (name, me) in enumerate(grid):
            ob = bpy.data.objects.new(name, me)
            ob.location = ((i % 3) * 1.1, (2 - i // 3) * 1.1, 0.0)
            scene.collection.objects.link(ob)
            me.materials.clear()
            set_materials([ob], passes["colour"])
        cam_data = bpy.data.cameras.new("probe_cam")
        cam_data.type = "ORTHO"
        cam_data.ortho_scale = 3.6
        cam = bpy.data.objects.new("probe_cam", cam_data)
        scene.collection.objects.link(cam)
        cam.location = (1.1, 1.1, 6.0)
        scene.camera = cam
        scene.render.engine = "CYCLES"
        scene.cycles.samples = 8
        scene.cycles.max_bounces = 0
        scene.render.film_transparent = True
        scene.render.resolution_x = scene.render.resolution_y = 900
        scene.view_settings.view_transform = "Standard"
        scene.render.filepath = str(TMP / "probe_top.png")
        bpy.ops.render.render(write_still=True)
        print("CARDS probe rendered", flush=True)
        return

    rows = len(SPRAYS)
    span = max(s["length"] for s in SPRAYS) + 2 * MARGIN
    row_h = span / rows  # a square atlas
    layout, objects = [], []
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
    cam_data.ortho_scale = span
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

    results = {}
    for mode in ("colour", "normal"):
        set_materials(objects, passes[mode])
        exr = TMP / f"{mode}.exr"
        scene.render.filepath = str(exr)
        bpy.ops.render.render(write_still=True)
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

    def save(name, rgba, with_alpha):
        img = bpy.data.images.new(name, size, results["colour"].shape[0], alpha=with_alpha)
        img.colorspace_settings.name = "Non-Color"  # the numbers are written as they are
        data = rgba.copy()
        if not with_alpha:
            data[..., 3] = 1.0
        img.pixels[:] = data.ravel()
        img.filepath_raw = str(OUT / name)
        img.file_format = "PNG"
        img.save()

    normal_px = results["normal"]
    normal_px[results["colour"][..., 3] <= 0.5, :3] = (0.5, 0.5, 1.0)  # flat outside the needles
    h = results["colour"].shape[0]
    for r, spec in enumerate(SPRAYS):
        # picture v = 0 is the top of the picture and numpy row 0 is the bottom: row r lives in the high rows
        lo_i, hi_i = h * (rows - 1 - r) // rows, h * (rows - r) // rows
        band = results["colour"][lo_i:hi_i, :, 3] > 0.5
        ys = np.where(band)[0]
        row_y = (rows - 1 - r + 0.5) * row_h
        lo = (lo_i + ys.min()) / h * span - row_y
        hi = (lo_i + ys.max()) / h * span - row_y
        print(f"CARDS row {spec['id']}: {band.mean():.0%} of its band, needles {lo:+.2f}..{hi:+.2f} m off the stem "
              f"(band is +-{row_h / 2:.2f})", flush=True)
    save("T_Pine_Cards_CA.png", results["colour"], True)
    save("T_Pine_Cards_N.png", normal_px, False)
    (OUT / "cards_pine.json").write_text(json.dumps({"atlas": "T_Pine_Cards", "size": [size, results["colour"].shape[0]],
                                                     "sprays": layout}, indent=1) + "\n", encoding="utf-8")
    bark = bark_c  # the trunk's texture, at a game size
    bark.scale(1024, 1024)
    bark.filepath_raw = str(OUT / "T_Pine_Bark_C.png")
    bark.file_format = "PNG"
    bark.save()
    cover = float((results["colour"][..., 3] > 0.5).mean())
    print(f"CARDS baked: {rows} sprays, {size}x{results['colour'].shape[0]}, needles cover {cover:.0%} of the atlas",
          flush=True)


main()
