"""Unreal editor: the buildings' materials, by slot name and sector (F006).

Run inside the editor by tools/night/S089/place.py (part of `tools\\unreal.ps1 -Night`, so also of `-Build`).
One master material, /MALighting/Materials/M_MABuilding, draws plaster, brick, stone, concrete, wood, painted and
bare metal, roof tiles, sheet metal and tar from the world position (the building meshes have no UVs); its code is
unreal/Plugins/MALighting/Shaders/MABuilding.ush. Each building's each slot gets one instance of it: the kind of
stuff and the colours come from the building's sector, style and seed, as the old game's picked them
(game/world/materials.gd, read as a reference: its numbers are here, nothing of it is loaded).
"""
import hashlib
import random

import unreal

DIR = "/MALighting/Materials"
INSTANCES = DIR + "/Buildings"
INCLUDE = "/Plugin/MALighting/MABuilding.ush"
SLOTS = ["wall", "wall_alt", "trim", "frame", "glass", "roof", "metal", "ground", "interior_wall", "floor"]

lib = unreal.MaterialEditingLibrary
assets = unreal.EditorAssetLibrary
tools = unreal.AssetToolsHelpers.get_asset_tools()
Prop = unreal.MaterialProperty
OUT1 = unreal.CustomMaterialOutputType.CMOT_FLOAT1
OUT3 = unreal.CustomMaterialOutputType.CMOT_FLOAT3

# pattern numbers are those of MABuilding.ush
KINDS = {
    "plaster": dict(pattern=0, variant=0, rough=0.9, metal=0.0, relief=1.0),
    "plaster_rough": dict(pattern=0, variant=1, rough=0.95, metal=0.0, relief=1.2),
    "plaster_painted": dict(pattern=0, variant=2, rough=0.72, metal=0.0, relief=0.8),
    "brick_running": dict(pattern=1, variant=0, rough=0.88, metal=0.0, relief=1.2),
    "brick_flemish": dict(pattern=1, variant=1, rough=0.88, metal=0.0, relief=1.2),
    "brick_english": dict(pattern=1, variant=2, rough=0.88, metal=0.0, relief=1.2),
    "ashlar": dict(pattern=2, variant=0, rough=0.8, metal=0.0, relief=1.0),
    "rubble": dict(pattern=3, variant=0, rough=0.9, metal=0.0, relief=1.6),
    "concrete": dict(pattern=4, variant=0, rough=0.85, metal=0.0, relief=0.8),
    "concrete_board": dict(pattern=4, variant=1, rough=0.88, metal=0.0, relief=0.9),
    "paving": dict(pattern=4, variant=0, rough=0.9, metal=0.0, relief=1.0, scale=0.4),
    "wood": dict(pattern=5, variant=0, rough=0.8, metal=0.0, relief=1.0),
    "wood_painted": dict(pattern=5, variant=1, rough=0.55, metal=0.0, relief=0.6),
    "siding": dict(pattern=5, variant=2, rough=0.7, metal=0.0, relief=1.2),
    "metal_painted": dict(pattern=6, variant=0, rough=0.45, metal=0.0, relief=0.6),
    "metal_bare": dict(pattern=6, variant=1, rough=0.35, metal=0.9, relief=0.3),
    "tiles_clay": dict(pattern=7, variant=0, rough=0.75, metal=0.0, relief=2.0),
    "tiles_slate": dict(pattern=7, variant=1, rough=0.55, metal=0.0, relief=1.6),
    "sheet_corrugated": dict(pattern=8, variant=0, rough=0.4, metal=0.85, relief=2.5),
    "sheet_seam": dict(pattern=8, variant=1, rough=0.35, metal=0.85, relief=1.5),
    "tar": dict(pattern=9, variant=0, rough=0.92, metal=0.0, relief=0.8),
    "plain": dict(pattern=10, variant=0, rough=0.85, metal=0.0, relief=0.15),
    "plain_floor": dict(pattern=10, variant=0, rough=0.6, metal=0.0, relief=0.2),
}

AGE = {"old_town": 0.75, "centre": 0.3, "modern": 0.2, "suburb": 0.4, "industrial": 0.9}

PALETTES = {
    "old_town": {
        "plaster": {"res": ["d9c7a0", "c98f6b", "e8c96f", "d6a6a0", "cfb08a", "e0d6c2", "b8875a"],
                    "com": ["e0d6c2", "d9c7a0", "cfb08a", "c98f6b", "d6b98a"]},
        "brick": ["8e4a32", "9c5a3c", "7a4030", "a0634a", "86503a"],
        "stone": ["b8a888", "a89878", "c2b494", "9e8f74"],
        "concrete": ["9a948a", "a49d90"],
        "siding": ["cfb08a", "8fa08a", "c98f6b"],
        "sheet": ["8a8478", "6e7468"],
        "trim": ["efeae0", "e6dcc6", "d8ccb0", "cbbd9e"],
        "frame": {"res": ["3d5a45", "6b3a2a", "efeae0", "4a3a2c", "2f4a5a"], "com": ["2b2b2b", "3d5a45", "6b3a2a", "4a3a2c"]},
        "tiles": ["a85a3a", "94503a", "b0664a"],
        "slate": ["4a4e54", "545a5e"],
        "tar": ["3a3836", "403c38"],
        "metal": ["2a2a2a", "33402f", "4a2a22", "2e3438"],
        "ground": ["8e8a83", "857f76", "948c80"],
        "interior": ["d8cdb8", "cbbfa6", "e0d6c2", "c9b99e"],
        "floor": ["7a5a40", "8a6a4a", "9a8a78", "6e5038"],
    },
    "centre": {
        "plaster": {"res": ["e0d6c2", "b5c4d6", "8fb3a8", "c4b5d9", "9fb7c9", "ece6da", "d9c7a0"],
                    "com": ["ece9e2", "e0d6c2", "d4d2cc", "c8ccd0", "e6e0d2"]},
        "brick": ["a86a4e", "8a5a48", "b07a5e", "9a6650"],
        "stone": ["d2cab8", "c8c0ae", "dcd6c8", "bfb8a8"],
        "concrete": ["b8b4ac", "c4c0b8"],
        "siding": ["e0d6c2", "b5c4d6"],
        "sheet": ["a0a4a8", "8a9096"],
        "trim": ["f4f1ea", "e8e4dc", "dcd8d0"],
        "frame": {"res": ["efeae0", "30343a", "5a6470", "3d4a42"], "com": ["22262b", "50565e", "30343a"]},
        "tiles": ["b0683f", "a05a3a"],
        "slate": ["50555c", "5a5e64", "464a50"],
        "tar": ["454545", "4a4846"],
        "metal": ["a8acb0", "8a9096", "6a6e72"],
        "ground": ["b4b0a8", "a8a49c", "bcb8b0"],
        "interior": ["e8e4dc", "dcd8d0", "e0d6c2", "d4d8dc"],
        "floor": ["8a7a68", "9a9690", "6e5a48", "b0a898"],
    },
    "modern": {
        "plaster": {"res": ["ece9e2", "d0d0cc", "e0d6c2", "c4ccd2"], "com": ["ece9e2", "d0d0cc", "c0c4c8"]},
        "brick": ["9a5a44", "b07050", "8a6a5a"],
        "stone": ["d0ccc2", "bcb8ae"],
        "concrete": ["b8b4ac", "a8a49c", "c4c0b8", "9c9a94"],
        "siding": ["8a8e92", "c4b8a4"],
        "sheet": ["a0a4a8", "6e747a"],
        "trim": ["dcdad4", "c8c6c0", "eae8e2"],
        "frame": {"res": ["2a2d30", "9aa0a6", "eae8e2"], "com": ["2a2d30", "4a4e52", "9aa0a6"]},
        "tiles": ["8a5a44"],
        "tar": ["4a4a4a", "525250"],
        "metal": ["b0b4b8", "9a9ea2", "7a7e82"],
        "ground": ["b8b4ac", "a8a49c"],
        "interior": ["eceae6", "e0e0dc", "d8dcd8"],
        "floor": ["a8a49c", "8a7a68", "c0bcb4"],
    },
    "suburb": {
        "plaster": {"res": ["a8b88a", "e8c96f", "b5c4d6", "d6a6a0", "e0d6c2", "c4b5d9", "9fb7c9"],
                    "com": ["e0d6c2", "ece6da", "d9c7a0"]},
        "brick": ["a0604a", "8e5a44", "b0745a"],
        "stone": ["c2b494", "b0a284"],
        "concrete": ["b0aca4"],
        "siding": ["efeae0", "b5c4d6", "a8b88a", "e8c96f", "d6a6a0"],
        "sheet": ["8a9096"],
        "trim": ["f4f1ea", "efeae0"],
        "frame": {"res": ["f4f1ea", "efeae0", "3d5a45"], "com": ["30343a", "f4f1ea"]},
        "tiles": ["a85a3a", "b0664a", "8a4a34"],
        "slate": ["4a4e54"],
        "tar": ["3e3e3e"],
        "metal": ["9a9ea2", "e8e8e4"],
        "ground": ["a8a49c", "9a9690"],
        "interior": ["ece6da", "e0d6c2", "dce4dc"],
        "floor": ["8a6a4a", "9a7a58"],
    },
    "industrial": {
        "plaster": {"res": ["b0a898", "a8a090"], "com": ["b8b4ac", "a8a49c"]},
        "brick": ["8a4430", "7a3c2c", "94503a", "6e3a2c"],
        "stone": ["9a9080", "8a8274"],
        "concrete": ["9c9a94", "a8a49c", "8e8c86"],
        "siding": ["7a7e72"],
        "sheet": ["a0a4a8", "6e7a70", "8a6e5a", "5a6a78"],
        "trim": ["b8b4ac", "a8a49c"],
        "frame": {"res": ["2f3a40", "3a3a3a"], "com": ["2f3a40", "3a3a3a", "5a4a3a"]},
        "tiles": ["8a5040"],
        "tar": ["363636", "3e3c3a"],
        "metal": ["8a8e92", "6a6e72"],
        "ground": ["8a8680", "7e7a74"],
        "interior": ["c8c4bc", "b8b4ac"],
        "floor": ["8a8680", "7a766e"],
    },
}


def rng(spec, what):
    key = f"{what}:{spec.get('seed', 0)}:{spec.get('id', '')}"
    return random.Random(int(hashlib.md5(key.encode()).hexdigest()[:12], 16))


def wall_kind(wall, sector, r):
    if wall == "brick":
        if sector == "old_town":
            return "brick_flemish" if r.random() < 0.4 else "brick_running"
        if sector == "industrial":
            return "brick_english" if r.random() < 0.5 else "brick_running"
        return "brick_running"
    if wall == "stone":
        return "rubble" if sector in ("old_town", "industrial") and r.random() < 0.3 else "ashlar"
    if wall == "panel":
        return "concrete_board" if r.random() < 0.35 else "concrete"
    if wall == "siding":
        return "siding"
    if wall == "corrugated":
        return "sheet_corrugated"
    if wall == "curtain":
        return "metal_bare"
    if sector in ("old_town", "industrial"):
        return "plaster_painted" if r.random() < 0.6 else "plaster_rough"
    if sector == "suburb":
        return "plaster_rough" if r.random() < 0.4 else "plaster_painted"
    return "plaster" if r.random() < 0.6 else "plaster_painted"


def kinds(spec):
    sector = spec.get("sector", "old_town")
    style = spec.get("style") or {}
    use = spec.get("use", "mixed")
    r = rng(spec, "kinds")
    base = style.get("base")
    wall = style.get("wall", "render")
    alt = base.get("wall", style.get("wall_alt", "brick")) if isinstance(base, dict) else style.get("wall_alt", "render")
    out = {
        "wall": wall_kind(wall, sector, r),
        "wall_alt": wall_kind(alt, sector, r),
        "glass": "glass",
        "ground": "paving",
        "interior_wall": "plain",
        "floor": "plain_floor",
    }
    if wall == "curtain":
        out["wall"] = "metal_bare"
    out["trim"] = "concrete" if sector in ("modern", "industrial") else "plaster_painted"
    painted_frames = sector in ("old_town", "suburb") or (sector == "centre" and use != "commercial")
    out["frame"] = "wood_painted" if painted_frames else "metal_painted"
    out["metal"] = "metal_painted" if sector in ("old_town", "suburb") else "metal_bare"
    roof = (spec.get("roof") or {}).get("kind", "parapet")
    if roof == "hip":
        if sector == "centre":
            out["roof"] = "tiles_slate" if r.random() < 0.6 else "tiles_clay"
        elif sector in ("industrial", "modern"):
            out["roof"] = "sheet_seam"
        else:
            out["roof"] = "tiles_clay" if r.random() < 0.8 else "tiles_slate"
    else:
        out["roof"] = "tar"
    return out


def family(kind):
    if kind.startswith("plaster"):
        return "plaster"
    if kind.startswith("brick"):
        return "brick"
    if kind in ("ashlar", "rubble"):
        return "stone"
    if kind.startswith("concrete"):
        return "concrete"
    if kind.startswith("sheet"):
        return "sheet"
    if kind.startswith("tiles"):
        return "slate" if kind == "tiles_slate" else "tiles"
    return {"siding": "siding", "tar": "tar", "paving": "ground", "plain": "interior", "plain_floor": "floor",
            "metal_bare": "metal", "metal_painted": "metal", "wood": "frame", "wood_painted": "frame"}.get(kind, "plaster")


def hex_rgb(h):
    return tuple(int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4))


def to_linear(c):
    return tuple((v / 12.92) if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in c)


def darken(c, amount):
    return tuple(v * (1.0 - amount) for v in c)


def mix(a, b, t):
    return tuple(x + (y - x) * t for x, y in zip(a, b))


def colours(spec, kind_of):
    sector = spec.get("sector", "old_town")
    pal = PALETTES.get(sector, PALETTES["old_town"])
    use = spec.get("use", "mixed")
    r = rng(spec, "colors")
    out = {}
    for slot in SLOTS:
        if slot == "glass":
            continue
        fam = family(kind_of[slot])
        if slot in ("frame", "trim", "metal") and fam != "concrete":
            fam = slot
        lst = pal.get(fam, PALETTES["old_town"].get(fam, ["c0c0c0"]))
        if isinstance(lst, dict):
            key = "com" if use == "commercial" else "res"
            if slot == "frame" and use == "mixed":
                key = "com"
            lst = lst[key]
        out[slot] = hex_rgb(lst[r.randrange(len(lst))])
    if kind_of["wall_alt"] == kind_of["wall"] and out["wall_alt"] == out["wall"]:
        out["wall_alt"] = darken(out["wall"], 0.12)
    return out


def second(kind, colour, age):
    fam = family(kind)
    if fam == "brick":
        return mix(hex_rgb("c8c0b0"), hex_rgb("8a8274"), age)
    if fam == "stone":
        return darken(colour, 0.35)
    if fam in ("concrete", "ground"):
        return darken(colour, 0.3)
    if fam == "tar":
        return hex_rgb("2a2826")
    if fam == "metal":
        return hex_rgb("5a4a40") if kind == "metal_painted" else colour
    if fam == "frame":
        return hex_rgb("6b5440")
    if fam == "siding":
        return hex_rgb("8a7a66")
    return mix(colour, hex_rgb("9a948a"), 0.6)  # plaster: grey render under the paint


# ---- the master material -------------------------------------------------------------------------------------

CODE = """float Rough, Ao;
float3 Nrm;
float3 Albedo = MABuildingSurface(Position, Face, (int)(Pattern + 0.5), (int)(Variant + 0.5), C1, C2, Age, Scale, Relief,
	Seed, GroundZ, Rough, Nrm, Ao);
OutRough = Rough;
OutNormal = Nrm;
OutAo = Ao;
return Albedo;"""


def fresh(name, cls=unreal.Material, factory=None, where=DIR):
    path = f"{where}/{name}"
    if assets.does_asset_exist(path):
        assets.delete_asset(path)
    made = tools.create_asset(name, where, cls, factory or unreal.MaterialFactoryNew())
    if not made:
        raise RuntimeError(f"cannot make {path}")
    return made


def master():
    mat = fresh("M_MABuilding")
    mat.set_editor_property("two_sided", True)
    mat.set_editor_property("tangent_space_normal", False)
    y = [0]

    def node(cls, x=-900, **props):
        n = lib.create_material_expression(mat, cls, x, y[0])
        y[0] += 120
        for k, v in props.items():
            n.set_editor_property(k, v)
        return n

    def scalar(name, default):
        return node(unreal.MaterialExpressionScalarParameter, parameter_name=name, default_value=default)

    def vector(name, default):
        return node(unreal.MaterialExpressionVectorParameter, parameter_name=name,
                    default_value=unreal.LinearColor(*default, 1.0))

    inputs = [("Position", node(unreal.MaterialExpressionWorldPosition), ""),
              ("Face", node(unreal.MaterialExpressionVertexNormalWS), ""),
              ("Pattern", scalar("Pattern", 0.0), ""), ("Variant", scalar("Variant", 0.0), ""),
              ("Scale", scalar("Scale", 1.0), ""), ("Relief", scalar("Relief", 1.0), ""),
              ("Age", scalar("Age", 0.4), ""), ("Seed", scalar("Seed", 0.0), ""),
              ("GroundZ", scalar("GroundZ", 0.0), ""),
              ("C1", vector("C1", (0.5, 0.5, 0.5)), ""), ("C2", vector("C2", (0.3, 0.3, 0.3)), "")]
    pins = []
    for name, _, _ in inputs:
        pin = unreal.CustomInput()
        pin.set_editor_property("input_name", name)
        pins.append(pin)
    extra = []
    for name, kind in (("OutRough", OUT1), ("OutNormal", OUT3), ("OutAo", OUT1)):
        out = unreal.CustomOutput()
        out.set_editor_property("output_name", name)
        out.set_editor_property("output_type", kind)
        extra.append(out)
    custom = node(unreal.MaterialExpressionCustom, -400, inputs=pins, additional_outputs=extra, output_type=OUT3,
                  include_file_paths=[INCLUDE], code=CODE)
    for name, source, out in inputs:
        if not lib.connect_material_expressions(source, out, custom, name):
            raise RuntimeError(f"cannot wire {name}")
    for out, prop in (("", Prop.MP_BASE_COLOR), ("OutRough", Prop.MP_ROUGHNESS), ("OutNormal", Prop.MP_NORMAL),
                      ("OutAo", Prop.MP_AMBIENT_OCCLUSION)):
        if not lib.connect_material_property(custom, out, prop):
            raise RuntimeError(f"cannot wire {out}")
    if not lib.connect_material_property(scalar("Metal", 0.0), "", Prop.MP_METALLIC):
        raise RuntimeError("cannot wire metal")
    lib.recompile_material(mat)
    assets.save_loaded_asset(mat)
    return mat


def shader_seed(spec):
    return (float(spec.get("seed", 0)) * 0.618034) % 97.0


def instance(parent, name, kind, colour, age, seed, ground_z=0.0):
    k = KINDS[kind]
    mi = fresh(name, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew(), INSTANCES)
    lib.set_material_instance_parent(mi, parent)
    values = dict(Pattern=k["pattern"], Variant=k["variant"], Scale=k.get("scale", 1.0), Relief=k["relief"], Age=age,
                  Seed=seed, GroundZ=ground_z, Metal=k["metal"])
    for key, value in values.items():
        lib.set_material_instance_scalar_parameter_value(mi, key, float(value))
    lib.set_material_instance_vector_parameter_value(mi, "C1", unreal.LinearColor(*to_linear(colour), 1.0))
    lib.set_material_instance_vector_parameter_value(mi, "C2", unreal.LinearColor(*to_linear(second(kind, colour, age)), 1.0))
    assets.save_loaded_asset(mi)
    return mi


def building_set(parent, spec):
    """{slot: material instance} for one building (the glass is left out: it is the glass plugin's)."""
    k = kinds(spec)
    c = colours(spec, k)
    age = AGE.get(spec.get("sector", "old_town"), 0.5)
    seed = shader_seed(spec)
    out = {}
    for slot in SLOTS:
        if slot == "glass":
            continue
        out[slot] = instance(parent, f"MI_{spec['id']}_{slot}", k[slot], c[slot], age, seed)
    return out, k, c


def flat_instance(parent, name, kind, hex_colour, age=0.5, seed=1.0):
    return instance(parent, name, kind, hex_rgb(hex_colour), age, seed)
