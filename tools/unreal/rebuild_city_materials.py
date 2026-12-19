"""Unreal editor: rebuild /Game/CityLib/Materials/M_Building and M_Glass in place (Pass 2B).

    python tools\\unreal\\live.py run tools\\unreal\\rebuild_city_materials.py

No GLB is imported: the 76 library meshes already point at these two materials, so replacing the graphs inside the
existing assets is all it takes (seconds). tools\\unreal\\city_library.py imports build_all() from here for a fresh
library, so a full -CityLib and this script make the same two materials.

M_Building  (opaque, two-sided, UsedWithInstancedStaticMeshes)
    params   BaseColor (vector), Roughness, Metallic, GrimeStrength, GroundZ (scalars; GroundZ is the ground's
             height in Unreal cm, the foot of the grime band)
    graph    WorldPosition feeds four MaterialExpressionNoise nodes (macro stains ~3 m, mid patches ~0.5 m, micro
             grain ~5 cm, and a vertically stretched rain-streak noise). Two Custom (HLSL) nodes combine them:
             colour = BaseColor x macro/mid/micro breakup x warm-cool tint, rain streaks, grime that is darkest at
             the foot of the wall (GrimeStrength, fading over ~5 m), and faint salt patches; roughness =
             Roughness +-0.14 mid-scale variation, +-0.04 grain, a little more where the grime is.
M_Glass     (opaque, two-sided, UsedWithInstancedStaticMeshes)
    params   BaseColor (default #0c1115), Roughness (0.14), Metallic (0.15), GrimeStrength (dust), GroundZ
    graph    two noise nodes, one Custom colour (dust film that lightens the tint a little, more near the ground)
             and one Custom roughness (0.08-0.22 around Roughness).

Both Custom nodes are float3 / float1 HLSL with named inputs, the same API tools\\P258_Clothes_WaveThree\\characters\\
dice\\setup.py (M_Dirt) already uses in this engine build; the noise nodes use the same properties as M_Dirt too.
Nothing here needs a recompile of C++. Log lines start with CITYMAT.
"""
import time

PKG = "/Game/CityLib"
MATERIAL_DIR = PKG + "/Materials"

BUILDING_DEFAULT_HEX = "505354"   # also what an unset instance shows; the runtime city overrides it per building
GLASS_DEFAULT_HEX = "0c1115"


def _srgb_to_linear(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def _linear(unreal, hex_colour):
    r, g, b = (_srgb_to_linear(int(hex_colour[i:i + 2], 16) / 255.0) for i in (0, 2, 4))
    return unreal.LinearColor(r, g, b, 1.0)


# ------------------------------------------------------------------------------------------------ HLSL
BUILDING_COLOR_CODE = """
float3 b = Base.rgb;
float m1 = saturate(Macro);
float m2 = saturate(Mid);
float m3 = saturate(Micro);
float h = max(0.0, Pos.z - GroundZ);
float low = saturate(1.0 - h / 520.0);
low = low * low;
float k = lerp(0.70, 1.20, m1) * lerp(0.86, 1.12, m2) * lerp(0.94, 1.06, m3);
float3 c = b * k;
float tint = m2 - 0.5;
c *= float3(1.0 + 0.10 * tint, 1.0, 1.0 - 0.12 * tint);
float streak = saturate((saturate(Streak) - 0.52) * 3.0) * saturate(h / 300.0) * 0.55;
c = lerp(c, c * float3(0.50, 0.49, 0.47), saturate(streak * Grime * 1.4));
float g = saturate(Grime * (low * (0.55 + 0.90 * m2) + 0.10 * m1));
c = lerp(c, c * float3(0.38, 0.36, 0.34), saturate(g * 1.2));
c += b * 0.10 * saturate((m1 - 0.78) * 4.0) * (1.0 - low);
return max(c, 0.0);
"""

BUILDING_ROUGH_CODE = """
float m1 = saturate(Macro);
float m2 = saturate(Mid);
float m3 = saturate(Micro);
float h = max(0.0, Pos.z - GroundZ);
float low = saturate(1.0 - h / 520.0);
float g = saturate(Grime * low * low * (0.55 + 0.90 * m2));
float r = Rough + (m2 - 0.5) * 0.28 + (m1 - 0.5) * 0.06 + (m3 - 0.5) * 0.08 + 0.04 * g;
return clamp(r, 0.40, 1.0);
"""

GLASS_COLOR_CODE = """
float3 b = Base.rgb;
float m2 = saturate(Mid);
float m3 = saturate(Micro);
float h = max(0.0, Pos.z - GroundZ);
float closeness = saturate(1.0 - h / 900.0);
float dust = saturate(Dust * (0.35 + 0.90 * m2) * (0.60 + 0.50 * closeness));
float3 c = lerp(b, float3(0.085, 0.090, 0.090), saturate(dust * 0.35));
c *= lerp(0.92, 1.10, m3);
return max(c, 0.0);
"""

GLASS_ROUGH_CODE = """
float m2 = saturate(Mid);
float h = max(0.0, Pos.z - GroundZ);
float closeness = saturate(1.0 - h / 900.0);
float dust = saturate(Dust * (0.35 + 0.90 * m2) * (0.60 + 0.50 * closeness));
return clamp(Rough + dust * 0.05 + (m2 - 0.5) * 0.04, 0.08, 0.22);
"""


class _Graph:
    def __init__(self, unreal, mat):
        self.unreal = unreal
        self.mat = mat
        self.lib = unreal.MaterialEditingLibrary

    def node(self, kind, x, y, **props):
        cls = getattr(self.unreal, "MaterialExpression" + kind)
        n = self.lib.create_material_expression(self.mat, cls, x, y)
        for key, value in props.items():
            n.set_editor_property(key, value)
        return n

    def link(self, src, dst, dst_input):
        self.lib.connect_material_expressions(src, "", dst, dst_input)

    def noise(self, x, y, scale, levels, pos):
        n = self.node("Noise", x, y, scale=scale, levels=levels, output_min=0.0, output_max=1.0,
                      noise_function=self.unreal.NoiseFunction.NOISEFUNCTION_GRADIENT_ALU)
        self.link(pos, n, "Position")
        return n

    def custom(self, x, y, code, output, inputs):
        """inputs: {HLSL name: source expression}."""
        unreal = self.unreal
        out_type = {"float3": unreal.CustomMaterialOutputType.CMOT_FLOAT3,
                    "float1": unreal.CustomMaterialOutputType.CMOT_FLOAT1}[output]
        c = self.node("Custom", x, y, output_type=out_type, code=code.strip())
        defs = []
        for name in inputs:
            d = unreal.CustomInput()
            d.set_editor_property("input_name", name)
            defs.append(d)
        c.set_editor_property("inputs", defs)
        for name, src in inputs.items():
            self.link(src, c, name)
        return c

    def param(self, kind, name, x, y, **values):
        return self.node(kind + "Parameter", x, y, parameter_name=name, **values)


def _prepare(unreal, name, pkg):
    """The asset to fill, in place: load it and empty its graph, or make it."""
    path = f"{pkg}/Materials/{name}"
    assets = unreal.EditorAssetLibrary
    mat = assets.load_asset(path) if assets.does_asset_exist(path) else None
    if mat is None:
        mat = unreal.AssetToolsHelpers.get_asset_tools().create_asset(
            name, f"{pkg}/Materials", unreal.Material, unreal.MaterialFactoryNew())
    if mat is None:
        raise RuntimeError(f"cannot create or load {path}")
    unreal.MaterialEditingLibrary.delete_all_material_expressions(mat)
    return path, mat


def _finish(unreal, path, mat, log):
    lib = unreal.MaterialEditingLibrary
    mat.set_editor_property("two_sided", True)
    mat.set_editor_property("used_with_instanced_static_meshes", True)
    lib.recompile_material(mat)
    saved = unreal.EditorAssetLibrary.save_asset(path, only_if_is_dirty=False)
    flag = mat.get_editor_property("used_with_instanced_static_meshes")
    stats = ""
    try:
        s = lib.get_statistics(mat)
        stats = (f", {s.get_editor_property('num_pixel_shader_instructions')} pixel / "
                 f"{s.get_editor_property('num_vertex_shader_instructions')} vertex instructions")
    except Exception:
        pass
    vec = sorted(str(n) for n in lib.get_vector_parameter_names(mat))
    sca = sorted(str(n) for n in lib.get_scalar_parameter_names(mat))
    if not saved:
        raise RuntimeError(f"{path}: save_asset returned False")
    log(f"OK {path}: saved, UsedWithInstancedStaticMeshes={flag}, vector params {vec}, scalar params {sca}{stats}")


def build_building(unreal, pkg=PKG, log=None):
    log = log or (lambda m: unreal.log("CITYMAT " + m))
    path, mat = _prepare(unreal, "M_Building", pkg)
    g = _Graph(unreal, mat)

    base = g.param("Vector", "BaseColor", -1500, -300, default_value=_linear(unreal, BUILDING_DEFAULT_HEX))
    rough = g.param("Scalar", "Roughness", -1500, -100, default_value=0.86)
    metal = g.param("Scalar", "Metallic", -1500, 60, default_value=0.0)
    grime = g.param("Scalar", "GrimeStrength", -1500, 220, default_value=0.65)
    ground = g.param("Scalar", "GroundZ", -1500, 380, default_value=0.0)

    pos = g.node("WorldPosition", -1500, 640)
    stretch = g.node("Constant3Vector", -1500, 820, constant=unreal.LinearColor(1.0, 1.0, 0.12, 1.0))
    squash = g.node("Multiply", -1300, 760)
    g.link(pos, squash, "A")
    g.link(stretch, squash, "B")

    macro = g.noise(-1100, 440, 0.0035, 4, pos)       # ~3 m stains and patchy discolouration
    mid = g.noise(-1100, 580, 0.018, 3, pos)          # ~0.5 m patches
    micro = g.noise(-1100, 720, 0.20, 2, pos)         # ~5 cm grain
    streak = g.noise(-1100, 860, 0.05, 3, squash)     # vertical rain streaks

    colour = g.custom(-650, -120, BUILDING_COLOR_CODE, "float3", {
        "Base": base, "Macro": macro, "Mid": mid, "Micro": micro, "Streak": streak,
        "Grime": grime, "Pos": pos, "GroundZ": ground})
    rgh = g.custom(-650, 380, BUILDING_ROUGH_CODE, "float1", {
        "Rough": rough, "Macro": macro, "Mid": mid, "Micro": micro,
        "Grime": grime, "Pos": pos, "GroundZ": ground})

    P = unreal.MaterialProperty
    g.lib.connect_material_property(colour, "", P.MP_BASE_COLOR)
    g.lib.connect_material_property(rgh, "", P.MP_ROUGHNESS)
    g.lib.connect_material_property(metal, "", P.MP_METALLIC)
    _finish(unreal, path, mat, log)
    return mat


def build_glass(unreal, pkg=PKG, log=None):
    log = log or (lambda m: unreal.log("CITYMAT " + m))
    path, mat = _prepare(unreal, "M_Glass", pkg)
    g = _Graph(unreal, mat)

    base = g.param("Vector", "BaseColor", -1300, -300, default_value=_linear(unreal, GLASS_DEFAULT_HEX))
    rough = g.param("Scalar", "Roughness", -1300, -100, default_value=0.14)
    metal = g.param("Scalar", "Metallic", -1300, 60, default_value=0.15)
    dust = g.param("Scalar", "GrimeStrength", -1300, 220, default_value=0.6)
    ground = g.param("Scalar", "GroundZ", -1300, 380, default_value=0.0)

    pos = g.node("WorldPosition", -1300, 640)
    mid = g.noise(-1000, 580, 0.012, 3, pos)
    micro = g.noise(-1000, 720, 0.25, 2, pos)

    colour = g.custom(-600, -120, GLASS_COLOR_CODE, "float3", {
        "Base": base, "Mid": mid, "Micro": micro, "Dust": dust, "Pos": pos, "GroundZ": ground})
    rgh = g.custom(-600, 380, GLASS_ROUGH_CODE, "float1", {
        "Rough": rough, "Mid": mid, "Dust": dust, "Pos": pos, "GroundZ": ground})

    P = unreal.MaterialProperty
    g.lib.connect_material_property(colour, "", P.MP_BASE_COLOR)
    g.lib.connect_material_property(rgh, "", P.MP_ROUGHNESS)
    g.lib.connect_material_property(metal, "", P.MP_METALLIC)
    _finish(unreal, path, mat, log)
    return mat


def is_current(unreal, name, pkg=PKG):
    """True when the asset already has this version's graph (it has the GrimeStrength + GroundZ parameters)."""
    path = f"{pkg}/Materials/{name}"
    assets = unreal.EditorAssetLibrary
    if not assets.does_asset_exist(path):
        return False
    mat = assets.load_asset(path)
    try:
        lib = unreal.MaterialEditingLibrary
        scalars = [str(n) for n in lib.get_scalar_parameter_names(mat)]
        vectors = [str(n) for n in lib.get_vector_parameter_names(mat)]
        return ("GrimeStrength" in scalars and "GroundZ" in scalars and "BaseColor" in vectors
                and bool(mat.get_editor_property("used_with_instanced_static_meshes")))
    except Exception:
        return False


def build_all(unreal, pkg=PKG, log=None, force=True):
    """Both materials. force=False skips one that is already this version (city_library.py's path)."""
    result = {}
    for name, fn in (("M_Building", build_building), ("M_Glass", build_glass)):
        if not force and is_current(unreal, name, pkg):
            result[name] = unreal.EditorAssetLibrary.load_asset(f"{pkg}/Materials/{name}")
            continue
        result[name] = fn(unreal, pkg, log)
    return result


def main():
    import unreal
    t0 = time.perf_counter()
    build_all(unreal, force=True)
    unreal.log(f"CITYMAT rebuilt M_Building and M_Glass in place in {time.perf_counter() - t0:.1f} s "
               f"(no meshes touched; the runtime city's WeatherFacades sets BaseColor / Roughness / Metallic / "
               f"GrimeStrength / GroundZ per building)")


if __name__ == "__main__":
    main()
