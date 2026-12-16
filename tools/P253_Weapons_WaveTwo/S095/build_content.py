"""Unreal editor (commandlet, no window): the plugin's content, /NightGuns/, from assets/guns/*.glb.

    -run=pythonscript -script=<this>     NIGHTGUNS_ROOT: the Make Alive folder

Meshes: <gun>/<gun>_body|_mag|_action. Materials: one master per kind, instances per gun slot.
"""
import os
from pathlib import Path

import unreal

ROOT = Path(os.environ["NIGHTGUNS_ROOT"])
NAMES = ["p19", "p90", "type95", "ak47", "asval", "usas12", "spas12", "t5000", "dragunov"]
MATS = "/NightGuns/Materials"
GUNS = "/NightGuns/Guns"

# The slots, as tools/P253_Weapons_WaveTwo/guns/slots.json.
SLOTS = {
    "metal": dict(Metallic=0.9, Rough=0.36, EdgeMetallic=1.0, EdgeRough=0.22, Edge=(0.62, 0.62, 0.64), Bare=1.0, Gain=1.0, Grime=0.45),
    "metal_worn": dict(Metallic=1.0, Rough=0.27, EdgeMetallic=1.0, EdgeRough=0.2, Edge=(0.85, 0.84, 0.82), Bare=1.0, Gain=1.0, Grime=0.35),
    "polymer": dict(Metallic=0.0, Rough=0.62, EdgeMetallic=0.0, EdgeRough=0.5, Edge=(0, 0, 0), Bare=0.0, Gain=1.9, Grime=0.4),
    "wood": dict(Metallic=0.0, Rough=0.5, EdgeMetallic=0.0, EdgeRough=0.4, Edge=(0, 0, 0), Bare=0.0, Gain=1.45, Grime=0.45),
    "rubber": dict(Metallic=0.0, Rough=0.88, EdgeMetallic=0.0, EdgeRough=0.8, Edge=(0, 0, 0), Bare=0.0, Gain=1.3, Grime=0.3),
}

tools = unreal.AssetToolsHelpers.get_asset_tools()
assets = unreal.EditorAssetLibrary
lib = unreal.MaterialEditingLibrary
P = unreal.MaterialProperty


def material(name, domain=None, blend=None, shading=None, two_sided=False):
    mat = tools.create_asset(name, MATS, unreal.Material, unreal.MaterialFactoryNew())
    if domain is not None:
        mat.set_editor_property("material_domain", domain)
    if blend is not None:
        mat.set_editor_property("blend_mode", blend)
    if shading is not None:
        mat.set_editor_property("shading_model", shading)
    mat.set_editor_property("two_sided", two_sided)
    return mat


def node(mat, cls, y=0, **props):
    made = lib.create_material_expression(mat, cls, -600, y)
    for key, value in props.items():
        made.set_editor_property(key, value)
    return made


def scalar(mat, name, value, y=0, primitive=None):
    made = node(mat, unreal.MaterialExpressionScalarParameter, y, parameter_name=name, default_value=float(value))
    if primitive is not None:
        made.set_editor_property("use_custom_primitive_data", True)
        made.set_editor_property("primitive_data_index", primitive)
    return made


def vector(mat, name, rgb, y=0):
    return node(mat, unreal.MaterialExpressionVectorParameter, y, parameter_name=name,
                default_value=unreal.LinearColor(*rgb, 1.0))


def custom(mat, code, output, inputs, y=0):
    """A line of HLSL. inputs: [(name, expression, output pin)]."""
    pins = []
    for name, _, _ in inputs:
        pin = unreal.CustomInput()
        pin.set_editor_property("input_name", name)
        pins.append(pin)
    made = node(mat, unreal.MaterialExpressionCustom, y, code=code, output_type=output, inputs=pins)
    for name, source, out in inputs:
        if not lib.connect_material_expressions(source, out, made, name):
            raise RuntimeError(f"{mat.get_name()}: cannot connect {name}")
    return made


def done(mat):
    lib.recompile_material(mat)
    assets.save_loaded_asset(mat)
    return mat


def instance(name, parent, scalars=None, vectors=None):
    made = tools.create_asset(name, MATS, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    lib.set_material_instance_parent(made, parent)
    for key, value in (scalars or {}).items():
        lib.set_material_instance_scalar_parameter_value(made, key, float(value))
    for key, value in (vectors or {}).items():
        lib.set_material_instance_vector_parameter_value(made, key, unreal.LinearColor(*value, 1.0))
    assets.save_loaded_asset(made)
    return made


F1 = unreal.CustomMaterialOutputType.CMOT_FLOAT1
F3 = unreal.CustomMaterialOutputType.CMOT_FLOAT3


def gun_materials():
    """The vertex colour is the finish (imported sRGB-coded bytes), its alpha the wear: 0.5 flat, 1 a bare
    edge, 0 a crease."""
    m = material("M_NG_Gun")
    vc = node(m, unreal.MaterialExpressionVertexColor)
    s = {k: scalar(m, k, v, 80 * i) for i, (k, v) in enumerate(
        [("Metallic", 0.9), ("Rough", 0.36), ("EdgeMetallic", 1.0), ("EdgeRough", 0.22), ("Bare", 1.0), ("Gain", 1.0), ("Grime", 0.45)])}
    edge = vector(m, "Edge", (0.62, 0.62, 0.64), 600)
    colour = custom(m, "float w = saturate((A - 0.5) * 2) * Bare; float g = saturate((0.5 - A) * 2) * Grime;\n"
                       "float3 base = pow(max(C, 0), 2.2) * Gain * (1 - g);\nreturn lerp(base, E, w);", F3,
                    [("C", vc, ""), ("A", vc, "A"), ("Gain", s["Gain"], ""), ("Grime", s["Grime"], ""), ("Bare", s["Bare"], ""), ("E", edge, "")], 0)
    metallic = custom(m, "return lerp(M, E, saturate((A - 0.5) * 2));", F1,
                      [("A", vc, "A"), ("M", s["Metallic"], ""), ("E", s["EdgeMetallic"], "")], 200)
    rough = custom(m, "return lerp(R, E, saturate((A - 0.5) * 2));", F1,
                   [("A", vc, "A"), ("R", s["Rough"], ""), ("E", s["EdgeRough"], "")], 400)
    lib.connect_material_property(colour, "", P.MP_BASE_COLOR)
    lib.connect_material_property(metallic, "", P.MP_METALLIC)
    lib.connect_material_property(rough, "", P.MP_ROUGHNESS)
    done(m)
    made = {}
    for slot, v in SLOTS.items():
        v = dict(v)
        made[slot] = instance(f"MI_Gun_{slot}", m, {k: x for k, x in v.items() if k != "Edge"}, {"Edge": v["Edge"]})

    g = material("M_NG_Glass", blend=unreal.BlendMode.BLEND_TRANSLUCENT, two_sided=False)
    g.set_editor_property("translucency_lighting_mode", unreal.TranslucencyLightingMode.TLM_SURFACE_PER_PIXEL_LIGHTING)
    lib.connect_material_property(vector(g, "Tint", (0.02, 0.06, 0.07)), "", P.MP_BASE_COLOR)
    lib.connect_material_property(scalar(g, "Rough", 0.04, 100), "", P.MP_ROUGHNESS)
    lib.connect_material_property(scalar(g, "Opacity", 0.25, 200), "", P.MP_OPACITY)
    made["glass"] = done(g)
    return made


def other_materials():
    solid = material("M_NG_Solid")
    lib.connect_material_property(vector(solid, "Colour", (0.5, 0.5, 0.5)), "", P.MP_BASE_COLOR)
    lib.connect_material_property(scalar(solid, "Metallic", 0.0, 100), "", P.MP_METALLIC)
    lib.connect_material_property(scalar(solid, "Rough", 0.6, 200), "", P.MP_ROUGHNESS)
    done(solid)
    instance("MI_Brass", solid, {"Metallic": 1.0, "Rough": 0.3}, {"Colour": (0.78, 0.5, 0.16)})
    instance("MI_Shell", solid, {"Rough": 0.45}, {"Colour": (0.35, 0.015, 0.01)})
    instance("MI_Glove", solid, {"Rough": 0.75}, {"Colour": (0.012, 0.012, 0.012)})
    instance("MI_Sleeve", solid, {"Rough": 0.9}, {"Colour": (0.035, 0.045, 0.025)})

    unlit = unreal.MaterialShadingModel.MSM_UNLIT
    # The flame: a star with a white-hot heart on a flat sheet.
    flash = material("M_NG_Flash", blend=unreal.BlendMode.BLEND_ADDITIVE, shading=unlit, two_sided=True)
    uv = node(flash, unreal.MaterialExpressionTextureCoordinate)
    flame = custom(flash,
                   "float2 p = UV * 2 - 1; float r = length(p); float a = atan2(p.y, p.x);\n"
                   "float edge = 0.72 + 0.17 * sin(a * 7 + 1.3) + 0.11 * sin(a * 13 + p.x * 9);\n"
                   "float body = saturate(1 - r / max(edge, 0.05));\n"
                   "float3 c = lerp(float3(1.0, 0.22, 0.02), float3(1.0, 0.78, 0.42), saturate(body * 1.6));\n"
                   "return c * pow(body, 1.4) * 38;", F3, [("UV", uv, "")])
    lib.connect_material_property(flame, "", P.MP_EMISSIVE_COLOR)
    done(flash)

    # Smoke and dust: a soft round puff; colour and opacity come from the primitive's own data.
    soft = material("M_NG_Soft", blend=unreal.BlendMode.BLEND_TRANSLUCENT, shading=unlit, two_sided=True)
    uv = node(soft, unreal.MaterialExpressionTextureCoordinate)
    r, g, b, o = [scalar(soft, n, d, 100 * i, primitive=i) for i, (n, d) in enumerate((("R", 0.4), ("G", 0.4), ("B", 0.4), ("O", 0.3)))]
    colour = custom(soft, "return float3(R, G, B);", F3, [("R", r, ""), ("G", g, ""), ("B", b, "")], 500)
    alpha = custom(soft, "float2 p = UV * 2 - 1; float n = 0.8 + 0.2 * sin(p.x * 7) * sin(p.y * 9 + p.x * 3);\n"
                         "return saturate(1 - dot(p, p)) * n * O;", F1, [("UV", uv, ""), ("O", o, "")], 700)
    lib.connect_material_property(colour, "", P.MP_EMISSIVE_COLOR)
    lib.connect_material_property(alpha, "", P.MP_OPACITY)
    done(soft)

    glow = material("M_NG_Glow", shading=unlit)
    r, g, b = [scalar(glow, n, d, 100 * i, primitive=i) for i, (n, d) in enumerate((("R", 5), ("G", 3), ("B", 1)))]
    colour = custom(glow, "return float3(R, G, B);", F3, [("R", r, ""), ("G", g, ""), ("B", b, "")], 500)
    lib.connect_material_property(colour, "", P.MP_EMISSIVE_COLOR)
    done(glow)

    # A bullet hole: a deferred decal, black in the middle, a broken lighter rim round it.
    hole = material("M_NG_Hole", domain=unreal.MaterialDomain.MD_DEFERRED_DECAL, blend=unreal.BlendMode.BLEND_TRANSLUCENT)
    uv = node(hole, unreal.MaterialExpressionTextureCoordinate)
    shape = ("float2 p = UV * 2 - 1; float a = atan2(p.y, p.x);\n"
             "float r = length(p) * (1 + 0.18 * sin(a * 5) + 0.12 * sin(a * 11 + 2));\n")
    colour = custom(hole, shape + "return lerp(float3(0.004, 0.004, 0.004), float3(0.16, 0.15, 0.13), smoothstep(0.3, 0.55, r));", F3, [("UV", uv, "")])
    alpha = custom(hole, shape + "return saturate(1 - smoothstep(0.55, 0.9, r));", F1, [("UV", uv, "")], 300)
    lib.connect_material_property(colour, "", P.MP_BASE_COLOR)
    lib.connect_material_property(alpha, "", P.MP_OPACITY)
    lib.connect_material_property(scalar(hole, "Rough", 0.9, 500), "", P.MP_ROUGHNESS)
    done(hole)


def import_gun(name, slots):
    task = unreal.AssetImportTask()
    task.filename = str(ROOT / f"assets/guns/{name}.glb")
    task.destination_path = f"{GUNS}/{name}/import"
    task.automated = True
    task.replace_existing = True
    task.save = True
    tools.import_asset_tasks([task])
    found = [assets.load_asset(p) for p in assets.list_assets(task.destination_path, recursive=True)]
    meshes = [a for a in found if isinstance(a, unreal.StaticMesh)]
    for mesh in meshes:
        part = next(p for p in ("body", "action", "mag") if mesh.get_name().lower().endswith(p))
        for i, slot in enumerate(mesh.get_editor_property("static_materials")):
            wanted = str(slot.get_editor_property("imported_material_slot_name")).lower()
            key = next((k for k in sorted(slots, key=len, reverse=True) if wanted.startswith(k)), None)
            if key is None:
                raise RuntimeError(f"{name} {part}: unknown slot {wanted}")
            mesh.set_material(i, slots[key])
        nanite = mesh.get_editor_property("nanite_settings")
        nanite.set_editor_property("enabled", False)  # small, near and moving: plain meshes
        mesh.set_editor_property("nanite_settings", nanite)
        at = f"{GUNS}/{name}/{name}_{part}"
        if not assets.rename_asset(mesh.get_path_name(), at):
            raise RuntimeError(f"cannot move {mesh.get_path_name()} to {at}")
        assets.save_asset(at)
        box = assets.load_asset(at).get_bounding_box()
        unreal.log(f"NG {name}_{part}: x {box.min.x:.1f}..{box.max.x:.1f} y {box.min.y:.1f}..{box.max.y:.1f} z {box.min.z:.1f}..{box.max.z:.1f}")
    want = 3 if name != "spas12" else 2
    if len(meshes) != want:
        raise RuntimeError(f"{name}: {len(meshes)} meshes, expected {want}: {[a.get_name() for a in found]}")


LOOT = "/NightGuns/Loot"
S081 = ROOT / "models/night/S081"


def import_loot(name, slots):
    """F007 (S081 joined): a silencer or a box of ammo, one mesh, from models/night/S081 (tools/P253_Weapons_WaveFour/S081/make.py)."""
    glb = S081 / f"{name}.glb"
    if not glb.exists():
        unreal.log_warning(f"NG loot: no {glb} (python tools/P253_Weapons_WaveFour/S081/make.py): skipped")
        return
    task = unreal.AssetImportTask()
    task.filename = str(glb)
    task.destination_path = f"{LOOT}/import_{name}"
    task.automated = True
    task.replace_existing = True
    task.save = True
    tools.import_asset_tasks([task])
    found = [assets.load_asset(p) for p in assets.list_assets(task.destination_path, recursive=True)]
    meshes = [a for a in found if isinstance(a, unreal.StaticMesh)]
    if len(meshes) != 1:
        raise RuntimeError(f"{name}: {len(meshes)} meshes: {[a.get_name() for a in found]}")
    mesh = meshes[0]
    for i, slot in enumerate(mesh.get_editor_property("static_materials")):
        wanted = str(slot.get_editor_property("imported_material_slot_name")).lower()
        key = next((k for k in sorted(slots, key=len, reverse=True) if wanted.startswith(k)), None)
        if key is None:
            raise RuntimeError(f"{name}: unknown slot {wanted}")
        mesh.set_material(i, slots[key])
    nanite = mesh.get_editor_property("nanite_settings")
    nanite.set_editor_property("enabled", False)
    mesh.set_editor_property("nanite_settings", nanite)
    at = f"{LOOT}/{name}"
    if not assets.rename_asset(mesh.get_path_name(), at):
        raise RuntimeError(f"cannot move {mesh.get_path_name()} to {at}")
    assets.save_asset(at)
    box = assets.load_asset(at).get_bounding_box()
    unreal.log(f"NG loot {name}: x {box.min.x:.1f}..{box.max.x:.1f} y {box.min.y:.1f}..{box.max.y:.1f} z {box.min.z:.1f}..{box.max.z:.1f}")


def main():
    if assets.does_directory_exist("/NightGuns/Materials") or assets.does_directory_exist("/NightGuns/Guns"):
        raise RuntimeError("content already built: delete the plugin's Content folder first")
    slots = gun_materials()
    other_materials()
    for name in NAMES:
        import_gun(name, slots)
    for name in NAMES:
        if name != "asval":                      # the AS Val is built with its silencer
            import_loot(f"sil_{name}", slots)
    for cal in ["9x19", "57x28", "58x42", "762x39", "9x39", "12ga", "338", "762x54r"]:
        import_loot(f"box_{cal}", slots)
    unreal.log("NG CONTENT built")


main()
