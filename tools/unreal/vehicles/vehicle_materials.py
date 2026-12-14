"""The vehicles' materials (P202a), into /Game/Authored/Environment/Vehicles (unreal/Content/Authored/Environment/Vehicles):

  T_VehicleTrim_D / _ORM (2048 atlas on UV1: trim cells, liveries; ORM alpha = where the paint colour shows),
  T_VehicleInterior_D (512, UV1), T_VehicleGrunge (UV0 metres: R dust, G mud, B rust, A peel), T_VehicleGlassCrack
  M_VehiclePaint     Clear Coat, opaque; Colour, Dirt, Mud, Rust, Fade, Burn. Draws paint and trim (LOD1 has both in one
                     slot); COLOR_0 R = rust weight (arches, sills), G = occlusion. Plain pixel shader, SM5 with Lumen off
  M_VehicleGlass     translucent, two-sided, Fresnel, dust; static switch bBroken (cracks and film from T_VehicleGlassCrack)
  M_VehicleGlassFar  opaque dark reflective (LOD1)
  M_VehicleInterior  the cabin atlas, Burn
  Instances (Instances/): MI_VehiclePaint_<colour> for the six civilian colours, Taxi, Police; _Burned of each state;
  MI_VehicleGlass, MI_VehicleGlass_Broken, MI_VehicleInterior, MI_VehicleInterior_Burned.

Run in the open editor: python tools/unreal/live.py run tools/unreal/vehicles/vehicle_materials.py
import_vehicles.py calls make_all() itself when the materials are not there."""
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
    "Grey": (122, 124, 124), "DullOlive": (98, 100, 66), "Taxi": (226, 170, 26), "Police": (16, 17, 20),
    "White": (226, 226, 220), "Khaki": (150, 136, 96),   # P202b: the cargo van, the 4x4
}
# per colour: dust, mud, rust, fade (an abandoned town: none of them is clean)
WEAR = {"Black": (0.35, 0.40, 0.25, 0.40), "OffWhite": (0.30, 0.45, 0.30, 0.25), "Beige": (0.30, 0.40, 0.30, 0.30),
        "FadedBrown": (0.30, 0.40, 0.40, 0.55), "Grey": (0.30, 0.45, 0.30, 0.35), "DullOlive": (0.30, 0.45, 0.35, 0.45),
        "Taxi": (0.28, 0.40, 0.25, 0.35), "Police": (0.28, 0.40, 0.22, 0.30),
        "White": (0.32, 0.45, 0.30, 0.25), "Khaki": (0.32, 0.55, 0.35, 0.40)}

PAINT_CODE = r"""
float4 trim = Texture2DSample(Trim, TrimSampler, Uv1);
float4 orm = Texture2DSample(Orm, OrmSampler, Uv1);
float4 g = Texture2DSample(Grunge, GrungeSampler, Uv0 * 0.55);
float4 g2 = Texture2DSample(Grunge, GrungeSampler, Uv0 * 0.17 + 0.37);
float paintMask = saturate(orm.a);
float up = saturate(Nrm.z);
float side = 1.0 - up;
float height = Local.z;                      // cm above the ground
// paint: the instance colour under the livery, faded by the sun from above
float3 paint = lerp(Colour.rgb, trim.rgb, trim.a);
float lum = dot(paint, float3(0.3, 0.59, 0.11));
float fade = Fade * (0.35 + 0.65 * up) * (0.6 + 0.4 * g2.a);
paint = lerp(paint, lerp(float3(lum, lum, lum), float3(0.62, 0.60, 0.56), 0.35), fade * 0.7);
float3 base = lerp(trim.rgb, paint, paintMask);
float rough = lerp(orm.g, 0.30 + 0.12 * g.a + 0.18 * fade, paintMask);
float metal = orm.b * (1.0 - paintMask);
float ao = orm.r * lerp(0.35, 1.0, Vc.g);
// rust: edges and arches (COLOR_0 R) broken up by the grunge, on paint and bare steel
float rust = saturate((Vc.r * 0.9 + g.b * 0.7 + g2.b * 0.3 - 1.15 + Rust * 0.9) * 3.0);
rust *= lerp(0.35, 1.0, paintMask);
float3 rustCol = lerp(float3(0.20, 0.07, 0.025), float3(0.42, 0.17, 0.05), g.b);
// paint flaked off on the panels' faces (peel), showing primer
float peel = saturate((g.a - 1.0 + Fade * 0.45) * 5.0) * paintMask;
base = lerp(base, float3(0.36, 0.36, 0.34), peel);
// mud from below, dust from above
float low = saturate(1.0 - height / 70.0);
float mud = saturate((g.g * 0.9 + low * 1.1 - 1.15 + Mud * 0.8) * 2.5) * side;
float dust = saturate((g.r * 0.8 + up * 0.6 + g2.r * 0.3 - 1.0 + Dirt * 0.9) * 1.6);
base = lerp(base, rustCol, rust);
base = lerp(base, float3(0.30, 0.26, 0.21), dust * 0.75);
base = lerp(base, float3(0.13, 0.10, 0.07), mud);
rough = lerp(rough, 0.85, saturate(rust + dust * 0.8 + mud));
metal *= 1.0 - saturate(rust + dust + mud);
// burn: soot black, grey ash on the tops, rust-orange patches where the paint burnt off
float b = saturate(Burn);
float ash = saturate(g.r * 1.2 + up * 0.5 - 0.9);
float3 charCol = lerp(float3(0.025, 0.022, 0.02), float3(0.16, 0.15, 0.14), ash);
charCol = lerp(charCol, float3(0.20, 0.08, 0.03), saturate((g.b + g2.a * 0.5 - 1.2) * 3.0));
float burnMask = saturate(b * 2.0 - g2.g * 0.3);
base = lerp(base, charCol, burnMask);
rough = lerp(rough, 0.92, burnMask);
metal *= 1.0 - burnMask;
float coat = paintMask * (1.0 - saturate(rust + dust * 0.9 + mud + peel + burnMask)) * (1.0 - fade * 0.5);
OutRough = rough;
OutMetal = metal;
OutCoat = coat;
OutCoatRough = 0.04 + 0.10 * fade + 0.05 * g.a;  // orange peel: the clear coat never quite a mirror
OutAo = ao;
return base;"""

GLASS_CODE = r"""
float4 g = Texture2DSample(Grunge, GrungeSampler, Uv0 * 0.55);
float f = pow(1.0 - saturate(abs(dot(normalize(Nrm), normalize(View)))), 3.0);
float dust = saturate((g.r * 0.9 - 0.55 + Dirt * 0.7) * 1.8);
float crack = saturate(Crack.r * 1.5 + Crack.g * 0.5);
OutOpacity = saturate(0.32 + 0.55 * f + dust * 0.5 + crack * 0.6);
OutRough = lerp(0.04, 0.6, saturate(dust + crack));
return lerp(lerp(Tint.rgb, float3(0.36, 0.32, 0.26), dust), float3(0.75, 0.76, 0.74), crack);"""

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
    """The five pictures from tools/vehicles/atlas.py, imported each time (they are rebuilt with the models)."""
    assets.make_directory(TEXS)
    kinds = {"T_VehicleTrim_D": "colour", "T_VehicleTrim_ORM": "mask", "T_VehicleInterior_D": "colour",
             "T_VehicleGrunge": "mask", "T_VehicleGlassCrack": "mask"}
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
            raise RuntimeError(f"{name}: not imported (python tools/vehicles/atlas.py first)")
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
            out.set_editor_property("output_type", OUT1)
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
        lib.recompile_material(self.mat)
        assets.save_loaded_asset(self.mat)
        return self.mat


def paint_master(t):
    mat = fresh("M_VehiclePaint", DIR)
    mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_CLEAR_COAT)
    g = Graph(mat)
    c = g.custom(PAINT_CODE, [
        ("Trim", g.tex(t["T_VehicleTrim_D"])), ("Orm", g.tex(t["T_VehicleTrim_ORM"])),
        ("Grunge", g.tex(t["T_VehicleGrunge"])), ("Uv0", g.uv(0)), ("Uv1", g.uv(1)),
        ("Vc", g.node(unreal.MaterialExpressionVertexColor)), ("Nrm", g.node(unreal.MaterialExpressionVertexNormalWS)),
        ("Local", g.local()), ("Colour", g.vector("Colour", (0.5, 0.45, 0.35))),
        ("Dirt", g.scalar("Dirt", 0.5)), ("Mud", g.scalar("Mud", 0.5)), ("Rust", g.scalar("Rust", 0.4)),
        ("Fade", g.scalar("Fade", 0.4)), ("Burn", g.scalar("Burn", 0.0))],
        ["OutRough", "OutMetal", "OutCoat", "OutCoatRough", "OutAo"])
    # Python has no clear coat pins (CustomData0/1): everything goes through Make Material Attributes
    mat.set_editor_property("use_material_attributes", True)
    make = g.node(unreal.MaterialExpressionMakeMaterialAttributes, -100)
    for out, pin in (("", "BaseColor"), ("OutRough", "Roughness"), ("OutMetal", "Metallic"), ("OutCoat", "ClearCoat"),
                     ("OutCoatRough", "ClearCoatRoughness"), ("OutAo", "AmbientOcclusion")):
        if not lib.connect_material_expressions(c, out, make, pin):
            raise RuntimeError(f"M_VehiclePaint: cannot wire {out or 'result'} to {pin}")
    g.out(make, "", Prop.MP_MATERIAL_ATTRIBUTES)
    return g.done()


def glass_master(t):
    mat = fresh("M_VehicleGlass", DIR)
    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
    mat.set_editor_property("two_sided", True)
    mat.set_editor_property("translucency_lighting_mode", unreal.TranslucencyLightingMode.TLM_SURFACE)
    g = Graph(mat)
    switch = g.node(unreal.MaterialExpressionStaticSwitchParameter, parameter_name="bBroken", default_value=False)
    crack = g.node(unreal.MaterialExpressionTextureSample, texture=t["T_VehicleGlassCrack"],
                   sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_MASKS)
    sc = g.node(unreal.MaterialExpressionMultiply, const_b=0.9)
    lib.connect_material_expressions(g.uv(0), "", sc, "A")
    lib.connect_material_expressions(sc, "", crack, "UVs")
    zero = g.node(unreal.MaterialExpressionConstant4Vector, constant=unreal.LinearColor(0, 0, 0, 0))
    lib.connect_material_expressions(crack, "", switch, "True")
    lib.connect_material_expressions(zero, "", switch, "False")
    c = g.custom(GLASS_CODE, [
        ("Grunge", g.tex(t["T_VehicleGrunge"])), ("Uv0", g.uv(0)), ("Crack", switch),
        ("Nrm", g.node(unreal.MaterialExpressionVertexNormalWS)), ("View", g.node(unreal.MaterialExpressionCameraVectorWS)),
        ("Tint", g.vector("Tint", (0.025, 0.035, 0.03))), ("Dirt", g.scalar("Dirt", 0.5))],
        ["OutOpacity", "OutRough"])
    g.out(c, "", Prop.MP_BASE_COLOR)
    g.out(c, "OutOpacity", Prop.MP_OPACITY)
    g.out(c, "OutRough", Prop.MP_ROUGHNESS)
    g.out(g.node(unreal.MaterialExpressionConstant, r=0.9), "", Prop.MP_SPECULAR)
    return g.done()


def glass_far_master():
    mat = fresh("M_VehicleGlassFar", DIR)
    g = Graph(mat)
    g.out(g.vector("Tint", (0.02, 0.025, 0.025)), "", Prop.MP_BASE_COLOR)
    g.out(g.scalar("Rough", 0.12), "", Prop.MP_ROUGHNESS)
    g.out(g.node(unreal.MaterialExpressionConstant, r=1.0), "", Prop.MP_SPECULAR)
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


def make_all():
    assets.make_directory(DIR)
    assets.make_directory(INST)
    t = textures()
    paint, glass, far, cabin = paint_master(t), glass_master(t), glass_far_master(), interior_master(t)
    made = {}
    for name, rgb in COLOURS.items():
        dust, mud, rust, fade = WEAR[name]
        made[f"Paint_{name}"] = instance(paint, f"MI_VehiclePaint_{name}", dict(Dirt=dust, Mud=mud, Rust=rust, Fade=fade),
                                         dict(Colour=linear(rgb)))
        made[f"Paint_{name}_Burned"] = instance(paint, f"MI_VehiclePaint_{name}_Burned",
                                                dict(Dirt=0.6, Mud=0.3, Rust=0.9, Fade=1.0, Burn=1.0), dict(Colour=linear(rgb)))
    made["Glass"] = instance(glass, "MI_VehicleGlass", dict(Dirt=0.5))
    made["Glass_Broken"] = instance(glass, "MI_VehicleGlass_Broken", dict(Dirt=0.6), switches=dict(bBroken=True))
    made["GlassFar"] = instance(far, "MI_VehicleGlassFar")
    made["Interior"] = instance(cabin, "MI_VehicleInterior", dict(Dirt=0.5))
    made["Interior_Burned"] = instance(cabin, "MI_VehicleInterior_Burned", dict(Dirt=0.5, Burn=1.0))
    log(f"materials: 4 masters, {len(made)} instances in {DIR}")
    return made


if __name__ == "__main__" or "LIVE" in globals():
    make_all()
