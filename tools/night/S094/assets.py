"""Unreal editor (commandlet): the Night Rain plugin's assets, rebuilt from nothing into /NightRain/.

    UnrealEditor-Cmd <project> -run=pythonscript -script=<this>

MPC_Weather (what other effects read), RT_RainCover (the top-down height map), MF_RainWetness, and the
materials. All motion is in the vertex shaders: the game only moves the box around the camera.
"""
import unreal

DIR = "/NightRain"
tools = unreal.AssetToolsHelpers.get_asset_tools()
assets = unreal.EditorAssetLibrary
lib = unreal.MaterialEditingLibrary


def fresh(name, cls, factory):
    path = f"{DIR}/{name}"
    if assets.does_asset_exist(path):
        # Not delete-and-create: in an editor window create_asset asks "Overwrite Existing Object?" and waits for a click.
        # Reuse the asset instead, emptied; every property is set again by the caller.
        old = assets.load_asset(path)
        if old is not None and old.get_class() == cls.static_class():
            if cls == unreal.Material:
                lib.delete_all_material_expressions(old)
            elif cls == unreal.MaterialFunction:
                lib.delete_all_material_expressions_in_function(old)
            return old
        assets.delete_asset(path)
    made = tools.create_asset(name, DIR, cls, factory)
    if not made:
        raise RuntimeError(f"could not make {path}")
    return made


def save(asset):
    if not assets.save_loaded_asset(asset, False):
        raise RuntimeError(f"could not save {asset.get_name()}")


# --- what the others read -----------------------------------------------------------------------------
SCALARS = {"Rain": 0.0, "Wetness": 0.0, "Flash": 0.0, "Drip": 0.0, "CoverTop": 12000.0}
VECTORS = {"Wind": (110.0, 45.0, 0.0, 0.0), "CoverRect": (-6400.0, -6400.0, 1.0 / 12800, 1.0 / 12800),
           "StrikeDirection": (1.0, 0.0, 0.4, 0.0)}


def collection():
    mpc = fresh("MPC_Weather", unreal.MaterialParameterCollection, unreal.MaterialParameterCollectionFactoryNew())
    scalars = []
    for name, value in SCALARS.items():
        p = unreal.CollectionScalarParameter()
        p.set_editor_property("parameter_name", name)
        p.set_editor_property("default_value", value)
        scalars.append(p)
    vectors = []
    for name, value in VECTORS.items():
        p = unreal.CollectionVectorParameter()
        p.set_editor_property("parameter_name", name)
        p.set_editor_property("default_value", unreal.LinearColor(*value))
        vectors.append(p)
    mpc.set_editor_property("scalar_parameters", scalars)
    mpc.set_editor_property("vector_parameters", vectors)
    save(mpc)
    return mpc


def cover_target():
    rt = fresh("RT_RainCover", unreal.TextureRenderTarget2D, unreal.TextureRenderTargetFactoryNew())
    rt.set_editor_property("render_target_format", unreal.TextureRenderTargetFormat.RTF_RGBA32F)
    rt.set_editor_property("size_x", 256)
    rt.set_editor_property("size_y", 256)
    rt.set_editor_property("clear_color", unreal.LinearColor(100000.0, 0, 0, 0))
    rt.set_editor_property("address_x", unreal.TextureAddress.TA_CLAMP)
    rt.set_editor_property("address_y", unreal.TextureAddress.TA_CLAMP)
    rt.set_editor_property("filter", unreal.TextureFilter.TF_NEAREST)
    save(rt)
    return rt


# --- graph helpers --------------------------------------------------------------------------------------
class Graph:
    """Nodes of one material or material function."""

    def __init__(self, owner, mpc, function=False):
        self.owner, self.mpc, self.function, self.y = owner, mpc, function, 0

    def node(self, cls, x=-900, **properties):
        self.y += 90
        if self.function:
            n = lib.create_material_expression_in_function(self.owner, cls, x, self.y)
        else:
            n = lib.create_material_expression(self.owner, cls, x, self.y)
        for key, value in properties.items():
            n.set_editor_property(key, value)
        return n

    def link(self, a, b, pin, out=""):
        if not lib.connect_material_expressions(a, out, b, pin):
            raise RuntimeError(f"{self.owner.get_name()}: cannot connect {a.get_name()}.{out} -> {b.get_name()}.{pin}")

    def param(self, name):
        n = self.node(unreal.MaterialExpressionCollectionParameter, -1100)
        n.set_editor_property("collection", self.mpc)
        n.set_editor_property("parameter_name", name)
        return n

    def scalar(self, name, value):
        return self.node(unreal.MaterialExpressionScalarParameter, -1100, parameter_name=name, default_value=value)

    def custom(self, code, inputs, kind=unreal.CustomMaterialOutputType.CMOT_FLOAT3, extra=(), x=-500, title="Custom"):
        """inputs: [(pin, node or (node, output))]; extra: [(name, type)] further outputs."""
        n = self.node(unreal.MaterialExpressionCustom, x)
        pins = []
        for pin, _ in inputs:
            i = unreal.CustomInput()
            i.set_editor_property("input_name", pin)
            pins.append(i)
        outs = []
        for name, type_ in extra:
            o = unreal.CustomOutput()
            o.set_editor_property("output_name", name)
            o.set_editor_property("output_type", type_)
            outs.append(o)
        n.set_editor_property("inputs", pins)
        n.set_editor_property("additional_outputs", outs)
        n.set_editor_property("output_type", kind)
        n.set_editor_property("code", code)
        n.set_editor_property("description", title)
        for pin, source in inputs:
            node, out = source if isinstance(source, tuple) else (source, "")
            self.link(node, n, pin, out)
        return n

    def data(self, count):
        return [self.node(unreal.MaterialExpressionPerInstanceCustomData, -1300, data_index=i, const_default_value=0.5)
                for i in range(count)]


FLOAT1 = unreal.CustomMaterialOutputType.CMOT_FLOAT1
FLOAT3 = unreal.CustomMaterialOutputType.CMOT_FLOAT3
FLOAT4 = unreal.CustomMaterialOutputType.CMOT_FLOAT4


def particle_material(name, mpc, lit=True):
    mat = fresh(name, unreal.Material, unreal.MaterialFactoryNew())
    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
    mat.set_editor_property("two_sided", True)
    mat.set_editor_property("used_with_instanced_static_meshes", True)
    if lit:   # lit by lamps and the flash, through the translucency lighting volume
        mat.set_editor_property("translucency_lighting_mode",
                                unreal.TranslucencyLightingMode.TLM_VOLUMETRIC_NON_DIRECTIONAL)
    else:
        mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    return mat


def common(g, rt):
    """The inputs every moving particle shares."""
    return {
        "WorldPos": g.node(unreal.MaterialExpressionWorldPosition, -1100,
                           world_position_shader_offset=unreal.WorldPositionIncludedOffsets.WPT_EXCLUDE_ALL_SHADER_OFFSETS),
        "CamPos": g.node(unreal.MaterialExpressionCameraPositionWS, -1100),
        "UV": g.node(unreal.MaterialExpressionTextureCoordinate, -1100),
        "Time": g.node(unreal.MaterialExpressionTime, -1100),
        "Rect": g.param("CoverRect"),
        "CoverTop": g.param("CoverTop"),
        "Cover": g.node(unreal.MaterialExpressionTextureObjectParameter, -1100, parameter_name="Cover", texture=rt,
                        sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR),
    }


def finish(g, vertex, lit, colour, glow, alpha_code, alpha_inputs):
    """vertex: the custom node whose first output is the position offset and 'Carry' (float4) goes to the pixels."""
    mat = g.owner
    if not lib.connect_material_property(vertex, "return", unreal.MaterialProperty.MP_WORLD_POSITION_OFFSET):
        raise RuntimeError(f"{mat.get_name()}: no WPO")
    interp = g.node(unreal.MaterialExpressionVertexInterpolator, -300)
    g.link(vertex, interp, "", "Carry")
    uv = g.node(unreal.MaterialExpressionTextureCoordinate, -500)
    alpha = g.custom(alpha_code, [("UV", uv), ("Carry", interp)] + alpha_inputs, FLOAT1, x=-200, title="Shape")
    lib.connect_material_property(alpha, "", unreal.MaterialProperty.MP_OPACITY)
    base = g.node(unreal.MaterialExpressionConstant3Vector, -300, constant=unreal.LinearColor(*colour, 1.0))
    if lit:
        lib.connect_material_property(base, "", unreal.MaterialProperty.MP_BASE_COLOR)
    flash = g.param("Flash")
    # A little light of its own, so rain reads against the dark; the flash whitens it.
    own = g.custom("return float3(0.62, 0.70, 0.85) * (Glow + Flash * 1.6);",
                   [("Glow", g.scalar("Glow", glow)), ("Flash", flash)], FLOAT3, x=-200, title="Own light")
    lib.connect_material_property(own, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    lib.recompile_material(mat)
    save(mat)


STREAK_VS = """
// One drop: falls with the wind, wraps in a box around the camera, and is not there under a roof.
float3 Box = float3(BoxSize, BoxSize, BoxHigh);
float3 Vel = float3(Wind.xy * (0.8 + 0.4 * S2), -Speed * (0.85 + 0.3 * S3));
float3 Seed = float3(S0, S1, S2);
float3 Travel = frac(Time * Vel / Box);
float3 Rel = frac(Seed + Travel - CamPos / Box + 0.5) - 0.5;
float3 C = CamPos + Rel * Box;
float3 Axis = normalize(Vel);
float3 ToCam = normalize(CamPos - C);
float3 Side = normalize(cross(Axis, ToCam));
float Len = Length * (0.7 + 0.6 * S3);
float2 At = (C.xy - Rect.xy) * Rect.zw;
float Top = -1000000.0;
if (all(At > 0.0) && all(At < 1.0))
{
    Top = CoverTop - Texture2DSampleLevel(Cover, CoverSampler, At, 0).r;
}
float Dist = distance(CamPos, C);
float Seen = step(frac(S3 * 7.31 + S0 * 3.17), Rain);
Seen *= step(Top + Len * 0.5, C.z);
// Fade at the box's walls and right in front of the eye.
float Fade = saturate((0.5 - max(abs(Rel.x), abs(Rel.y))) * 6.0) * saturate((Dist - Near) / Near);
Carry = float4(Fade * Seen, S1, 0, 0);
float Wide = max(Width, Dist * 0.00075);   // never thinner than about a pixel
Carry.z = Width / Wide;
float3 Target = C;
if (Seen * Fade > 0.0)
{
    Target += Side * (UV.x - 0.5) * Wide + Axis * (UV.y - 0.5) * Len;
}
return Target - WorldPos;
"""

STREAK_PS = """
float Across = saturate(1.0 - abs(UV.x * 2.0 - 1.0));
float Along = saturate(sin(UV.y * 3.14159));
return Across * Along * Carry.x * (0.6 + 0.4 * Carry.y) * lerp(0.6, 1.0, Carry.z) * Opacity;
"""


def streaks(mpc, rt):
    mat = particle_material("M_RainStreak", mpc)
    g = Graph(mat, mpc)
    c = common(g, rt)
    s = g.data(4)
    inputs = [(k, v) for k, v in c.items()] + [(f"S{i}", s[i]) for i in range(4)] + [
        ("Wind", g.param("Wind")), ("Rain", g.param("Rain")),
        ("BoxSize", g.scalar("Box", 1800.0)), ("BoxHigh", g.scalar("BoxHeight", 1100.0)),
        ("Speed", g.scalar("Speed", 880.0)), ("Length", g.scalar("Length", 38.0)),
        ("Width", g.scalar("Width", 0.55)), ("Near", g.scalar("NearFade", 70.0))]
    vs = g.custom(STREAK_VS, inputs, extra=[("Carry", FLOAT4)], title="Fall")
    finish(g, vs, True, (0.75, 0.8, 0.88), 0.06, STREAK_PS, [("Opacity", g.scalar("Opacity", 0.42))])
    # The far curtain: the same drops in a bigger, thinner box.
    far = fresh("MI_RainStreakFar", unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    lib.set_material_instance_parent(far, mat)
    for name, value in (("Box", 6000.0), ("BoxHeight", 2400.0), ("Length", 70.0), ("Width", 1.1),
                        ("Opacity", 0.2), ("NearFade", 450.0), ("Glow", 0.045)):
        lib.set_material_instance_scalar_parameter_value(far, name, value)
    save(far)


SPLASH_VS = """
// A splash: each life it picks a new spot around the camera and sits on whatever is highest there.
float Period = 0.28 * (0.7 + 0.6 * S1);
float Turn = Time / Period + S0;
float Life = frac(Turn);
float N = fmod(floor(Turn), 977.0);
float2 H = frac(sin(float2(dot(float2(S0 * 91.7 + N, S2 * 47.3), float2(12.9898, 78.233)),
                          dot(float2(S1 * 53.1 + N, S3 * 29.9), float2(39.3468, 11.135)))) * 43758.5453);
float Box = 2200.0;
float2 Rel = frac(H - CamPos.xy / Box + 0.5) - 0.5;
float2 XY = CamPos.xy + Rel * Box;
float2 At = (XY - Rect.xy) * Rect.zw;
float Top = -1000000.0;
if (all(At > 0.0) && all(At < 1.0))
{
    Top = CoverTop - Texture2DSampleLevel(Cover, CoverSampler, At, 0).r;
}
float Seen = step(frac(S3 * 5.77 + N * 0.317), Rain);
Seen *= step(-100000.0, Top) * step(Top, CamPos.z + 500.0);
float Fade = saturate((0.5 - max(abs(Rel.x), abs(Rel.y))) * 5.0);
float Crown = step(0.55, S2);   // the rest are rings on the surface
float3 C = float3(XY, Top + 0.8);
float3 Target = C;
if (Seen > 0.0)
{
    if (Crown > 0.5)
    {
        float3 ToCam = normalize(float3(CamPos.xy - XY, 0.0));
        float3 Side = float3(-ToCam.y, ToCam.x, 0.0);
        float Wide = lerp(3.0, 10.0, Life);
        float High = 7.0 * sin(Life * 3.14159) * (0.6 + 0.8 * S3);
        Target += Side * (UV.x - 0.5) * Wide + float3(0, 0, (1.0 - UV.y) * High);
    }
    else
    {
        float Size = lerp(3.0, 15.0, sqrt(Life)) * (0.7 + 0.6 * S3);
        Target += float3((UV - 0.5) * Size, 0.0);
    }
}
Carry = float4(Life, Crown, Fade * Seen, frac(S1 * 13.7 + N * 0.11));
return Target - WorldPos;
"""

SPLASH_PS = """
float Life = Carry.x;
if (Carry.y > 0.5)
{
    // droplets thrown up: a few teeth along the top, thin at the foot
    float Tooth = pow(saturate(sin(UV.x * 15.0 + Carry.w * 6.28) * 0.5 + 0.5), 4.0);
    float Rise = saturate(1.0 - abs(UV.y - (0.25 + 0.3 * Life)) * 2.6);
    return Tooth * Rise * saturate(1.0 - abs(UV.x * 2.0 - 1.0)) * (1.0 - Life) * Carry.z * 0.9;
}
float R = length(UV * 2.0 - 1.0);
float Ring = saturate(1.0 - abs(R - 0.78) * 6.0);
return Ring * (1.0 - Life) * Carry.z * 0.5;
"""


def splashes(mpc, rt):
    mat = particle_material("M_RainSplash", mpc)
    g = Graph(mat, mpc)
    c = common(g, rt)
    s = g.data(4)
    inputs = [(k, v) for k, v in c.items()] + [(f"S{i}", s[i]) for i in range(4)] + [("Rain", g.param("Rain"))]
    vs = g.custom(SPLASH_VS, inputs, extra=[("Carry", FLOAT4)], title="Splash")
    finish(g, vs, True, (0.8, 0.85, 0.92), 0.07, SPLASH_PS, [])


DRIP_VS = """
// A drip from an edge: swells, falls from TopZ to BottomZ, bursts where it lands.
float Fall = sqrt(2.0 * max(TopZ - BottomZ, 1.0) / 980.0);
float Period = Fall + 0.15 + 0.9 * frac(Seed * 7.13);
float Turn = Time / Period + Seed;
float T = frac(Turn) * Period;
float Seen = step(frac(Seed * 3.91 + fmod(floor(Turn), 101.0) * 0.271), saturate(Drip * 1.15));
float3 ToCam = normalize(float3(CamPos.x - X, CamPos.y - Y, 0.001));
float3 Side = float3(-ToCam.y, ToCam.x, 0.0);
float Dist = distance(CamPos, float3(X, Y, TopZ));
float3 Target = float3(X, Y, TopZ);
float Splash = 0.0;
float Life = 0.0;
if (T < Fall)
{
    float Z = TopZ - 490.0 * T * T;
    float Len = clamp(980.0 * T * 0.028, 2.0, 30.0);
    float Wide = max(1.3, Dist * 0.001);
    Target = float3(X, Y, Z) + Side * (UV.x - 0.5) * Wide + float3(0, 0, (1.0 - UV.y) * Len);
}
else
{
    Splash = 1.0;
    Life = saturate((T - Fall) / 0.15);
    float Wide = lerp(4.0, 14.0, Life);
    Target = float3(X, Y, BottomZ + 0.8) + Side * (UV.x - 0.5) * Wide
        + float3(0, 0, (1.0 - UV.y) * 6.0 * (1.0 - Life * 0.6));
    Seen *= step(T - Fall, 0.15);
}
if (Seen <= 0.0)
{
    Target = float3(X, Y, TopZ);
}
Carry = float4(Splash, Life, Seen * saturate((3500.0 - Dist) / 700.0), 0);
return Target - WorldPos;
"""

DRIP_PS = """
float Across = saturate(1.0 - abs(UV.x * 2.0 - 1.0));
if (Carry.x > 0.5)
{
    float Tooth = pow(saturate(sin(UV.x * 17.0) * 0.5 + 0.5), 3.0);
    return Tooth * Across * saturate(1.0 - abs(UV.y - 0.55) * 2.2) * (1.0 - Carry.y) * Carry.z * 0.8;
}
// heavier at the bottom of the falling drop
return Across * saturate(UV.y * 1.4) * saturate((1.0 - UV.y) * 6.0) * Carry.z * 0.75;
"""


def drips(mpc, rt):
    mat = particle_material("M_RainDrip", mpc)
    g = Graph(mat, mpc)
    c = common(g, rt)
    s = g.data(5)
    inputs = [("WorldPos", c["WorldPos"]), ("CamPos", c["CamPos"]), ("UV", c["UV"]), ("Time", c["Time"]),
              ("X", s[0]), ("Y", s[1]), ("TopZ", s[2]), ("BottomZ", s[3]), ("Seed", s[4]), ("Drip", g.param("Drip"))]
    vs = g.custom(DRIP_VS, inputs, extra=[("Carry", FLOAT4)], title="Drip")
    finish(g, vs, True, (0.8, 0.86, 0.95), 0.08, DRIP_PS, [])


def lightning(mpc):
    bolt = fresh("M_Bolt", unreal.Material, unreal.MaterialFactoryNew())
    bolt.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    bolt.set_editor_property("used_with_instanced_static_meshes", True)
    g = Graph(bolt, mpc)
    c = g.custom("return float3(0.7, 0.8, 1.0) * (2.0 + Flash * 14.0);", [("Flash", g.param("Flash"))])
    lib.connect_material_property(c, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    lib.recompile_material(bolt)
    save(bolt)

    # The sky lit from inside the clouds: a far shell around the camera, brightest toward the strike.
    sky = fresh("M_FlashSky", unreal.Material, unreal.MaterialFactoryNew())
    sky.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    sky.set_editor_property("blend_mode", unreal.BlendMode.BLEND_ADDITIVE)
    sky.set_editor_property("two_sided", True)
    g = Graph(sky, mpc)
    code = """
float3 D = normalize(WorldPos - CamPos);
float Toward = pow(saturate(dot(D, normalize(Strike.xyz)) * 0.5 + 0.5), 6.0);
float Up = saturate(D.z * 3.0 + 0.25);
float2 P = D.xy / (abs(D.z) + 0.25) * 2.3;
float Cloud = 0.0, Amp = 0.5;
for (int i = 0; i < 4; ++i)
{
    float2 Cell = floor(P), F = frac(P);
    F = F * F * (3.0 - 2.0 * F);
    float4 H = frac(sin(float4(dot(Cell, float2(127.1, 311.7)), dot(Cell + float2(1, 0), float2(127.1, 311.7)),
        dot(Cell + float2(0, 1), float2(127.1, 311.7)), dot(Cell + float2(1, 1), float2(127.1, 311.7)))) * 43758.5453);
    Cloud += Amp * lerp(lerp(H.x, H.y, F.x), lerp(H.z, H.w, F.x), F.y);
    P *= 2.1;
    Amp *= 0.5;
}
return float3(0.45, 0.55, 0.85) * Flash * Up * (0.12 + 0.9 * Toward) * (0.25 + 1.5 * Cloud * Cloud);
"""
    c = g.custom(code, [
        ("WorldPos", g.node(unreal.MaterialExpressionWorldPosition, -1100)),
        ("CamPos", g.node(unreal.MaterialExpressionCameraPositionWS, -1100)),
        ("Strike", g.param("StrikeDirection")), ("Flash", g.param("Flash"))])
    lib.connect_material_property(c, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    lib.recompile_material(sky)
    save(sky)


WETNESS = """
// 0..1: how wet the surface at WorldPos is. Under cover it is dry; walls get less than ground.
float2 At = (WorldPos.xy - Rect.xy) * Rect.zw;
float Top = -1000000.0;
if (all(At > 0.0) && all(At < 1.0))
{
    Top = CoverTop - Texture2DSampleLevel(Cover, CoverSampler, At, 0).r;
}
Open = saturate((WorldPos.z - Top + 25.0) / 15.0);
float Flat = saturate(Normal.z * 1.5);
return Wetness * Open * lerp(0.55, 1.0, Flat);
"""


def wetness_function(mpc, rt):
    """For any material: outputs Wetness (here, now) and Open (1 where rain reaches)."""
    mf = fresh("MF_RainWetness", unreal.MaterialFunction, unreal.MaterialFunctionFactoryNew())
    mf.set_editor_property("expose_to_library", True)
    g = Graph(mf, mpc, function=True)
    inputs = [
        ("WorldPos", g.node(unreal.MaterialExpressionWorldPosition, -1100)),
        ("Normal", g.node(unreal.MaterialExpressionVertexNormalWS, -1100)),
        ("Rect", g.param("CoverRect")), ("CoverTop", g.param("CoverTop")), ("Wetness", g.param("Wetness")),
        ("Cover", g.node(unreal.MaterialExpressionTextureObject, -1100, texture=rt,
                         sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR))]
    c = g.custom(WETNESS, inputs, FLOAT1, extra=[("Open", FLOAT1)], title="Rain wetness")
    for i, (name, pin) in enumerate((("Wetness", "return"), ("Open", "Open"))):
        out = g.node(unreal.MaterialExpressionFunctionOutput, -100, output_name=name, sort_priority=i)
        g.link(c, out, "", pin)
    lib.update_material_function(mf)
    save(mf)


def main():
    mpc = collection()
    rt = cover_target()
    wetness_function(mpc, rt)
    streaks(mpc, rt)
    splashes(mpc, rt)
    drips(mpc, rt)
    lightning(mpc)
    unreal.log("RAINASSETS done")


main()
