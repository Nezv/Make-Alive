"""Unreal editor: the seeded city's own kit into /Game/CityKit - its trees, its street cover and its barricades'
materials, its water and its ground (the photo ground and grass clumps: city_land.py). tools\\city.ps1 runs it (step "kit").

Needs the full editor (-ExecutePythonScript): the trees' LODs need its mesh editor subsystem. The cover takes the
props' shared materials, so the props step comes first. What is already there is kept.
"""
import json
import runpy
from pathlib import Path

import unreal

TOOLS = Path(__file__).resolve().parents[1]
assets = unreal.EditorAssetLibrary


def publish(mesh, path):
    """Interchange sometimes puts the mesh in a nested StaticMeshes folder; the game loads <folder>/<name>/<name>."""
    if not assets.does_asset_exist(path):
        mesh = assets.duplicate_loaded_asset(mesh, path)
    if not mesh or not assets.save_loaded_asset(mesh, only_if_is_dirty=False):
        raise RuntimeError(f"Failed to publish {path}")


def trees():
    maker = runpy.run_path(str(TOOLS / "P141_Foliage_WaveOne/trees/place_outskirts.py"))
    species = json.loads((maker["MODELS"] / "trees.json").read_bytes())
    materials = cards = None
    for s in species:
        path = f"{maker['DIR']}/{s['id']}/{s['id']}"
        if assets.does_asset_exist(path):
            continue
        if s.get("foliage") == "cards":  # P325: the conifers' card foliage has its own materials and importer
            cards = cards or runpy.run_path(str(TOOLS / "P141_Foliage_WaveThree/import_cards.py"))
            cards["import_card_tree"](s)
            continue
        nested = f"{path}/StaticMeshes/{s['id']}"
        if assets.does_asset_exist(nested):
            publish(assets.load_asset(nested), path)
            continue
        materials = materials or maker["materials"]()
        publish(maker["import_tree"](s, materials), path)
    return len(species)


def cover():
    physics = runpy.run_path(str(TOOLS / "P015_Physics_WaveOne/physics/place_world_physics.py"))
    for stem in physics["COVER_MODELS"]:
        path = f"{physics['COVER_PKG']}/{stem}/{stem}"
        nested = f"{path}/StaticMeshes/{stem}"
        if not assets.does_asset_exist(path) and assets.does_asset_exist(nested):
            publish(assets.load_asset(nested), path)
    made = physics["import_cover"]()
    for stem, (mesh, _) in made.items():
        publish(mesh, f"{physics['COVER_PKG']}/{stem}/{stem}")
    return len(made)


def barricade_materials():
    placer = runpy.run_path(str(TOOLS / "unreal/place_barricades.py"))
    for kind, value in placer["KIND_GREY"].items():
        placer["grey"](f"M_Barricade_{kind}", value)
    return len(placer["KIND_GREY"])


def water():
    """The sea, lakes and rivers: dark and glossy, with two layers of ripples drifting over world position."""
    folder, name = "/Game/CityKit/Materials", "M_CityWater"
    if assets.does_asset_exist(f"{folder}/{name}"):
        return 1
    mel = unreal.MaterialEditingLibrary
    mat = unreal.AssetToolsHelpers.get_asset_tools().create_asset(name, folder, unreal.Material, unreal.MaterialFactoryNew())
    mat.set_editor_property("used_with_instanced_static_meshes", True)

    def node(kind, x, y, **values):
        made = mel.create_material_expression(mat, getattr(unreal, "MaterialExpression" + kind), x, y)
        for key, value in values.items():
            made.set_editor_property(key, value)
        return made

    def wire(source, target, pin="", out=""):
        if not mel.connect_material_expressions(source, out, target, pin):
            raise RuntimeError(f"M_CityWater: cannot connect to {target.get_name()} {pin}")

    ripples = unreal.load_asset("/Engine/Functions/Engine_MaterialFunctions02/ExampleContent/Textures/water_n")
    packed = ripples.get_editor_property("compression_settings") == unreal.TextureCompressionSettings.TC_NORMALMAP
    sampler = unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL if packed else unreal.MaterialSamplerType.SAMPLERTYPE_COLOR
    world = node("WorldPosition", -1400, 0)
    flat = node("ComponentMask", -1240, 0, r=True, g=True, b=False, a=False)
    wire(world, flat)
    layers = []
    for row, (size_cm, speed) in enumerate(((700.0, (0.03, 0.017)), (2300.0, (-0.006, 0.011)))):
        scaled = node("Divide", -1060, row * 300, const_b=size_cm)
        wire(flat, scaled, "A")
        pan = node("Panner", -880, row * 300, speed_x=speed[0], speed_y=speed[1])
        wire(scaled, pan, "Coordinate")
        sample = node("TextureSample", -700, row * 300, texture=ripples, sampler_type=sampler)
        wire(pan, sample, "UVs")
        if packed:
            layers.append((sample, "RGB"))
        else:
            signed = node("ConstantBiasScale", -460, row * 300, bias=-0.5, scale=2.0)
            wire(sample, signed, "", "RGB")
            layers.append((signed, ""))
    both = node("Add", -320, 150)
    wire(layers[0][0], both, "A", layers[0][1])
    wire(layers[1][0], both, "B", layers[1][1])
    calm = node("Multiply", -180, 150)
    wire(both, calm, "A")
    wire(node("Constant3Vector", -320, 320, constant=unreal.LinearColor(0.3, 0.3, 1.0, 1.0)), calm, "B")
    normal = node("Normalize", -60, 150)
    wire(calm, normal, "VectorInput")
    colour = node("Constant3Vector", -200, -200, constant=unreal.LinearColor(0.012, 0.04, 0.048, 1.0))
    rough = node("Constant", -200, -60, r=0.08)
    mel.connect_material_property(normal, "", unreal.MaterialProperty.MP_NORMAL)
    mel.connect_material_property(colour, "", unreal.MaterialProperty.MP_BASE_COLOR)
    mel.connect_material_property(rough, "", unreal.MaterialProperty.MP_ROUGHNESS)
    mel.recompile_material(mat)
    if not assets.save_loaded_asset(mat):
        raise RuntimeError("Failed to save M_CityWater")
    return 1


# The ground's surfaces (P316), drawn from world position alone, so slabs, shore pieces and overlapping roads match
# without UVs. Colours are linear. patch/grain are sizes in cm, bare how rarely the third colour shows (0..1), joint the
# slab size in cm (0: none), side what a vertical face (a river bank, a kerb) shows.
#          first colour            second colour           third colour            side               patch grain amount bare joint rough
EARTH = (0.070, 0.048, 0.030)
STONE = (0.150, 0.142, 0.125)
GROUNDS = {
    "Grass":    ((0.040, 0.065, 0.020), (0.095, 0.105, 0.038), (0.105, 0.075, 0.045), EARTH, 2600, 14, 0.45, 0.66, 0, 0.95),
    "Lawn":     ((0.045, 0.095, 0.025), (0.070, 0.120, 0.030), (0.090, 0.075, 0.040), EARTH, 800, 9, 0.35, 0.75, 0, 0.95),
    # weathered dusty grey road, pale dust patches (kept in step with MACityRuntimeParts.cpp Weather(), which sets the same at run time)
    "Asphalt":  ((0.165, 0.163, 0.155), (0.190, 0.187, 0.177), (0.212, 0.205, 0.188), (0.110, 0.105, 0.095), 1200, 6, 0.08, 0.60, 0, 0.93),
    "Dirt":     ((0.115, 0.078, 0.045), (0.165, 0.118, 0.070), (0.075, 0.052, 0.030), EARTH, 600, 8, 0.40, 0.70, 0, 0.95),
    "Pavement": ((0.165, 0.168, 0.164), (0.200, 0.203, 0.198), (0.140, 0.142, 0.138), (0.130, 0.130, 0.124), 700, 5, 0.28, 0.45, 150, 0.90),
    "Plaza":    ((0.160, 0.163, 0.159), (0.195, 0.198, 0.193), (0.138, 0.140, 0.136), (0.130, 0.130, 0.124), 800, 5, 0.28, 0.48, 90, 0.90),
    "Lot":      ((0.130, 0.125, 0.110), (0.185, 0.176, 0.155), (0.100, 0.105, 0.070), (0.100, 0.095, 0.085), 420, 6, 0.75, 0.55, 0, 0.95),
    "Crop":     ((0.085, 0.052, 0.030), (0.125, 0.080, 0.048), (0.100, 0.075, 0.045), EARTH, 1500, 12, 0.45, 0.70, 0, 0.95),
    "CropRow":  ((0.100, 0.130, 0.030), (0.240, 0.190, 0.060), (0.120, 0.090, 0.040), (0.09, 0.09, 0.03), 900, 10, 0.70, 0.68, 0, 0.95),
    "Pasture":  ((0.065, 0.110, 0.028), (0.120, 0.135, 0.042), (0.110, 0.085, 0.045), EARTH, 1800, 12, 0.40, 0.70, 0, 0.95),
    "Concrete": ((0.168, 0.170, 0.166), (0.205, 0.207, 0.201), (0.142, 0.144, 0.140), (0.130, 0.130, 0.124), 700, 5, 0.28, 0.45, 0, 0.90),
    "Bed":      ((0.028, 0.030, 0.022), (0.050, 0.048, 0.032), (0.020, 0.022, 0.018), EARTH, 900, 20, 0.30, 0.60, 0, 0.90),
}

GROUND_CODE = """struct FGround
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
FGround G;
float2 P = Position.xy;
if (abs(Normal.z) < 0.5)
{
	return SideColor * (0.7 + 0.6 * G.N(float2(Position.x + Position.y, Position.z) / float2(120.0, 25.0)));
}
// cm of ground under one pixel: a layer finer than that fades to its mean instead of sparkling
float Px = max(max(length(ddx(P)), length(ddy(P))), 0.001);
float Patch = lerp(0.5, G.N(P / PatchCm) * 0.7 + G.N(P / (PatchCm * 0.31) + 37.0) * 0.3, saturate(PatchCm * 0.3 / Px - 1.0));
float Mid = lerp(0.5, G.N(P / (GrainCm * 9.0) + 11.0), saturate(GrainCm * 9.0 / Px - 1.0));
float Grain = lerp(0.5, G.N(P / GrainCm + 71.0), saturate(GrainCm / Px - 1.0));
float3 C = lerp(ColorA, ColorB, smoothstep(0.35, 0.65, Patch));
C = lerp(C, ColorC, smoothstep(BareAt, BareAt + 0.1, G.N(P / (PatchCm * 1.7) + 113.0)));
C *= 1.0 + (Mid - 0.5) * 0.5 * GrainAmount + (Grain - 0.5) * GrainAmount;
if (JointCm > 0.0)
{
	float2 In = abs(frac(P / JointCm) - 0.5) * JointCm;
	float Edge = JointCm * 0.5 - max(In.x, In.y);
	float Seen = saturate(JointCm / (Px * 4.0) - 1.0);
	C *= 1.0 - 0.45 * saturate((1.2 + Px * 0.5 - Edge) / Px) * Seen;
	C *= 1.0 + (G.H(floor(P / JointCm)) - 0.5) * 0.16 * Seen;
}
// a hillside shows its earth where it is too steep to stay covered
C = lerp(C, SideColor * (0.8 + 0.4 * Mid), 0.85 * smoothstep(0.92, 0.80, Normal.z));
return C;"""


def ground():
    """M_CityGround and one instance of it per surface (MI_City<name>); the game loads them by name."""
    folder, master = "/Game/CityKit/Materials", "M_CityGround"
    mel = unreal.MaterialEditingLibrary
    tools = unreal.AssetToolsHelpers.get_asset_tools()
    path = f"{folder}/{master}"
    if assets.does_asset_exist(path):   # rebuilt in place: this script is what the surfaces are
        mat = unreal.load_asset(path)
        mel.delete_all_material_expressions(mat)
    else:
        mat = tools.create_asset(master, folder, unreal.Material, unreal.MaterialFactoryNew())
    mat.set_editor_property("used_with_instanced_static_meshes", True)
    row = [0]

    def node(kind, **values):
        made = mel.create_material_expression(mat, getattr(unreal, "MaterialExpression" + kind), -900, row[0])
        row[0] += 110
        for key, value in values.items():
            made.set_editor_property(key, value)
        return made

    def scalar(name, default):
        return node("ScalarParameter", parameter_name=name, default_value=default)

    def vector(name, value):
        return node("VectorParameter", parameter_name=name, default_value=unreal.LinearColor(*value, 1.0))

    first = GROUNDS["Grass"]
    inputs = [("Position", node("WorldPosition")), ("Normal", node("VertexNormalWS")),
              ("ColorA", vector("ColorA", first[0])), ("ColorB", vector("ColorB", first[1])),
              ("ColorC", vector("ColorC", first[2])), ("SideColor", vector("SideColor", first[3])),
              ("PatchCm", scalar("PatchCm", first[4])), ("GrainCm", scalar("GrainCm", first[5])),
              ("GrainAmount", scalar("GrainAmount", first[6])), ("BareAt", scalar("BareAt", first[7])),
              ("JointCm", scalar("JointCm", first[8]))]
    pins = []
    for name, _ in inputs:
        pin = unreal.CustomInput()
        pin.set_editor_property("input_name", name)
        pins.append(pin)
    custom = node("Custom", inputs=pins, output_type=unreal.CustomMaterialOutputType.CMOT_FLOAT3, code=GROUND_CODE)
    for name, source in inputs:
        if not mel.connect_material_expressions(source, "", custom, name):
            raise RuntimeError(f"M_CityGround: cannot wire {name}")
    mel.connect_material_property(custom, "", unreal.MaterialProperty.MP_BASE_COLOR)
    mel.connect_material_property(scalar("Roughness", first[9]), "", unreal.MaterialProperty.MP_ROUGHNESS)
    mel.connect_material_property(node("Constant", r=0.2), "", unreal.MaterialProperty.MP_SPECULAR)
    mel.recompile_material(mat)
    if not assets.save_loaded_asset(mat, only_if_is_dirty=False):
        raise RuntimeError("Failed to save M_CityGround")

    for surface, (a, b, c, side, patch, grain, amount, bare, joint, rough) in GROUNDS.items():
        name = f"MI_City{surface}"
        if assets.does_asset_exist(f"{folder}/{name}"):
            mi = unreal.load_asset(f"{folder}/{name}")
        else:
            mi = tools.create_asset(name, folder, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
        mel.set_material_instance_parent(mi, mat)
        for key, value in (("ColorA", a), ("ColorB", b), ("ColorC", c), ("SideColor", side)):
            mel.set_material_instance_vector_parameter_value(mi, key, unreal.LinearColor(*value, 1.0))
        for key, value in (("PatchCm", patch), ("GrainCm", grain), ("GrainAmount", amount), ("BareAt", bare),
                           ("JointCm", joint), ("Roughness", rough)):
            mel.set_material_instance_scalar_parameter_value(mi, key, float(value))
        mel.update_material_instance(mi)
        if not assets.save_loaded_asset(mi, only_if_is_dirty=False):
            raise RuntimeError(f"Failed to save {name}")
    return len(GROUNDS)


def main():
    counts = trees(), cover(), barricade_materials(), water(), ground()
    # after ground(): the land, lawn, pasture and dirt instances move to the photo ground (P320)
    runpy.run_path(str(TOOLS / "unreal/city_land.py"))["build"]()
    unreal.log("CITYKIT built: %d tree species, %d cover meshes, %d barricade materials, %d water material, "
               "%d ground surfaces" % counts)


main()
