"""Unreal editor: the insides of the city's buildings, /Game/CityKit/Interior (P367). tools\\city.ps1 -Only kit runs
it through city_kit.py; alone: python tools\\unreal\\live.py run tools\\P367_Interiors_WaveOne\\make_kit.py

  Textures/   the photo surfaces of assets/textures/interior as three arrays (colour, normal, roughness), the wear mask
  Materials/  M_Building: the facade material (rebuild_city_materials.build_building, so the outside stays exactly as
              it is) with the room layer on top; MACityInteriorLook.cpp gives it each building's room map.
              M_Litter: the litter atlas, cut out, two-sided, instanced.
  Litter/     the models of assets/litter, one mesh each, no collision
"""
import sys
from pathlib import Path

import unreal

ROOT = Path(__file__).resolve().parents[2]
TEXTURES = ROOT / "assets" / "textures" / "interior"
LITTER = ROOT / "assets" / "litter"
FOLDER = "/Game/CityKit/Interior"

assets = unreal.EditorAssetLibrary
tools = unreal.AssetToolsHelpers.get_asset_tools()
mel = unreal.MaterialEditingLibrary
MP = unreal.MaterialProperty
ONE = unreal.CustomMaterialOutputType.CMOT_FLOAT1
THREE = unreal.CustomMaterialOutputType.CMOT_FLOAT3

# the slices, in fetch_textures.py's order, and how many metres one repeat covers
LAYERS = (("plaster", 2.5), ("wallpaper_stripes", 1.0), ("wallpaper_floral", 1.0), ("wallpaper_dots", 1.0),
          ("tile_white", 1.2), ("tile_small", 1.0), ("wood_panel", 2.0), ("brick", 1.2), ("concrete_wall", 3.0),
          ("floor_oak", 2.0), ("floor_laminate", 2.0), ("floor_plank", 2.0), ("floor_tile", 2.4),
          ("floor_checker", 1.8), ("floor_terrazzo", 2.0), ("floor_carpet", 1.5), ("floor_concrete", 3.0),
          ("ceiling_tile", 3.6), ("plaster_peeled", 2.0))
PLASTER, STRIPES, FLORAL, DOTS, TILE, TILE_SMALL, PANEL, BRICK, CONCRETE, OAK, LAMINATE, PLANK, FLOOR_TILE, \
    CHECKER, TERRAZZO, CARPET, SCREED, CEILING_TILE, PEELED = range(len(LAYERS))

# Tints multiply the photo's colour (linear). Walls end up light to mid (0.35 to 0.65), a step above the props.
CREAM, WHITE, SAGE, BLUE, PEACH, SAND, GREY = (1.15, 1.06, 0.88), (1.22, 1.2, 1.15), (0.88, 1.06, 0.9), \
    (0.86, 0.98, 1.14), (1.18, 0.95, 0.82), (1.1, 0.98, 0.78), (0.95, 0.96, 0.98)
PAPER_WARM, PAPER_GREEN, PAPER_BLUE, PAPER_ROSE = (0.74, 0.66, 0.52), (0.58, 0.68, 0.56), (0.54, 0.64, 0.76), (0.76, 0.58, 0.56)


def four(a, b=None, c=None, d=None):
    return (a, b or a, c or a, d or b or a)


# one row per ERoomClass of MACityInteriorLook.h, four looks each: (layer, tint)
WALLS = (
    four((PLASTER, WHITE)),                                                                              # None
    ((PLASTER, CREAM), (STRIPES, PAPER_WARM), (FLORAL, PAPER_GREEN), (DOTS, PAPER_BLUE)),                # Home
    ((PLASTER, CREAM), (PLASTER, SAGE), (PLASTER, WHITE), (FLORAL, PAPER_WARM)),                         # Kitchen
    ((TILE, (0.66, 0.68, 0.7)), (TILE_SMALL, (0.8, 0.8, 0.8)), (TILE, (0.6, 0.68, 0.62)), (TILE_SMALL, (0.95, 0.82, 0.7))),
    ((PLASTER, WHITE), (PLASTER, GREY), (PLASTER, BLUE), (PLASTER, SAND)),                               # Office
    ((PLASTER, WHITE), (PLASTER, CREAM), (PLASTER, SAND), (BRICK, (1.1, 1.05, 1.0))),                    # Shop
    ((CONCRETE, (0.95, 0.95, 0.93)), (BRICK, (1.0, 1.0, 1.0)), (CONCRETE, (0.82, 0.8, 0.76)), (PLASTER, GREY)),  # Store
    ((PLASTER, WHITE), (PLASTER, (1.0, 1.18, 1.08)), (PLASTER, (1.05, 1.14, 1.22)), (PLASTER, WHITE)),   # Hospital
    ((PLASTER, CREAM), (PLASTER, SAND), (PLASTER, SAGE), (PLASTER, WHITE)),                              # School
    ((PLASTER, SAND), (PLASTER, GREY), (PLASTER, CREAM), (PLASTER, PEACH)),                              # Passage
    ((PLASTER, PEACH), (PANEL, (2.6, 2.6, 2.6)), (BRICK, (1.05, 1.0, 0.95)), (STRIPES, PAPER_ROSE)),     # Eatery
    ((PLASTER, GREY), (CONCRETE, (1.0, 1.0, 1.0)), (PLASTER, (0.9, 0.98, 0.9)), (PLASTER, SAND)),        # Guard
    ((CONCRETE, (0.85, 0.85, 0.84)), (BRICK, (0.95, 0.95, 0.95)), (CONCRETE, (1.0, 0.98, 0.94)), (CONCRETE, (0.75, 0.75, 0.74))),
)
FLOORS = (
    four((SCREED, (1.6, 1.6, 1.6))),                                                                     # None
    ((OAK, (1.05, 1.3, 1.7)), (LAMINATE, (1.3, 1.45, 1.6)), (CARPET, (0.8, 0.86, 1.1)), (PLANK, (2.4, 2.7, 3.2))),
    ((CHECKER, (1.6, 1.6, 1.6)), (FLOOR_TILE, (0.62, 0.55, 0.45)), (LAMINATE, (1.0, 1.0, 1.0)), (FLOOR_TILE, (0.6, 0.6, 0.6))),
    ((FLOOR_TILE, (0.55, 0.57, 0.6)), (CHECKER, (2.0, 2.0, 2.0)), (TERRAZZO, (0.65, 0.65, 0.65)), (FLOOR_TILE, (0.62, 0.52, 0.42))),
    ((CARPET, (0.62, 0.7, 0.95)), (LAMINATE, (1.1, 1.1, 1.1)), (CARPET, (0.7, 0.72, 0.72)), (OAK, (0.9, 0.9, 0.9))),
    ((FLOOR_TILE, (0.7, 0.68, 0.64)), (TERRAZZO, (0.7, 0.68, 0.64)), (FLOOR_TILE, (0.58, 0.58, 0.6)), (OAK, (1.0, 1.0, 1.0))),
    four((SCREED, (1.7, 1.7, 1.7)), (SCREED, (2.2, 2.15, 2.05))),                                        # Store
    ((TERRAZZO, (0.68, 0.7, 0.7)), (FLOOR_TILE, (0.62, 0.66, 0.66)), (TERRAZZO, (0.6, 0.68, 0.64)), (FLOOR_TILE, (0.66, 0.66, 0.66))),
    ((LAMINATE, (1.2, 1.2, 1.2)), (TERRAZZO, (0.62, 0.6, 0.56)), (OAK, (1.0, 1.0, 1.0)), (LAMINATE, (1.0, 1.0, 1.0))),
    ((TERRAZZO, (0.6, 0.58, 0.54)), (CHECKER, (1.8, 1.8, 1.8)), (FLOOR_TILE, (0.55, 0.53, 0.5)), (SCREED, (2.0, 2.0, 2.0))),
    ((CHECKER, (1.8, 1.8, 1.8)), (PLANK, (1.8, 1.8, 1.8)), (OAK, (0.85, 0.85, 0.85)), (FLOOR_TILE, (0.6, 0.45, 0.36))),
    four((SCREED, (1.9, 1.9, 1.9)), (FLOOR_TILE, (0.55, 0.57, 0.55))),                                   # Guard
    four((SCREED, (1.5, 1.5, 1.5))),                                                                     # Garage
)
# one per class: (layer, tint)
CEILINGS = ((PLASTER, WHITE), (PLASTER, WHITE), (PLASTER, WHITE), (PLASTER, WHITE), (CEILING_TILE, (0.95,) * 3),
            (CEILING_TILE, (0.95,) * 3), (CONCRETE, (1.2,) * 3), (CEILING_TILE, (0.98,) * 3), (CEILING_TILE, (0.95,) * 3),
            (PLASTER, WHITE), (PLASTER, CREAM), (PLASTER, GREY), (CONCRETE, (0.9,) * 3))
# the lower wall where it is something else: (layer, tint, height cm); 0 cm = none
NONE = (0, (1.0,) * 3, 0.0)
DADOS = (NONE, NONE, (TILE, (0.68, 0.68, 0.68), 150.0), NONE, NONE, NONE, NONE,
         (PLASTER, (0.8, 1.05, 0.95), 120.0), (PLASTER, (1.05, 0.78, 0.45), 130.0), (PLASTER, (0.7, 0.8, 0.86), 110.0),
         (PANEL, (2.4,) * 3, 100.0), (PLASTER, (0.62, 0.7, 0.6), 140.0), NONE)


def _f4(layer, tint):
    return "float4(%.3f, %.3f, %.3f, %d)" % (*tint, layer)


def tables():
    walls = ", ".join(_f4(*look) for row in WALLS for look in row)
    floors = ", ".join(_f4(*look) for row in FLOORS for look in row)
    ceilings = ", ".join(_f4(*look) for look in CEILINGS)
    dados = ", ".join(_f4(layer, tint) for layer, tint, _ in DADOS)
    heights = ", ".join("%.1f" % h for _, _, h in DADOS)
    scales = ", ".join("%.1f" % (m * 100.0) for _, m in LAYERS)
    n = len(WALLS)
    return (f"const float4 Walls[{n * 4}] = {{ {walls} }};\nconst float4 Floors[{n * 4}] = {{ {floors} }};\n"
            f"const float4 Ceilings[{n}] = {{ {ceilings} }};\nconst float4 Dados[{n}] = {{ {dados} }};\n"
            f"const float DadoCm[{n}] = {{ {heights} }};\nconst float RepeatCm[{len(LAYERS)}] = {{ {scales} }};\n")


# The Mix must stay the one of MACityLooted.cpp: a room's level is the same for its walls and its litter.
CODE = """
struct FMixer
{
    uint Mix(uint H)
    {
        H ^= H >> 16; H *= 0x7feb352du; H ^= H >> 15; H *= 0x846ca68bu; H ^= H >> 16;
        return H;
    }
};
FMixer M;

float3 N = normalize(NormalWS);
OutRough = RoughIn;
OutNormal = N;

// derivatives before any branch leaves
float3 dPx = ddx(WorldPos), dPy = ddy(WorldPos);
float3 dLx = ddx(LocalPos), dLy = ddy(LocalPos);

float3 p = LocalPos;
float3 n = normalize(LocalNormal);
float3 q = p + n * 8.0;
if (q.z < -6.0)
    return BaseIn;
float Ground = Storeys.x, Storey = max(Storeys.y, 100.0), Count = Storeys.z;
float k = q.z < Ground ? 0.0 : 1.0 + floor((q.z - Ground) / Storey);
if (k >= Count)
    return BaseIn;
float2 Cell = floor((q.xy - MapOrigin.xy) / max(MapOrigin.z, 1.0));
if (Cell.x < 0.0 || Cell.y < 0.0 || Cell.x >= MapSize.x || Cell.y >= MapSize.y)
    return BaseIn;
float Across = max(MapSize.z, 1.0);
float2 Tile = float2(fmod(k, Across), floor((k + 0.5) / Across));
float4 Room = RoomMap.Load(int3(int2(Tile * MapSize.xy + Cell), 0));
int Class = (int)round(Room.r * 255.0);
if (Class <= 0 || Class > 12)
    return BaseIn;
uint Index = (uint)round(Room.g * 255.0);

// the room's looted level: the building's, now and then one more or less
uint Seed = (uint)round(Data.y);
int Level = (int)round(Data.x);
if (Level > 0)
{
    float F = (float)(M.Mix((Seed * 73856093u) ^ (Index * 19349663u)) & 0xffffu) / 65536.0;
    Level = clamp(Level + (F < 0.15 ? -1 : (F > 0.85 ? 1 : 0)), 0, 4);
}
float W = Level / 4.0;

TABLES

bool IsFloor = n.z > 0.7, IsCeiling = n.z < -0.7;
float FloorZ = k < 0.5 ? 0.0 : Ground + (k - 1.0) * Storey;
float Up = q.z - FloorZ;
float3 T = float3(1.0, 0.0, 0.0), B = float3(0.0, 1.0, 0.0);
if (IsCeiling)
    B = float3(0.0, -1.0, 0.0);
else if (!IsFloor)
{
    T = normalize(cross(float3(0.0, 0.0, 1.0), n));
    B = float3(0.0, 0.0, -1.0);
}
float2 At = float2(dot(p, T), dot(p, B));
float2 Ax = float2(dot(dLx, T), dot(dLx, B)), Ay = float2(dot(dLy, T), dot(dLy, B));

uint Pick = M.Mix(Seed * 7919u + Index * 104729u) & 3u;
uint FloorPick = M.Mix(Seed * 31u + (uint)Class) & 3u;
float4 Look = IsFloor ? Floors[Class * 4 + FloorPick] : (IsCeiling ? Ceilings[Class] : Walls[Class * 4 + Pick]);
bool Lower = !IsFloor && !IsCeiling && Up < DadoCm[Class];
if (Lower)
    Look = Dados[Class];
int Layer = (int)round(Look.w);
float Repeat = RepeatCm[Layer];
float2 UV = At / Repeat;
float3 C = Colour.SampleGrad(ColourSampler, float3(UV, Layer), Ax / Repeat, Ay / Repeat).rgb * Look.rgb;
float2 Bump = Bumps.SampleGrad(BumpsSampler, float3(UV, Layer), Ax / Repeat, Ay / Repeat).rg * 2.0 - 1.0;
float R = Rougher.SampleGrad(RougherSampler, float3(UV, Layer), Ax / Repeat, Ay / Repeat).r;
// painted and papered walls are near smooth: the photos' bumps read as blotches under the flashlight
if (Layer <= 3)
    Bump *= 0.3;
if (TrimSlot > 0.5)
{
    C = float3(0.56, 0.54, 0.50);
    Bump = float2(0.0, 0.0);
    R = 0.5;
}
// each room a shade of its own
C *= 0.94 + 0.12 * (float)(M.Mix(Seed + Index * 2657u) & 255u) / 255.0;

if (W > 0.0)
{
    float2 Shift = float2((M.Mix(Seed + Index) & 1023u) / 1024.0, (M.Mix(Seed * 3u + Index) & 1023u) / 1024.0);
    float3 Big = Wear.SampleGrad(WearSampler, At / 370.0 + Shift, Ax / 370.0, Ay / 370.0).rgb;
    float3 Small = Wear.SampleGrad(WearSampler, At / 140.0 + Shift.yx, Ax / 140.0, Ay / 140.0).rgb;
    // How near a corner (on a wall) or a wall (on the floor) this is: is the room's own map still there a step away?
    float Near = 0.0;
    if (!IsCeiling)
    {
        const float Steps[2] = { 22.0, 48.0 };
        for (int s = 0; s < 2; ++s)
        {
            float Hit = 0.0;
            for (int d = 0; d < (IsFloor ? 4 : 2); ++d)
            {
                float2 Dir = IsFloor ? (d == 0 ? float2(1.0, 0.0) : d == 1 ? float2(-1.0, 0.0)
                    : d == 2 ? float2(0.0, 1.0) : float2(0.0, -1.0)) : (d == 0 ? T.xy : -T.xy);
                float2 Step = floor((q.xy + Dir * (Steps[s] + (Small.r - 0.5) * 24.0) - MapOrigin.xy) / max(MapOrigin.z, 1.0));
                float4 Other = float4(0.0, 0.0, 0.0, 0.0);
                if (Step.x >= 0.0 && Step.y >= 0.0 && Step.x < MapSize.x && Step.y < MapSize.y)
                    Other = RoomMap.Load(int3(int2(Tile * MapSize.xy + Step), 0));
                if ((int)round(Other.r * 255.0) != Class || (uint)round(Other.g * 255.0) != Index)
                    Hit = 1.0;
            }
            Near += Hit * 0.5;
        }
    }
    // 25 %: a light line of dirt at the floor and in the corners. Scuffs from 50 %. Stains and torn patches are
    // few at 75 % and only spread at 100 %, so the paint's own colour always shows.
    float Patch = Level >= 4 ? 1.0 : (Level == 3 ? 0.35 : 0.0);
    float Dirt = smoothstep(0.6, 1.0, Big.r) * Patch;
    float Worn = max(W - 0.25, 0.0);
    if (!IsFloor && !IsCeiling && !Lower && TrimSlot < 0.5 && Level >= 3 && Layer <= 3)
    {
        float Peel = Level >= 4 ? smoothstep(0.88, 0.97, Big.b)
            : smoothstep(0.95, 1.0, Big.b) * smoothstep(0.3, 0.6, Small.r);
        if (Peel > 0.0)
        {
            float2 Pu = At / RepeatCm[18];
            float3 Under = Colour.SampleGrad(ColourSampler, float3(Pu, 18), Ax / RepeatCm[18], Ay / RepeatCm[18]).rgb * 1.05;
            C = lerp(C, Under, Peel);
            R = lerp(R, 0.92, Peel);
        }
    }
    C *= lerp(float3(1.0, 1.0, 1.0), float3(0.72, 0.66, 0.56), saturate(Dirt * (IsCeiling ? 0.4 : 0.8)));
    if (IsFloor)
    {
        float Edge = saturate(Near * (0.25 + 0.55 * W) * (0.5 + Small.r));
        float Dust = saturate(Worn * (0.3 + 0.9 * Small.r));
        C = lerp(C, float3(0.28, 0.25, 0.20), saturate(Edge * 0.6 + Dust * 0.35));
        C = lerp(C, float3(0.40, 0.37, 0.32), saturate(Small.g * Worn) * 0.5);
        R = lerp(R, 0.9, Dust);
    }
    else if (IsCeiling)
    {
        float Ring = saturate(1.0 - abs(Big.r - 0.55) * 14.0) * 0.6 + smoothstep(0.55, 0.62, Big.r) * 0.3;
        C *= lerp(float3(1.0, 1.0, 1.0), float3(0.70, 0.60, 0.42), saturate(Ring * (W - 0.5) * 2.0));
    }
    else
    {
        float Low = saturate(1.0 - Up / (25.0 + 50.0 * W));
        float Edge = max(Low, Near * 0.8);
        C *= lerp(float3(1.0, 1.0, 1.0), float3(0.58, 0.51, 0.40), saturate(Edge * (0.3 + 0.35 * W) * (0.4 + Small.r)));
        float Band = saturate(1.0 - abs(Up - 95.0) / 75.0);
        C *= 1.0 - saturate(Small.g * Worn * (0.5 + Band)) * 0.6;
        if (Level >= 4)
        {
            float Splash = smoothstep(0.66, 0.84, Small.r) * saturate(1.0 - abs(Up - 120.0) / 110.0);
            C *= lerp(float3(1.0, 1.0, 1.0), float3(0.50, 0.36, 0.28), Splash * 0.7);
        }
    }
    R = saturate(R + Dirt * 0.2);
}

// the normal map in the world, along the same directions as the picture
float3 Perp1 = cross(N, dPx), Perp2 = cross(dPy, N);
float Det = dot(dPx, Perp2);
float Sign = Det < 0.0 ? -1.0 : 1.0;
float3 Tw = (Perp2 * Ax.x + Perp1 * Ay.x) * Sign;
float3 Bw = (Perp2 * Ax.y + Perp1 * Ay.y) * Sign;
float Longest = max(dot(Tw, Tw), dot(Bw, Bw));
if (Longest > 1e-12)
{
    float Scale = rsqrt(Longest);
    float Z = sqrt(saturate(1.0 - dot(Bump, Bump)));
    OutNormal = normalize(Tw * Scale * Bump.x + Bw * Scale * Bump.y + N * Z);
}
OutRough = clamp(R, 0.12, 1.0);
return saturate(C);
"""


def made(path, cls, factory):
    if assets.does_asset_exist(path):
        return assets.load_asset(path)
    folder, name = path.rsplit("/", 1)
    asset = tools.create_asset(name, folder, cls, factory)
    if not asset:
        raise RuntimeError(f"cannot make {path}")
    return asset


def save(asset):
    if not assets.save_loaded_asset(asset, only_if_is_dirty=False):
        raise RuntimeError(f"Failed to save {asset.get_name()}")


def texture(source, name, srgb, compression, **more):
    task = unreal.AssetImportTask()
    task.filename = str(source)
    task.destination_path = f"{FOLDER}/Textures"
    task.destination_name = name
    task.automated = True
    task.replace_existing = True
    task.save = False
    tools.import_asset_tasks([task])
    tex = assets.load_asset(f"{FOLDER}/Textures/{name}")
    if not tex:
        raise RuntimeError(f"cannot import {source}")
    tex.set_editor_property("compression_settings", compression)
    tex.set_editor_property("srgb", srgb)
    for key, value in more.items():
        tex.set_editor_property(key, value)
    save(tex)
    return tex


def textures():
    C = unreal.TextureCompressionSettings
    out = {}
    for title, suffix, srgb, compression in (("Colour", "colour", True, C.TC_DEFAULT),
                                             ("Bumps", "normal", False, C.TC_NORMALMAP),
                                             ("Rougher", "rough", False, C.TC_MASKS)):
        slices = [texture(TEXTURES / f"{name}_{suffix}.jpg", f"T_{name}_{suffix}", srgb, compression) for name, _ in LAYERS]
        array = made(f"{FOLDER}/Textures/TA_Interior{title}", unreal.Texture2DArray, unreal.Texture2DArrayFactory())
        array.set_editor_property("compression_settings", compression)
        array.set_editor_property("srgb", srgb)
        if suffix == "rough":
            array.set_editor_property("max_texture_size", 512)
        array.set_editor_property("source_textures", slices)
        save(array)
        out[title] = array
    out["Wear"] = texture(TEXTURES / "wear.jpg", "T_InteriorWear", False, C.TC_MASKS)
    return out


def no_rooms():
    """The room map a building has before the game gives it one: nothing is a room."""
    import struct
    import zlib

    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))

    png = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 4, 4, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress((b"\x00" + b"\x00" * 12) * 4)) + chunk(b"IEND", b""))
    source = Path(unreal.Paths.project_saved_dir()) / "no_rooms.png"
    source = Path(unreal.Paths.convert_relative_path_to_full(str(source)))
    source.parent.mkdir(parents=True, exist_ok=True)
    source.write_bytes(png)
    return texture(source, "T_NoRooms", False, unreal.TextureCompressionSettings.TC_VECTOR_DISPLACEMENTMAP,
                   filter=unreal.TextureFilter.TF_NEAREST)


def shell(maps):
    sys.path.insert(0, str(ROOT / "tools" / "unreal"))
    import rebuild_city_materials
    mat = rebuild_city_materials.build_building(unreal, f"{FOLDER}", lambda m: unreal.log("CITYKIT " + m))
    colour = mel.get_material_property_input_node(mat, MP.MP_BASE_COLOR)
    rough = mel.get_material_property_input_node(mat, MP.MP_ROUGHNESS)
    if not colour or not rough:
        raise RuntimeError("the facade material has no colour or roughness node")
    mat.set_editor_property("tangent_space_normal", False)
    # some library buildings may still be Nanite (P370 turns it off): without the flag they draw as the default grey
    mat.set_editor_property("used_with_nanite", True)
    row = [-600]

    def node(kind, x=-200, **values):
        made_node = mel.create_material_expression(mat, getattr(unreal, "MaterialExpression" + kind), x, row[0])
        row[0] += 130
        for key, value in values.items():
            made_node.set_editor_property(key, value)
        return made_node

    def wire(source, target, pin, out=""):
        if not mel.connect_material_expressions(source, out, target, pin):
            raise RuntimeError(f"cannot wire {source.get_name()} to {target.get_name()}.{pin}")

    def interpolated(source):
        v = node("VertexInterpolator", x=0)
        wire(source, v, "")
        return v

    data = node("AppendVector", x=-100)
    for pin, index in (("A", 0), ("B", 1)):
        wire(node("PerInstanceCustomData", data_index=index, const_default_value=0.0), data, pin)

    def vector(name, value):
        return node("VectorParameter", parameter_name=name, default_value=unreal.LinearColor(*value, 0.0))

    def texture_object(name, asset, sampler):
        return node("TextureObjectParameter", parameter_name=name, texture=asset, sampler_type=sampler)

    S = unreal.MaterialSamplerType
    inputs = [("BaseIn", colour), ("RoughIn", rough),
              ("LocalPos", interpolated(node("PreSkinnedPosition"))),
              ("LocalNormal", interpolated(node("PreSkinnedNormal"))),
              ("Data", interpolated(data)),
              ("WorldPos", node("WorldPosition")), ("NormalWS", node("VertexNormalWS")),
              ("MapOrigin", vector("MapOrigin", (0.0, 0.0, 20.0))), ("MapSize", vector("MapSize", (0.0, 0.0, 1.0))),
              ("Storeys", vector("Storeys", (330.0, 330.0, 0.0))),
              ("TrimSlot", node("ScalarParameter", parameter_name="TrimSlot", default_value=0.0)),
              ("Colour", texture_object("Colour", maps["Colour"], S.SAMPLERTYPE_COLOR)),
              ("Bumps", texture_object("Bumps", maps["Bumps"], S.SAMPLERTYPE_NORMAL)),
              ("Rougher", texture_object("Rougher", maps["Rougher"], S.SAMPLERTYPE_MASKS)),
              ("Wear", texture_object("Wear", maps["Wear"], S.SAMPLERTYPE_MASKS)),
              ("RoomMap", texture_object("RoomMap", maps["NoRooms"], S.SAMPLERTYPE_LINEAR_COLOR))]
    pins = []
    for name, _ in inputs:
        pin = unreal.CustomInput()
        pin.set_editor_property("input_name", name)
        pins.append(pin)
    outputs = []
    for name, kind in (("OutRough", ONE), ("OutNormal", THREE)):
        out = unreal.CustomOutput()
        out.set_editor_property("output_name", name)
        out.set_editor_property("output_type", kind)
        outputs.append(out)
    custom = node("Custom", x=300, code=CODE.replace("TABLES", tables()).strip(), output_type=THREE, inputs=pins,
                  additional_outputs=outputs)
    for name, source in inputs:
        wire(source, custom, name)
    for out, prop in (("return", MP.MP_BASE_COLOR), ("OutRough", MP.MP_ROUGHNESS), ("OutNormal", MP.MP_NORMAL)):
        names = ("", "return") if out == "return" else (out,)
        if not any(mel.connect_material_property(custom, name, prop) for name in names):
            raise RuntimeError(f"cannot connect {out}")
    errors = mel.recompile_material(mat)
    if errors:
        raise RuntimeError(f"the interior material does not compile: {list(errors)}")
    save(mat)


def litter_material():
    atlas = texture(LITTER / "atlas.png", "T_LitterAtlas", True, unreal.TextureCompressionSettings.TC_DEFAULT)
    mat = made(f"{FOLDER}/Materials/M_Litter", unreal.Material, unreal.MaterialFactoryNew())
    mel.delete_all_material_expressions(mat)
    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_MASKED)
    mat.set_editor_property("two_sided", True)
    mat.set_editor_property("used_with_instanced_static_meshes", True)
    sample = mel.create_material_expression(mat, unreal.MaterialExpressionTextureSample, -500, 0)
    sample.set_editor_property("texture", atlas)
    rough = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -500, 300)
    rough.set_editor_property("r", 0.72)
    mel.connect_material_property(sample, "RGB", MP.MP_BASE_COLOR)
    mel.connect_material_property(sample, "A", MP.MP_OPACITY_MASK)
    mel.connect_material_property(rough, "", MP.MP_ROUGHNESS)
    mel.recompile_material(mat)
    save(mat)
    return mat


def litter_meshes(material):
    pipe = unreal.load_asset("/Interchange/Pipelines/DefaultGLTFAssetsPipeline.DefaultGLTFAssetsPipeline")
    common = pipe.get_editor_property("common_meshes_properties")
    common.set_editor_property("import_lods", False)
    mesh_pipe = pipe.get_editor_property("mesh_pipeline")
    for key, value in (("build_nanite", False), ("max_lumen_mesh_cards", 0), ("distance_field_resolution_scale", 0.0),
                       ("collision", False), ("generate_lightmap_u_vs", False), ("build_reversed_index_buffer", False)):
        mesh_pipe.set_editor_property(key, value)
    pipe.set_editor_property("scene_name_sub_folder", False)
    pipe.set_editor_property("asset_type_sub_folders", False)
    options = unreal.InterchangePipelineStackOverride()
    options.add_pipeline(pipe)
    count = 0
    for source in sorted(LITTER.glob("*.glb")):
        name = source.stem
        folder = f"{FOLDER}/Litter/{name}"
        task = unreal.AssetImportTask()
        task.filename = str(source)
        task.destination_path = folder
        task.automated = True
        task.replace_existing = True
        task.save = True
        task.options = options
        tools.import_asset_tasks([task])
        meshes = [a for a in (assets.load_asset(p) for p in assets.list_assets(folder, recursive=True))
                  if isinstance(a, unreal.StaticMesh)]
        if len(meshes) != 1:
            raise RuntimeError(f"{name}: expected one mesh, got {len(meshes)}")
        mesh = meshes[0]
        if not assets.does_asset_exist(f"{folder}/{name}"):
            mesh = assets.duplicate_loaded_asset(mesh, f"{folder}/{name}")
        nanite = mesh.get_editor_property("nanite_settings")
        nanite.set_editor_property("enabled", False)
        mesh.set_editor_property("nanite_settings", nanite)
        for i in range(len(mesh.get_editor_property("static_materials"))):
            mesh.set_material(i, material)
        save(mesh)
        count += 1
    return count


def build():
    maps = textures()
    maps["NoRooms"] = no_rooms()
    shell(maps)
    count = litter_meshes(litter_material())
    unreal.log(f"CITYKIT interior: {len(LAYERS)} surfaces, {count} litter meshes")


if __name__ == "__main__":
    build()
