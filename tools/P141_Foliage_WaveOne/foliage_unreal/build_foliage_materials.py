"""P142 (FOL-02 / S051): the interactive wind + push-bend foliage shader, and the six P141 bushes wearing it.

Run in the open editor:  python tools/unreal/live.py run tools/P141_Foliage_WaveOne/foliage_unreal/build_foliage_materials.py [FOLIAGE_TEST_MAP=1]
(or by the commandlet path of tools/unreal.ps1; it only needs the editor's Python). Safe to run again: the collection and the
master are rebuilt in place (their assets are never deleted, so nothing that points at them breaks), the meshes are imported
again over the old ones.

    /Game/Authored/Environment/Foliage/MPC_FoliageInteraction   WindDirectionSpeedGust, InteractorPosRadius_0..7
                                                                (written once a frame by UMAWindAndFoliageSubsystem)
    /Game/Authored/Environment/Foliage/M_MAFoliage_Interactive   the master (TwoSidedFoliage, masked, instanced meshes)
    /Game/Authored/Environment/Foliage/Materials/MI_<bush>_<slot> wood, leaf_cluster (atlas), berry, leaf_light
    /Game/Authored/Environment/Foliage/Textures/T_<bush>_leaves   assets/foliage/bushes/textures/<bush>_leaves.png
    /Game/Authored/Environment/Foliage/Bushes/SM_<bush>           LOD0-2 of assets/foliage/bushes/<bush>*.glb

The master's world position offset (one Custom node, all in cm):
  * wind: the direction/speed/gust of the collection leans the branches (vertex colour R, root-locked by B) with two
    frequencies, and flutters the leaves (G) at a high one; gusts surge it for everybody at once, a per-bush phase keeps the
    bushes from nodding together;
  * push: for each of the eight interactors (w > 0) a vertex within its radius is moved radially outward and bent down, by a
    smoothstep of the distance, over the body's height (knees to shoulders), weighted by B (the root does not move, the tip
    does) -- so the leaves part round whoever walks through and close behind them.

FOLIAGE_TEST_MAP=1 also makes /Game/Authored/Environment/Foliage/Maps/FoliageTest (a floor, the lighting rig, a bush with a pole and
three bushes with a mannequin walking up to each) for the pictures of the gate (tools/P141_Foliage_WaveOne/foliage_unreal/views_p142.txt);
FOLIAGE_ONLY_MAP=1 makes only that map, FOLIAGE_ONLY_MATERIAL=1 only the collection and the master. It is not needed in the game.
"""
import json
import os
from pathlib import Path

import unreal

ROOT = Path(__file__).resolve().parents[3]
BUSHES = ROOT / "assets/foliage/bushes"
DIR = "/Game/Authored/Environment/Foliage"
MPC_PATH = f"{DIR}/MPC_FoliageInteraction"
MASTER = f"{DIR}/M_MAFoliage_Interactive"

assets = unreal.EditorAssetLibrary
lib = unreal.MaterialEditingLibrary
tools = unreal.AssetToolsHelpers.get_asset_tools()
MP = unreal.MaterialProperty
F1 = unreal.CustomMaterialOutputType.CMOT_FLOAT1
F3 = unreal.CustomMaterialOutputType.CMOT_FLOAT3

N_INTERACTORS = 8

# ---- the wind and the push -----------------------------------------------------------------------------------------
# Inputs: VC (vertex colour), TimeSec, ObjPos (the bush's pivot), InstRand, VertPos (absolute world), WindA (xy: direction,
# z: m/s, w: gust 0..1), P0..P7 (xyz: a body's centre, w: radius, 0 = empty slot), and the scalars below.
# The glTF's vertex colour reaches the shader sRGB-encoded (the static mesh build does that to the mesh description's
# linear colour); the same decode as the trees' (tools/P141_Foliage_WaveOne/trees/place_outskirts.py) gives the file's numbers back. Alpha is not.
WIND_PUSH_CODE = """
float3 Stored = saturate(VC.rgb);
float3 W = lerp(Stored, lerp(Stored / 12.92, pow((Stored + 0.055) / 1.055, 2.4), step(0.04045, Stored)), DecodeSRGB);
float SwayW = W.r;      // branch sway: how far from the root axis
float FlutterW = W.g;   // leaf flutter
float Root = W.b;       // height above ground / bush height: 0 at the root, 1 at the top, so nothing at the ground moves

float2 Dir = WindA.xy;
float Speed = WindA.z;
float Gust = saturate(WindA.w);
float Strength = saturate(Speed / 8.0);               // 8 m/s is a gale: full swing
float Calm = 0.10 + 0.90 * Strength;                  // dead air still breathes a little

float Phase = dot(ObjPos.xy, float2(0.0017, 0.0023)) + InstRand * 6.2831853;
// the gusts surge the whole street together, a front moving along the wind
float Front = dot(ObjPos.xy, Dir) * 0.0007;
float Surge = 1.0 + Gust * (0.75 * sin(TimeSec * 0.43 - Front) + 0.35 * sin(TimeSec * 1.17 - Front * 1.7) - 0.2);
Surge = max(Surge, 0.0);

// two frequencies of sway: a slow lean, and a quicker nod riding on it (the bigger the branch, the slower: Root)
float Slow = sin(TimeSec * 0.95 + Phase);
float Quick = sin(TimeSec * (2.3 + 1.2 * Strength) + Phase * 1.7 + Root * 3.1);
float Lean = 0.55 + 0.45 * (0.65 * Slow + 0.35 * Quick);
float2 Across = float2(-Dir.y, Dir.x);
float SwayAmt = SwayCm * pow(Root, 1.3) * (0.4 + 0.6 * SwayW) * Calm * Surge;  // the whole bush leans, the outer tips most
float3 Move = float3(Dir * (Lean * SwayAmt) + Across * (sin(TimeSec * 1.31 + Phase * 2.3) * 0.28 * SwayAmt), 0.0);
Move.z -= abs(Lean) * SwayAmt * 0.18;                 // a bent branch drops a little

// high frequency flutter of the leaves
float Fp = TimeSec * (7.0 + 6.0 * Strength) + dot(VertPos, float3(0.037, 0.031, 0.043)) + Phase * 3.0;
float3 Jit = float3(sin(Fp), sin(Fp * 1.37 + 2.1), sin(Fp * 1.91 + 4.2));
Move += Jit * (FlutterCm * FlutterW * Calm * (0.6 + 0.4 * Surge));

// bodies parting the leaves: radially outward and down, smoothstep by distance, knees to shoulders, root-locked by B
float4 P[8] = {P0, P1, P2, P3, P4, P5, P6, P7};
float2 Pushed = float2(0.0, 0.0);
float Down = 0.0;
[unroll]
for (int i = 0; i < 8; i++)
{
    float4 Q = P[i];
    if (Q.w > 1.0)
    {
        float2 D = VertPos.xy - Q.xy;
        float Dist = length(D);
        if (Dist < Q.w)
        {
            float T = 1.0 - Dist / Q.w;
            float Falloff = T * T * (3.0 - 2.0 * T);
            float Reach = 1.0 - saturate((abs(VertPos.z - Q.z) - HalfH) / 60.0);
            float2 Out = Dist > 2.0 ? D / Dist : Dir;
            float Amount = Falloff * Reach * Root * PushCm;
            Pushed += Out * Amount;
            Down += Amount;
        }
    }
}
float PL = length(Pushed);
Pushed *= PL > PushCm ? PushCm / PL : 1.0;            // two bodies side by side do not throw a leaf across the room
Move.xy += Pushed;
Move.z -= min(Down, PushCm) * DroopCm;
return Move;
"""

# opacity mask: the leaf atlas's cut-out, thinned by an ordered dither with the distance so a far bush fades out of the mask
# without a hard edge (the mask is cut at 0.5; the noise is interleaved gradient noise, one value per pixel).
MASK_CODE = """
float A = lerp(1.0, TexA, UseAlpha);
float Fade = saturate((PixelDepth - FadeStart) / max(FadeLen, 1.0));
float N = frac(52.9829189 * frac(dot(Parameters.SvPosition.xy, float2(0.06711056, 0.00583715))));
return A * (N >= Fade ? 1.0 : 0.0);
"""

DEBUG_CODE = """
float3 Stored = saturate(VC.rgb);
float3 W = lerp(Stored, lerp(Stored / 12.92, pow((Stored + 0.055) / 1.055, 2.4), step(0.04045, Stored)), DecodeSRGB);
float V = Debug < 1.5 ? W.r : (Debug < 2.5 ? W.g : W.b);
return Debug > 0.5 ? float3(V, V * 0.5, 1.0 - V) : Base;
"""

LEAF_SLOTS = {"leaf_cluster": True, "leaf_light": True}
# slot -> (base colour, subsurface colour, subsurface amount, roughness, uses the atlas)
SLOT_LOOK = {
    "wood": ((0.075, 0.062, 0.045), (0.0, 0.0, 0.0), 0.0, 0.93, False),
    "berry": ((0.34, 0.025, 0.07), (0.25, 0.02, 0.04), 0.25, 0.45, False),
    "leaf_cluster": ((0.55, 0.62, 0.38), (0.30, 0.50, 0.10), 0.7, 0.82, True),
    "leaf_light": ((0.62, 0.55, 0.32), (0.45, 0.35, 0.10), 0.5, 0.86, True),
}


def log(msg):
    unreal.log(f"FOLIAGE {msg}")


class Graph:
    def __init__(self, mat):
        self.mat = mat
        self.y = 0

    def node(self, cls, x=-900, y=None, **props):
        if y is None:
            y = self.y
            self.y += 140
        n = lib.create_material_expression(self.mat, cls, x, y)
        for key, value in props.items():
            n.set_editor_property(key, value)
        return n

    def scalar(self, name, default, x=-1300):
        return self.node(unreal.MaterialExpressionScalarParameter, x, parameter_name=name, default_value=default)

    def wire(self, src, dst, pin, out=""):
        if not lib.connect_material_expressions(src, out, dst, pin):
            raise RuntimeError(f"{self.mat.get_name()}: cannot wire {src.get_name()}.{out} to {dst.get_name()}.{pin}")

    def custom(self, x, code, inputs, out):
        """inputs: [(name, node, output pin)]"""
        pins = []
        for name, _src, _pin in inputs:
            one = unreal.CustomInput()
            one.set_editor_property("input_name", name)
            pins.append(one)
        n = self.node(unreal.MaterialExpressionCustom, x, output_type=out, code=code, inputs=pins)
        for name, src, pin in inputs:
            self.wire(src, n, name, pin)
        return n


def asset(path, cls, factory):
    """The asset at path, made if it is not there (never deleted: meshes, instances and the map point at it)."""
    if assets.does_asset_exist(path):
        return assets.load_asset(path)
    folder, name = path.rsplit("/", 1)
    made = tools.create_asset(name, folder, cls, factory)
    if not made:
        raise RuntimeError(f"cannot make {path}")
    return made


# ---- the collection ------------------------------------------------------------------------------------------------

def collection():
    mpc = asset(MPC_PATH, unreal.MaterialParameterCollection, unreal.MaterialParameterCollectionFactoryNew())
    params = []

    def vec(name, value):
        p = unreal.CollectionVectorParameter()
        p.set_editor_property("parameter_name", name)
        p.set_editor_property("default_value", unreal.LinearColor(*value))
        params.append(p)

    vec("WindDirectionSpeedGust", (0.8, 0.6, 3.0, 0.5))
    for i in range(N_INTERACTORS):
        vec(f"InteractorPosRadius_{i}", (0.0, 0.0, 0.0, 0.0))
    mpc.set_editor_property("vector_parameters", params)
    assets.save_loaded_asset(mpc)
    return mpc


# ---- the master ----------------------------------------------------------------------------------------------------

def master(mpc):
    mat = asset(MASTER, unreal.Material, unreal.MaterialFactoryNew())
    lib.delete_all_material_expressions(mat)
    mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE)
    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_MASKED)
    mat.set_editor_property("two_sided", True)
    mat.set_editor_property("opacity_mask_clip_value", 0.5)
    mat.set_editor_property("dithered_lod_transition", True)
    # without this the packaged game draws instances in the default material
    lib.set_base_material_usage(mat, unreal.MaterialUsage.MATUSAGE_INSTANCED_STATIC_MESHES, True)
    g = Graph(mat)

    # --- world position offset
    colour = g.node(unreal.MaterialExpressionVertexColor, -1700, 0)
    time = g.node(unreal.MaterialExpressionTime, -1700, 140)
    obj = g.node(unreal.MaterialExpressionObjectPositionWS, -1700, 280)
    rnd = g.node(unreal.MaterialExpressionPerInstanceRandom, -1700, 420)
    pos = g.node(unreal.MaterialExpressionWorldPosition, -1700, 560)
    wind = g.node(unreal.MaterialExpressionCollectionParameter, -1700, 700, collection=mpc, parameter_name="WindDirectionSpeedGust")
    inputs = [("VC", colour, ""), ("TimeSec", time, ""), ("ObjPos", obj, ""), ("InstRand", rnd, ""), ("VertPos", pos, ""),
              ("WindA", wind, "")]
    for i in range(N_INTERACTORS):
        n = g.node(unreal.MaterialExpressionCollectionParameter, -1700, 840 + 140 * i, collection=mpc,
                   parameter_name=f"InteractorPosRadius_{i}")
        inputs.append((f"P{i}", n, ""))
    g.y = 0
    params = {}
    for name, default in (("SwayCm", 85.0), ("FlutterCm", 3.2), ("PushCm", 50.0), ("DroopCm", 0.45), ("HalfH", 95.0),
                          ("DecodeSRGB", 1.0)):
        params[name] = g.scalar(name, default, -1950)
        inputs.append((name, params[name], ""))
    shader = g.custom(-1200, WIND_PUSH_CODE, inputs, F3)
    lib.connect_material_property(shader, "", MP.MP_WORLD_POSITION_OFFSET)

    # --- surface
    uv = g.node(unreal.MaterialExpressionTextureCoordinate, -1200, 1500, coordinate_index=0)
    atlas = g.node(unreal.MaterialExpressionTextureSampleParameter2D, -900, 1500, parameter_name="LeafAtlas",
                   texture=unreal.load_asset("/Engine/EngineResources/WhiteSquareTexture"),
                   sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_COLOR)
    g.wire(uv, atlas, "UVs")
    tint = g.node(unreal.MaterialExpressionVectorParameter, -900, 1750, parameter_name="Tint",
                  default_value=unreal.LinearColor(0.5, 0.5, 0.5, 1))
    base = g.node(unreal.MaterialExpressionMultiply, -600, 1600)
    g.wire(atlas, base, "A", "RGB")
    g.wire(tint, base, "B")
    # DebugView 1/2/3 paints the vertex colour weights (sway R, flutter G, height B) over the base colour: the author's check
    # that the glTF's channels arrive the way the shader reads them
    shown = g.custom(-400, DEBUG_CODE, [("Base", base, ""), ("VC", colour, ""), ("Debug", g.scalar("DebugView", 0.0, -900), ""),
                                       ("DecodeSRGB", params["DecodeSRGB"], "")], F3)
    lib.connect_material_property(shown, "", MP.MP_BASE_COLOR)

    sub_tint = g.node(unreal.MaterialExpressionVectorParameter, -900, 1900, parameter_name="SubsurfaceTint",
                      default_value=unreal.LinearColor(0.3, 0.5, 0.1, 1))
    sub_amt = g.scalar("SubsurfaceAmount", 0.7, -900)
    sub = g.node(unreal.MaterialExpressionMultiply, -600, 1900)
    g.wire(sub_tint, sub, "A")
    g.wire(sub_amt, sub, "B")
    lib.connect_material_property(sub, "", MP.MP_SUBSURFACE_COLOR)

    lib.connect_material_property(g.scalar("Roughness", 0.85, -600), "", MP.MP_ROUGHNESS)
    lib.connect_material_property(g.node(unreal.MaterialExpressionConstant, -600, 2050, r=0.0), "", MP.MP_METALLIC)
    lib.connect_material_property(g.node(unreal.MaterialExpressionConstant, -600, 2150, r=0.25), "", MP.MP_SPECULAR)

    # baked AO (vertex colour A, 1 open .. 0.1 enclosed): the inside of a bush is dark; not decoded, alpha is stored linear
    ao = g.custom(-600, "return lerp(1.0, saturate(VCa), AOStrength);",
                  [("VCa", colour, "A"), ("AOStrength", g.scalar("AOStrength", 0.85, -900), "")], F1)
    lib.connect_material_property(ao, "", MP.MP_AMBIENT_OCCLUSION)

    # opacity mask: the atlas's alpha cut at 0.5, thinned with the distance by a dither
    mask = g.custom(-600, MASK_CODE,
                    [("TexA", atlas, "A"), ("UseAlpha", g.scalar("UseAlpha", 1.0, -900), ""),
                     ("PixelDepth", g.node(unreal.MaterialExpressionPixelDepth, -900, 2550), ""),
                     ("FadeStart", g.scalar("FadeStartCm", 6000.0, -900), ""), ("FadeLen", g.scalar("FadeLenCm", 1500.0, -900), "")], F1)
    lib.connect_material_property(mask, "", MP.MP_OPACITY_MASK)

    errors = lib.recompile_material(mat)
    if errors:
        raise RuntimeError(f"{MASTER} does not compile: {list(errors)}")
    assets.save_loaded_asset(mat)
    stats = lib.get_statistics(mat)
    log(f"master compiled: {stats.num_vertex_shader_instructions} vertex, {stats.num_pixel_shader_instructions} pixel "
        f"instructions, {stats.num_samplers} samplers, {stats.num_vertex_texture_samples} vertex texture samples")
    return mat


def instance(parent, name, tint, sub_tint, sub_amt, rough, atlas):
    path = f"{DIR}/Materials/{name}"
    assets.make_directory(f"{DIR}/Materials")
    mi = asset(path, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    lib.set_material_instance_parent(mi, parent)
    lib.set_material_instance_vector_parameter_value(mi, "Tint", unreal.LinearColor(*tint, 1.0))
    lib.set_material_instance_vector_parameter_value(mi, "SubsurfaceTint", unreal.LinearColor(*sub_tint, 1.0))
    lib.set_material_instance_scalar_parameter_value(mi, "SubsurfaceAmount", sub_amt)
    lib.set_material_instance_scalar_parameter_value(mi, "Roughness", rough)
    lib.set_material_instance_scalar_parameter_value(mi, "UseAlpha", 1.0 if atlas else 0.0)
    lib.set_material_instance_scalar_parameter_value(mi, "DebugView", 0.0)
    if atlas:
        lib.set_material_instance_texture_parameter_value(mi, "LeafAtlas", atlas)
    lib.update_material_instance(mi)
    assets.save_loaded_asset(mi)
    return mi


# ---- the bushes ----------------------------------------------------------------------------------------------------

def import_texture(bush):
    src = BUSHES / "textures" / f"{bush}_leaves.png"
    if not src.exists():
        return None
    name = f"T_{bush}_leaves"
    assets.make_directory(f"{DIR}/Textures")
    task = unreal.AssetImportTask()
    task.filename = str(src)
    task.destination_path = f"{DIR}/Textures"
    task.destination_name = name
    task.automated = True
    task.replace_existing = True
    task.save = True
    tools.import_asset_tasks([task])
    tex = assets.load_asset(f"{DIR}/Textures/{name}")
    tex.set_editor_property("srgb", True)
    tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_DEFAULT)
    tex.set_editor_property("mip_gen_settings", unreal.TextureMipGenSettings.TMGS_FROM_TEXTURE_GROUP)
    assets.save_loaded_asset(tex)
    return tex


def import_bush(info, parent):
    bush = info["id"]
    sub = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
    folder = f"{DIR}/Bushes"
    scratch = f"{folder}/_import_{bush}"
    task = unreal.AssetImportTask()
    task.filename = str(BUSHES / info["lods"]["lod0"]["file"])
    task.destination_path = scratch
    task.automated = True
    task.replace_existing = True
    task.save = False
    tools.import_asset_tasks([task])
    found = [assets.load_asset(p) for p in assets.list_assets(scratch, recursive=True)]
    meshes = [a for a in found if isinstance(a, unreal.StaticMesh)]
    if len(meshes) != 1:
        raise RuntimeError(f"{bush}: expected one static mesh, got {len(meshes)}")
    mesh = meshes[0]
    final = f"{folder}/SM_{bush}"
    if assets.does_asset_exist(final):
        assets.delete_asset(final)
    if not assets.rename_asset(mesh.get_path_name().split(".")[0], final):
        raise RuntimeError(f"{bush}: cannot move the mesh to {final}")
    mesh = assets.load_asset(final)
    assets.delete_directory(scratch)  # the glTF's own materials and textures: replaced by ours

    nanite = mesh.get_editor_property("nanite_settings")
    nanite.set_editor_property("enabled", False)  # Nanite WPO is not what we want on cards
    mesh.set_editor_property("nanite_settings", nanite)
    if sub.get_lod_count(mesh) > 1:
        sub.remove_lods(mesh)
    for index in (1, 2):
        got = sub.import_lod(mesh, index, str(BUSHES / info["lods"][f"lod{index}"]["file"]))
        if got != index or sub.get_lod_count(mesh) != index + 1:
            raise RuntimeError(f"{bush}: LOD{index} was not imported")
    # one box of collision for the walk: none (the capsule says "walk-through shrub"); the figures hit nothing here
    sub.remove_collisions(mesh)

    atlas = import_texture(bush)
    made = {}
    for i, slot in enumerate(mesh.get_editor_property("static_materials")):
        name = str(slot.get_editor_property("imported_material_slot_name")).lower()
        key = next((k for k in SLOT_LOOK if k == name), None) or next((k for k in SLOT_LOOK if k in name), None)
        if key is None:
            raise RuntimeError(f"{bush}: unknown material slot '{name}'")
        if key not in made:
            tint, sub_tint, sub_amt, rough, uses_atlas = SLOT_LOOK[key]
            made[key] = instance(parent, f"MI_{bush}_{key}", tint, sub_tint, sub_amt, rough, atlas if uses_atlas else None)
        mesh.set_material(i, made[key])
    assets.save_loaded_asset(mesh)
    verts = [sub.get_number_verts(mesh, i) for i in range(sub.get_lod_count(mesh))]
    log(f"imported {bush}: LOD vertices {verts}, slots {sorted(made)}")
    return mesh


def test_map():
    """A floor, the lighting rig, the rest/wind bush with a reference pole, and three bushes with a mannequin walking up to each
    (outside, at the edge, in the middle), 15 m apart, for the pictures of the gate (tools/P141_Foliage_WaveOne/foliage_unreal/views_p142.txt)."""
    path = f"{DIR}/Maps/FoliageTest"
    assets.make_directory(f"{DIR}/Maps")
    level = unreal.EditorLevelLibrary
    if assets.does_asset_exist(path):
        assets.delete_asset(path)
    unreal.EditorLoadingAndSavingUtils.new_blank_map(False)
    cube = unreal.load_asset("/Engine/BasicShapes/Cube")
    cyl = unreal.load_asset("/Engine/BasicShapes/Cylinder")
    floor = level.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(0, 0, -5))
    floor.static_mesh_component.set_static_mesh(cube)
    floor.set_actor_scale3d(unreal.Vector(120, 40, 0.1))
    floor.set_actor_label("Floor")
    soil = asset(f"{DIR}/Maps/M_TestSoil", unreal.Material, unreal.MaterialFactoryNew())
    lib.delete_all_material_expressions(soil)
    colour = lib.create_material_expression(soil, unreal.MaterialExpressionConstant3Vector, -400, 0)
    colour.set_editor_property("constant", unreal.LinearColor(0.035, 0.04, 0.025, 1))
    lib.connect_material_property(colour, "", MP.MP_BASE_COLOR)
    lib.recompile_material(soil)
    assets.save_loaded_asset(soil)
    floor.static_mesh_component.set_material(0, soil)
    # the rig brings its own sun, sky and exposure, and it is what starts the picture runner (MALightingShots)
    rig = level.spawn_actor_from_class(unreal.MALightingRig, unreal.Vector())
    rig.set_actor_label("Lighting")

    bush = unreal.load_asset(f"{DIR}/Bushes/SM_broadleaf_undergrowth")
    quinn = unreal.load_asset("/Game/Characters/Mannequins/Meshes/SKM_Quinn_Simple")

    def put_bush(x, y, label):
        actor = level.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(x, y, 0.0))
        actor.static_mesh_component.set_static_mesh(bush)
        actor.static_mesh_component.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
        actor.set_actor_label(label)
        return actor

    put_bush(0.0, 0.0, "Bush_Wind")
    pole = level.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(-170.0, -30.0, 90.0))
    pole.static_mesh_component.set_static_mesh(cyl)
    pole.set_actor_scale3d(unreal.Vector(0.02, 0.02, 1.8))
    pole.set_actor_label("Reference pole")
    for i, (dx, label) in enumerate(((-230.0, "outside"), (-95.0, "edge"), (0.0, "inside"))):
        x = 1500.0 * (i + 1)
        put_bush(x, 0.0, f"Bush_Walk_{label}")
        who = level.spawn_actor_from_class(unreal.Character, unreal.Vector(x + dx, -20.0, 90.0))
        who.set_actor_label(f"Walker_{label}")
        who.mesh.set_skeletal_mesh_asset(quinn)
        who.mesh.set_relative_location(unreal.Vector(0, 0, -90), False, False)
        who.mesh.set_relative_rotation(unreal.Rotator(roll=0, pitch=0, yaw=-90), False, False)
    unreal.EditorLoadingAndSavingUtils.save_map(unreal.EditorLevelLibrary.get_editor_world(), path)
    log(f"test map {path}")


def main():
    if os.environ.get("FOLIAGE_ONLY_MAP"):
        test_map()
        return
    mpc = collection()
    parent = master(mpc)
    if os.environ.get("FOLIAGE_ONLY_MATERIAL"):  # the master changed, the meshes did not
        for path in assets.list_assets(f"{DIR}/Materials"):
            mi = assets.load_asset(path)
            if isinstance(mi, unreal.MaterialInstanceConstant):
                lib.set_material_instance_scalar_parameter_value(mi, "DebugView", 0.0)
                lib.update_material_instance(mi)
                assets.save_loaded_asset(mi)
        return
    infos = json.loads((BUSHES / "bushes.json").read_text(encoding="utf-8"))
    meshes = [import_bush(info, parent) for info in infos]
    if os.environ.get("FOLIAGE_TEST_MAP"):
        test_map()
    log(f"done: {len(meshes)} bushes")


main()
