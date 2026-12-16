"""P036 (ZOM-02): Unreal Editor importer & shader builder for necrotic zombie skin M_ZombieSkin.

Called by `python tools/P035_ZombieLook_WaveOne/zombies/build_zombie_materials.py ue` (via tools/unreal/live.py):
  - Imports procedural cavity, face-mask, vein/livor, and wound-blood textures from assets/zombies/textures/
    into /Game/Authored/Characters/Zombies/Materials/
  - Builds M_ZombieSkin + MI_ZombieSkin_F / _M (body) and MI_ZombieSkinHead_F / _M (head), keeping controls
    consistent with M_SurvivorSkin_Smooth and M_W2_Body:
      Basecolor Baked, Normal Baked, Basecolor Global Multiply Post-Bake, Normal Flatten,
      Dirt (0..1), Dirt Strength, Blood (0..1), DecayStage (0..1), FreshBlood (0..1), Roughness, Specular.
"""
from pathlib import Path
import unreal as ue

ROOT = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir())).parent
TEX_SRC = ROOT / "assets/zombies/textures"
DEST = "/Game/Authored/Characters/Zombies/Materials"
HERO = "/Game/Characters/Hero/MetaHumans/"
NOISE = "/Game/Authored/Characters/Mutable/T_Survivor_Noise"

assets = ue.EditorAssetLibrary
tools = ue.AssetToolsHelpers.get_asset_tools()
mel = ue.MaterialEditingLibrary


def import_tex(png_name):
    src = TEX_SRC / png_name
    if not src.is_file():
        raise RuntimeError(f"Missing {src}: run `python tools/P035_ZombieLook_WaveOne/zombies/build_zombie_materials.py bake` and `tiles` first")
    assets.make_directory(DEST)
    task = ue.AssetImportTask()
    task.filename = str(src)
    task.destination_path = DEST
    task.destination_name = src.stem
    task.automated = True
    task.replace_existing = True
    task.save = False
    tools.import_asset_tasks([task])
    tex = ue.load_asset(f"{DEST}/{src.stem}")
    tex.set_editor_property("srgb", False)
    tex.set_editor_property("compression_settings", ue.TextureCompressionSettings.TC_MASKS)
    assets.save_loaded_asset(tex, False)
    return tex


def make_asset(name, cls, factory):
    path = f"{DEST}/{name}"
    if assets.does_asset_exist(path):
        return ue.load_asset(path)
    assets.make_directory(DEST)
    return tools.create_asset(name, DEST, cls, factory)


def build_master(t_veins, t_blood, t_cav_default, t_face_default):
    mat = make_asset("M_ZombieSkin", ue.Material, ue.MaterialFactoryNew())
    mel.delete_all_material_expressions(mat)
    mat.set_editor_property("shading_model", ue.MaterialShadingModel.MSM_DEFAULT_LIT)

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

    default_bc = ue.load_asset(HERO + "MHC_HeroFemale/Body/Baked/T_Body_BC") if assets.does_asset_exist(HERO + "MHC_HeroFemale/Body/Baked/T_Body_BC") else t_cav_default
    default_n = ue.load_asset(HERO + "MHC_HeroFemale/Body/Baked/T_Body_N")
    noise_tex = ue.load_asset(NOISE) if assets.does_asset_exist(NOISE) else t_veins

    uv0 = expr(ue.MaterialExpressionTextureCoordinate, -1800, -100, coordinate_index=0)
    # Fold UDIM tile 1002 (body UVs u in 1..2) into 0..1 cleanly so cavity & baked textures align
    uv_fold = custom(-1550, -100, "return frac(UV);", [("UV", uv0, "")], ue.CustomMaterialOutputType.CMOT_FLOAT2)

    bc = expr(ue.MaterialExpressionTextureSampleParameter2D, -1250, -320, parameter_name="Basecolor Baked", texture=default_bc, group="Skin")
    nb = expr(
        ue.MaterialExpressionTextureSampleParameter2D,
        -1250,
        -120,
        parameter_name="Normal Baked",
        texture=default_n,
        sampler_type=ue.MaterialSamplerType.SAMPLERTYPE_NORMAL,
        group="Skin",
    )
    cav = expr(ue.MaterialExpressionTextureSampleParameter2D, -1250, 80, parameter_name="Zombie Cavity", texture=t_cav_default, group="Zombie")
    fmask = expr(ue.MaterialExpressionTextureSampleParameter2D, -1250, 260, parameter_name="Zombie Face Mask", texture=t_face_default, group="Zombie")
    mel.connect_material_expressions(uv_fold, "", bc, "UVs")
    mel.connect_material_expressions(uv_fold, "", nb, "UVs")
    mel.connect_material_expressions(uv_fold, "", cav, "UVs")
    mel.connect_material_expressions(uv_fold, "", fmask, "UVs")

    uv_v = expr(ue.MaterialExpressionTextureCoordinate, -1600, 480, coordinate_index=0, u_tiling=5.5, v_tiling=5.5)
    uv_b = expr(ue.MaterialExpressionTextureCoordinate, -1600, 660, coordinate_index=0, u_tiling=3.0, v_tiling=3.0)
    uv_d = expr(ue.MaterialExpressionTextureCoordinate, -1600, 840, coordinate_index=0, u_tiling=4.0, v_tiling=4.0)

    zv = expr(ue.MaterialExpressionTextureSampleParameter2D, -1250, 480, parameter_name="Zombie Veins", texture=t_veins, group="Zombie")
    zb = expr(ue.MaterialExpressionTextureSampleParameter2D, -1250, 660, parameter_name="Zombie Wound Blood", texture=t_blood, group="Zombie")
    nd = expr(ue.MaterialExpressionTextureSampleParameter2D, -1250, 840, parameter_name="Overlay Noise D", texture=noise_tex, group="Overlays")
    mel.connect_material_expressions(uv_v, "", zv, "UVs")
    mel.connect_material_expressions(uv_b, "", zb, "UVs")
    mel.connect_material_expressions(uv_d, "", nd, "UVs")

    tone = expr(
        ue.MaterialExpressionVectorParameter,
        -1250,
        1020,
        parameter_name="Basecolor Global Multiply Post-Bake",
        default_value=ue.LinearColor(1.0, 1.0, 1.0, 1.0),
        group="Skin",
    )
    is_head = scalar("IsHead", 0.0, -1250, 1140, "Zombie")
    decay = scalar("DecayStage", 0.65, -1250, 1240, "Zombie")
    fresh = scalar("FreshBlood", 0.35, -1250, 1340, "Zombie")
    dirt = scalar("Dirt", 0.25, -1250, 1440, "Overlays")
    dirt_str = scalar("Dirt Strength", 0.85, -1250, 1540, "Overlays")
    blood = scalar("Blood", 0.0, -1250, 1640, "Overlays")
    nflat = scalar("Normal Flatten", 0.35, -1250, 1740, "Surface")
    rough = scalar("Roughness", 0.60, -1250, 1840, "Surface")
    spec = scalar("Specular", 0.32, -550, 360, "Surface")

    col_code = """
float3 Live = BaseCol * SkinTone.rgb;
float Luma = dot(Live, float3(0.299, 0.587, 0.114));
float Dec = saturate(DecayStage);

// Pallor + necrotic olive-grey shift + gaunt rib/cheek cavities (Cav: R groove, G sunken, B bone ridge)
float3 Pallor = lerp(Live, float3(Luma, Luma, Luma) * float3(0.76, 0.79, 0.68), 0.55 + 0.35 * Dec);
Pallor *= (1.0 - Cav.r * 0.42 * (0.4 + 0.6 * Dec)) * (1.0 - Cav.g * 0.30 * Dec);
Pallor = lerp(Pallor, Pallor * 1.18 + float3(0.03, 0.03, 0.025), Cav.b * 0.45 * Dec);

// Veins (R) + livor mortis mottling (G)
float Livor = Veins.g * Dec * 0.52;
float Vein = saturate((Veins.r - 0.32) * 2.4) * Dec;
float3 Nec = lerp(Pallor, float3(0.14, 0.10, 0.18), Livor);
Nec = lerp(Nec, float3(0.06, 0.09, 0.13), Vein * 0.70);

// Head socket hollows (Face.r), dark necrotic lips (Face.g), and dried chin blood runs (Face.b)
float Hd = step(0.5, IsHead);
Nec *= lerp(1.0, 1.0 - Face.r * 0.68, Hd);
Nec = lerp(Nec, float3(0.07, 0.04, 0.045), Face.g * 0.75 * Hd);

// Dirt & blood overlays
float DMask = saturate(NoiseD + Dirt * 2.0 - 1.0);
Nec = lerp(Nec, float3(0.08, 0.06, 0.04), DMask * DirtStrength);

float MouthRun = Face.b * Hd * saturate(0.35 + FreshBlood);
float Splat = saturate(max(ZBlood.r, ZBlood.b * 0.85) + max(FreshBlood, Blood) * 1.5 - 0.92) * saturate(max(FreshBlood, Blood) * 2.2);
float BMask = saturate(max(MouthRun, Splat));
float3 DriedCol = float3(0.085, 0.014, 0.011);
float3 WetCol = float3(0.26, 0.012, 0.010);
float Wetness = saturate(FreshBlood * ZBlood.g);
return lerp(Nec, lerp(DriedCol, WetCol, Wetness), BMask);
"""
    col_node = custom(
        -550,
        -80,
        col_code,
        [
            ("BaseCol", bc, "RGB"),
            ("SkinTone", tone, ""),
            ("Cav", cav, "RGB"),
            ("Face", fmask, "RGB"),
            ("Veins", zv, "RGB"),
            ("ZBlood", zb, "RGB"),
            ("NoiseD", nd, "R"),
            ("IsHead", is_head, ""),
            ("DecayStage", decay, ""),
            ("FreshBlood", fresh, ""),
            ("Dirt", dirt, ""),
            ("DirtStrength", dirt_str, ""),
            ("Blood", blood, ""),
        ],
        ue.CustomMaterialOutputType.CMOT_FLOAT3,
    )
    mel.connect_material_property(col_node, "", ue.MaterialProperty.MP_BASE_COLOR)

    rough_node = custom(
        -550,
        160,
        """
float DMask = saturate(NoiseD + Dirt * 2.0 - 1.0);
float BMask = saturate(max(Face.b * step(0.5, IsHead), max(ZBlood.r, ZBlood.b * 0.85) + max(FreshBlood, Blood) * 1.5 - 0.92) * saturate(max(FreshBlood, Blood) * 2.2));
float R = lerp(BaseRough, 0.90, DMask);
return saturate(lerp(R, lerp(0.48, 0.16, saturate(FreshBlood)), BMask));
""",
        [
            ("NoiseD", nd, "R"),
            ("Face", fmask, "RGB"),
            ("ZBlood", zb, "RGB"),
            ("IsHead", is_head, ""),
            ("Dirt", dirt, ""),
            ("Blood", blood, ""),
            ("FreshBlood", fresh, ""),
            ("BaseRough", rough, ""),
        ],
        ue.CustomMaterialOutputType.CMOT_FLOAT1,
    )
    mel.connect_material_property(rough_node, "", ue.MaterialProperty.MP_ROUGHNESS)
    mel.connect_material_property(spec, "", ue.MaterialProperty.MP_SPECULAR)

    nrm_node = custom(
        -550,
        -260,
        "return normalize(lerp(NBaked, float3(0.0, 0.0, 1.0), saturate(Flatten)));",
        [("NBaked", nb, "RGB"), ("Flatten", nflat, "")],
        ue.CustomMaterialOutputType.CMOT_FLOAT3,
    )
    mel.connect_material_property(nrm_node, "", ue.MaterialProperty.MP_NORMAL)

    mel.set_material_usage(mat, ue.MaterialUsage.MATUSAGE_SKELETAL_MESH)
    mel.set_material_usage(mat, ue.MaterialUsage.MATUSAGE_MORPH_TARGETS)
    mel.recompile_material(mat)
    assets.save_loaded_asset(mat, False)
    return mat


def build_instances(master, texs):
    for sex, hero_name in (("F", "Female"), ("M", "Male")):
        # Body instance
        mi_body = make_asset(f"MI_ZombieSkin_{sex}", ue.MaterialInstanceConstant, ue.MaterialInstanceConstantFactoryNew())
        mel.set_material_instance_parent(mi_body, master)
        src_body = ue.load_asset(f"{HERO}MHC_Hero{hero_name}/Body/Materials/MI_Body_Baked")
        if src_body:
            for p in ("Basecolor Baked", "Normal Baked"):
                t = mel.get_material_instance_texture_parameter_value(src_body, p)
                if t:
                    mel.set_material_instance_texture_parameter_value(mi_body, p, t)
        mel.set_material_instance_texture_parameter_value(mi_body, "Zombie Cavity", texs[f"cav_body_{sex}"])
        mel.set_material_instance_scalar_parameter_value(mi_body, "IsHead", 0.0)
        mel.update_material_instance(mi_body)
        assets.save_loaded_asset(mi_body, False)

        # Head instance
        mi_head = make_asset(f"MI_ZombieSkinHead_{sex}", ue.MaterialInstanceConstant, ue.MaterialInstanceConstantFactoryNew())
        mel.set_material_instance_parent(mi_head, master)
        src_face = ue.load_asset(f"{HERO}MHC_Hero{hero_name}/Face/Materials/MI_Face_Baked")
        if src_face:
            for p in ("Basecolor Baked", "Normal Baked"):
                t = mel.get_material_instance_texture_parameter_value(src_face, p)
                if t:
                    mel.set_material_instance_texture_parameter_value(mi_head, p, t)
        mel.set_material_instance_texture_parameter_value(mi_head, "Zombie Cavity", texs[f"cav_head_{sex}"])
        mel.set_material_instance_texture_parameter_value(mi_head, "Zombie Face Mask", texs[f"face_{sex}"])
        mel.set_material_instance_scalar_parameter_value(mi_head, "IsHead", 1.0)
        mel.update_material_instance(mi_head)
        assets.save_loaded_asset(mi_head, False)
        ue.log(f"ZOMBIE_SKIN built MI_ZombieSkin_{sex} and MI_ZombieSkinHead_{sex}")


def main():
    texs = {
        "veins": import_tex("T_ZombieVeins_Mottled.png"),
        "blood": import_tex("T_ZombieWoundBlood.png"),
        "cav_body_F": import_tex("T_ZombieCavity_F_Body.png"),
        "cav_head_F": import_tex("T_ZombieCavity_F_Head.png"),
        "face_F": import_tex("T_ZombieMouthEyeDark_F.png"),
        "cav_body_M": import_tex("T_ZombieCavity_M_Body.png"),
        "cav_head_M": import_tex("T_ZombieCavity_M_Head.png"),
        "face_M": import_tex("T_ZombieMouthEyeDark_M.png"),
    }
    master = build_master(texs["veins"], texs["blood"], texs["cav_body_F"], texs["face_F"])
    build_instances(master, texs)
    assets.save_directory(DEST, only_if_is_dirty=False, recursive=True)
    ue.log("ZOMBIE_SKIN DONE")


if "LIVE" in globals() or __name__ == "__main__":
    main()
