"""Unreal editor (python): the plugin's materials into /NightGlass/Materials. With -- or the environment variable
NIGHTGLASS_TEST=<folder of .glb>, also the test meshes into /Game/NGTest (the scratch project only).

    UnrealEditor-Cmd.exe <project> -ExecCmds="py '<this file>'" -unattended -nosplash -nopause -RenderOffScreen
"""
import os
import traceback
from pathlib import Path

import unreal

tools = unreal.AssetToolsHelpers.get_asset_tools()
assets = unreal.EditorAssetLibrary
lib = unreal.MaterialEditingLibrary
HOME = "/NightGlass/Materials"
MP = unreal.MaterialProperty
CMOT = unreal.CustomMaterialOutputType


def fresh(path):
    if assets.does_asset_exist(path):
        assets.delete_asset(path)


def create(name, cls, factory):
    fresh(f"{HOME}/{name}")
    return tools.create_asset(name, HOME, cls, factory)


def node(mat, cls, x=-600, y=0, **props):
    e = lib.create_material_expression(mat, cls, x, y)
    for k, v in props.items():
        e.set_editor_property(k, v)
    return e


def custom(mat, code, inputs, out=CMOT.CMOT_FLOAT3, extra=(), x=-300, y=0, desc="ng"):
    """A Custom (HLSL) node. inputs: [(name, expression, output name)]; extra: [(name, type)] more outputs."""
    e = node(mat, unreal.MaterialExpressionCustom, x, y, code=code, output_type=out, description=desc)
    pins = []
    for name, _, _ in inputs:
        pin = unreal.CustomInput()
        pin.set_editor_property("input_name", name)
        pins.append(pin)
    e.set_editor_property("inputs", pins)
    outs = []
    for name, kind in extra:
        o = unreal.CustomOutput()
        o.set_editor_property("output_name", name)
        o.set_editor_property("output_type", kind)
        outs.append(o)
    e.set_editor_property("additional_outputs", outs)
    for name, source, pin in inputs:
        if not lib.connect_material_expressions(source, pin, e, name):
            raise RuntimeError(f"cannot connect {name}")
    return e


def scalar(mat, name, value, y):
    return node(mat, unreal.MaterialExpressionScalarParameter, -900, y, parameter_name=name, default_value=value)


def vector(mat, name, value, y):
    return node(mat, unreal.MaterialExpressionVectorParameter, -900, y, parameter_name=name,
                default_value=unreal.LinearColor(*value))


def out(expr, pin, prop):
    if not lib.connect_material_property(expr, pin, prop):
        raise RuntimeError(f"cannot connect {pin} to {prop}")


# ---------------------------------------------------------------- weather and night values shared by every glass

def collection():
    mpc = create("MPC_NightGlass", unreal.MaterialParameterCollection, unreal.MaterialParameterCollectionFactoryNew())
    params = []
    for name, value in (("Wetness", 0.0), ("Rain", 0.0), ("Dew", 0.0), ("LitShare", 0.0), ("LitStrength", 3.0)):
        p = unreal.CollectionScalarParameter()
        p.set_editor_property("parameter_name", name)
        p.set_editor_property("default_value", value)
        params.append(p)
    mpc.set_editor_property("scalar_parameters", params)
    assets.save_loaded_asset(mpc)
    return mpc


def shared(mat, mpc, name, y):
    e = node(mat, unreal.MaterialExpressionCollectionParameter, -900, y, collection=mpc)
    e.set_editor_property("parameter_name", name)
    return e


# ---------------------------------------------------------------- glass

HASH = """
struct NG {
  static float h(float2 p) { return frac(sin(dot(p, float2(127.1, 311.7))) * 43758.5453); }
  static float n(float2 p) { float2 i = floor(p), f = frac(p); f = f*f*(3-2*f);
    return lerp(lerp(h(i), h(i+float2(1,0)), f.x), lerp(h(i+float2(0,1)), h(i+float2(1,1)), f.x), f.y); }
};
"""

# World position P (cm), the surface's world normal N. Returns the normal; the other outputs feed the pins.
WINDOW = HASH + """
float3 N = normalize(Nw);
float3 T = normalize(cross(float3(0,0,1), N) + float3(1e-4,0,0));
float3 B = cross(N, T);
float2 uv = float2(dot(P, T), P.z) * 0.01;                      // metres along the wall, up
float shop = 1.0 - step(ShopTop, P.z);                          // the street floor: big flat clear panes
float2 pane = floor(float2(uv.x / PaneWidth, (P.z - 40.0) / 290.0));
// every pane sits a hair off true, and old glass ripples: the reflection breaks from pane to pane
float2 tilt = (float2(NG::h(pane), NG::h(pane + 17.3)) - 0.5) * PaneTilt * (1 - 0.7*shop);
float2 wave = (float2(NG::n(uv * 2.1), NG::n(uv * 2.1 + 31.7)) - 0.5) * Wave * (1 - 0.8*shop);
// dirt: blotches, thicker toward the foot of the storey
float blot = NG::n(uv * 1.7) * 0.6 + NG::n(uv * 7.0) * 0.4;
float foot = 1.0 - frac((P.z - 40.0) / 290.0);
float d = saturate((blot - 0.45) * 1.6 + foot * foot * 0.5) * Dirt * (1 - 0.5*shop);
// rain runs in lanes; dew fogs the pane
float lane = NG::n(float2(uv.x * 9.0, 0.0));
float drop = smoothstep(0.62, 0.88, NG::n(float2(uv.x * 40.0, uv.y * 3.0 + Time * 2.2 * lane))) * Rain;
float2 bead = float2(NG::n(uv * 90.0) - 0.5, NG::n(uv * 90.0 + 9.0) - 0.5) * (drop * 0.5 + Wetness * 0.03);
float2 o = tilt + wave + bead;
Roughness = saturate(lerp(0.015, 0.3, d) + drop * 0.08 + Dew * 0.35);
Opacity = saturate(d * 0.55 + Dew * 0.5 + drop * 0.05);          // how much of the pane is film, not glass
Colour = lerp(float3(0.01, 0.012, 0.014), float3(0.28, 0.26, 0.22), saturate(d * 2.0 + Dew));
Through = lerp(Tint, ShopTint, shop);
float on = step(NG::h(pane + 5.7), LitShare);
Glow = on * float3(1.0, 0.62, 0.3) * LitStrength * (0.45 + 0.55 * NG::h(pane + 2.1)) * (1 - shop);
Opacity = saturate(Opacity + on * 0.35);
return normalize(N + T * o.x + B * o.y);
"""


def glass_base(mat):
    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
    mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_THIN_TRANSLUCENT)
    mat.set_editor_property("translucency_lighting_mode", unreal.TranslucencyLightingMode.TLM_SURFACE_PER_PIXEL_LIGHTING)
    print("NGBUILD lighting mode", mat.get_editor_property("translucency_lighting_mode"), mat.get_editor_property("shading_model"))
    mat.set_editor_property("tangent_space_normal", False)


def connect_thin(src, thin):
    """The thin translucent output node's one input: try its names."""
    for pin in ("TransmittanceColor", "Transmittance Color", "", "Transmittance"):
        if lib.connect_material_expressions(src, "Through", thin, pin):
            print("NGBUILD thin pin", repr(pin))
            return True
    return False


def window(mpc):
    mat = create("M_NG_Window", unreal.Material, unreal.MaterialFactoryNew())
    glass_base(mat)
    P = node(mat, unreal.MaterialExpressionWorldPosition, -900, -500)
    N = node(mat, unreal.MaterialExpressionVertexNormalWS, -900, -420)
    clock = node(mat, unreal.MaterialExpressionTime, -900, -340)
    inputs = [("P", P, ""), ("Nw", N, ""), ("Time", clock, "")]
    y = -260
    for name, value in (("PaneWidth", 1.4), ("PaneTilt", 0.035), ("Wave", 0.022), ("Dirt", 0.55), ("ShopTop", 360.0)):
        inputs.append((name, scalar(mat, name, value, y), ""))
        y += 80
    for name, value in (("Tint", (0.62, 0.72, 0.72, 1)), ("ShopTint", (0.86, 0.91, 0.9, 1))):
        inputs.append((name, vector(mat, name, value, y), ""))
        y += 160
    for name in ("Wetness", "Rain", "Dew", "LitShare", "LitStrength"):
        inputs.append((name, shared(mat, mpc, name, y), ""))
        y += 80
    body = WINDOW.replace("ShopTint, shop", "ShopTint.rgb, shop").replace("lerp(Tint,", "lerp(Tint.rgb,")
    c = custom(mat, body, inputs, extra=(("Roughness", CMOT.CMOT_FLOAT1), ("Opacity", CMOT.CMOT_FLOAT1),
                                         ("Colour", CMOT.CMOT_FLOAT3), ("Through", CMOT.CMOT_FLOAT3),
                                         ("Glow", CMOT.CMOT_FLOAT3)), desc="window")
    out(c, "return", MP.MP_NORMAL)
    out(c, "Roughness", MP.MP_ROUGHNESS)
    out(c, "Opacity", MP.MP_OPACITY)
    out(c, "Colour", MP.MP_BASE_COLOR)
    out(c, "Glow", MP.MP_EMISSIVE_COLOR)
    spec = scalar(mat, "Specular", 1.0, 1000)  # 8 percent head on: a pane's two faces
    out(spec, "", MP.MP_SPECULAR)
    thin = node(mat, unreal.MaterialExpressionThinTranslucentMaterialOutput, 0, 600)
    if not connect_thin(c, thin):
        raise RuntimeError("cannot connect Through to the thin translucent output")
    finish(mat)
    return mat


LENS = """
float3 N = normalize(Nw);
float face = saturate(abs(dot(N, V)));
float edge = pow(1.0 - face, 2.0);
Colour = lerp(Coating.rgb, CoatingEdge.rgb, edge);
Through = Transmit.rgb;
return Colour;
"""


def lens(mpc):
    mat = create("M_NG_Lens", unreal.Material, unreal.MaterialFactoryNew())
    glass_base(mat)
    mat.set_editor_property("tangent_space_normal", True)
    N = node(mat, unreal.MaterialExpressionVertexNormalWS, -900, -420)
    V = node(mat, unreal.MaterialExpressionCameraVectorWS, -900, -340)
    inputs = [("Nw", N, ""), ("V", V, ""),
              ("Coating", vector(mat, "Coating", (0.12, 0.42, 0.4, 1), -200), ""),
              ("CoatingEdge", vector(mat, "CoatingEdge", (0.45, 0.16, 0.5, 1), -40), ""),
              ("Transmit", vector(mat, "Transmit", (0.5, 0.65, 0.62, 1), 120), "")]
    code = LENS.replace("Coating.rgb, CoatingEdge.rgb", "Coating.rgb, CoatingEdge.rgb")
    c = custom(mat, code, inputs, extra=(("Colour", CMOT.CMOT_FLOAT3), ("Through", CMOT.CMOT_FLOAT3)), desc="lens")
    out(c, "Colour", MP.MP_BASE_COLOR)
    out(scalar(mat, "Mirror", 0.5, 300), "", MP.MP_METALLIC)  # metallic colours the reflection: the coating
    out(scalar(mat, "Film", 0.25, 380), "", MP.MP_OPACITY)
    out(scalar(mat, "Roughness", 0.03, 460), "", MP.MP_ROUGHNESS)
    out(scalar(mat, "Specular", 1.0, 540), "", MP.MP_SPECULAR)
    thin = node(mat, unreal.MaterialExpressionThinTranslucentMaterialOutput, 0, 600)
    if not connect_thin(c, thin):
        raise RuntimeError("cannot connect Through to the thin translucent output")
    finish(mat)
    return mat


# ---------------------------------------------------------------- gun metal and the other gun slots

# The numbers are the Godot game's (game/guns/gun_materials.gd, SLOTS): metallic, roughness, the bare edge.
# Vertex colour: rgb the finish, a the wear (0.5 flat, toward 1 convex edges, toward 0 creases). UV.x: the surface
# texture (0 plain, 1 stipple, 2 checkering, 3 lines along, 4 lines across, 5 knurl).
GUN = HASH + """
float3 q = Lp * 0.01;                                            // metres, in the gun's own space
float3 tint = pow(saturate(VC), Gamma);
float speck = NG::n(q.xy * 130.0 + q.z * 71.0) - 0.5;
float worn = smoothstep(0.64, 0.9, Wear + speck * 0.12);
float grime = smoothstep(0.43, 0.2, Wear) * Grime;
if (Grain > 0.5) {                                               // wood: rings drawn out along the gun
  float ring = NG::n(float2(q.y * 90.0 + q.z * 90.0, q.x * 6.0)) * 6.0 + q.z * 60.0;
  tint *= lerp(0.72, 1.12, smoothstep(0.2, 0.8, abs(frac(ring) - 0.5) * 2.0));
}
float3 edge = Bare > 0.5 ? EdgeColour.rgb : tint * Gain;
float3 colour = lerp(tint, edge, worn) * (1.0 - grime * 0.55);
float r = lerp(Rough, EdgeRough, worn) + grime * 0.15;
// scratches and handling: the shine is not even
r = saturate(r + (NG::n(q.xz * float2(35.0, 420.0)) - 0.5) * 0.09 + (NG::n(q.xy * 18.0) - 0.5) * 0.08);
// the surface textures, as height
float code = floor(Code + 0.01);
#define RIDGE(u) smoothstep(0.08, 0.32, abs(frac(u) - 0.5))
float h = 0.0;
if (code == 1) h = NG::n(q.xz * 750.0 + q.y * 400.0);
else if (code == 2) h = min(RIDGE((q.x + q.z) * 520.0), RIDGE((q.x - q.z) * 520.0));
else if (code == 3) h = RIDGE((q.z + q.y) * 450.0);
else if (code == 4) h = RIDGE(q.x * 420.0);
else if (code == 5) h = min(RIDGE((q.x + q.y + q.z) * 700.0), RIDGE((q.x - q.y + q.z) * 700.0));
float3 N = normalize(Nw);
float3 dpx = ddx(P) * 0.01, dpy = ddy(P) * 0.01;
float3 r1 = cross(dpy, N), r2 = cross(N, dpx);
float det = dot(dpx, r1);
float3 grad = sign(det) * (ddx(h) * r1 + ddy(h) * r2) * 0.00028;
float far = saturate(1.0 - length(fwidth(q)) * 900.0);           // the pattern fades before it shimmers
float3 Nb = normalize(abs(det) * N - grad * far);
// wet: darker, glossier
colour *= lerp(1.0, 0.7, Wetness * Porous);
r = lerp(r, 0.06, Wetness * 0.75);
Colour = colour;
Metal = lerp(Metallic, EdgeMetallic, worn);
Roughness = r;
return normalize(lerp(N, Nb, 1.0));
"""

SLOTS = {
    "metal": dict(Metallic=0.9, Rough=0.34, EdgeMetallic=1.0, EdgeRough=0.2, edge=(0.62, 0.62, 0.64), Bare=1, Gain=1.0, Grime=0.45, Porous=0.0, Grain=0),
    "metal_worn": dict(Metallic=1.0, Rough=0.25, EdgeMetallic=1.0, EdgeRough=0.18, edge=(0.85, 0.84, 0.82), Bare=1, Gain=1.0, Grime=0.35, Porous=0.0, Grain=0),
    "polymer": dict(Metallic=0.0, Rough=0.55, EdgeMetallic=0.0, EdgeRough=0.45, edge=(0, 0, 0), Bare=0, Gain=1.9, Grime=0.4, Porous=0.15, Grain=0),
    "wood": dict(Metallic=0.0, Rough=0.42, EdgeMetallic=0.0, EdgeRough=0.35, edge=(0, 0, 0), Bare=0, Gain=1.45, Grime=0.45, Porous=0.8, Grain=1),
    "rubber": dict(Metallic=0.0, Rough=0.85, EdgeMetallic=0.0, EdgeRough=0.75, edge=(0, 0, 0), Bare=0, Gain=1.3, Grime=0.3, Porous=0.3, Grain=0),
}


def gun(mpc):
    mat = create("M_NG_Gun", unreal.Material, unreal.MaterialFactoryNew())
    mat.set_editor_property("tangent_space_normal", False)
    P = node(mat, unreal.MaterialExpressionWorldPosition, -900, -700)
    N = node(mat, unreal.MaterialExpressionVertexNormalWS, -900, -620)
    colour = node(mat, unreal.MaterialExpressionVertexColor, -900, -540)
    uv = node(mat, unreal.MaterialExpressionTextureCoordinate, -1100, -380)
    code = node(mat, unreal.MaterialExpressionComponentMask, -900, -380, r=True, g=False, b=False, a=False)
    lib.connect_material_expressions(uv, "", code, "")
    # position in the part's own space, so the grain does not swim when the gun moves
    local = node(mat, unreal.MaterialExpressionTransformPosition, -900, -460,
                 transform_source_type=unreal.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_WORLD,
                 transform_type=unreal.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_LOCAL)
    lib.connect_material_expressions(P, "", local, "")
    inputs = [("P", P, ""), ("Nw", N, ""), ("VC", colour, ""), ("Wear", colour, "A"), ("Code", code, ""), ("Lp", local, "")]
    y = -300
    for name in ("Metallic", "Rough", "EdgeMetallic", "EdgeRough", "Bare", "Gain", "Grime", "Porous", "Grain"):
        inputs.append((name, scalar(mat, name, float(SLOTS["metal"][name]), y), ""))
        y += 80
    inputs.append(("Gamma", scalar(mat, "Gamma", 1.35, y), ""))
    inputs.append(("EdgeColour", vector(mat, "EdgeColour", (0.62, 0.62, 0.64, 1), y + 80), ""))
    inputs.append(("Wetness", shared(mat, mpc, "Wetness", y + 240), ""))
    c = custom(mat, GUN, inputs, extra=(("Colour", CMOT.CMOT_FLOAT3), ("Metal", CMOT.CMOT_FLOAT1),
                                        ("Roughness", CMOT.CMOT_FLOAT1)), desc="gun")
    out(c, "return", MP.MP_NORMAL)
    out(c, "Colour", MP.MP_BASE_COLOR)
    out(c, "Metal", MP.MP_METALLIC)
    out(c, "Roughness", MP.MP_ROUGHNESS)
    finish(mat)
    return mat


def finish(mat):
    lib.recompile_material(mat)
    assets.save_loaded_asset(mat)


def instance(name, parent, scalars=None, vectors=None):
    inst = create(name, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    lib.set_material_instance_parent(inst, parent)
    for k, v in (scalars or {}).items():
        lib.set_material_instance_scalar_parameter_value(inst, k, float(v))
    for k, v in (vectors or {}).items():
        lib.set_material_instance_vector_parameter_value(inst, k, unreal.LinearColor(*v, 1.0))
    lib.update_material_instance(inst)
    assets.save_loaded_asset(inst)


def materials():
    mpc = collection()
    w = window(mpc)
    instance("MI_NG_Window", w)
    l = lens(mpc)
    instance("MI_NG_ScopeLens", l)
    # spectacles: nearly clear, a faint green and violet anti-reflection coating
    instance("MI_NG_Spectacle", l, {"Mirror": 0.12, "Film": 0.04, "Specular": 0.7},
             {"Coating": (0.25, 0.7, 0.45), "CoatingEdge": (0.55, 0.35, 0.8), "Transmit": (0.95, 0.97, 0.96)})
    g = gun(mpc)
    for slot, v in SLOTS.items():
        instance(f"MI_NG_{slot}", g, {k: x for k, x in v.items() if k != "edge"}, {"EdgeColour": v["edge"]})
    unreal.log("NGBUILD materials done")


def test_meshes(folder):
    """Scratch project only: the test .glb files, one mesh each, at /Game/NGTest/<stem>."""
    for glb in sorted(Path(folder).glob("*.glb")):
        stem = glb.stem
        task = unreal.AssetImportTask()
        task.filename = str(glb)
        task.destination_path = f"/Game/NGTest/_{stem}"
        task.automated = True
        task.replace_existing = True
        task.save = True
        tools.import_asset_tasks([task])
        found = [assets.load_asset(p) for p in assets.list_assets(task.destination_path, recursive=True)]
        meshes = [a for a in found if isinstance(a, unreal.StaticMesh)]
        if len(meshes) != 1:
            unreal.log_warning(f"NGBUILD {stem}: {len(meshes)} meshes")
            continue
        mesh = meshes[0]
        nanite = mesh.get_editor_property("nanite_settings")
        nanite.set_editor_property("enabled", False)
        mesh.set_editor_property("nanite_settings", nanite)
        assets.save_loaded_asset(mesh)
        slots = [str(s.get_editor_property("imported_material_slot_name")) for s in mesh.get_editor_property("static_materials")]
        assets.rename_asset(mesh.get_path_name().split(".")[0], f"/Game/NGTest/{stem}")
        box = mesh.get_bounding_box()
        unreal.log(f"NGBUILD mesh {stem}: slots {slots} min {box.min} max {box.max}")
    bulb = create("M_NG_Bulb", unreal.Material, unreal.MaterialFactoryNew())
    bulb.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    c = node(bulb, unreal.MaterialExpressionConstant3Vector, -300, 0, constant=unreal.LinearColor(18.0, 10.0, 4.0, 1.0))
    out(c, "", MP.MP_EMISSIVE_COLOR)
    finish(bulb)


try:
    materials()
    if os.environ.get("NIGHTGLASS_TEST"):
        test_meshes(os.environ["NIGHTGLASS_TEST"])
    unreal.log("NGBUILD done")
except Exception:
    unreal.log_error("NGBUILD " + traceback.format_exc())
unreal.SystemLibrary.quit_editor()
