"""Unreal editor: the lighting plugin's materials into /MALighting/Materials (generated, not in git)."""
import unreal

DIR = "/MALighting/Materials"
lib = unreal.MaterialEditingLibrary
assets = unreal.EditorAssetLibrary
Prop = unreal.MaterialProperty

# What shows in a lit window: the room behind it (unreal/Plugins/MALighting/Shaders/MAWindow.ush, F006). UV is the
# window's own 0..1, Roll.y picks the dressing, Size is the pane in cm, Hash two numbers of this window.
WINDOW = "return MAWindowRoom(UV, Roll, Size, Hash, Tint, Out, CamVec, Glow);"
INCLUDE = "/Plugin/MALighting/MAWindow.ush"


def fresh(name, blend=None, shading=None):
    path = f"{DIR}/{name}"
    if assets.does_asset_exist(path):
        assets.delete_asset(path)
    mat = unreal.AssetToolsHelpers.get_asset_tools().create_asset(name, DIR, unreal.Material, unreal.MaterialFactoryNew())
    if blend is not None:
        mat.set_editor_property("blend_mode", blend)
    if shading is not None:
        mat.set_editor_property("shading_model", shading)
    return mat


def node(mat, cls, x=-500, y=0, **props):
    n = lib.create_material_expression(mat, cls, x, y)
    for k, v in props.items():
        n.set_editor_property(k, v)
    return n


def number(mat, value, x=-500, y=0):
    return node(mat, unreal.MaterialExpressionConstant, x, y, r=value)


def colour(mat, r, g, b, x=-500, y=0):
    return node(mat, unreal.MaterialExpressionConstant3Vector, x, y, constant=unreal.LinearColor(r, g, b, 1.0))


def parameter(mat, name, value, y):
    return node(mat, unreal.MaterialExpressionScalarParameter, -700, y, parameter_name=name, default_value=value)


def custom(mat, code, inputs, output, y):
    pins = []
    for name in inputs:
        pin = unreal.CustomInput()
        pin.set_editor_property("input_name", name)
        pins.append(pin)
    n = node(mat, unreal.MaterialExpressionCustom, -300, y, code=code, output_type=output, inputs=pins)
    for name, (source, out) in inputs.items():
        lib.connect_material_expressions(source, out, n, name)
    return n


def done(mat):
    lib.recompile_material(mat)
    assets.save_loaded_asset(mat)
    return mat


def window():
    mat = fresh("M_MAWindow", unreal.BlendMode.BLEND_MASKED, unreal.MaterialShadingModel.MSM_UNLIT)
    mat.set_editor_property("two_sided", False)
    uv = node(mat, unreal.MaterialExpressionTextureCoordinate, -700, -300, coordinate_index=0)
    roll = node(mat, unreal.MaterialExpressionTextureCoordinate, -700, -200, coordinate_index=1)
    size = node(mat, unreal.MaterialExpressionTextureCoordinate, -700, -400, coordinate_index=2)
    hashes = node(mat, unreal.MaterialExpressionTextureCoordinate, -700, -500, coordinate_index=3)
    tint = node(mat, unreal.MaterialExpressionVertexColor, -700, -100)
    # VertexColor's first output is RGB only: put the strength back beside it.
    rgba = node(mat, unreal.MaterialExpressionAppendVector, -550, -100)
    lib.connect_material_expressions(tint, "", rgba, "A")
    lib.connect_material_expressions(tint, "A", rgba, "B")
    glow = parameter(mat, "Glow", 0.5, 100)
    share = parameter(mat, "LitShare", 0.3, 200)
    out = node(mat, unreal.MaterialExpressionVertexNormalWS, -700, 300)
    eye = node(mat, unreal.MaterialExpressionCameraVectorWS, -700, 400)
    names = {"UV": uv, "Roll": roll, "Size": size, "Hash": hashes, "Tint": rgba, "Out": out, "CamVec": eye, "Glow": glow}
    pins = []
    for name in names:
        pin = unreal.CustomInput()
        pin.set_editor_property("input_name", name)
        pins.append(pin)
    emit = node(mat, unreal.MaterialExpressionCustom, -300, -200, code=WINDOW, output_type=unreal.CustomMaterialOutputType.CMOT_FLOAT3,
                inputs=pins, include_file_paths=[INCLUDE])
    for name, source in names.items():
        if not lib.connect_material_expressions(source, "", emit, name):
            raise RuntimeError(f"cannot wire {name} of the window material")
    lit = custom(mat, "return Roll.x < Share ? 1.0 : 0.0;", {"Roll": (roll, ""), "Share": (share, "")},
                 unreal.CustomMaterialOutputType.CMOT_FLOAT1, 200)
    lib.connect_material_property(emit, "", Prop.MP_EMISSIVE_COLOR)
    lib.connect_material_property(lit, "", Prop.MP_OPACITY_MASK)
    return done(mat)


def lamp():
    mat = fresh("M_MALampGlass")
    lib.connect_material_property(colour(mat, 0.35, 0.33, 0.28), "", Prop.MP_BASE_COLOR)
    lib.connect_material_property(number(mat, 0.25, y=100), "", Prop.MP_ROUGHNESS)
    warm = node(mat, unreal.MaterialExpressionVectorParameter, -700, 200, parameter_name="Colour",
                default_value=unreal.LinearColor(1.0, 0.66, 0.32, 1.0))
    glow = parameter(mat, "Glow", 0.0, 300)
    strong = number(mat, 3.0, y=400)
    a = node(mat, unreal.MaterialExpressionMultiply, -350, 250)
    lib.connect_material_expressions(warm, "", a, "A")
    lib.connect_material_expressions(glow, "", a, "B")
    b = node(mat, unreal.MaterialExpressionMultiply, -200, 300)
    lib.connect_material_expressions(a, "", b, "A")
    lib.connect_material_expressions(strong, "", b, "B")
    lib.connect_material_property(b, "", Prop.MP_EMISSIVE_COLOR)
    return done(mat)


def pole():
    mat = fresh("M_MAPole")
    lib.connect_material_property(colour(mat, 0.035, 0.04, 0.045), "", Prop.MP_BASE_COLOR)
    lib.connect_material_property(number(mat, 0.45, y=100), "", Prop.MP_ROUGHNESS)
    lib.connect_material_property(number(mat, 0.7, y=200), "", Prop.MP_METALLIC)
    return done(mat)


def glass():
    """A stand-in until S092's glass: see-through, so daylight gets into the rooms."""
    mat = fresh("M_MAGlass", unreal.BlendMode.BLEND_TRANSLUCENT)
    mat.set_editor_property("translucency_lighting_mode", unreal.TranslucencyLightingMode.TLM_SURFACE_PER_PIXEL_LIGHTING)
    lib.connect_material_property(colour(mat, 0.015, 0.02, 0.025), "", Prop.MP_BASE_COLOR)
    lib.connect_material_property(number(mat, 0.04, y=100), "", Prop.MP_ROUGHNESS)
    lib.connect_material_property(number(mat, 0.9, y=200), "", Prop.MP_SPECULAR)
    edge = node(mat, unreal.MaterialExpressionFresnel, -500, 300, exponent=4.0, base_reflect_fraction=0.04)
    see = node(mat, unreal.MaterialExpressionLinearInterpolate, -250, 300)
    lib.connect_material_expressions(number(mat, 0.42, y=450), "", see, "A")
    lib.connect_material_expressions(number(mat, 0.85, y=550), "", see, "B")
    lib.connect_material_expressions(edge, "", see, "Alpha")
    lib.connect_material_property(see, "", Prop.MP_OPACITY)
    return done(mat)


def make():
    return {"window": window(), "lamp": lamp(), "pole": pole(), "glass": glass()}
