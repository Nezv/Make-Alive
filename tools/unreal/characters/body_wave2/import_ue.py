"""UE 5.8 editor. Import Wave 2 survivor & zombie bodies beside the current heroes with unified parametric skin controls.

M_W2_Body keeps Astra's UV1 painted look at default parameters while exposing the exact same material controls as
M_SurvivorSkin_Smooth, Dice.cpp, and M_ZombieSkin:
  - Palette (UV1 light/base), PaletteDark (UV1 dark skin variant), SkinToneBlend (0..1 continuous blend)
  - Basecolor Global Multiply Post-Bake (VectorParameter, Dice.cpp SkinTone multiplier, masked away from eyes/teeth)
  - Normal Baked (UV0 body normal) + Normal Flatten (0..1, default 0.65; head/eyes stay smooth)
  - Dirt (0..1), Dirt Strength, Dirt Roughness, Blood (0..1), Blood Roughness (blotch overlays from T_Survivor_Noise)
  - DecayStage (0..1), FreshBlood (0..1) (necrotic veins/livor & blood splatter from T_ZombieVeins_Mottled / T_ZombieWoundBlood)
  - Roughness, Specular
"""
import json
import os
from pathlib import Path

import unreal as ue

ROOT = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir())).parent
SRC = ROOT / "assets/characters/body_wave2"
GATE = ROOT / "library/gated/characters/body_wave2"
DEST = "/Game/Authored/Characters/BodyWave2"
GREY = os.environ.get("GREY") == "1"
if GREY:
    DEST += "/Grey"
    GATE = GATE / "grey"
    GATE.mkdir(exist_ok=True, parents=True)

SK = "/Game/Characters/Hero/MetaHumans/Common/Female/Medium/NormalWeight/Body/metahuman_base_skel"
NOISE_PATH = "/Game/Authored/Characters/Mutable/T_Survivor_Noise"
BODY_N_F = "/Game/Characters/Hero/MetaHumans/MHC_HeroFemale/Body/Baked/T_Body_N"
BODY_N_M = "/Game/Characters/Hero/MetaHumans/MHC_HeroMale/Body/Baked/T_Body_N"
ZOM_VEINS = "/Game/Authored/Characters/Zombies/Materials/T_ZombieVeins_Mottled"
ZOM_BLOOD = "/Game/Authored/Characters/Zombies/Materials/T_ZombieWoundBlood"

assets = ue.EditorAssetLibrary
tools = ue.AssetToolsHelpers.get_asset_tools()
mel = ue.MaterialEditingLibrary
skeleton = ue.load_asset(SK)
assert isinstance(skeleton, ue.Skeleton)


def fetch(filename, options=None, dest_override=None):
    target_dest = dest_override or DEST
    assets.make_directory(target_dest)
    task = ue.AssetImportTask()
    task.filename = str(filename if Path(filename).is_absolute() else (SRC / filename))
    task.destination_path = target_dest
    task.destination_name = Path(filename).stem
    task.automated = True
    task.replace_existing = True
    task.replace_existing_settings = True
    task.save = False
    if options:
        task.options = options
    tools.import_asset_tasks([task])
    path = target_dest + "/" + Path(filename).stem
    obj = ue.load_asset(path)
    if not obj:
        raise RuntimeError("Import failed for " + path)
    return obj


def make_asset(name, cls, factory):
    path = DEST + "/" + name
    if assets.does_asset_exist(path):
        return ue.load_asset(path)
    assets.make_directory(DEST)
    return tools.create_asset(name, DEST, cls, factory)


def ensure_aux_textures(fallback_tex):
    noise = ue.load_asset(NOISE_PATH) if assets.does_asset_exist(NOISE_PATH) else fallback_tex
    body_n = ue.load_asset(BODY_N_F) if assets.does_asset_exist(BODY_N_F) else None
    veins = ue.load_asset(ZOM_VEINS) if assets.does_asset_exist(ZOM_VEINS) else None
    zblood = ue.load_asset(ZOM_BLOOD) if assets.does_asset_exist(ZOM_BLOOD) else None
    ztex_dir = ROOT / "assets/zombies/textures"
    if veins is None and (ztex_dir / "T_ZombieVeins_Mottled.png").is_file():
        veins = fetch(ztex_dir / "T_ZombieVeins_Mottled.png", dest_override="/Game/Authored/Characters/Zombies/Materials")
        veins.set_editor_property("srgb", False)
        assets.save_loaded_asset(veins, False)
    if zblood is None and (ztex_dir / "T_ZombieWoundBlood.png").is_file():
        zblood = fetch(ztex_dir / "T_ZombieWoundBlood.png", dest_override="/Game/Authored/Characters/Zombies/Materials")
        zblood.set_editor_property("srgb", False)
        assets.save_loaded_asset(zblood, False)
    return noise or fallback_tex, body_n, veins or noise or fallback_tex, zblood or noise or fallback_tex


def master(texture, dark_texture=None):
    mat = make_asset("M_W2_Body", ue.Material, ue.MaterialFactoryNew())
    mel.delete_all_material_expressions(mat)
    mat.set_editor_property("shading_model", ue.MaterialShadingModel.MSM_DEFAULT_LIT)

    noise_tex, body_n_tex, veins_tex, zblood_tex = ensure_aux_textures(texture)

    def expr(cls, x, y, **props):
        n = mel.create_material_expression(mat, cls, x, y)
        for k, v in props.items():
            n.set_editor_property(k, v)
        return n

    def scalar(name, val, x, y, group=""):
        return expr(ue.MaterialExpressionScalarParameter, x, y, parameter_name=name, default_value=float(val), group=group)

    def custom(x, y, code, inputs, out_type):
        pins = []
        for nm, _src, _pin in inputs:
            ci = ue.CustomInput()
            ci.set_editor_property("input_name", nm)
            pins.append(ci)
        n = expr(ue.MaterialExpressionCustom, x, y, code=code, output_type=out_type, inputs=pins)
        for nm, src, pin in inputs:
            mel.connect_material_expressions(src, pin, n, nm)
        return n

    uv0 = expr(ue.MaterialExpressionTextureCoordinate, -1800, -300, coordinate_index=0)
    uv1 = expr(ue.MaterialExpressionTextureCoordinate, -1800, -140, coordinate_index=1)

    pal = expr(ue.MaterialExpressionTextureSampleParameter2D, -1450, -220, parameter_name="Palette", texture=texture, group="Skin")
    mel.connect_material_expressions(uv1, "", pal, "UVs")
    pal_dark = expr(
        ue.MaterialExpressionTextureSampleParameter2D,
        -1450,
        -20,
        parameter_name="PaletteDark",
        texture=dark_texture or texture,
        group="Skin",
    )
    mel.connect_material_expressions(uv1, "", pal_dark, "UVs")

    tone_blend = scalar("SkinToneBlend", 0.0, -1450, 180, "Skin")
    tone_vec = expr(
        ue.MaterialExpressionVectorParameter,
        -1450,
        300,
        parameter_name="Basecolor Global Multiply Post-Bake",
        default_value=ue.LinearColor(1.0, 1.0, 1.0, 1.0),
        group="Skin",
    )

    # Tiling overlay noise & zombie necrotic detail sampled on UV1 so both body & head receive coherent blotches
    uv_d = expr(ue.MaterialExpressionTextureCoordinate, -1800, 520, coordinate_index=1, u_tiling=5.0, v_tiling=5.0)
    uv_b = expr(ue.MaterialExpressionTextureCoordinate, -1800, 680, coordinate_index=1, u_tiling=3.1, v_tiling=3.1)
    uv_z = expr(ue.MaterialExpressionTextureCoordinate, -1800, 840, coordinate_index=1, u_tiling=6.5, v_tiling=6.5)

    nd = expr(ue.MaterialExpressionTextureSampleParameter2D, -1450, 520, parameter_name="Overlay Noise D", texture=noise_tex, group="Overlays")
    nb = expr(ue.MaterialExpressionTextureSampleParameter2D, -1450, 680, parameter_name="Overlay Noise B", texture=noise_tex, group="Overlays")
    zv = expr(ue.MaterialExpressionTextureSampleParameter2D, -1450, 840, parameter_name="Zombie Veins", texture=veins_tex, group="Zombie")
    zb = expr(ue.MaterialExpressionTextureSampleParameter2D, -1450, 1020, parameter_name="Zombie Wound Blood", texture=zblood_tex, group="Zombie")
    mel.connect_material_expressions(uv_d, "", nd, "UVs")
    mel.connect_material_expressions(uv_b, "", nb, "UVs")
    mel.connect_material_expressions(uv_z, "", zv, "UVs")
    mel.connect_material_expressions(uv_b, "", zb, "UVs")

    dirt = scalar("Dirt", 0.0, -1450, 1200, "Overlays")
    dirt_str = scalar("Dirt Strength", 0.85, -1450, 1300, "Overlays")
    blood = scalar("Blood", 0.0, -1450, 1400, "Overlays")
    decay = scalar("DecayStage", 0.0, -1450, 1500, "Zombie")
    fresh = scalar("FreshBlood", 0.0, -1450, 1600, "Zombie")
    rough_base = scalar("Roughness", 0.66, -1450, 1700, "Surface")
    dirt_rough = scalar("Dirt Roughness", 0.90, -1450, 1800, "Overlays")
    blood_rough = scalar("Blood Roughness", 0.22, -1450, 1900, "Overlays")
    spec = scalar("Specular", 0.31, -600, 420, "Surface")

    # In Wave2 UV1 (palette.py): body+head tiles occupy v in [0.005..0.854] (UE V is flipped: 1 - Blender_v -> UV1.y < 0.856),
    # while eyes/mouth/teeth sit in Blender bottom strip v < 0.125 -> UE UV1.y > 0.865!
    # Masking SkinMask = step(UV1.y, 0.860) protects eyes, catchlights, teeth, and mouth cavity from skin tint/dirt/blood/decay.
    code_surface = """
float SkinMask = step(UV1.y, 0.860);
float3 PalCol = lerp(PalLight, PalDark, saturate(ToneBlend));
float3 Tinted = lerp(PalCol, PalCol * SkinTone.rgb, SkinMask);

// Necrotic zombie decay (veins R, livor mortis G, fine grain B)
float Dec = saturate(DecayStage) * SkinMask;
float VeinM = saturate((Veins.r - 0.35) * 2.2) * Dec;
float LivorM = Veins.g * Dec * 0.55;
float3 Necrotic = Tinted * lerp(float3(1.0, 1.0, 1.0), float3(0.76, 0.80, 0.72), Dec);
Necrotic = lerp(Necrotic, float3(0.16, 0.12, 0.20), LivorM);
Necrotic = lerp(Necrotic, float3(0.08, 0.11, 0.14), VeinM * 0.65);

// Dirt & blood blotches (consistent with M_SurvivorSkin_Smooth)
float DMask = saturate(NoiseD + Dirt * 2.0 - 1.0) * SkinMask;
float BMask = saturate(NoiseB + Blood * 2.0 - 1.0) * SkinMask;
float ZBMask = saturate(max(ZBlood.r, ZBlood.b * 0.85) + FreshBlood * 1.6 - 0.95) * saturate(FreshBlood * 2.5) * SkinMask;
float TotalBlood = saturate(max(BMask, ZBMask));

float3 DirtCol = float3(0.10, 0.075, 0.05);
float3 DriedBlood = float3(0.11, 0.018, 0.014);
float3 WetBlood = float3(0.28, 0.015, 0.012);
float3 BloodCol = lerp(DriedBlood, WetBlood, saturate(max(Blood, FreshBlood * ZBlood.g)));

float3 OutCol = lerp(Necrotic, DirtCol, DMask * DirtStrength);
OutCol = lerp(OutCol, BloodCol, TotalBlood);
return OutCol;
"""
    col_node = custom(
        -600,
        -100,
        code_surface,
        [
            ("UV1", uv1, ""),
            ("PalLight", pal, "RGB"),
            ("PalDark", pal_dark, "RGB"),
            ("ToneBlend", tone_blend, ""),
            ("SkinTone", tone_vec, ""),
            ("NoiseD", nd, "R"),
            ("NoiseB", nb, "R"),
            ("Veins", zv, "RGB"),
            ("ZBlood", zb, "RGB"),
            ("Dirt", dirt, ""),
            ("DirtStrength", dirt_str, ""),
            ("Blood", blood, ""),
            ("DecayStage", decay, ""),
            ("FreshBlood", fresh, ""),
        ],
        ue.CustomMaterialOutputType.CMOT_FLOAT3,
    )
    mel.connect_material_property(col_node, "", ue.MaterialProperty.MP_BASE_COLOR)

    code_rough = """
float SkinMask = step(UV1.y, 0.860);
float DMask = saturate(NoiseD + Dirt * 2.0 - 1.0) * SkinMask;
float BMask = saturate(NoiseB + Blood * 2.0 - 1.0) * SkinMask;
float ZBMask = saturate(max(ZBlood.r, ZBlood.b * 0.85) + FreshBlood * 1.6 - 0.95) * saturate(FreshBlood * 2.5) * SkinMask;
float TotalBlood = saturate(max(BMask, ZBMask));
float R = lerp(BaseRough, DirtRough, DMask);
R = lerp(R, BloodRough, TotalBlood);
return saturate(R);
"""
    rough_node = custom(
        -600,
        180,
        code_rough,
        [
            ("UV1", uv1, ""),
            ("NoiseD", nd, "R"),
            ("NoiseB", nb, "R"),
            ("ZBlood", zb, "RGB"),
            ("Dirt", dirt, ""),
            ("Blood", blood, ""),
            ("FreshBlood", fresh, ""),
            ("BaseRough", rough_base, ""),
            ("DirtRough", dirt_rough, ""),
            ("BloodRough", blood_rough, ""),
        ],
        ue.CustomMaterialOutputType.CMOT_FLOAT1,
    )
    mel.connect_material_property(rough_node, "", ue.MaterialProperty.MP_ROUGHNESS)
    mel.connect_material_property(spec, "", ue.MaterialProperty.MP_SPECULAR)

    # Optional UV0 baked body normal + Normal Flatten (applied only on the body tile UV1.x < 0.5 & UV1.y <= 0.860)
    if body_n_tex is not None:
        nbaked = expr(
            ue.MaterialExpressionTextureSampleParameter2D,
            -1450,
            -460,
            parameter_name="Normal Baked",
            texture=body_n_tex,
            sampler_type=ue.MaterialSamplerType.SAMPLERTYPE_NORMAL,
            group="Surface",
        )
        mel.connect_material_expressions(uv0, "", nbaked, "UVs")
        nflat = scalar("Normal Flatten", 0.65, -1450, -320, "Surface")
        nrm_node = custom(
            -600,
            -340,
            """
float BodyTile = step(UV1.x, 0.5) * step(UV1.y, 0.860);
float3 Flat = float3(0.0, 0.0, 1.0);
float3 BodyN = normalize(lerp(NBaked, Flat, saturate(Flatten)));
return normalize(lerp(Flat, BodyN, BodyTile));
""",
            [("UV1", uv1, ""), ("NBaked", nbaked, "RGB"), ("Flatten", nflat, "")],
            ue.CustomMaterialOutputType.CMOT_FLOAT3,
        )
        mel.connect_material_property(nrm_node, "", ue.MaterialProperty.MP_NORMAL)

    mel.set_material_usage(mat, ue.MaterialUsage.MATUSAGE_SKELETAL_MESH)
    mel.set_material_usage(mat, ue.MaterialUsage.MATUSAGE_MORPH_TARGETS)
    mel.recompile_material(mat)
    assets.save_loaded_asset(mat, False)
    return mat


def import_mesh(tag, mi):
    ue.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")
    o = ue.FbxImportUI()
    o.import_mesh = True
    o.import_as_skeletal = True
    o.mesh_type_to_import = ue.FBXImportType.FBXIT_SKELETAL_MESH
    o.skeleton = skeleton
    o.create_physics_asset = False
    o.import_materials = False
    o.import_textures = False
    o.import_animations = False
    data = o.skeletal_mesh_import_data
    data.set_editor_property("update_skeleton_reference_pose", False)
    data.set_editor_property("normal_import_method", ue.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS)
    data.set_editor_property("import_morph_targets", True)
    mesh = fetch("SKM_W2_" + tag + ".fbx", o)
    assert isinstance(mesh, ue.SkeletalMesh) and mesh.get_editor_property("skeleton") == skeleton
    slots = list(mesh.get_editor_property("materials"))
    assert len(slots) == 1
    slots[0].set_editor_property("material_interface", mi)
    mesh.set_editor_property("materials", slots)
    assets.save_loaded_asset(mesh, False)
    return mesh


def check(mesh, tag):
    slots = mesh.get_editor_property("materials")
    assert slots[0].get_editor_property("material_interface").get_name() == ("M_W2_GreyClay" if GREY else "MI_W2_" + tag)
    assert mesh.get_editor_property("skeleton") == skeleton
    height = 2 * mesh.get_bounds().box_extent.z
    assert 160 < height < 195, height
    counts = list(ue.MutableGraphLib.triangle_counts(mesh))
    assert 0 < counts[0] <= (90000 if GREY else 25000 if tag == "Zombie" else 80000)
    result = dict(
        path=mesh.get_path_name(),
        skeleton=skeleton.get_path_name(),
        height_cm=round(height, 2),
        materials=len(slots),
        triangles=counts,
    )
    if hasattr(mesh, "get_morph_targets"):
        result["morphs"] = [m.get_name() for m in mesh.get_morph_targets()]
    elif hasattr(mesh, "get_morph_target_names"):
        result["morphs"] = list(map(str, mesh.get_morph_target_names()))
    else:
        result["morphs"] = [m.get_name() for m in mesh.get_editor_property("morph_targets")]
    ue.log("BODY_W2 " + str(result))
    return result


report = {}
base = None
for tag in (["ZombieGrey"] if GREY else ["Female", "Male", "Zombie"]):
    if os.environ.get("CHECK_ONLY") == "1":
        mesh = ue.load_asset(DEST + "/SKM_W2_" + tag)
    elif GREY:
        clay = make_asset("M_W2_GreyClay", ue.Material, ue.MaterialFactoryNew())
        mel.delete_all_material_expressions(clay)
        for i, (value, prop) in enumerate(
            [
                (0.32, ue.MaterialProperty.MP_BASE_COLOR),
                (0.65, ue.MaterialProperty.MP_ROUGHNESS),
                (0.32, ue.MaterialProperty.MP_SPECULAR),
            ]
        ):
            node = mel.create_material_expression(clay, ue.MaterialExpressionConstant, -300, 150 * i)
            node.set_editor_property("r", value)
            mel.connect_material_property(node, "", prop)
        mel.set_material_usage(clay, ue.MaterialUsage.MATUSAGE_SKELETAL_MESH)
        mel.set_material_usage(clay, ue.MaterialUsage.MATUSAGE_MORPH_TARGETS)
        mel.recompile_material(clay)
        assets.save_loaded_asset(clay, False)
        mesh = import_mesh(tag, clay)
    else:
        tex_map = {}
        variants = [tag] if tag == "Zombie" else [tag + "_Black", tag]
        for variant in variants:
            tex = fetch("T_W2_" + variant + ".png")
            tex.set_editor_property("srgb", True)
            assets.save_loaded_asset(tex, False)
            tex_map[variant] = tex

        light_tex = tex_map[tag]
        dark_tex = tex_map.get(tag + "_Black", light_tex)
        if not base:
            base = ue.load_asset(DEST + "/M_W2_Body") if os.environ.get("KEEP_MASTER") else master(light_tex, dark_tex)

        body_n_path = BODY_N_M if tag in ("Male", "Zombie") else BODY_N_F
        body_n_asset = ue.load_asset(body_n_path) if assets.does_asset_exist(body_n_path) else None

        mi = None
        for variant in variants:
            mi = make_asset("MI_W2_" + variant, ue.MaterialInstanceConstant, ue.MaterialInstanceConstantFactoryNew())
            mel.set_material_instance_parent(mi, base)
            mel.set_material_instance_texture_parameter_value(mi, "Palette", light_tex)
            mel.set_material_instance_texture_parameter_value(mi, "PaletteDark", dark_tex)
            if body_n_asset is not None:
                mel.set_material_instance_texture_parameter_value(mi, "Normal Baked", body_n_asset)
            is_dark = variant.endswith("_Black")
            mel.set_material_instance_scalar_parameter_value(mi, "SkinToneBlend", 1.0 if is_dark else 0.0)
            mel.set_material_instance_scalar_parameter_value(mi, "DecayStage", 0.35 if tag == "Zombie" else 0.0)
            mel.set_material_instance_scalar_parameter_value(mi, "FreshBlood", 0.20 if tag == "Zombie" else 0.0)
            mel.update_material_instance(mi)
            assets.save_loaded_asset(mi, False)

        if os.environ.get("SKINS_ONLY") == "1":
            mesh = ue.load_asset(DEST + "/SKM_W2_" + tag)
        else:
            mesh = import_mesh(tag, mi)
    report[tag] = check(mesh, tag)

GATE.mkdir(exist_ok=True, parents=True)
(GATE / "unreal.json").write_text(json.dumps(report, indent=2), encoding="utf8")
