"""S104, in the editor: everything the dice puts on the built woman in the game, into /Game/Dice.

    python tools/unreal/live.py run tools/P258_Clothes_WaveThree/characters/dice/setup.py

Clothes (sew.py, dress.py) on her skeleton with a colourable cloth material, hairstyles bound to her head, a dirt layer for
the skin, and her skeleton told that the mannequin's animations are hers too. Run again after `unreal.ps1 -Hero`.
"""
import os
from pathlib import Path

import unreal

ROOT = Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())).parent
MALE = os.environ.get("DICE_WHO") == "male"  # S117: the man; his clothes, hair and beards in /Game/Dice/Male, her shared dirt and eyes stay
P = "his" if MALE else "her"
SRC = ROOT / ("unreal/Source_models/dice_male" if MALE else "unreal/Source_models/dice")
DICE = "/Game/Dice"
DEST = DICE + "/Male" if MALE else DICE
NAME = "HeroMale" if MALE else "HeroFemale"
HERO = "/Game/Characters/Hero/MetaHumans/MHC_" + NAME
tools = unreal.AssetToolsHelpers.get_asset_tools()
assets = unreal.EditorAssetLibrary
mel = unreal.MaterialEditingLibrary

# The order is the game's (Dice.cpp): the hairstyles it rolls.
HAIR = ["Hair_M_SideSweptFringe", "Hair_L_Straight", "Hair_L_StraightBangs", "Hair_M_BobStraight", "Hair_M_Layered",
        "Hair_M_BobCurly", "Hair_S_Pixie", "Hair_S_LowPonytail", "Hair_S_UpdoBuns", "Hair_S_Cornrows"]
if MALE:  # the first is the one he was built with
    HAIR = ["Hair_S_SlickBack", "Hair_S_Casual", "Hair_S_BuzzCut", "Hair_S_CurlyFade", "Hair_S_AfroFade", "Hair_S_Messy",
            "Hair_S_RecedeMessy", "Hair_S_CoilBuzzCut", "Hair_S_360Waves", "Hair_M_SideSweptFringe"]
BEARDS = ["Beards/Beard_S_Stubble", "Beards/Goatee_S_ChinStrap", "Beards/Beard_S_Full", "Beards/Beard_S_Uneven",
          "Mustaches/Mustache_S_Full", "Beards/Goatee_S_SoulpatchStrip"] if MALE else []  # Dice.cpp: 0 is no beard
CLOTHES = ["tee", "shirt", "hoodie", "jacket_work", "jacket_leather", "jeans", "skirt", "boots"]
WAVE2 = ["jeans2", "tee2", "henley2", "flannel2", "polo2"]  # S118: wave 2's own meshes, on M_Garment (fabrics.py); the rest of wave 2 wears wave 1's
COPIES = ["hoodie_j2", "jacket_work_j2", "jacket_leather_j2",  # wave 1's tops shaped over the jeans2 (dress.py)
          "tee2_u", "henley2_u", "flannel2_u"]  # wave 2's shirts shaped to go under the open jackets

body_mesh = assets.load_asset(HERO + "/Body/SKM_MHC_%s_BodyMesh" % NAME)
face_mesh = assets.load_asset(HERO + "/Face/SKM_MHC_%s_FaceMesh" % NAME)
skeleton = body_mesh.get_editor_property("skeleton")



def fresh(name, folder, cls, factory):
    """The asset to fill: the one that is there, or a new one. Deleting and making again in an open editor asks questions."""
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


# ---- the cloth: one colour, the garment's own baked folds and seams (dress.py's cleaned copies) ------------------------------------------
def picture(name):
    task = unreal.AssetImportTask()
    task.filename = str(SRC / ("%s_%s.png" % (P, name)))
    task.destination_path = DEST + "/Clothes"
    task.destination_name = "T_" + name
    task.automated = True
    task.replace_existing = True
    tools.import_asset_tasks([task])
    tex = assets.load_asset("%s/Clothes/T_%s" % (DEST, name))
    tex.set_editor_property("srgb", False)
    tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP)
    tex.set_editor_property("flip_green_channel", True)  # Blender bakes the other way up
    assets.save_loaded_asset(tex)
    return tex


textures = {name: picture(name + "_normal") for name in CLOTHES + WAVE2}


def detail_picture(name):
    """S118: a garment's stitches, seams and pockets (garments/construction.py): data, not colour."""
    task = unreal.AssetImportTask()
    task.filename = str(SRC / ("%s_%s_detail.png" % (P, name)))
    task.destination_path = DEST + "/Clothes"
    task.destination_name = "T_%s_detail" % name
    task.automated = True
    task.replace_existing = True
    tools.import_asset_tasks([task])
    tex = assets.load_asset("%s/Clothes/T_%s_detail" % (DEST, name))
    tex.set_editor_property("srgb", False)
    tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_MASKS)
    tex.set_editor_property("compression_no_alpha", False)
    tex.set_editor_property("flip_green_channel", True)  # as the fold maps: Blender's green is the other way up
    assets.save_loaded_asset(tex)
    return tex

cloth = fresh("M_Cloth", DEST + "/Clothes", unreal.Material, unreal.MaterialFactoryNew())
uv = node(cloth, unreal.MaterialExpressionTextureCoordinate, -900, 200, coordinate_index=1)
normal = node(cloth, unreal.MaterialExpressionTextureSampleParameter2D, -600, 250, parameter_name="Normal",
              texture=textures["tee"], sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL)
mel.connect_material_expressions(uv, "", normal, "UVs")
colour = node(cloth, unreal.MaterialExpressionVectorParameter, -600, -250, parameter_name="Colour",
              default_value=unreal.LinearColor(0.18, 0.18, 0.2, 1))
mel.connect_material_property(colour, "", unreal.MaterialProperty.MP_BASE_COLOR)
mel.connect_material_property(normal, "", unreal.MaterialProperty.MP_NORMAL)
rough = node(cloth, unreal.MaterialExpressionScalarParameter, -350, 450, parameter_name="Roughness", default_value=0.82)
mel.connect_material_property(rough, "", unreal.MaterialProperty.MP_ROUGHNESS)
cloth.set_editor_property("two_sided", True)
cloth.set_editor_property("used_with_skeletal_mesh", True)
mel.recompile_material(cloth)
assets.save_loaded_asset(cloth)

# ---- the garments --------------------------------------------------------------------------------------------
# the older FBX importer takes a given skeleton as told (survivors/import_survivors.py)
unreal.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")
for name in CLOTHES + WAVE2 + COPIES:
    base = name.rsplit("_", 1)[0] if name in COPIES else name
    if name in COPIES:  # the same garment in a second shape: it wears that one's material, made just above
        inst = assets.load_asset("%s/Clothes/MI_%s" % (DEST, base))
    else:
        inst = fresh("MI_" + name, DEST + "/Clothes", unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
        if name in WAVE2:  # a child of the fabric material: the folds on its FoldNormal, the stitches on its DetailMap
            mel.set_material_instance_parent(inst, assets.load_asset("/Game/Dice/Fabric/M_Garment"))
            mel.set_material_instance_texture_parameter_value(inst, "FoldNormal", textures[name])
            mel.set_material_instance_texture_parameter_value(inst, "DetailMap", detail_picture(name))
        else:
            mel.set_material_instance_parent(inst, cloth)
            mel.set_material_instance_texture_parameter_value(inst, "Normal", textures[name])
        assets.save_loaded_asset(inst)
    options = unreal.FbxImportUI()
    options.import_mesh = True
    options.import_as_skeletal = True
    options.mesh_type_to_import = unreal.FBXImportType.FBXIT_SKELETAL_MESH
    options.skeleton = skeleton
    options.import_animations = False
    options.import_materials = False
    options.import_textures = False
    options.create_physics_asset = False
    data = options.skeletal_mesh_import_data
    data.set_editor_property("update_skeleton_reference_pose", False)
    data.set_editor_property("normal_import_method", unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS)
    # importing over a skeletal mesh turns it on its back: take the old one out first
    if assets.does_asset_exist("%s/Clothes/SK_%s" % (DEST, name)):
        assets.delete_asset("%s/Clothes/SK_%s" % (DEST, name))
    task = unreal.AssetImportTask()
    task.filename = str(SRC / ("SK_%s.fbx" % name))
    task.destination_path = DEST + "/Clothes"
    task.destination_name = "SK_" + name
    task.automated = True
    task.replace_existing = True
    task.options = options
    tools.import_asset_tasks([task])
    mesh = assets.load_asset("%s/Clothes/SK_%s" % (DEST, name))
    if not isinstance(mesh, unreal.SkeletalMesh):
        raise RuntimeError("%s: no skeletal mesh came in" % name)
    if mesh.get_editor_property("skeleton") != skeleton:
        raise RuntimeError("%s: not on her skeleton" % name)
    slots = []
    for number, slot in enumerate(mesh.get_editor_property("materials")):
        # the second slot of a wave 2 garment is its rivets and buttons (finish.py)
        slot.set_editor_property("material_interface", inst if number == 0 or base not in WAVE2 else assets.load_asset("/Game/Dice/Fabric/M_Hardware"))
        slots.append(slot)
    mesh.set_editor_property("materials", slots)
    assets.save_loaded_asset(mesh)
    box = mesh.get_bounds()
    unreal.log("HERO cloth %s: %.0f to %.0f cm" % (name, box.origin.z - box.box_extent.z, box.origin.z + box.box_extent.z))
    top = box.origin.z + box.box_extent.z
    if not (10 if name == "boots" else 90) < top < 180:
        raise RuntimeError("%s: wrong size or axes (top at %.0f cm)" % (name, top))

# ---- the hairstyles, bound to her head -----------------------------------------------------------------------
shipped = "/MetaHumanCharacter/Optional/Grooms"
for style in HAIR:
    groom = assets.load_asset("%s/GroomAssets/Hair/%s/%s" % (shipped, style, style))
    # the head the style was made on: the one its shipped binding is for
    made_on = assets.load_asset("%s/Bindings/Hair/%s_Binding" % (shipped, style)).get_editor_property("target_skeletal_mesh")
    path = "%s/Hair/%s_Binding" % (DEST, style)
    binding = assets.load_asset(path) if assets.does_asset_exist(path) else         unreal.GroomLibrary.create_new_groom_binding_asset_with_path(path, groom, face_mesh, 100, made_on, 0)
    if binding is None:
        raise RuntimeError("%s: no binding" % style)
    assets.save_loaded_asset(binding)
    unreal.log("HERO hair %s (from %s)" % (style, made_on.get_name() if made_on else None))

# ---- the beards, bound to his head (S117) ---------------------------------------------------------------------
for entry in BEARDS:
    folder, style = entry.split("/")
    groom = assets.load_asset("%s/GroomAssets/%s/%s/%s" % (shipped, folder, style, style))
    made_on = assets.load_asset("%s/Bindings/%s/%s_Binding" % (shipped, folder, style)).get_editor_property("target_skeletal_mesh")
    path = "%s/Beard/%s_Binding" % (DEST, style)
    binding = assets.load_asset(path) if assets.does_asset_exist(path) else         unreal.GroomLibrary.create_new_groom_binding_asset_with_path(path, groom, face_mesh, 100, made_on, 0)
    if binding is None:
        raise RuntimeError("%s: no binding" % style)
    assets.save_loaded_asset(binding)
    unreal.log("HERO beard %s" % style)

if not MALE:  # shared by both: his dirt and eyes are hers
    # ---- dirt: a see-through layer over the skin, in patches that stay on the skin as she moves --------------------
    dirt = fresh("M_Dirt", DEST, unreal.Material, unreal.MaterialFactoryNew())
    dirt.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
    dirt.set_editor_property("translucency_lighting_mode", unreal.TranslucencyLightingMode.TLM_SURFACE)
    dirt.set_editor_property("used_with_skeletal_mesh", True)
    dirt.set_editor_property("used_with_morph_targets", True)
    where = node(dirt, unreal.MaterialExpressionPreSkinnedPosition, -900, 200)
    patches = node(dirt, unreal.MaterialExpressionNoise, -650, 200, scale=0.16, levels=5, output_min=0.0, output_max=1.0,
                   noise_function=unreal.NoiseFunction.NOISEFUNCTION_GRADIENT_ALU)
    mel.connect_material_expressions(where, "", patches, "Position")
    grain = node(dirt, unreal.MaterialExpressionNoise, -650, 330, scale=1.1, levels=4, output_min=0.0, output_max=1.0,
                 noise_function=unreal.NoiseFunction.NOISEFUNCTION_GRADIENT_ALU)
    mel.connect_material_expressions(where, "", grain, "Position")
    amount = node(dirt, unreal.MaterialExpressionScalarParameter, -650, 450, parameter_name="Dirt", default_value=0.5)
    # soft smudges, broken up by a fine grain; more dirt makes them wider and stronger
    code = node(dirt, unreal.MaterialExpressionCustom, -300, 300, output_type=unreal.CustomMaterialOutputType.CMOT_FLOAT1,
                code="return smoothstep(0.48 - 0.16 * Dirt, 1.05 - 0.10 * Dirt, Noise) * saturate(0.4 + 1.2 * Grain)"
                     " * saturate(Dirt * 1.2) * 0.55;")
    a, b, c = unreal.CustomInput(), unreal.CustomInput(), unreal.CustomInput()
    c.set_editor_property("input_name", "Grain")
    a.set_editor_property("input_name", "Noise")
    b.set_editor_property("input_name", "Dirt")
    code.set_editor_property("inputs", [a, b, c])
    mel.connect_material_expressions(patches, "", code, "Noise")
    mel.connect_material_expressions(grain, "", code, "Grain")
    mel.connect_material_expressions(amount, "", code, "Dirt")
    mud = node(dirt, unreal.MaterialExpressionConstant3Vector, -300, 0, constant=unreal.LinearColor(0.022, 0.017, 0.012, 1))
    mel.connect_material_property(mud, "", unreal.MaterialProperty.MP_BASE_COLOR)
    matt = node(dirt, unreal.MaterialExpressionConstant, -300, 120, r=0.9)
    mel.connect_material_property(matt, "", unreal.MaterialProperty.MP_ROUGHNESS)
    mel.connect_material_property(code, "", unreal.MaterialProperty.MP_OPACITY)
    mel.recompile_material(dirt)
    assets.save_loaded_asset(dirt)

    # ---- eye colours: her own iris picture in other colours (dress.py), swapped in by the game ---------------------
    for side in ("L", "R"):
        for colour in range(1, 5):
            task = unreal.AssetImportTask()
            task.filename = str(SRC / ("her_iris_%s_%d.png" % (side, colour)))
            task.destination_path = DEST + "/Eyes"
            task.destination_name = "T_Iris%s_%d" % (side, colour)
            task.automated = True
            task.replace_existing = True
            tools.import_asset_tasks([task])
            assets.save_loaded_asset(assets.load_asset("%s/Eyes/T_Iris%s_%d" % (DEST, side, colour)))
    for side in ("L", "R"):  # an earlier try's material copies
        if assets.does_asset_exist("%s/Eyes/MI_DiceEye%s" % (DEST, side)):
            assets.delete_asset("%s/Eyes/MI_DiceEye%s" % (DEST, side))

# ---- the mannequin's animations are hers too -----------------------------------------------------------------
manny = assets.load_asset("/Game/Characters/Mannequins/Meshes/SK_Mannequin")
if hasattr(skeleton, "add_compatible_skeleton"):
    skeleton.add_compatible_skeleton(manny)
else:
    skeleton.add_compatible_skeleton_soft(manny)
assets.save_loaded_asset(skeleton)
unreal.log("HERO dice setup done")
