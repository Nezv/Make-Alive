"""The vehicles' materials (P202a), into /Game/Authored/Environment/Vehicles (unreal/Content/Authored/Environment/Vehicles):

  T_VehicleTrim_D / _ORM (2048 atlas on UV1: trim cells, liveries; ORM alpha = where the paint colour shows),
  T_VehicleInterior_D (512, UV1), T_VehicleGrunge (UV0 metres: R dust, G mud, B rust, A peel), T_VehicleGlassCrack
  M_VehiclePaint     Clear Coat, opaque; Colour, Dirt, Mud, Rust, Fade, Burn. Draws paint and trim (LOD1 has both in one
                     slot); COLOR_0 R = rust weight (arches, sills), G = occlusion. Plain pixel shader, SM5 with Lumen off
  M_VehicleGlass     alpha composite (reflection kept), two-sided, Fresnel, dirt film; Cracks, Soot (T_VehicleGlassCrack)
  M_VehicleGlassFar  opaque dark reflective (LOD1)
  M_VehicleInterior  the cabin atlas, Burn
  Instances (Instances/): MI_VehiclePaint_<colour> for the six civilian colours, Taxi, Police; _Burned of each state;
  MI_VehicleGlass, MI_VehicleGlass_Broken, MI_VehicleInterior, MI_VehicleInterior_Burned.

Run in the open editor, one step per job (P319c: the whole script in one job crashed the GPU):
  python tools/unreal/live.py run tools/P202_Vehicles_WaveOne/vehicles_unreal/vehicle_materials.py STEP=textures|paint|glass|far|interior|paint_instances|other_instances [ONLY=FireRed,BusCream for some paint instances]
(no STEP = all of them in that order). The job first loads a blank map (see quiet_map).
import_vehicles.py calls make_all() itself when the materials are not there."""
import os
import time
from pathlib import Path

import unreal

ROOT = Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())).parent
TEX_DIR = ROOT / "assets" / "vehicles" / "textures"
DIR = "/Game/Authored/Environment/Vehicles"
TEXS = f"{DIR}/Textures"
INST = f"{DIR}/Instances"
lib = unreal.MaterialEditingLibrary
assets = unreal.EditorAssetLibrary
tools = unreal.AssetToolsHelpers.get_asset_tools()
Prop = unreal.MaterialProperty
OUT1 = unreal.CustomMaterialOutputType.CMOT_FLOAT1
OUT3 = unreal.CustomMaterialOutputType.CMOT_FLOAT3

# sRGB colours: the brief's six civilian paints, the taxi's yellow, the police car's black (its white is the livery)
COLOURS = {
    "Black": (24, 24, 26), "OffWhite": (214, 210, 196), "Beige": (190, 168, 128), "FadedBrown": (112, 78, 52),
    "Grey": (122, 124, 124), "DullOlive": (98, 100, 66), "Taxi": (214, 166, 38), "Police": (16, 17, 20),
    "White": (226, 226, 220), "Khaki": (150, 136, 96),   # P202b: the cargo van, the 4x4
    "FireRed": (150, 30, 26), "BusCream": (222, 210, 170), "OliveDrab": (78, 82, 48),   # P202c: fire engine, bus, army truck
}
# per colour: dust, mud, rust, fade (an abandoned town: none of them is clean)
WEAR = {"Black": (0.22, 0.40, 0.25, 0.40), "OffWhite": (0.17, 0.45, 0.30, 0.25), "Beige": (0.17, 0.40, 0.30, 0.30),
        "FadedBrown": (0.17, 0.40, 0.40, 0.55), "Grey": (0.17, 0.45, 0.30, 0.35), "DullOlive": (0.17, 0.45, 0.35, 0.45),
        "Taxi": (0.15, 0.40, 0.25, 0.35), "Police": (0.15, 0.40, 0.22, 0.30),
        "White": (0.19, 0.45, 0.30, 0.25), "Khaki": (0.19, 0.55, 0.35, 0.40),
        "FireRed": (0.17, 0.40, 0.30, 0.35), "BusCream": (0.19, 0.45, 0.30, 0.30), "OliveDrab": (0.27, 0.60, 0.30, 0.45)}

PAINT_CODE = r"""
float4 trim = Texture2DSample(Trim, TrimSampler, Uv1);
float4 orm = Texture2DSample(Orm, OrmSampler, Uv1);
float4 g = Texture2DSample(Grunge, GrungeSampler, Uv0 * 0.55);
float4 g2 = Texture2DSample(Grunge, GrungeSampler, Uv0 * 0.17 + 0.37);
float4 g3 = Texture2DSample(Grunge, GrungeSampler, float2(Uv0.x * 0.9 + 0.2, Uv0.y * 0.08));   // stretched up: runs of dirt
float4 dt = Texture2DSample(Detail, DetailSampler, Uv0 * 1.25);
float paintMask = saturate(orm.a);
float up = saturate(Nrm.z);
float side = 1.0 - up;
float height = Local.z;                      // cm above the ground
// paint: the instance colour under the livery; each panel a touch different (repaints, sun)
float3 paint = lerp(Colour.rgb, trim.rgb, trim.a);
paint *= 1.0 + (g2.r - 0.5) * 0.24 * (1.0 - trim.a);
float lum = dot(paint, float3(0.3, 0.59, 0.11));
// sun fade: strongest on the roof, hood and trunk, chalky and rough there
float fade = saturate(Fade * (0.18 + 0.82 * up * up) * (0.55 + 0.45 * g2.a) * 1.25);
float3 chalk = lerp(float3(lum, lum, lum), float3(0.62, 0.60, 0.55), 0.35) * 1.12 + 0.025;
paint = lerp(paint, chalk, fade * 0.55);
float3 base = lerp(trim.rgb, paint, paintMask);
float rough = lerp(orm.g, 0.30 + 0.08 * g.a + 0.30 * fade, paintMask);
float metal = orm.b * (1.0 - paintMask);
float ao = orm.r * lerp(0.35, 1.0, Vc.g);
// rust: only where the body rusts (arches, sills, lower edges: COLOR_0 R) with blotches, a dark core and an orange fringe
float rust = saturate((Vc.r * (0.45 + 1.1 * g.b) * (0.6 + Rust) - 0.42) * 3.2);
rust *= lerp(0.35, 1.0, paintMask);
float3 rustCol = lerp(float3(0.13, 0.05, 0.02), float3(0.40, 0.16, 0.05), saturate(g.b * 1.4 - 0.3));
float peel = saturate((g.a - 1.0 + Fade * 0.45) * 2.2) * paintMask;       // paint flaked off, primer showing
base = lerp(base, lerp(base, float3(0.36, 0.36, 0.34), 0.7), peel * 0.7);
// road dirt: a smooth band low on the body, splashes above it, runs of dust from the top edge
float low = saturate(1.0 - height / 60.0);
float grime = saturate(low * low * 1.1 + Vc.r * 0.25 + (g.g - 0.5) * 0.5) * saturate(0.25 + Mud) * side;
float mud = saturate((g.g * 0.9 + low * low * 1.3 + Vc.r * 0.3 - 1.05 + Mud * 0.7) * 2.5) * side;
float dustK = lerp(0.5, 1.0, paintMask);
float dust = saturate((g.r * 0.8 + up * 0.6 + g2.r * 0.3 - 1.0 + Dirt * 0.9) * 0.8) * 0.7;
float runs = saturate((g3.r * 1.5 - 0.65 + Dirt * 0.5)) * side * (0.35 + 0.65 * saturate(height / 120.0)) * dustK;
base = lerp(base, rustCol, rust);
base = lerp(base, lerp(base * 0.8, float3(0.40, 0.35, 0.28), 0.5), saturate(dust * dustK * 0.6 + runs * 0.3));
base = lerp(base, float3(0.11, 0.09, 0.07), saturate(grime * 0.55 + mud));
rough = lerp(rough, 0.88, saturate(rust + dust * dustK * 0.8 + runs * 0.5 + grime * 0.6 + mud));
metal *= 1.0 - saturate(rust + (dust * 0.6 + mud) * 0.8);
// burn: soot, grey ash on the tops, bare orange rust where the paint burnt through, edges rusted
float b = saturate(Burn);
float ash = saturate(g.r * 1.3 + up * 0.7 - 0.85);
float patch = saturate((g.b * 0.8 + g2.a * 0.6 + g3.g * 0.3 - 0.8) * 1.8);
float3 charCol = lerp(float3(0.032, 0.029, 0.027), float3(0.30, 0.285, 0.27), ash * 0.85);
charCol = lerp(charCol, float3(0.27, 0.10, 0.035) * (0.55 + 0.9 * g2.g), saturate(patch + saturate(Vc.r * 1.2) * 0.55));
charCol *= 0.8 + 0.4 * dt.a;
float burnMask = saturate(b * 2.0 - g2.g * 0.3);
base = lerp(base, charCol, burnMask);
rough = lerp(rough, lerp(0.93, 0.55, patch * 0.7), burnMask);
metal = lerp(metal, 0.0, burnMask);
float coat = paintMask * (1.0 - saturate(rust + dust * dustK * 0.9 + mud + grime * 0.5 + peel + burnMask)) * (1.0 - fade * 0.55);
OutRough = rough;
OutMetal = metal;
OutCoat = coat;
OutCoatRough = 0.03 + 0.24 * fade + 0.14 * dt.b + 0.04 * g.a;   // never a perfect mirror
OutAo = ao;
// orange peel and slow waviness: the detail normal (RG), kept off the trim, damped where dirt covers it
float2 nxy = (dt.rg * 2.0 - 1.0) * lerp(0.2, 0.42, paintMask) * (1.0 - 0.5 * saturate(dust + mud));
OutNormal = float3(nxy, sqrt(saturate(1.0 - dot(nxy, nxy))));
return base;"""

GLASS_CODE = r"""
float4 g = Texture2DSample(Grunge, GrungeSampler, Uv0 * 0.55);
float f = pow(1.0 - saturate(abs(dot(normalize(Nrm), normalize(View)))), 3.0);
float film = saturate((g.r * 0.9 + Crack.g * 0.5 - 0.55 + Dirt * 0.7) * 1.8);              // dirt film
float streak = Crack.b * saturate(Dirt * 1.2 - 0.25);                                       // rain-washed runs
float crack = saturate(Crack.r * 1.6) * Cracks;
float soot = saturate(Soot);
float dirty = saturate(film + streak * 0.4);
OutOpacity = saturate(0.36 + 0.40 * f + dirty * 0.45 + crack * 0.45 + soot * 0.5);
OutRough = lerp(0.03, 0.55, saturate(dirty + crack * 0.6 + soot));
OutSpec = lerp(0.75, 0.3, saturate(dirty * 0.8 + soot));
float3 col = lerp(Tint.rgb, float3(0.30, 0.26, 0.20), dirty * 0.85);
col = lerp(col, float3(0.8, 0.82, 0.8), crack * 0.6);
return lerp(col, float3(0.02, 0.018, 0.016), soot);"""

INTERIOR_CODE = r"""
float3 c = Texture2DSample(Cabin, CabinSampler, Uv1).rgb;
float4 g = Texture2DSample(Grunge, GrungeSampler, Uv0 * 0.7);
c = lerp(c, float3(0.24, 0.21, 0.17), saturate(g.r * 0.6 + Dirt * 0.3 - 0.35));
float b = saturate(Burn * 1.5 - g.g * 0.4);
c = lerp(c, lerp(float3(0.02, 0.018, 0.016), float3(0.14, 0.13, 0.12), saturate(g.r * 1.3 - 0.6)), b);
OutRough = lerp(0.8, 0.95, b);
return c;"""


def log(text):
    unreal.log(f"[vehicles] {text}")


def fresh(name, where, cls=unreal.Material, factory=None):
    """The asset made, or the one there emptied in place (meshes and instances keep pointing at it)."""
    path = f"{where}/{name}"
    if assets.does_asset_exist(path):
        old = assets.load_asset(path)
        if isinstance(old, cls):
            if isinstance(old, unreal.Material):
                lib.delete_all_material_expressions(old)
            return old
        assets.delete_asset(path)
    made = tools.create_asset(name, where, cls, factory or unreal.MaterialFactoryNew())
    if not made:
        raise RuntimeError(f"cannot make {path}")
    return made


def textures():
    """The five pictures from tools/P202_Vehicles_WaveOne/vehicles/atlas.py, imported each time (they are rebuilt with the models)."""
    assets.make_directory(TEXS)
    kinds = {"T_VehicleTrim_D": "colour", "T_VehicleTrim_ORM": "mask", "T_VehicleInterior_D": "colour",
             "T_VehicleGrunge": "mask", "T_VehicleGlassCrack": "mask", "T_VehicleDetail": "mask"}
    out = {}
    for name, kind in kinds.items():
        task = unreal.AssetImportTask()
        task.filename = str(TEX_DIR / f"{name}.png")
        task.destination_path = TEXS
        task.destination_name = name
        task.automated = True
        task.replace_existing = True
        tools.import_asset_tasks([task])
        tex = assets.load_asset(f"{TEXS}/{name}")
        if tex is None:
            raise RuntimeError(f"{name}: not imported (python tools/P202_Vehicles_WaveOne/vehicles/atlas.py first)")
        if kind == "mask":
            tex.set_editor_property("srgb", False)
            tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_MASKS)
        else:
            tex.set_editor_property("srgb", True)
        if name.startswith("T_VehicleTrim"):
            # an atlas: no mip bleeding across cells far away is worth more than the last mips
            tex.set_editor_property("mip_gen_settings", unreal.TextureMipGenSettings.TMGS_SHARPEN4)
        assets.save_loaded_asset(tex)
        out[name] = tex
    return out


class Graph:
    def __init__(self, mat):
        self.mat, self.y = mat, 0

    def node(self, cls, x=-900, **props):
        n = lib.create_material_expression(self.mat, cls, x, self.y)
        self.y += 110
        for k, v in props.items():
            n.set_editor_property(k, v)
        return n

    def scalar(self, name, default):
        return self.node(unreal.MaterialExpressionScalarParameter, parameter_name=name, default_value=default)

    def vector(self, name, rgb):
        return self.node(unreal.MaterialExpressionVectorParameter, parameter_name=name,
                         default_value=unreal.LinearColor(*rgb, 1.0))

    def tex(self, texture, name=None):
        if name:
            return self.node(unreal.MaterialExpressionTextureObjectParameter, parameter_name=name, texture=texture)
        return self.node(unreal.MaterialExpressionTextureObject, texture=texture)

    def uv(self, index):
        return self.node(unreal.MaterialExpressionTextureCoordinate, coordinate_index=index)

    def local(self):
        if hasattr(unreal, "MaterialExpressionLocalPosition"):
            return self.node(unreal.MaterialExpressionLocalPosition)
        sub = self.node(unreal.MaterialExpressionSubtract)
        lib.connect_material_expressions(self.node(unreal.MaterialExpressionWorldPosition), "", sub, "A")
        lib.connect_material_expressions(self.node(unreal.MaterialExpressionObjectPositionWS), "", sub, "B")
        return sub

    def custom(self, code, inputs, outputs):
        pins = []
        for name, _src in inputs:
            pin = unreal.CustomInput()
            pin.set_editor_property("input_name", name)
            pins.append(pin)
        extra = []
        for name in outputs:
            out = unreal.CustomOutput()
            out.set_editor_property("output_name", name)
            out.set_editor_property("output_type", OUT3 if name in ("OutNormal",) else OUT1)
            extra.append(out)
        c = self.node(unreal.MaterialExpressionCustom, -350, inputs=pins, additional_outputs=extra, output_type=OUT3,
                      code=code)
        for name, src in inputs:
            if not lib.connect_material_expressions(src, "", c, name):
                raise RuntimeError(f"{self.mat.get_name()}: cannot wire {name}")
        return c

    def out(self, src, pin, prop):
        if not lib.connect_material_property(src, pin, prop):
            raise RuntimeError(f"{self.mat.get_name()}: cannot wire {pin or 'result'} to {prop}")

    def done(self):
        # the drivable cars (skeletal meshes, P273) draw with the same masters
        self.mat.set_editor_property("used_with_skeletal_mesh", True)
        lib.recompile_material(self.mat)
        assets.save_loaded_asset(self.mat)
        return self.mat


def paint_master(t):
    mat = fresh("M_VehiclePaint", DIR)
    mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_CLEAR_COAT)
    g = Graph(mat)
    c = g.custom(PAINT_CODE, [
        ("Trim", g.tex(t["T_VehicleTrim_D"])), ("Orm", g.tex(t["T_VehicleTrim_ORM"])),
        ("Grunge", g.tex(t["T_VehicleGrunge"])), ("Detail", g.tex(t["T_VehicleDetail"])), ("Uv0", g.uv(0)), ("Uv1", g.uv(1)),
        ("Vc", g.node(unreal.MaterialExpressionVertexColor)), ("Nrm", g.node(unreal.MaterialExpressionVertexNormalWS)),
        ("Local", g.local()), ("Colour", g.vector("Colour", (0.5, 0.45, 0.35))),
        ("Dirt", g.scalar("Dirt", 0.5)), ("Mud", g.scalar("Mud", 0.5)), ("Rust", g.scalar("Rust", 0.4)),
        ("Fade", g.scalar("Fade", 0.4)), ("Burn", g.scalar("Burn", 0.0))],
        ["OutRough", "OutMetal", "OutCoat", "OutCoatRough", "OutAo", "OutNormal"])
    # Python has no clear coat pins (CustomData0/1): everything goes through Make Material Attributes
    mat.set_editor_property("use_material_attributes", True)
    make = g.node(unreal.MaterialExpressionMakeMaterialAttributes, -100)
    for out, pin in (("", "BaseColor"), ("OutRough", "Roughness"), ("OutMetal", "Metallic"), ("OutCoat", "ClearCoat"),
                     ("OutCoatRough", "ClearCoatRoughness"), ("OutAo", "AmbientOcclusion"),
                     ("OutNormal", "Normal")):
        if not lib.connect_material_expressions(c, out, make, pin):
            raise RuntimeError(f"M_VehiclePaint: cannot wire {out or 'result'} to {pin}")
    g.out(make, "", Prop.MP_MATERIAL_ATTRIBUTES)
    return g.done()


def glass_master(t):
    mat = fresh("M_VehicleGlass", DIR)
    # alpha composite: the opacity dims what is behind, the sky's reflection stays at full strength (a plain
    # translucent material fades the reflection with the opacity, and the glass reads as a hole)
    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_ALPHA_COMPOSITE)
    mat.set_editor_property("two_sided", True)
    mat.set_editor_property("translucency_lighting_mode", unreal.TranslucencyLightingMode.TLM_SURFACE)
    g = Graph(mat)
    crack = g.node(unreal.MaterialExpressionTextureSample, texture=t["T_VehicleGlassCrack"],
                   sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_MASKS)
    sc = g.node(unreal.MaterialExpressionMultiply, const_b=0.9)
    lib.connect_material_expressions(g.uv(0), "", sc, "A")
    lib.connect_material_expressions(sc, "", crack, "UVs")
    c = g.custom(GLASS_CODE, [
        ("Grunge", g.tex(t["T_VehicleGrunge"])), ("Uv0", g.uv(0)), ("Crack", crack),
        ("Nrm", g.node(unreal.MaterialExpressionVertexNormalWS)), ("View", g.node(unreal.MaterialExpressionCameraVectorWS)),
        ("Tint", g.vector("Tint", (0.02, 0.03, 0.03))), ("Dirt", g.scalar("Dirt", 0.5)),
        ("Cracks", g.scalar("Cracks", 0.0)), ("Soot", g.scalar("Soot", 0.0))],
        ["OutOpacity", "OutRough", "OutSpec"])
    g.out(c, "", Prop.MP_BASE_COLOR)
    g.out(c, "OutOpacity", Prop.MP_OPACITY)
    g.out(c, "OutRough", Prop.MP_ROUGHNESS)
    g.out(c, "OutSpec", Prop.MP_SPECULAR)
    return g.done()


def glass_far_master():
    mat = fresh("M_VehicleGlassFar", DIR)
    g = Graph(mat)
    g.out(g.vector("Tint", (0.045, 0.055, 0.06)), "", Prop.MP_BASE_COLOR)
    g.out(g.scalar("Rough", 0.09), "", Prop.MP_ROUGHNESS)
    g.out(g.node(unreal.MaterialExpressionConstant, r=0.55), "", Prop.MP_METALLIC)
    g.out(g.node(unreal.MaterialExpressionConstant, r=0.8), "", Prop.MP_SPECULAR)
    return g.done()


def interior_master(t):
    mat = fresh("M_VehicleInterior", DIR)
    g = Graph(mat)
    c = g.custom(INTERIOR_CODE, [
        ("Cabin", g.tex(t["T_VehicleInterior_D"])), ("Grunge", g.tex(t["T_VehicleGrunge"])), ("Uv0", g.uv(0)),
        ("Uv1", g.uv(1)), ("Dirt", g.scalar("Dirt", 0.5)), ("Burn", g.scalar("Burn", 0.0))], ["OutRough"])
    g.out(c, "", Prop.MP_BASE_COLOR)
    g.out(c, "OutRough", Prop.MP_ROUGHNESS)
    return g.done()


def linear(rgb):
    return tuple(((c / 255.0 + 0.055) / 1.055) ** 2.4 if c / 255.0 > 0.04045 else c / 255.0 / 12.92 for c in rgb)


def instance(parent, name, scalars=None, vectors=None, switches=None):
    mi = fresh(name, INST, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    lib.set_material_instance_parent(mi, parent)
    for k, v in (scalars or {}).items():
        lib.set_material_instance_scalar_parameter_value(mi, k, float(v))
    for k, v in (vectors or {}).items():
        lib.set_material_instance_vector_parameter_value(mi, k, unreal.LinearColor(*v, 1.0))
    for k, v in (switches or {}).items():
        lib.set_material_instance_static_switch_parameter_value(mi, k, v)
    lib.update_material_instance(mi)
    assets.save_loaded_asset(mi)
    return mi


def settle(what):
    """Let every shader the last step queued finish compiling before the next one starts: the editor's viewport and the
    thumbnails each save renders both draw with the new materials, and on this laptop's GPU a still-compiling master under a
    busy map ended in DXGI_ERROR_DEVICE_REMOVED (P319c)."""
    t0 = time.time()
    try:
        unreal.AssetCompilingManager.get().finish_all_compilation()
    except Exception as err:   # not exposed to Python in this build: the material compile calls already block
        log(f"no compile wait ({err})")
    log(f"{what}: compiled in {time.time() - t0:.1f}s")


def load_textures():
    return {n: assets.load_asset(f"{TEXS}/{n}") for n in
            ("T_VehicleTrim_D", "T_VehicleTrim_ORM", "T_VehicleInterior_D", "T_VehicleGrunge", "T_VehicleGlassCrack",
             "T_VehicleDetail")}


def master(name):
    return assets.load_asset(f"{DIR}/{name}")


def quiet_map():
    """The cause of P319c's three (then a fourth) GPU crashes: the editor viewport keeps drawing whatever map is open, the
    seeded city's 65k primitives, and its async-compute SceneCulling_ComputeExplicitChunkBounds under UpdateAllPrimitiveSceneInfos
    got the device removed (DXGI_ERROR_DEVICE_REMOVED) once the GPU was also busy with shaders and thumbnails. The material
    jobs run on a blank map instead (ONLY_MAP=keep leaves the open one)."""
    if os.environ.get("KEEP_MAP") != "1":
        unreal.EditorLoadingAndSavingUtils.new_blank_map(False)
        log("blank map loaded for the material job")


def paint_instances(paint):
    only = [c for c in os.environ.get("ONLY", "").split(",") if c]
    for name, rgb in COLOURS.items():
        if only and name not in only:
            continue
        dust, mud, rust, fade = WEAR[name]
        instance(paint, f"MI_VehiclePaint_{name}", dict(Dirt=dust, Mud=mud, Rust=rust, Fade=fade), dict(Colour=linear(rgb)))
        instance(paint, f"MI_VehiclePaint_{name}_Burned", dict(Dirt=0.6, Mud=0.3, Rust=0.9, Fade=1.0, Burn=1.0),
                 dict(Colour=linear(rgb)))
        log(f"paint instances {name} saved")


def other_instances(glass, far, cabin):
    instance(glass, "MI_VehicleGlass", dict(Dirt=0.45))
    instance(glass, "MI_VehicleGlass_Dirty", dict(Dirt=0.9))
    instance(glass, "MI_VehicleGlass_Broken", dict(Dirt=0.6, Cracks=1.0))
    instance(glass, "MI_VehicleGlass_Burned", dict(Dirt=0.7, Cracks=0.6, Soot=0.8))
    instance(far, "MI_VehicleGlassFar")
    instance(cabin, "MI_VehicleInterior", dict(Dirt=0.5))
    instance(cabin, "MI_VehicleInterior_Burned", dict(Dirt=0.5, Burn=1.0))


def make_step(step):
    """One job per STEP (NAME=value on the live.py run line): textures | paint | glass | far | interior | paint_instances |
    other_instances. Every step saves what it made, so a crash loses one step. `all` (the old behaviour, import_vehicles) runs
    them in that order with a compile wait between."""
    quiet_map()
    assets.make_directory(DIR)
    assets.make_directory(INST)
    steps = ["textures", "paint", "glass", "far", "interior", "paint_instances", "other_instances"] if step == "all" else [step]
    for st in steps:
        t0 = time.time()
        if st == "textures":
            textures()
        elif st == "paint":
            paint_master(load_textures())
        elif st == "glass":
            glass_master(load_textures())
        elif st == "far":
            glass_far_master()
        elif st == "interior":
            interior_master(load_textures())
        elif st == "paint_instances":
            paint_instances(master("M_VehiclePaint"))
        elif st == "other_instances":
            other_instances(master("M_VehicleGlass"), master("M_VehicleGlassFar"), master("M_VehicleInterior"))
        else:
            raise RuntimeError(f"unknown STEP {st}")
        settle(st)
        log(f"step {st} done in {time.time() - t0:.1f}s")


def make_all():
    make_step("all")
    return {}


if __name__ == "__main__" or "LIVE" in globals():
    make_step(os.environ.get("STEP", "all"))
