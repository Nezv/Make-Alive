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
    materials = cards = pines = None
    for s in species:
        path = f"{maker['DIR']}/{s['id']}/{s['id']}"
        if assets.does_asset_exist(path):
            continue
        if s.get("atlas") == "T_Pine_Cards":  # P335: Poly Haven pines, their own atlas and materials
            pines = pines or runpy.run_path(str(TOOLS / "P141_Foliage_WaveFour/import_pine_cards.py"))
            pines["BASE"]["import_card_tree"](s)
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
# Kept in step with MACityRuntimeParts.cpp GroundLooks (Weather() sets the same at run time for the paved surfaces).
#          first colour            second colour           third colour            side               patch grain amount bare joint rough
EARTH = (0.070, 0.048, 0.030)
STONE = (0.150, 0.142, 0.125)
GROUNDS = {
    "Grass":    ((0.040, 0.065, 0.020), (0.095, 0.105, 0.038), (0.105, 0.075, 0.045), EARTH, 2600, 14, 0.45, 0.66, 0, 0.95),
    "Lawn":     ((0.045, 0.095, 0.025), (0.070, 0.120, 0.030), (0.090, 0.075, 0.040), EARTH, 800, 9, 0.35, 0.75, 0, 0.95),
    # P326: dark weathered urban asphalt (ref_city_terrain.jpg): aggregate sparkle, oil and damp patches, polished wheel tracks
    "Asphalt":  ((0.062, 0.061, 0.058), (0.076, 0.074, 0.070), (0.095, 0.092, 0.086), (0.050, 0.048, 0.045), 1100, 4, 0.22, 0.62, 0, 0.74),
    "Dirt":     ((0.115, 0.078, 0.045), (0.165, 0.118, 0.070), (0.075, 0.052, 0.030), EARTH, 600, 8, 0.40, 0.70, 0, 0.95),
    # P326: poured concrete panels with recessed joints, per-slab tone, seam grime and hairline cracks
    # P339: dirtier seams, more broken panels and damp patches so pavements stop reading as one flat grey
    "Pavement": ((0.172, 0.170, 0.162), (0.208, 0.205, 0.195), (0.145, 0.143, 0.137), (0.130, 0.128, 0.122), 700, 5, 0.32, 0.46, 150, 0.82),
    "Plaza":    ((0.168, 0.165, 0.156), (0.202, 0.198, 0.188), (0.142, 0.139, 0.132), (0.130, 0.128, 0.122), 800, 5, 0.32, 0.48, 100, 0.78),
    "Lot":      ((0.130, 0.125, 0.110), (0.185, 0.176, 0.155), (0.100, 0.105, 0.070), (0.100, 0.095, 0.085), 420, 6, 0.80, 0.55, 0, 0.93),
    "Crop":     ((0.085, 0.052, 0.030), (0.125, 0.080, 0.048), (0.100, 0.075, 0.045), EARTH, 1500, 12, 0.45, 0.70, 0, 0.95),
    "CropRow":  ((0.100, 0.130, 0.030), (0.240, 0.190, 0.060), (0.120, 0.090, 0.040), (0.09, 0.09, 0.03), 900, 10, 0.70, 0.68, 0, 0.95),
    "Pasture":  ((0.065, 0.110, 0.028), (0.120, 0.135, 0.042), (0.110, 0.085, 0.045), EARTH, 1800, 12, 0.40, 0.70, 0, 0.95),
    "Concrete": ((0.176, 0.173, 0.165), (0.214, 0.210, 0.199), (0.148, 0.145, 0.138), (0.132, 0.130, 0.124), 700, 5, 0.34, 0.45, 200, 0.80),
    "Bed":      ((0.028, 0.030, 0.022), (0.050, 0.048, 0.032), (0.020, 0.022, 0.018), EARTH, 900, 20, 0.30, 0.60, 0, 0.90),
}

# P326: the surface detail. normal: micro-bump strength (aggregate, joint grooves, cracks), rough_var: how far roughness
# wanders (worn sheen, matte dry aggregate), crack: hairline cracks, oil: dark oil and damp patches, wear: polished wheel
# tracks across a road slab's width (its local Y). Surfaces not listed take GROUND_DEFAULT.
GROUND_DEFAULT = {"NormalStrength": 0.5, "RoughVar": 0.10, "CrackAmount": 0.0, "OilAmount": 0.0, "WearAmount": 0.0}
GROUND_EXTRAS = {
    "Asphalt":  {"NormalStrength": 1.25, "RoughVar": 0.65, "CrackAmount": 0.50, "OilAmount": 0.60, "WearAmount": 0.70},
    "Pavement": {"NormalStrength": 1.25, "RoughVar": 0.45, "CrackAmount": 0.62, "OilAmount": 0.24, "WearAmount": 0.0},
    "Plaza":    {"NormalStrength": 1.25, "RoughVar": 0.45, "CrackAmount": 0.48, "OilAmount": 0.18, "WearAmount": 0.0},
    "Lot":      {"NormalStrength": 0.85, "RoughVar": 0.32, "CrackAmount": 0.18, "OilAmount": 0.18, "WearAmount": 0.0},
    "Concrete": {"NormalStrength": 1.25, "RoughVar": 0.50, "CrackAmount": 0.78, "OilAmount": 0.30, "WearAmount": 0.0},
}

# Shared by both ground materials: a hash, value noise, and value noise with its analytic gradient (x value, yz d/dP).
NOISE_CODE = """struct FGround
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
	float3 D(float2 P)
	{
		float2 I = floor(P), F = P - I;
		float2 U = F * F * (3.0 - 2.0 * F);
		float2 DU = 6.0 * F * (1.0 - F);
		float A = H(I), B = H(I + float2(1, 0)), C = H(I + float2(0, 1)), E = H(I + float2(1, 1));
		float K = A - B - C + E;
		return float3(A + (B - A) * U.x + (C - A) * U.y + K * U.x * U.y, DU * float2(B - A + K * U.y, C - A + K * U.x));
	}
};
FGround G;
float2 P = Position.xy;
"""

# Base colour out; OutNormal (world space) and OutRough as extra outputs.
GROUND_CODE = NOISE_CODE + """OutNormal = Normal;
OutRough = Roughness;
if (abs(Normal.z) < 0.5)
{
	return SideColor * (0.7 + 0.6 * G.N(float2(Position.x + Position.y, Position.z) / float2(120.0, 25.0)));
}
// cm of ground under one pixel: a layer finer than that fades to its mean instead of sparkling
float Px = max(max(length(ddx(P)), length(ddy(P))), 0.001);
float Patch = lerp(0.5, G.N(P / PatchCm) * 0.7 + G.N(P / (PatchCm * 0.31) + 37.0) * 0.3, saturate(PatchCm * 0.3 / Px - 1.0));
float MidSeen = saturate(GrainCm * 9.0 / Px - 1.0);
float FineSeen = saturate(GrainCm / Px - 1.0);
float3 Gm = G.D(P / (GrainCm * 9.0) + 11.0);
float3 Gg = G.D(P / GrainCm + 71.0);
float3 Gf = G.D(P / (GrainCm * 0.45) + 151.0);
float Mid = lerp(0.5, Gm.x, MidSeen);
float Grain = lerp(0.5, Gg.x, FineSeen);
float3 C = lerp(ColorA, ColorB, smoothstep(0.35, 0.65, Patch));
C = lerp(C, ColorC, smoothstep(BareAt, BareAt + 0.1, G.N(P / (PatchCm * 1.7) + 113.0)));
C *= 1.0 + (Mid - 0.5) * 0.5 * GrainAmount + (Grain - 0.5) * GrainAmount;
// P339: broad weathering: sun-bleached dry areas, damp darker blotches and tint drift, so big slabs never read flat
float Weather = G.N(P / (PatchCm * 2.3) + 57.0) * 0.6 + G.N(P / (PatchCm * 0.8) + 91.0) * 0.4;
C *= lerp(0.80, 1.20, Weather);
C *= lerp(float3(0.94, 0.97, 1.04), float3(1.06, 1.03, 0.95), Weather);
// damp patches: darker, a little glossier
float Damp = smoothstep(0.58, 0.86, G.N(P / (PatchCm * 1.4) + 433.0)) * (0.35 + 0.65 * saturate(OilAmount + RoughVar));
C *= 1.0 - 0.20 * Damp;
// aggregate: the odd pale or dark stone in the binder, seen only close up
float2 Cell = floor(P / 1.1);
float StoneSeen = saturate(1.1 / Px - 1.0);
C *= 1.0 + step(0.86, G.H(Cell + 517.0)) * (G.H(Cell + 919.0) - 0.4) * 0.9 * GrainAmount * StoneSeen;
// height slope (cm per cm): fine aggregate, finer grit and a medium undulation
float2 Slope = Gg.yz * (0.22 / GrainCm) * FineSeen
	+ Gf.yz * (0.09 / (GrainCm * 0.45)) * saturate(GrainCm * 0.45 / Px - 1.0)
	+ Gm.yz * (0.9 / (GrainCm * 9.0)) * MidSeen;
// roughness: matte dry aggregate, and smoother worn patches
float R = Roughness + ((Grain - 0.5) * 0.30 + (Mid - 0.5) * 0.26) * RoughVar;
R -= smoothstep(0.5, 0.85, G.N(P / (PatchCm * 0.55) + 211.0)) * 0.26 * RoughVar;
R -= Damp * 0.22;
// oil and damp: dark, glossier patches; on a road they gather down the middle of each lane
float Oil = smoothstep(0.64, 0.82, G.N(P / (PatchCm * 0.4) + 300.0)) * (0.6 + 0.4 * G.N(P / 37.0 + 9.0));
if (WearAmount > 0.0)
{
	// across the slab: 0 at the crown, 1 at the kerb (a road is a cube stretched along local X)
	float V = saturate(abs(Local.y) / 50.0);
	float2 Off = (float2(V, V) - float2(0.22, 0.78)) / 0.085;
	float Track = (exp(-Off.x * Off.x) + exp(-Off.y * Off.y)) * (0.7 + 0.3 * G.N(P / 300.0 + 41.0)) * WearAmount;
	R -= Track * 0.25;
	C *= 1.0 - Track * 0.08;
	float Lane = (V - 0.5) / 0.12;
	Oil = max(Oil, exp(-Lane * Lane) * smoothstep(0.35, 0.75, G.N(P / 140.0 + 63.0)) * 0.8 * WearAmount);
}
Oil *= OilAmount;
C *= 1.0 - 0.38 * Oil;
R -= 0.32 * Oil;
if (JointCm > 0.0)
{
	float2 Fr = frac(P / JointCm) - 0.5;
	float2 In = abs(Fr) * JointCm;
	float Edge = JointCm * 0.5 - max(In.x, In.y);
	float Seen = saturate(JointCm / (Px * 4.0) - 1.0);
	float Seam = saturate((1.2 + Px * 0.5 - Edge) / Px) * Seen;
	float2 Slab = floor(P / JointCm);
	C *= 1.0 - 0.50 * Seam;
	C *= 1.0 + (G.H(Slab) - 0.5) * 0.26 * Seen;
	// grime gathers along every seam
	C *= 1.0 - 0.16 * Seen * saturate(1.0 - Edge / 11.0) * (0.5 + G.N(P / 23.0 + 3.0));
	// P339: moss and damp dirt creep out along the joints in patches
	float Moss = smoothstep(0.42, 0.72, G.N(P / 34.0 + 187.0) * 0.55 + G.N(P / 8.0 + 211.0) * 0.45)
		* Seen * saturate(1.0 - Edge / 16.0);
	C = lerp(C, C * float3(0.70, 0.86, 0.58) * 0.80, Moss * 0.60);
	R += 0.14 * Moss;
	// the recessed groove, 0.6 cm deep with 1.5 cm walls, and each slab settled at its own slight tilt
	float W = 1.5 + Px;
	float T = saturate(Edge / W);
	float2 Out = In.x > In.y ? float2(sign(Fr.x), 0.0) : float2(0.0, sign(Fr.y));
	Slope -= Out * (0.6 * 6.0 * T * (1.0 - T) / W) * Seen;
	Slope += (float2(G.H(Slab + 7.0), G.H(Slab + 13.0)) - 0.5) * 0.006 * Seen;
	R += (0.10 * Seam + (G.H(Slab + 29.0) - 0.5) * 0.12 * Seen) * RoughVar;
}
if (CrackAmount > 0.0)
{
	// hairline cracks: the warped mid line of a noise, only in some stretches
	float3 Cr = G.D(P / 140.0 + G.N(P / 31.0) * 0.6 + 401.0);
	float Gl = max(length(Cr.yz), 0.05);
	float Dist = abs(Cr.x - 0.5) / Gl * 140.0;
	float Where = smoothstep(0.55, 0.75, G.N(P / 900.0 + 77.0)) * CrackAmount;
	float Width = 0.25 + 0.35 * G.N(P / 60.0 + 5.0);
	float Crack = (1.0 - smoothstep(Width, Width + Px * 1.5, Dist)) * Where * saturate(40.0 / Px - 1.0);
	C *= 1.0 - 0.62 * Crack;
	R += 0.10 * Crack;
	Slope += sign(Cr.x - 0.5) * (Cr.yz / Gl) * Crack * 0.50;
}
// a hillside shows its earth where it is too steep to stay covered
C = lerp(C, SideColor * (0.8 + 0.4 * Mid), 0.85 * smoothstep(0.92, 0.80, Normal.z));
OutNormal = normalize(Normal - float3(Slope * NormalStrength, 0.0));
// P339: stronger matte/glossy roughness contrast
OutRough = clamp(0.5 + (R - 0.5) * 1.14, 0.26, 1.0);
return C;"""

# P326: road paint. Worn through to the asphalt in flakes, dimmer and dirtier where wheels run; no alpha.
ROAD_MARK_CODE = NOISE_CODE + """float Px = max(max(length(ddx(P)), length(ddy(P))), 0.001);
float Flake = lerp(0.5, G.N(P / 9.0 + 17.0) * 0.65 + G.N(P / 2.5 + 3.0) * 0.35, saturate(2.5 / Px - 1.0));
float Wear = G.N(P / 160.0 + 59.0);
float Chip = smoothstep(0.66 - 0.18 * Wear, 0.74 - 0.18 * Wear, Flake) * ChipAmount;
float Grime = G.N(P / 45.0 + 91.0);
float3 C = Color * (0.86 + 0.14 * Grime) * (1.0 - 0.18 * Wear * ChipAmount);
OutRough = clamp(lerp(Roughness, 0.85, Chip) + (Grime - 0.5) * 0.1, 0.3, 1.0);
return lerp(C, Under, Chip);"""

ROAD_MARKS = {
    "RoadMarkWhite":  (0.72, 0.71, 0.67),
    "RoadMarkYellow": (0.72, 0.48, 0.08),
}


def _material(folder, master):
    """The master at folder/master, emptied to be rebuilt in place (this script is what it is)."""
    mel = unreal.MaterialEditingLibrary
    path = f"{folder}/{master}"
    if assets.does_asset_exist(path):
        mat = unreal.load_asset(path)
        mel.delete_all_material_expressions(mat)
    else:
        mat = unreal.AssetToolsHelpers.get_asset_tools().create_asset(master, folder, unreal.Material, unreal.MaterialFactoryNew())
    mat.set_editor_property("used_with_instanced_static_meshes", True)
    return mat


def _custom(mat, inputs, code, extra_outputs, node):
    """A Custom HLSL node fed by inputs [(name, expression)], float3 out, plus extra float3/float1 outputs."""
    mel = unreal.MaterialEditingLibrary
    pins = []
    for name, _ in inputs:
        pin = unreal.CustomInput()
        pin.set_editor_property("input_name", name)
        pins.append(pin)
    outs = []
    for name, kind in extra_outputs:
        out = unreal.CustomOutput()
        out.set_editor_property("output_name", name)
        out.set_editor_property("output_type", kind)
        outs.append(out)
    custom = node("Custom", inputs=pins, output_type=unreal.CustomMaterialOutputType.CMOT_FLOAT3, code=code,
                  additional_outputs=outs)
    for name, source in inputs:
        if not mel.connect_material_expressions(source, "", custom, name):
            raise RuntimeError(f"{mat.get_name()}: cannot wire {name}")
    return custom


def _wire_out(custom, pin, prop):
    """A Custom node output into a material property. With extra outputs its main pin is named "return" in some
    engine versions and unnamed in others, so the main pin ("") tries both."""
    mel = unreal.MaterialEditingLibrary
    for name in ((pin,) if pin else ("", "return")):
        if mel.connect_material_property(custom, name, prop):
            return
    raise RuntimeError(f"cannot wire {custom.get_name()} {pin or 'return'} to {prop}")


def _instance(folder, name, parent, vectors, scalars):
    mel = unreal.MaterialEditingLibrary
    if assets.does_asset_exist(f"{folder}/{name}"):
        mi = unreal.load_asset(f"{folder}/{name}")
    else:
        mi = unreal.AssetToolsHelpers.get_asset_tools().create_asset(
            name, folder, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    mel.set_material_instance_parent(mi, parent)
    for key, value in vectors:
        mel.set_material_instance_vector_parameter_value(mi, key, unreal.LinearColor(*value, 1.0))
    for key, value in scalars:
        mel.set_material_instance_scalar_parameter_value(mi, key, float(value))
    mel.update_material_instance(mi)
    if not assets.save_loaded_asset(mi, only_if_is_dirty=False):
        raise RuntimeError(f"Failed to save {name}")


def ground():
    """M_CityGround and one instance of it per surface (MI_City<name>), and M_CityRoadMark with its white and yellow
    paint (MI_CityRoadMarkWhite, MI_CityRoadMarkYellow); the game loads them by name."""
    folder = "/Game/CityKit/Materials"
    mel = unreal.MaterialEditingLibrary
    float3 = unreal.CustomMaterialOutputType.CMOT_FLOAT3
    float1 = unreal.CustomMaterialOutputType.CMOT_FLOAT1

    mat = _material(folder, "M_CityGround")
    mat.set_editor_property("tangent_space_normal", False)   # OutNormal is world space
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
    inputs = [("Position", node("WorldPosition")), ("Normal", node("VertexNormalWS")), ("Local", node("LocalPosition")),
              ("ColorA", vector("ColorA", first[0])), ("ColorB", vector("ColorB", first[1])),
              ("ColorC", vector("ColorC", first[2])), ("SideColor", vector("SideColor", first[3])),
              ("PatchCm", scalar("PatchCm", first[4])), ("GrainCm", scalar("GrainCm", first[5])),
              ("GrainAmount", scalar("GrainAmount", first[6])), ("BareAt", scalar("BareAt", first[7])),
              ("JointCm", scalar("JointCm", first[8])), ("Roughness", scalar("Roughness", first[9]))]
    inputs += [(key, scalar(key, value)) for key, value in GROUND_DEFAULT.items()]
    custom = _custom(mat, inputs, GROUND_CODE, (("OutNormal", float3), ("OutRough", float1)), node)
    _wire_out(custom, "", unreal.MaterialProperty.MP_BASE_COLOR)
    _wire_out(custom, "OutNormal", unreal.MaterialProperty.MP_NORMAL)
    _wire_out(custom, "OutRough", unreal.MaterialProperty.MP_ROUGHNESS)
    mel.connect_material_property(node("Constant", r=0.3), "", unreal.MaterialProperty.MP_SPECULAR)
    mel.recompile_material(mat)
    if not assets.save_loaded_asset(mat, only_if_is_dirty=False):
        raise RuntimeError("Failed to save M_CityGround")

    for surface, (a, b, c, side, patch, grain, amount, bare, joint, rough) in GROUNDS.items():
        extras = {**GROUND_DEFAULT, **GROUND_EXTRAS.get(surface, {})}
        _instance(folder, f"MI_City{surface}", mat,
                  (("ColorA", a), ("ColorB", b), ("ColorC", c), ("SideColor", side)),
                  (("PatchCm", patch), ("GrainCm", grain), ("GrainAmount", amount), ("BareAt", bare),
                   ("JointCm", joint), ("Roughness", rough), *extras.items()))

    # road paint: a lightweight master of its own
    mark = _material(folder, "M_CityRoadMark")
    mrow = [0]

    def mnode(kind, **values):
        made = mel.create_material_expression(mark, getattr(unreal, "MaterialExpression" + kind), -900, mrow[0])
        mrow[0] += 110
        for key, value in values.items():
            made.set_editor_property(key, value)
        return made

    white = ROAD_MARKS["RoadMarkWhite"]
    minputs = [("Position", mnode("WorldPosition")),
               ("Color", mnode("VectorParameter", parameter_name="Color", default_value=unreal.LinearColor(*white, 1.0))),
               ("Under", mnode("VectorParameter", parameter_name="Under", default_value=unreal.LinearColor(0.07, 0.068, 0.064, 1.0))),
               ("Roughness", mnode("ScalarParameter", parameter_name="Roughness", default_value=0.64)),
               ("ChipAmount", mnode("ScalarParameter", parameter_name="ChipAmount", default_value=0.5))]
    mcustom = _custom(mark, minputs, ROAD_MARK_CODE, (("OutRough", float1),), mnode)
    _wire_out(mcustom, "", unreal.MaterialProperty.MP_BASE_COLOR)
    _wire_out(mcustom, "OutRough", unreal.MaterialProperty.MP_ROUGHNESS)
    mel.connect_material_property(mnode("Constant", r=0.4), "", unreal.MaterialProperty.MP_SPECULAR)
    mel.recompile_material(mark)
    if not assets.save_loaded_asset(mark, only_if_is_dirty=False):
        raise RuntimeError("Failed to save M_CityRoadMark")
    for surface, colour in ROAD_MARKS.items():
        _instance(folder, f"MI_City{surface}", mark, (("Color", colour),),
                  (("Roughness", 0.64 if surface == "RoadMarkWhite" else 0.66),
                   ("ChipAmount", 0.5 if surface == "RoadMarkWhite" else 0.6)))
    return len(GROUNDS) + len(ROAD_MARKS)


def main():
    counts = trees(), cover(), barricade_materials(), water(), ground()
    # after ground(): the land, lawn, pasture and dirt instances move to the photo ground (P320)
    runpy.run_path(str(TOOLS / "unreal/city_land.py"))["build"]()
    # the rooms' surfaces and the looters' litter (P367), after the tools above
    runpy.run_path(str(TOOLS / "P367_Interiors_WaveOne/make_kit.py"))["build"]()
    unreal.log("CITYKIT built: %d tree species, %d cover meshes, %d barricade materials, %d water material, "
               "%d ground surfaces" % counts)


main()
