"""S118, in the editor: the fabrics of the survivors' clothes, into /Game/Dice/Fabric. Both sexes use the same.

    python tools/unreal/live.py run tools/P258_Clothes_WaveThree/characters/dice/fabrics.py

Needs unreal/Source_models/fabric (garments/fabric/make.py). Makes M_Garment, one master material, and MI_G_<fabric> for each of the
eight fabrics (denim, twill, canvas, jersey, rib, flannel, fleece, leather). Beside wave 1's M_Cloth and MI_<garment> in
/Game/Dice/Clothes, which are not touched: the game picks (MA.Clothes 1|2, Fabric.cpp) and Dice.cpp makes the instance a survivor wears,
setting the dyes (Colour, Colour2, Colour3) and handing it the garment's own fold map (FoldNormal, from the wave 1 instance's Normal).

M_Garment reads UV0 of the garment, the flat pattern in metres (finish.py's UV_flat), so a tile lands at its real size and the weave
runs the way the panel was cut. The tile's channels are said in make.py: R and G choose between the dyes, B is the thread's shade, A the
uneven dye; a second look at A, 8 times larger, is the dye's blotches at about 20 cm.
"""
import json
from pathlib import Path

import unreal

ROOT = Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())).parent
SRC = ROOT / "unreal/Source_models/fabric"
DEST = "/Game/Dice/Fabric"
tools = unreal.AssetToolsHelpers.get_asset_tools()
assets = unreal.EditorAssetLibrary
mel = unreal.MaterialEditingLibrary
MP = unreal.MaterialProperty


def fresh(name, folder, cls, factory):
    """The asset to fill: the one that is there, or a new one (deleting and making again in an open editor asks questions)."""
    path = "%s/%s" % (folder, name)
    if not assets.does_asset_exist(path):
        return tools.create_asset(name, folder, cls, factory)
    asset = assets.load_asset(path)
    if cls is unreal.Material:
        mel.delete_all_material_expressions(asset)
    return asset


def node(mat, cls, x, y, **props):
    n = mel.create_material_expression(mat, cls, x, y)
    for key, value in props.items():
        n.set_editor_property(key, value)
    return n


def tile(name, normal):
    task = unreal.AssetImportTask()
    task.filename = str(SRC / ("%s_%s.png" % (name, "n" if normal else "c")))
    task.destination_path = DEST
    task.destination_name = "T_%s_%s" % (name, "n" if normal else "c")
    task.automated = True
    task.replace_existing = True
    tools.import_asset_tasks([task])
    tex = assets.load_asset("%s/T_%s_%s" % (DEST, name, "n" if normal else "c"))
    tex.set_editor_property("srgb", False)
    # the weave repeats every 2 to 16 texels: averaged plainly, some smaller level keeps it as stripes a texel apart, and on a curved
    # chest those beat against the screen's pixels in rings like wood grain (S118 tops v2). Blurred, the small levels go even.
    tex.set_editor_property("mip_gen_settings", unreal.TextureMipGenSettings.TMGS_BLUR5)
    if normal:
        tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP)
        tex.set_editor_property("flip_green_channel", True)  # make.py writes OpenGL's green, as Blender does
    else:
        tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_DEFAULT)
        tex.set_editor_property("compression_no_alpha", False)  # the fourth channel is the uneven dye
    assets.save_loaded_asset(tex)
    return tex


def custom(mat, x, y, code, inputs, out=unreal.CustomMaterialOutputType.CMOT_FLOAT3):
    n = node(mat, unreal.MaterialExpressionCustom, x, y, output_type=out, code=code)
    made = []
    for name in inputs:
        one = unreal.CustomInput()
        one.set_editor_property("input_name", name)
        made.append(one)
    n.set_editor_property("inputs", made)
    return n


manifest = json.loads((SRC / "fabric.json").read_text(encoding="utf-8"))
unreal.EditorAssetLibrary.make_directory(DEST)
flat = assets.load_asset("/Engine/EngineMaterials/FlatNormal")  # not DefaultNormal: that one is bumpy
tiles = {name: (tile(name, False), tile(name, True)) for name in manifest}


def masks(name, source, flip=False):
    """A picture that is data, not colour (S118's detail map: R, G the stitches' and seams' normal, B the thread, A the cavity)."""
    task = unreal.AssetImportTask()
    task.filename = str(source)
    task.destination_path = DEST
    task.destination_name = name
    task.automated = True
    task.replace_existing = True
    tools.import_asset_tasks([task])
    tex = assets.load_asset("%s/%s" % (DEST, name))
    tex.set_editor_property("srgb", False)
    tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_MASKS)
    tex.set_editor_property("compression_no_alpha", False)
    tex.set_editor_property("flip_green_channel", flip)
    assets.save_loaded_asset(tex)
    return tex


no_detail = masks("T_DetailFlat", SRC / "detail_flat.png")

# ---- M_Garment ----------------------------------------------------------------------------------------------------
mat = fresh("M_Garment", DEST, unreal.Material, unreal.MaterialFactoryNew())
uv0 = node(mat, unreal.MaterialExpressionTextureCoordinate, -1500, 0, coordinate_index=0)
uv1 = node(mat, unreal.MaterialExpressionTextureCoordinate, -1500, 500, coordinate_index=1)
per_m = node(mat, unreal.MaterialExpressionScalarParameter, -1500, 200, parameter_name="TilesPerM", default_value=10.0)
fine = node(mat, unreal.MaterialExpressionMultiply, -1250, 50)
mel.connect_material_expressions(uv0, "", fine, "A")
mel.connect_material_expressions(per_m, "", fine, "B")
eighth = node(mat, unreal.MaterialExpressionConstant, -1250, 250, r=0.125)
coarse = node(mat, unreal.MaterialExpressionMultiply, -1050, 150)
mel.connect_material_expressions(fine, "", coarse, "A")
mel.connect_material_expressions(eighth, "", coarse, "B")

first = tiles["denim"]
look = node(mat, unreal.MaterialExpressionTextureSampleParameter2D, -800, -150, parameter_name="FabricC", texture=first[0],
            sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
mel.connect_material_expressions(fine, "", look, "UVs")
blotch = node(mat, unreal.MaterialExpressionTextureSampleParameter2D, -800, 50, parameter_name="FabricC", texture=first[0],
              sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
mel.connect_material_expressions(coarse, "", blotch, "UVs")
weave = node(mat, unreal.MaterialExpressionTextureSampleParameter2D, -800, 300, parameter_name="FabricN", texture=first[1],
             sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL)
mel.connect_material_expressions(fine, "", weave, "UVs")
folds = node(mat, unreal.MaterialExpressionTextureSampleParameter2D, -800, 550, parameter_name="FoldNormal", texture=flat,
             sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL)
mel.connect_material_expressions(uv1, "", folds, "UVs")

dmap = node(mat, unreal.MaterialExpressionTextureSampleParameter2D, -800, 1000, parameter_name="DetailMap", texture=no_detail,
            sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_MASKS)
mel.connect_material_expressions(uv1, "", dmap, "UVs")
thread = node(mat, unreal.MaterialExpressionVectorParameter, -800, -550, parameter_name="Thread",
              default_value=unreal.LinearColor(0.30, 0.24, 0.15, 1))
stitch_n = node(mat, unreal.MaterialExpressionScalarParameter, -800, 1080, parameter_name="DetailStrength", default_value=1.0)

dye_a = node(mat, unreal.MaterialExpressionVectorParameter, -800, -450, parameter_name="Colour",
             default_value=unreal.LinearColor(0.1, 0.1, 0.12, 1))
dye_b = node(mat, unreal.MaterialExpressionVectorParameter, -800, -350, parameter_name="Colour2",
             default_value=unreal.LinearColor(0.2, 0.2, 0.22, 1))
dye_c = node(mat, unreal.MaterialExpressionVectorParameter, -800, -250, parameter_name="Colour3",
             default_value=unreal.LinearColor(0.05, 0.05, 0.06, 1))
detail = node(mat, unreal.MaterialExpressionScalarParameter, -800, 760, parameter_name="Detail", default_value=0.35)
uneven = node(mat, unreal.MaterialExpressionScalarParameter, -800, 840, parameter_name="Dye", default_value=0.3)
bend = node(mat, unreal.MaterialExpressionScalarParameter, -800, 920, parameter_name="NormalStrength", default_value=1.0)
rough = node(mat, unreal.MaterialExpressionScalarParameter, -400, 760, parameter_name="Roughness", default_value=0.88)

# the dye: A, or B where the tile's red says, or C where its green does; the thread's shade; the slubs, small and large
colour = custom(mat, -350, -150,
                "float3 c = lerp(A, B, saturate(L.r)); c = lerp(c, C, saturate(L.g));"
                "float shade = 1 + (L.b - 0.5) * Detail * 2;"
                "float slub = 1 + ((L.a * 0.7 + Big.a * 0.3) - 0.5) * Dye * 2;"
                "float3 d = c * max(shade, 0) * max(slub, 0);"
                "return lerp(d, T, saturate(M.b) * 0.92);",   # the stitches: the thread's own colour over the cloth
                ["A", "B", "C", "L", "Big", "Detail", "Dye", "T", "M"])
for src, out, pin in ((dye_a, "", "A"), (dye_b, "", "B"), (dye_c, "", "C"), (look, "RGBA", "L"), (blotch, "RGBA", "Big"),
                       (detail, "", "Detail"), (uneven, "", "Dye"), (thread, "", "T"), (dmap, "RGBA", "M")):
    mel.connect_material_expressions(src, out, colour, pin)
mel.connect_material_property(colour, "", MP.MP_BASE_COLOR)

# the weave bends the light as the garment's own folds do: the folds' direction, with the weave's slopes added
# and the construction's: the seams' ridges and the stitches (S118, the detail map's R and G, a normal's xy)
shape = custom(mat, -350, 450, "float2 xy = F.xy + W.xy * S + (M.xy * 2 - 1) * K; return normalize(float3(xy, max(F.z, 0.2)));",
               ["W", "F", "S", "M", "K"])
mel.connect_material_expressions(weave, "", shape, "W")
mel.connect_material_expressions(folds, "", shape, "F")
mel.connect_material_expressions(bend, "", shape, "S")
mel.connect_material_expressions(dmap, "RGBA", shape, "M")
mel.connect_material_expressions(stitch_n, "", shape, "K")
mel.connect_material_property(shape, "", MP.MP_NORMAL)
mel.connect_material_property(dmap, "A", MP.MP_AMBIENT_OCCLUSION)
mel.connect_material_property(rough, "", MP.MP_ROUGHNESS)

mat.set_editor_property("two_sided", True)
mat.set_editor_property("used_with_skeletal_mesh", True)
mel.recompile_material(mat)
assets.save_loaded_asset(mat)

# ---- M_Hardware: the rivets and buttons (S118), plain steel, a little worn ---------------------------------------------
hw = fresh("M_Hardware", DEST, unreal.Material, unreal.MaterialFactoryNew())
steel = node(hw, unreal.MaterialExpressionVectorParameter, -600, -100, parameter_name="Colour",
             default_value=unreal.LinearColor(0.42, 0.42, 0.43, 1))
mel.connect_material_property(steel, "", MP.MP_BASE_COLOR)
shiny = node(hw, unreal.MaterialExpressionConstant, -600, 100, r=1.0)
mel.connect_material_property(shiny, "", MP.MP_METALLIC)
dull = node(hw, unreal.MaterialExpressionConstant, -600, 200, r=0.38)
mel.connect_material_property(dull, "", MP.MP_ROUGHNESS)
hw.set_editor_property("used_with_skeletal_mesh", True)
mel.recompile_material(hw)
assets.save_loaded_asset(hw)

# ---- one instance a fabric ----------------------------------------------------------------------------------------
for name, how in manifest.items():
    inst = fresh("MI_G_" + name, DEST, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    mel.set_material_instance_parent(inst, mat)
    mel.set_material_instance_texture_parameter_value(inst, "FabricC", tiles[name][0])
    mel.set_material_instance_texture_parameter_value(inst, "FabricN", tiles[name][1])
    mel.set_material_instance_scalar_parameter_value(inst, "TilesPerM", 1.0 / how["tile_m"])
    mel.set_material_instance_scalar_parameter_value(inst, "Roughness", how["rough"])
    mel.set_material_instance_scalar_parameter_value(inst, "NormalStrength", how["normal"])
    mel.set_material_instance_scalar_parameter_value(inst, "Detail", how["detail"])
    mel.set_material_instance_scalar_parameter_value(inst, "Dye", how["dye"])
    assets.save_loaded_asset(inst)
    unreal.log("FABRIC %s: a tile is %.0f cm" % (name, how["tile_m"] * 100))
unreal.log("FABRIC fabrics done")
