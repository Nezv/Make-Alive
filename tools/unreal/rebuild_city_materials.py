"""Unreal editor: rebuild the city buildings' three materials in place (/Game/CityLib/Materials).

    python tools\\unreal\\live.py run tools\\unreal\\rebuild_city_materials.py

No GLB is imported: the library meshes already point at these materials, so replacing the graphs inside the existing
assets is all it takes (seconds). tools\\unreal\\city_library.py imports build_all() from here for a fresh library.

M_Building     (opaque, two-sided, UsedWithInstancedStaticMeshes)
    params   BaseColor (vector), Roughness, Metallic, GrimeStrength, GroundZ (GroundZ is the ground's height in Unreal
             cm, the foot of the grime band), Pattern (P370: 0 plain, 1 brick, 2 cut stone, 3 concrete panels, 4 boards,
             5 corrugated sheet, 6 shingles; MACityStreetFurniture sets it with the colour)
    graph    one Custom node turns the world position into metres along and up the wall; four samples of T_FacadeNoise
             (stains ~3 m, patches ~0.5 m, grain ~4 cm, rain streaks) and one of T_FacadePattern go into two Custom
             nodes: colour = BaseColor x pattern x breakup x warm-cool tint, rain streaks, grime that is darkest at the
             foot of the wall, faint salt patches; roughness = Roughness with a little of the same. Before P370 the
             noise was twelve octaves computed per pixel.
M_Glass        the same foot, glossier: dust film, params BaseColor, Roughness, Metallic, GrimeStrength (dust), GroundZ
M_BuildingFar  P370: the far mesh's one material. UV u says which part a face is (wall, second wall, trim, roof, metal,
             ground, glass: city_library.py FAR_ROLES), BaseColor is the wall's colour. No texture.

The two textures are assets/textures/facade (tools/P370_City_WaveFive/facade_textures.py), imported into <pkg>/Textures.
Nothing here needs a recompile of C++. Log lines start with CITYMAT.
"""
import time
from pathlib import Path

TEXTURES = Path(__file__).resolve().parents[2] / "assets" / "textures" / "facade"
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
# Metres along the wall and down it; z is 1 on a level surface (which takes no pattern), else 0.
WALL_UV_CODE = """
float level = abs(N.z) > 0.995 ? 1.0 : 0.0;
float3 t = level > 0.5 ? float3(1.0, 0.0, 0.0) : normalize(float3(-N.y, N.x, 0.0));
float3 down = level > 0.5 ? float3(0.0, 1.0, 0.0) : -normalize(cross(N, t));
return float3(dot(Pos, t) * 0.01, dot(Pos, down) * 0.01, level);
"""

# Which channel of T_FacadePattern and how many metres its square covers. Returns the uv.
PATTERN_UV_CODE = """
float p = floor(Pattern + 0.5);
float2 uv = p > 4.5 && p < 5.5 ? Wall.yx : Wall.xy;
float tile = p < 1.5 ? 2.0 : p < 2.5 ? 4.0 : p < 3.5 ? 6.0 : p < 4.5 ? 1.6 : p < 5.5 ? 0.9 : 3.2;
return uv / tile;
"""

BUILDING_COLOR_CODE = """
float p = floor(Pattern + 0.5);
float v = p < 0.5 ? 0.5 : (p < 1.5 || p > 5.5) ? Pat.r : p < 2.5 ? Pat.g : p < 3.5 ? Pat.b : Pat.a;
float3 b = Base.rgb * (Wall.z > 0.5 ? 1.0 : 0.38 + 1.24 * v);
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


FAR_COLOR_CODE = """
float r = UV.x * 8.0;
float3 w = Base.rgb;
float3 c = r < 1.0 ? w : r < 2.0 ? w * 1.10 : r < 3.0 ? w * 0.60 : r < 4.0 ? float3(0.040, 0.044, 0.045)
         : r < 5.0 ? float3(0.011, 0.012, 0.014) : r < 6.0 ? float3(0.059, 0.064, 0.066) : float3(0.0040, 0.0060, 0.0085);
float h = max(0.0, Pos.z - GroundZ);
return c * lerp(1.0 - 0.45 * Grime, 0.96, saturate(h / 700.0));
"""

FAR_ROUGH_CODE = """
return UV.x * 8.0 >= 6.0 ? 0.16 : Rough;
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
        """`src` is a node, or (node, "R") for one of its outputs."""
        src, out = src if isinstance(src, tuple) else (src, "")
        if not self.lib.connect_material_expressions(src, out, dst, dst_input):
            raise RuntimeError(f"cannot connect {src.get_name()}.{out} to {dst.get_name()}.{dst_input}")

    def sample(self, x, y, texture, uv, across=None, down=None):
        """One sample of a mask texture that covers `across` x `down` metres (None: uv is used as it is)."""
        unreal = self.unreal
        if across:
            uv = self.custom(x - 200, y, f"return Wall.xy / float2({across}, {down or across});", "float2", {"Wall": uv})
        s = self.node("TextureSample", x, y, texture=texture, sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_MASKS,
                      sampler_source=unreal.SamplerSourceMode.SSM_WRAP_WORLD_GROUP_SETTINGS)
        self.link(uv, s, "UVs")
        return s

    def wall_uv(self, pos):
        return self.custom(-1300, 700, WALL_UV_CODE, "float3", {"Pos": pos, "N": self.node("VertexNormalWS", -1500, 800)})

    def custom(self, x, y, code, output, inputs):
        """inputs: {HLSL name: source expression}."""
        unreal = self.unreal
        out_type = {"float3": unreal.CustomMaterialOutputType.CMOT_FLOAT3,
                    "float2": unreal.CustomMaterialOutputType.CMOT_FLOAT2,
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


def _texture(unreal, name, pkg):
    """assets/textures/facade/<name>.png as a mask texture in <pkg>/Textures."""
    task = unreal.AssetImportTask()
    task.set_editor_property("filename", str(TEXTURES / f"{name}.png"))
    task.set_editor_property("destination_path", f"{pkg}/Textures")
    task.set_editor_property("destination_name", name)
    task.set_editor_property("automated", True)
    task.set_editor_property("replace_existing", True)
    task.set_editor_property("save", False)
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    path = f"{pkg}/Textures/{name}"
    tex = unreal.EditorAssetLibrary.load_asset(path)
    if tex is None:
        raise RuntimeError(f"{path} was not imported")
    tex.set_editor_property("srgb", False)
    tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_MASKS)
    if not unreal.EditorAssetLibrary.save_loaded_asset(tex, only_if_is_dirty=False):
        raise RuntimeError(f"Could not save {path}. The facade materials need this texture at cook time.")
    return tex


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
    errors = lib.recompile_material(mat)
    if errors:
        raise RuntimeError(f"{path} does not compile: {list(errors)}")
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
    pattern = g.param("Scalar", "Pattern", -1500, 500, default_value=0.0)

    pos = g.node("WorldPosition", -1500, 640)
    wall = g.wall_uv(pos)
    noise = _texture(unreal, "T_FacadeNoise", pkg)
    macro = (g.sample(-900, 440, noise, wall, 22.8), "R")        # ~3 m stains and patchy discolouration
    mid = (g.sample(-900, 580, noise, wall, 4.44), "G")          # ~0.5 m patches
    micro = (g.sample(-900, 720, noise, wall, 0.71), "B")        # ~4 cm grain
    streak = (g.sample(-900, 860, noise, wall, 5.3, 6.9), "A")   # rain streaks down the wall
    pat = g.sample(-900, 1000, _texture(unreal, "T_FacadePattern", pkg),
                   g.custom(-1100, 1000, PATTERN_UV_CODE, "float2", {"Wall": wall, "Pattern": pattern}))

    colour = g.custom(-650, -120, BUILDING_COLOR_CODE, "float3", {
        "Pattern": pattern, "Pat": (pat, "RGBA"), "Wall": wall, "Base": base, "Macro": macro, "Mid": mid, "Micro": micro, "Streak": streak,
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
    wall = g.wall_uv(pos)
    noise = _texture(unreal, "T_FacadeNoise", pkg)
    mid = (g.sample(-900, 580, noise, wall, 6.7), "G")
    micro = (g.sample(-900, 720, noise, wall, 0.6), "B")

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


def build_far(unreal, pkg=PKG, log=None):
    log = log or (lambda m: unreal.log("CITYMAT " + m))
    path, mat = _prepare(unreal, "M_BuildingFar", pkg)
    g = _Graph(unreal, mat)
    base = g.param("Vector", "BaseColor", -900, -300, default_value=_linear(unreal, BUILDING_DEFAULT_HEX))
    rough = g.param("Scalar", "Roughness", -900, -100, default_value=0.88)
    grime = g.param("Scalar", "GrimeStrength", -900, 60, default_value=0.65)
    ground = g.param("Scalar", "GroundZ", -900, 200, default_value=0.0)
    uv = g.node("TextureCoordinate", -900, 340)
    pos = g.node("WorldPosition", -900, 480)
    colour = g.custom(-500, -120, FAR_COLOR_CODE, "float3", {"UV": uv, "Base": base, "Grime": grime, "GroundZ": ground, "Pos": pos})
    rgh = g.custom(-500, 260, FAR_ROUGH_CODE, "float1", {"UV": uv, "Rough": rough})
    P = unreal.MaterialProperty
    g.lib.connect_material_property(colour, "", P.MP_BASE_COLOR)
    g.lib.connect_material_property(rgh, "", P.MP_ROUGHNESS)
    _finish(unreal, path, mat, log)
    return mat


def is_current(unreal, name, pkg=PKG):
    """True when the asset already has this version's graph."""
    path = f"{pkg}/Materials/{name}"
    assets = unreal.EditorAssetLibrary
    if not assets.does_asset_exist(path):
        return False
    mat = assets.load_asset(path)
    try:
        lib = unreal.MaterialEditingLibrary
        scalars = [str(n) for n in lib.get_scalar_parameter_names(mat)]
        vectors = [str(n) for n in lib.get_vector_parameter_names(mat)]
        return (("Pattern" in scalars or name != "M_Building") and "GrimeStrength" in scalars and "GroundZ" in scalars and "BaseColor" in vectors
                and bool(mat.get_editor_property("used_with_instanced_static_meshes")))
    except Exception:
        return False


def build_all(unreal, pkg=PKG, log=None, force=True):
    """All three materials. force=False skips one that is already this version (city_library.py's path)."""
    # A partial library can have the right material parameters and no textures. Resolve the
    # saved references before loading either graph, or the missing inputs will be cached as null.
    assets = unreal.EditorAssetLibrary
    if not force and any(assets.does_asset_exist(f"{pkg}/Materials/{name}") for name in ("M_Building", "M_Glass")):
        for name in ("T_FacadeNoise", "T_FacadePattern"):
            if not assets.does_asset_exist(f"{pkg}/Textures/{name}"):
                _texture(unreal, name, pkg)
    result = {}
    for name, fn in (("M_Building", build_building), ("M_Glass", build_glass), ("M_BuildingFar", build_far)):
        if not force and is_current(unreal, name, pkg):
            result[name] = unreal.EditorAssetLibrary.load_asset(f"{pkg}/Materials/{name}")
            continue
        result[name] = fn(unreal, pkg, log)
    return result


def main():
    import unreal
    t0 = time.perf_counter()
    build_all(unreal, force=True)
    unreal.log(f"CITYMAT rebuilt M_Building, M_Glass and M_BuildingFar in place in {time.perf_counter() - t0:.1f} s "
               f"(no meshes touched; the runtime city's WeatherFacades sets BaseColor / Roughness / Metallic / "
               f"GrimeStrength / GroundZ per building)")


if __name__ == "__main__":
    main()
