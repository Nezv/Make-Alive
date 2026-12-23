"""Unreal editor: P369's farm plots into /Game/CityKit/Farms (City/Runtime/MACityCrops). city_kit.py runs it.

    T_Crop_Atlas, T_Far_<crop>_{side,top}, T_Soil*, T_Crust*   from assets/textures/crops (atlas.py, build_crops.py)
    <name>/<name>            the meshes of assets/foliage/farms: crops, their picture cards, soil ridge, weeds, bales,
                             fruit trees
    M_Crop                   every plant: masked, two-sided, light through the leaves, wind, parted by whoever walks,
                             each pixel handed from one distance level to the next (MI_Crop*, MI_Cards_*, MI_Canopy_*)
    M_CropSoil               ploughed earth: furrows along the plot's rows, wheel tracks, headland (MI_Soil_*)

Only a part, in the open editor (then `live.py stop`: it holds the one Unreal slot):
    python tools\\unreal\\live.py run tools\\P369_Fields_WaveOne\\import_farms.py ONLY=materials
    ONLY: textures, materials, meshes, canopy, props, or crops (corn,wheat...), comma separated; none = everything
"""
import os
import runpy
import sys
from pathlib import Path

import unreal

ROOT = Path(__file__).resolve().parents[2]
MODELS = ROOT / "assets/foliage/farms"
TEXTURES = ROOT / "assets/textures/crops"
FARMS = "/Game/CityKit/Farms"
MPC = "/Game/Authored/Environment/Foliage/MPC_FoliageInteraction"

assets = unreal.EditorAssetLibrary
mel = unreal.MaterialEditingLibrary
tools = unreal.AssetToolsHelpers.get_asset_tools()
MP = unreal.MaterialProperty
ONE, THREE = unreal.CustomMaterialOutputType.CMOT_FLOAT1, unreal.CustomMaterialOutputType.CMOT_FLOAT3

# the distance levels, cm (MACityCrops.cpp streams to match): whole plants hand over to cards, cards to the canopy
NEAR_OUT = (2200.0, 2800.0)
MID_OUT = (7500.0, 9000.0)
ALWAYS_IN = (-2.0, -1.0)
NEVER_OUT = (1.0e7, 2.0e7)

# the planted crops with a far canopy: what shows through it from above (linear)
CANOPY = {
    "corn": (0.030, 0.048, 0.008), "wheat": (0.190, 0.140, 0.055), "sunflower": (0.028, 0.050, 0.006),
    "sorghum": (0.028, 0.046, 0.007), "soy": (0.048, 0.040, 0.020), "cabbage": (0.052, 0.040, 0.024),
    "pumpkin": (0.040, 0.050, 0.014),
}
CARDS = tuple(CANOPY) + ("stubble",)
# soil instance: (metres between rows, furrow depth, wheel tracks, straw lying)
SOILS = {
    "corn": (0.65, 1.0, 0.5, 0.0), "wheat": (0.2, 0.45, 1.0, 0.35), "sunflower": (0.6, 1.0, 0.5, 0.0),
    "sorghum": (0.65, 1.0, 0.5, 0.0), "soy": (0.5, 1.0, 0.6, 0.0), "cabbage": (0.75, 1.0, 0.6, 0.0),
    "pumpkin": (1.2, 0.5, 0.5, 0.0), "stubble": (0.2, 0.5, 1.0, 1.0), "ploughed": (0.9, 1.35, 0.8, 0.0),
    "orchard": (1.0, 0.0, 0.0, 0.0), "ridge": (1.0, 0.0, 0.0, 0.0),
}

FADE_CODE = """float n = frac(52.9829189 * frac(dot(Parameters.SvPosition.xy + 5.588238 * View.StateFrameIndexMod8,
    float2(0.06711056, 0.00583715))));
float D = distance(Position, Eye);
float In = saturate((D - InFrom) / max(InTo - InFrom, 1.0));
float Out = saturate((D - OutFrom) / max(OutTo - OutFrom, 1.0));
float Lens = saturate((D - 35.0) / 40.0);
return (n < In || In >= 1.0) && n >= Out && (n < Lens || Lens >= 1.0) ? max(Alpha, Solid) : 0.0;"""

# UV1: x the height as a share of the plant, y the light that reaches the vertex
COLOUR_CODE = """float3 C = lerp(Tex, lerp(Gap, Tex, saturate(Alpha * 1.4)), Solid);
float Lum = dot(C, float3(0.2126, 0.7152, 0.0722));
C = lerp(C, float3(Lum, Lum, Lum), Dull);
float Warm = frac(Rand * 7.31);
C *= lerp(float3(0.82, 0.86, 0.90), float3(1.18, 1.08, 0.82), Warm * 0.55 + 0.2) * lerp(0.82, 1.12, Rand);
float2 P = Position.xy / 900.0;
float Broad = sin(P.x * 1.7 + sin(P.y * 0.9) * 2.0) * sin(P.y * 1.3 + sin(P.x * 0.7) * 2.0) * 0.5 + 0.5;
float Fine = sin(P.x * 6.9 + sin(P.y * 5.3) * 2.0) * sin(P.y * 6.1 + sin(P.x * 4.7) * 2.0) * 0.5 + 0.5;
return C * Tint * UV1.y * lerp(0.80, 1.16, Broad) * lerp(0.86, 1.12, Fine);"""

SWAY_CODE = """float Root = saturate(UV1.x);
float2 Dir = WindA.xy;
float Strength = saturate(WindA.z / 8.0);
float Calm = 0.15 + 0.85 * Strength;
float Phase = dot(VertPos.xy, float2(0.0029, 0.0021));
float Front = dot(VertPos.xy, Dir) * 0.004;
float Lean = sin(TimeSec * 1.8 - Front + Phase) * 0.6 + sin(TimeSec * 3.7 + Phase * 2.3) * 0.25 + 0.5 * Strength;
float3 Move = float3(Dir * (Lean * Sway * Calm), 0.0) * Root * Root;
float4 P[8] = {P0, P1, P2, P3, P4, P5, P6, P7};
float2 Pushed = float2(0.0, 0.0);
float Down = 0.0;
[unroll]
for (int i = 0; i < 8; i++)
{
    if (P[i].w > 1.0)
    {
        float2 D = VertPos.xy - P[i].xy;
        float Dist = length(D);
        if (Dist < P[i].w && abs(VertPos.z - P[i].z) < 160.0)
        {
            float T = 1.0 - Dist / P[i].w;
            float Amount = T * T * (3.0 - 2.0 * T) * Root * Push;
            Pushed += (Dist > 2.0 ? D / Dist : Dir) * Amount;
            Down += Amount;
        }
    }
}
Move.xy += Pushed;
Move.z -= min(Down, Push) * 0.4;
return Move;"""

NORMAL_CODE = """float3 N = normalize(Normal) * lerp(Side, 1.0, Fixed);
return normalize(lerp(N, float3(0, 0, 1), 0.55));"""

SOIL_CODE = """struct FSoil
{
    float H(float2 C)
    {
        uint2 Q = uint2(int2(C)) * uint2(1597334673u, 3812015801u);
        return float((Q.x ^ Q.y) * 1597334673u) * (1.0 / 4294967295.0);
    }
    float N(float2 P)
    {
        float2 I = floor(P), F = P - I;
        F = F * F * (3.0 - 2.0 * F);
        return lerp(lerp(H(I), H(I + float2(1, 0)), F.x), lerp(H(I + float2(0, 1)), H(I + float2(1, 1)), F.x), F.y);
    }
};
FSoil G;
// metres; u along the rows, v across them (MACityCropsGround.cpp gives each field its Frame)
float2 P = Position.xy * 0.01;
float2 Across = normalize(Frame.xy);
float2 Along = float2(Across.y, -Across.x);
float u = dot(P, Along), v = dot(P, Across);
float Edge = lerp(10.0, VC.r * 10.0, Sheet);
float Head = smoothstep(-0.25, 0.25, VC.g * 5.0 - Edge) * Sheet;
float2 Q = P / 2.2;
float3 Earth = Texture2DSample(SoilTex, SoilTexSampler, Q).rgb * float3(0.70, 0.58, 0.54);
float3 Crust = Texture2DSample(CrustTex, CrustTexSampler, Q * 0.83 + 0.41).rgb * float3(0.76, 0.98, 1.36);
float Dry = smoothstep(0.52, 0.78, G.N(P / 7.0 + 3.0) * 0.6 + G.N(P / 2.1) * 0.4) * 0.7;
float3 C = lerp(Earth, Crust, Dry);
float2 Bump = lerp(Texture2DSample(SoilBump, SoilBumpSampler, Q).rg, Texture2DSample(CrustBump, CrustBumpSampler, Q * 0.83 + 0.41).rg, Dry) * 2.6 - 1.3;
// the furrows: ridge tops on v = k * RowS, where the plants stand
float Sharp = saturate(1.6 - 3.0 * fwidth(v) / RowS);
float Phase = 6.2831853 * v / RowS;
float Deep = Furrows * (1.0 - Head) * smoothstep(0.3, 1.0, Edge);
C *= lerp(1.0, lerp(0.55, 1.22, 0.5 + 0.5 * cos(Phase)), saturate(Deep * Sharp));
float2 Lean = Across * sin(Phase) * 0.6 * Deep * Sharp;
// the headland: earth packed flat and paler, the tractor's two ruts round the field and its tramlines through it
C = lerp(C, C * 1.22 + 0.004, Head * 0.7);
float Ruts = max(1.0 - smoothstep(0.16, 0.32, abs(Edge - 1.5)), 1.0 - smoothstep(0.16, 0.32, abs(Edge - 3.1)));
float M = frac(v / 18.0) * 18.0;
float Tram = max(1.0 - smoothstep(0.17, 0.3, abs(M - 8.1)), 1.0 - smoothstep(0.17, 0.3, abs(M - 9.9))) * (1.0 - Head);
float Rut = saturate(max(Ruts, Tram * 0.85) * Tracks * Sheet * (0.7 + 0.5 * G.N(P * 1.3)));
float Tread = lerp(0.82, 1.12, step(0.5, frac((u + abs(frac(v * 2.2) - 0.5) * 0.6) * 4.0)));
C *= lerp(1.0, Tread * 0.68, Rut);
Lean *= 1.0 - Rut;
Bump *= 1.0 - 0.6 * Rut;
// the bare, trodden strip under the fence
C = lerp(C, float3(0.100, 0.074, 0.050) * (0.8 + 0.4 * G.N(P * 6.0)), smoothstep(0.9, 0.2, Edge) * Sheet);
if (Straw > 0.01)
{
    float Fine = saturate(1.6 - fwidth(v) * 30.0);
    float Lying = 0.0;
    for (int k = 0; k < 3; ++k)
    {
        float2 S = P * 6.5 + float2(k * 0.37, k * 0.61);
        float2 I = floor(S), F = frac(S) - 0.5;
        float a = G.H(I + k * 37.0) * 3.14159;
        float2 D = float2(cos(a), sin(a));
        float Stalk = step(abs(dot(F, D)), 0.46) * (1.0 - smoothstep(0.02, 0.055, abs(F.x * D.y - F.y * D.x)));
        Lying = max(Lying, Stalk * step(0.45, G.H(I + 11.0 + k * 5.0)));
    }
    C = lerp(C, float3(0.29, 0.23, 0.12), saturate(Lying * Fine + (1.0 - Fine) * 0.2) * Straw);
}
C *= lerp(0.84, 1.14, G.N(P / 23.0 + 11.0));
OutNormal = normalize(normalize(Normal) + float3(Bump + Lean, 0.0));
OutRough = lerp(0.62, 0.9, saturate(Dry + 0.2 * cos(Phase) + Head * 0.5));
return C;"""

land = runpy.run_path(str(ROOT / "tools/unreal/city_land.py"))
Graph, made, save, imported = land["Graph"], land["made"], land["save"], land["imported"]


def wire(source, pin, prop):
    if not mel.connect_material_property(source, pin, prop):
        raise RuntimeError(f"cannot connect {prop}")


def join(source, pin, target, name):
    if not mel.connect_material_expressions(source, pin, target, name):
        raise RuntimeError(f"cannot wire {name}")


def picture(path, name, srgb=True, normal=False, cutout=False):
    tex = imported(path, FARMS, name)
    tex.set_editor_property("srgb", srgb and not normal)
    tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP if normal
                            else unreal.TextureCompressionSettings.TC_DEFAULT)
    if cutout:
        # the far pictures are not a power of two: without this they would have no mips
        tex.set_editor_property("power_of_two_mode", unreal.TexturePowerOfTwoSetting.STRETCH_TO_POWER_OF_TWO)
        tex.set_editor_property("do_scale_mips_for_alpha_coverage", True)
        tex.set_editor_property("alpha_coverage_thresholds", unreal.Vector4(0.0, 0.0, 0.0, 0.33))
    save(tex)
    return tex


def crop_material(atlas):
    mpc = assets.load_asset(MPC)
    if not mpc:
        raise RuntimeError(f"no {MPC}: run tools\\P141_Foliage_WaveOne\\foliage_unreal\\build_foliage_materials.py")
    mat = made(f"{FARMS}/M_Crop", unreal.Material, unreal.MaterialFactoryNew())
    mat.set_editor_property("used_with_instanced_static_meshes", True)
    mat.set_editor_property("two_sided", True)
    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_MASKED)
    mat.set_editor_property("opacity_mask_clip_value", 0.33)
    mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE)
    mat.set_editor_property("tangent_space_normal", False)
    g = Graph(mat)
    tex = g.node("TextureSampleParameter2D", parameter_name="Tex", texture=atlas)
    second = g.node("TextureCoordinate", coordinate_index=1)
    position = g.node("WorldPosition")
    solid = g.scalar("Solid", 0.0)

    fade = g.custom(FADE_CODE, [("Position", position, ""), ("Eye", g.node("CameraPositionWS"), ""), ("Alpha", tex, "A"),
                                ("Solid", solid, ""), ("InFrom", g.scalar("InFrom", ALWAYS_IN[0]), ""),
                                ("InTo", g.scalar("InTo", ALWAYS_IN[1]), ""), ("OutFrom", g.scalar("OutFrom", NEVER_OUT[0]), ""),
                                ("OutTo", g.scalar("OutTo", NEVER_OUT[1]), "")], ONE)
    plain = g.custom("return max(Alpha, Solid);", [("Alpha", tex, "A"), ("Solid", solid, "")], ONE)
    shadows = g.node("ShadowReplace")                       # shadows take the plain cutout, not the dithered hand-over
    join(fade, "", shadows, "Default")
    join(plain, "", shadows, "Shadow")
    wire(shadows, "", MP.MP_OPACITY_MASK)

    colour = g.custom(COLOUR_CODE, [("Tex", tex, "RGB"), ("Alpha", tex, "A"), ("Solid", solid, ""),
                                    ("Gap", g.vector("Gap", (0.03, 0.04, 0.01)), ""), ("Dull", g.scalar("Dull", 0.18), ""),
                                    ("Rand", g.node("PerInstanceRandom"), ""), ("Position", position, ""),
                                    ("Tint", g.vector("Tint", (1.0, 1.0, 1.0)), ""), ("UV1", second, "")], THREE)
    wire(colour, "", MP.MP_BASE_COLOR)
    through = g.custom("return Colour * 0.75;", [("Colour", colour, "")], THREE)
    wire(through, "", MP.MP_SUBSURFACE_COLOR)

    sway = [("UV1", second, ""), ("VertPos", position, ""), ("TimeSec", g.node("Time"), ""),
            ("WindA", g.node("CollectionParameter", collection=mpc, parameter_name="WindDirectionSpeedGust"), ""),
            ("Sway", g.scalar("Sway", 11.0), ""), ("Push", g.scalar("Push", 34.0), "")]
    for i in range(8):
        sway.append((f"P{i}", g.node("CollectionParameter", collection=mpc, parameter_name=f"InteractorPosRadius_{i}"), ""))
    wire(g.custom(SWAY_CODE, sway, THREE), "", MP.MP_WORLD_POSITION_OFFSET)

    normal = g.custom(NORMAL_CODE, [("Normal", g.node("VertexNormalWS"), ""), ("Side", g.node("TwoSidedSign"), ""),
                                    ("Fixed", g.scalar("Fixed", 0.0), "")], THREE)
    wire(normal, "", MP.MP_NORMAL)
    wire(g.scalar("Roughness", 0.8), "", MP.MP_ROUGHNESS)
    wire(g.node("Constant", r=0.12), "", MP.MP_SPECULAR)
    g.finish()
    return mat


def soil_material(textures):
    mat = made(f"{FARMS}/M_CropSoil", unreal.Material, unreal.MaterialFactoryNew())
    mat.set_editor_property("used_with_instanced_static_meshes", True)
    mat.set_editor_property("two_sided", True)
    mat.set_editor_property("tangent_space_normal", False)
    g = Graph(mat)
    inputs = [("Position", g.node("WorldPosition"), ""), ("Normal", g.node("VertexNormalWS"), ""), ("VC", g.node("VertexColor"), ""),
              ("Frame", g.vector("Frame", (0.0, 1.0, 0.0)), ""), ("Sheet", g.scalar("Sheet", 1.0), ""),
              ("RowS", g.scalar("RowS", 0.65), ""), ("Furrows", g.scalar("Furrows", 1.0), ""),
              ("Tracks", g.scalar("Tracks", 0.6), ""), ("Straw", g.scalar("Straw", 0.0), "")]
    for pin, (tex, kind) in textures.items():
        inputs.append((pin, g.node("TextureObjectParameter", parameter_name=pin, texture=tex, sampler_type=kind), ""))
    shader = g.custom(SOIL_CODE, inputs, THREE, (("OutNormal", THREE), ("OutRough", ONE)))
    wire(shader, "", MP.MP_BASE_COLOR)
    wire(shader, "OutNormal", MP.MP_NORMAL)
    wire(shader, "OutRough", MP.MP_ROUGHNESS)
    wire(g.node("Constant", r=0.22), "", MP.MP_SPECULAR)
    g.finish()
    return mat


def instance(name, parent, scalars=(), vectors=(), textures=()):
    mi = made(f"{FARMS}/{name}", unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    mel.set_material_instance_parent(mi, parent)
    # the whole lists at once: setting one parameter at a time recompiles the instance each time (seconds each)
    mel.clear_all_material_instance_parameters(mi)
    info = unreal.MaterialParameterInfo
    mi.set_editor_property("scalar_parameter_values", [unreal.ScalarParameterValue(
        parameter_info=info(name=key), parameter_value=float(value)) for key, value in scalars])
    mi.set_editor_property("vector_parameter_values", [unreal.VectorParameterValue(
        parameter_info=info(name=key), parameter_value=unreal.LinearColor(*value, 1.0)) for key, value in vectors])
    mi.set_editor_property("texture_parameter_values", [unreal.TextureParameterValue(
        parameter_info=info(name=key), parameter_value=value) for key, value in textures])
    mel.update_material_instance(mi)
    save(mi)
    return mi


def fade(come, go):
    return (("InFrom", come[0]), ("InTo", come[1]), ("OutFrom", go[0]), ("OutTo", go[1]))


def model(name, looks):
    """assets/foliage/farms/<name>.glb as FARMS/<name>/<name>; looks: material by slot name."""
    meshes = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
    folder, scratch = f"{FARMS}/{name}", f"{FARMS}/_import_{name}"
    for old in (folder, scratch):
        if assets.does_directory_exist(old):
            assets.delete_directory(old)
    task = unreal.AssetImportTask()
    task.filename = str(MODELS / f"{name}.glb")
    task.destination_path = scratch
    task.automated = True
    task.replace_existing = True
    task.save = False
    tools.import_asset_tasks([task])
    found = [assets.load_asset(p) for p in assets.list_assets(scratch, recursive=True)]
    mesh = next((a for a in found if isinstance(a, unreal.StaticMesh)), None)
    if not mesh or not assets.rename_asset(mesh.get_path_name().split(".")[0], f"{folder}/{name}"):
        raise RuntimeError(f"{name}: import failed")
    assets.delete_directory(scratch)
    mesh = assets.load_asset(f"{folder}/{name}")
    nanite = mesh.get_editor_property("nanite_settings")
    nanite.set_editor_property("enabled", False)
    mesh.set_editor_property("nanite_settings", nanite)
    meshes.remove_collisions(mesh)
    build = meshes.get_lod_build_settings(mesh, 0)
    build.set_editor_property("generate_lightmap_u_vs", False)        # it would overwrite UV1 (height, light)
    build.set_editor_property("use_full_precision_u_vs", True)        # the atlas is 2048 wide
    meshes.set_lod_build_settings(mesh, 0, build)
    for i, slot in enumerate(mesh.get_editor_property("static_materials")):
        label = str(slot.get_editor_property("imported_material_slot_name")).lower()
        if label not in looks:
            raise RuntimeError(f"{name}: unknown material slot '{label}'")
        mesh.set_material(i, looks[label])
    if meshes.get_num_uv_channels(mesh, 0) < 2:
        raise RuntimeError(f"{name}: UV1 was lost in the import")
    save(mesh)


PARTS = ("textures", "materials", "meshes", "canopy", "props")
PROPS = ("weed_0", "weed_1", "soil_ridge", "bale_round", "bale_square", "fruit_tree_0", "fruit_tree_1")
GROUND = {"SoilTex": ("soil_colour", "T_Soil_colour"), "CrustTex": ("crust_colour", "T_Crust_colour"),
          "SoilBump": ("soil_normal", "T_Soil_normal"), "CrustBump": ("crust_normal", "T_Crust_normal")}


def build(only=()):
    """Everything, or only the parts named: "textures", "materials", "meshes" (crops and props), "canopy" (the far
    instances), "props", or crops ("corn", "wheat"...: their far pictures, instances and meshes). What a part stands on
    must be there."""
    if not (MODELS / "cards_corn.glb").exists() or not (TEXTURES / "T_Crop_Atlas.png").exists():
        raise RuntimeError("no crop models: tools\\P369_Fields_WaveOne (fetch.py, atlas.py, build_crops.py)")
    unknown = [o for o in only if o not in PARTS + CARDS]
    if unknown:
        raise RuntimeError(f"no such part: {unknown} (parts: {', '.join(PARTS + CARDS)})")
    parts = {o for o in only if o in PARTS} or (set() if only else set(PARTS))
    crops = tuple(o for o in only if o in CARDS)
    pictured = CARDS if "textures" in parts else crops
    looked = CARDS if "materials" in parts else crops
    meshed = CARDS if "meshes" in parts else crops
    canopied = tuple(CANOPY) if parts & {"materials", "canopy"} else tuple(c for c in crops if c in CANOPY)

    def have(name):
        found = assets.load_asset(f"{FARMS}/{name}")
        if not found:
            raise RuntimeError(f"no {FARMS}/{name}: import it first (no --only does everything)")
        return found

    if "textures" in parts:
        picture(TEXTURES / "T_Crop_Atlas.png", "T_Crop_Atlas", cutout=True)
        for source, name in GROUND.values():
            picture(TEXTURES / f"{source}.jpg", name, normal=source.endswith("normal"))
    for crop in pictured:
        for face in ("side", "top"):
            picture(TEXTURES / f"T_Far_{crop}_{face}.png", f"T_Far_{crop}_{face}", cutout=True)

    if "materials" in parts:
        colour = unreal.MaterialSamplerType.SAMPLERTYPE_COLOR
        bump = unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL
        ground = {pin: (have(name), bump if source.endswith("normal") else colour) for pin, (source, name) in GROUND.items()}
        plant, soil = crop_material(have("T_Crop_Atlas")), soil_material(ground)
        instance("MI_CropPlants", plant, fade(ALWAYS_IN, NEAR_OUT))
        instance("MI_CropStill", plant, (("Sway", 0.0), ("Push", 0.0)))
        instance("MI_CropTrees", plant, (("Sway", 6.0), ("Push", 0.0), ("Dull", 0.3)))
        for name, (row, furrows, tracks, straw) in SOILS.items():
            instance(f"MI_Soil_{name}", soil, (("RowS", row), ("Furrows", furrows), ("Tracks", tracks), ("Straw", straw),
                                               ("Sheet", 0.0 if name == "ridge" else 1.0)))
    def far(crop, face):
        return (("Tex", have(f"T_Far_{crop}_{face}")),)

    for crop in looked:
        plant = have("M_Crop")
        for face in ("side", "top"):
            solid = 1.0 if crop == "wheat" and face == "top" else 0.0      # from above wheat is one gold carpet
            instance(f"MI_Cards_{crop}_{face}", plant,
                     fade(NEAR_OUT, MID_OUT) + (("Sway", 6.0), ("Push", 0.0), ("Solid", solid)),
                     (("Gap", CANOPY.get(crop, (0.1, 0.07, 0.03))),), far(crop, face))
    for crop in canopied:
        plant = have("M_Crop")
        for face in ("side", "top"):
            instance(f"MI_Canopy_{crop}_{face}", plant,
                     fade(MID_OUT, NEVER_OUT) + (("Sway", 0.0), ("Push", 0.0), ("Fixed", 1.0),
                                                 ("Solid", 1.0 if face == "top" else 0.0)),
                     (("Gap", CANOPY[crop]),), far(crop, face))

    count = 0
    for crop in meshed:
        model(f"cards_{crop}", {face: have(f"MI_Cards_{crop}_{face}") for face in ("side", "top")})
        for variant in range(3):
            model(f"crop_{crop}_{variant}", {"crop": have("MI_CropPlants")})
        count += 4
    if parts & {"meshes", "props"}:
        looks = {"soil_ridge": "MI_Soil_ridge", "bale_round": "MI_CropStill", "bale_square": "MI_CropStill",
                 "fruit_tree_0": "MI_CropTrees", "fruit_tree_1": "MI_CropTrees"}
        for name in PROPS:
            model(name, {"crop": have(looks.get(name, "MI_CropPlants"))})
            count += 1
    unreal.log(f"CITYFARMS built: {count} meshes, parts {sorted(parts)} crops {list(crops)} into {FARMS}")
    return count


if __name__ == "__main__":
    # --only meshes,corn  (or ONLY=meshes,corn with tools/unreal/live.py)
    text = sys.argv[sys.argv.index("--only") + 1] if "--only" in sys.argv else os.environ.get("ONLY", "")
    build(tuple(w for w in text.split(",") if w))
