"""Unreal editor (commandlet): the Ground Water plugin's assets into /GroundWater (the plugin's Content).

    UnrealEditor-Cmd <proj> -run=pythonscript -script=<this file> -AllowCommandletRendering

The parameter collection, the two render targets the C++ writes, the material function MF_GroundWater any ground
material can end with, and the road and pavement materials made with it. Safe to run again: it starts over.
"""
import unreal

BASE = "/GroundWater"
INCLUDE = "/Plugin/GroundWater/GroundWater.ush"

tools = unreal.AssetToolsHelpers.get_asset_tools()
assets = unreal.EditorAssetLibrary
lib = unreal.MaterialEditingLibrary

OUT1 = unreal.CustomMaterialOutputType.CMOT_FLOAT1
OUT3 = unreal.CustomMaterialOutputType.CMOT_FLOAT3


def make(name, cls, factory):
    asset = tools.create_asset(name, BASE, cls, factory)
    if not asset:
        raise RuntimeError(f"could not make {BASE}/{name}")
    return asset


def collection():
    mpc = make("MPC_GroundWater", unreal.MaterialParameterCollection, unreal.MaterialParameterCollectionFactoryNew())
    scalars = []
    for name in ("Enabled", "BaseZ", "Rain", "Time"):
        p = unreal.CollectionScalarParameter()
        p.set_editor_property("parameter_name", name)
        p.set_editor_property("default_value", 0.0)
        scalars.append(p)
    vectors = []
    for name in ["MapRect"] + [f"Splash{i}" for i in range(8)]:
        p = unreal.CollectionVectorParameter()
        p.set_editor_property("parameter_name", name)
        p.set_editor_property("default_value", unreal.LinearColor(0.0, 0.0, -100.0, 0.0))
        vectors.append(p)
    mpc.set_editor_property("scalar_parameters", scalars)
    mpc.set_editor_property("vector_parameters", vectors)
    assets.save_loaded_asset(mpc)
    return mpc


def target(name, fmt):
    rt = make(name, unreal.TextureRenderTarget2D, unreal.TextureRenderTargetFactoryNew())
    rt.set_editor_property("render_target_format", fmt)
    rt.set_editor_property("size_x", 240)
    rt.set_editor_property("size_y", 960)
    rt.set_editor_property("address_x", unreal.TextureAddress.TA_CLAMP)
    rt.set_editor_property("address_y", unreal.TextureAddress.TA_CLAMP)
    rt.set_editor_property("clear_color", unreal.LinearColor(0.0, 0.0, 0.0, 0.0))
    assets.save_loaded_asset(rt)
    return rt


class Graph:
    """Nodes in a material or a material function."""

    def __init__(self, owner):
        self.owner = owner
        self.function = isinstance(owner, unreal.MaterialFunction)
        self.y = 0

    def node(self, cls, x=-900, **props):
        create = lib.create_material_expression_in_function if self.function else lib.create_material_expression
        n = create(self.owner, cls, x, self.y)
        self.y += 110
        for k, v in props.items():
            n.set_editor_property(k, v)
        return n

    def wire(self, src, dst, pin, out=""):
        if not lib.connect_material_expressions(src, out, dst, pin):
            raise RuntimeError(f"cannot wire {src.get_name()}.{out} to {dst.get_name()}.{pin}")

    def custom(self, code, inputs, main, extra, x=-350):
        """inputs: [(name, node)] or [(name, node, output pin)]; main: output type; extra: [(name, type)]."""
        pins = []
        for item in inputs:
            pin = unreal.CustomInput()
            pin.set_editor_property("input_name", item[0])
            pins.append(pin)
        outs = []
        for name, kind in extra:
            out = unreal.CustomOutput()
            out.set_editor_property("output_name", name)
            out.set_editor_property("output_type", kind)
            outs.append(out)
        n = self.node(unreal.MaterialExpressionCustom, x)
        n.set_editor_property("inputs", pins)
        n.set_editor_property("additional_outputs", outs)
        n.set_editor_property("output_type", main)
        n.set_editor_property("include_file_paths", [INCLUDE])
        n.set_editor_property("code", code)
        for item in inputs:
            self.wire(item[1], n, item[0], item[2] if len(item) > 2 else "")
        return n

    def param(self, mpc, name):
        return self.node(unreal.MaterialExpressionCollectionParameter, collection=mpc, parameter_name=name)

    def texture(self, rt):
        return self.node(unreal.MaterialExpressionTextureObject, texture=rt,
                         sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)


def function(mpc, water, ground):
    """MF_GroundWater: a dry surface in, the same surface with the water on it out. World-space normals."""
    mf = make("MF_GroundWater", unreal.MaterialFunction, unreal.MaterialFunctionFactoryNew())
    g = Graph(mf)
    kinds = unreal.FunctionInputType
    pins = []
    for i, (name, kind, preview) in enumerate((
            ("BaseColor", kinds.FUNCTION_INPUT_VECTOR3, (0.2, 0.2, 0.2, 0)),
            ("Roughness", kinds.FUNCTION_INPUT_SCALAR, (0.85, 0, 0, 0)),
            ("Normal", kinds.FUNCTION_INPUT_VECTOR3, (0, 0, 1, 0)),
            ("Porosity", kinds.FUNCTION_INPUT_SCALAR, (0.7, 0, 0, 0)))):
        pins.append((name, g.node(unreal.MaterialExpressionFunctionInput, -1300, input_name=name, input_type=kind,
                                  sort_priority=i)))
    inputs = [("Water", g.texture(water)), ("Ground", g.texture(ground)),
              ("Position", g.node(unreal.MaterialExpressionWorldPosition)),
              ("Face", g.node(unreal.MaterialExpressionVertexNormalWS))]
    names = ["MapRect", "Enabled", "BaseZ", "Rain", "Time"] + [f"Splash{i}" for i in range(8)]
    inputs += [(n, g.param(mpc, n)) for n in names]
    inputs += pins
    code = """float4 Splashes[8] = { Splash0, Splash1, Splash2, Splash3, Splash4, Splash5, Splash6, Splash7 };
float3 Albedo = BaseColor;
float Rough = Roughness;
float3 N = normalize(Normal);
float Spec;
GroundWaterApply(Water, WaterSampler, Ground, GroundSampler, Position, normalize(Face), MapRect, Enabled, BaseZ,
	Rain, Time, Splashes, Porosity, Albedo, Rough, N, Spec);
OutRoughness = Rough;
OutNormal = N;
OutSpecular = Spec;
return Albedo;"""
    wet = g.custom(code, inputs, OUT3, [("OutRoughness", OUT1), ("OutNormal", OUT3), ("OutSpecular", OUT1)])
    for i, (name, out) in enumerate((("BaseColor", ""), ("Roughness", "OutRoughness"),
                                     ("Normal", "OutNormal"), ("Specular", "OutSpecular"))):
        end = g.node(unreal.MaterialExpressionFunctionOutput, 100, output_name=name, sort_priority=i)
        g.wire(wet, end, "", out)
    lib.update_material_function(mf)
    assets.save_loaded_asset(mf)
    return mf


def ground_material(mpc, ground, mf):
    mat = make("M_WetGround", unreal.Material, unreal.MaterialFactoryNew())
    mat.set_editor_property("tangent_space_normal", False)
    mat.set_editor_property("two_sided", True)
    g = Graph(mat)
    kind = g.node(unreal.MaterialExpressionScalarParameter, parameter_name="Kind", default_value=0.0)
    code = """float3 Albedo, N;
float Rough, Pore, Metal;
GroundSurface(Ground, GroundSampler, Position, normalize(Face), MapRect, Enabled, Kind, Albedo, Rough, N, Pore, Metal);
OutRoughness = Rough;
OutNormal = N;
OutPorosity = Pore;
OutMetal = Metal;
return Albedo;"""
    dry = g.custom(code, [("Ground", g.texture(ground)), ("Position", g.node(unreal.MaterialExpressionWorldPosition)),
                          ("Face", g.node(unreal.MaterialExpressionVertexNormalWS)),
                          ("MapRect", g.param(mpc, "MapRect")), ("Enabled", g.param(mpc, "Enabled")), ("Kind", kind)],
                   OUT3, [("OutRoughness", OUT1), ("OutNormal", OUT3), ("OutPorosity", OUT1), ("OutMetal", OUT1)], -700)
    call = g.node(unreal.MaterialExpressionMaterialFunctionCall, -250)
    call.set_material_function(mf)
    g.wire(dry, call, "BaseColor")
    g.wire(dry, call, "Roughness", "OutRoughness")
    g.wire(dry, call, "Normal", "OutNormal")
    g.wire(dry, call, "Porosity", "OutPorosity")
    props = unreal.MaterialProperty
    for out, prop in (("BaseColor", props.MP_BASE_COLOR), ("Roughness", props.MP_ROUGHNESS),
                      ("Normal", props.MP_NORMAL), ("Specular", props.MP_SPECULAR)):
        if not lib.connect_material_property(call, out, prop):
            raise RuntimeError(f"cannot wire {out}")
    if not lib.connect_material_property(dry, "OutMetal", props.MP_METALLIC):
        raise RuntimeError("cannot wire metal")
    lib.recompile_material(mat)
    assets.save_loaded_asset(mat)
    return mat


def instance(name, parent, kind):
    mi = make(name, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    lib.set_material_instance_parent(mi, parent)
    lib.set_material_instance_scalar_parameter_value(mi, "Kind", kind)
    assets.save_loaded_asset(mi)


def main():
    for name in ("MI_WetRoad", "MI_WetPavement", "M_WetGround", "MF_GroundWater", "MPC_GroundWater",
                 "RT_Water", "RT_Ground"):
        if assets.does_asset_exist(f"{BASE}/{name}"):
            assets.delete_asset(f"{BASE}/{name}")
    mpc = collection()
    water = target("RT_Water", unreal.TextureRenderTargetFormat.RTF_RGBA8)
    ground = target("RT_Ground", unreal.TextureRenderTargetFormat.RTF_RGBA16F)
    mf = function(mpc, water, ground)
    mat = ground_material(mpc, ground, mf)
    instance("MI_WetRoad", mat, 0.0)
    instance("MI_WetPavement", mat, 1.0)
    unreal.log("GW assets built")


main()
