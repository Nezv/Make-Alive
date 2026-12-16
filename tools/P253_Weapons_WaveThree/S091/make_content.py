"""Unreal editor (commandlet), in the scratch project: the scope's material into the plugin's content, the two
scoped guns and a test material into /Game/Night/S091 (scratch only)."""
from pathlib import Path

import unreal

ROOT = Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())).resolve().parents[3]
HLSL = (ROOT / "tools/P253_Weapons_WaveThree/S091/scope.hlsl").read_text()

tools = unreal.AssetToolsHelpers.get_asset_tools()
assets = unreal.EditorAssetLibrary
lib = unreal.MaterialEditingLibrary


def fresh(name, folder):
    path = f"{folder}/{name}"
    if assets.does_asset_exist(path):
        assets.delete_asset(path)
    return tools.create_asset(name, folder, unreal.Material, unreal.MaterialFactoryNew())


def scope_material():
    mat = fresh("M_Scope", "/MakeAliveScope")
    mat.set_editor_property("material_domain", unreal.MaterialDomain.MD_POST_PROCESS)
    mat.set_editor_property("blendable_location", unreal.BlendableLocation.BL_SCENE_COLOR_AFTER_TONEMAPPING)

    custom = lib.create_material_expression(mat, unreal.MaterialExpressionCustom, -350, 0)
    custom.set_editor_property("code", HLSL)
    custom.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT3)
    inputs = []
    wires = []

    def add(name, node, output=""):
        pin = unreal.CustomInput()
        pin.set_editor_property("input_name", name)
        inputs.append(pin)
        wires.append((node, output, name))

    def node(cls, y):
        return lib.create_material_expression(mat, cls, -800, y)

    uv = node(unreal.MaterialExpressionScreenPosition, -400)
    add("UV", uv, "ViewportUV")
    scene = node(unreal.MaterialExpressionSceneTexture, -250)
    scene.set_editor_property("scene_texture_id", unreal.SceneTextureId.PPI_POST_PROCESS_INPUT0)
    add("Scene", scene, "Color")
    tex = node(unreal.MaterialExpressionTextureObjectParameter, -80)
    tex.set_editor_property("parameter_name", "ScopeTex")
    tex.set_editor_property("texture", assets.load_asset("/Engine/EngineResources/WhiteSquareTexture"))
    add("ScopeTex", tex)
    y = 80
    for name, value in (("ViewSize", (1920, 1080)), ("Centre", (960, 540)), ("ShadowOffset", (0, 0))):
        vec = node(unreal.MaterialExpressionVectorParameter, y)
        vec.set_editor_property("parameter_name", name)
        vec.set_editor_property("default_value", unreal.LinearColor(value[0], value[1], 0, 0))
        add(name, vec)
        y += 220
    for name, value in (("Radius", 440), ("Shown", 1), ("Surround", 1), ("Picture", 1), ("Reticle", 0),
                        ("ReticleLight", 0)):
        scalar = node(unreal.MaterialExpressionScalarParameter, y)
        scalar.set_editor_property("parameter_name", name)
        scalar.set_editor_property("default_value", float(value))
        add(name, scalar)
        y += 100
    custom.set_editor_property("inputs", inputs)
    for source, output, name in wires:
        if not lib.connect_material_expressions(source, output, custom, name):
            raise RuntimeError(f"could not wire {name} from output {output!r}")
    lib.connect_material_property(custom, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    lib.recompile_material(mat)
    assets.save_loaded_asset(mat)
    unreal.log("SCOPE material saved")


def target_material():
    """Flat unlit magenta: the measuring board check.py looks for."""
    mat = fresh("M_Target", "/Game/Night/S091")
    mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    colour = lib.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -350, 0)
    colour.set_editor_property("constant", unreal.LinearColor(1.0, 0.0, 1.0, 1.0))
    lib.connect_material_property(colour, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    lib.recompile_material(mat)
    assets.save_loaded_asset(mat)


def guns():
    for gun in ("t5000", "dragunov"):
        folder = f"/Game/Night/S091/Guns/{gun}"
        if assets.does_directory_exist(folder):
            continue
        task = unreal.AssetImportTask()
        task.filename = str(ROOT / f"assets/guns/{gun}.glb")
        task.destination_path = folder
        task.automated = True
        task.replace_existing = True
        task.save = True
        tools.import_asset_tasks([task])
        meshes = [p for p in assets.list_assets(folder, recursive=True)
                  if isinstance(assets.load_asset(p), unreal.StaticMesh)]
        for path in meshes:
            mesh = assets.load_asset(path)
            box = mesh.get_bounding_box()
            unreal.log(f"SCOPE gun {path} x {box.min.x:.1f} {box.max.x:.1f} y {box.min.y:.1f} {box.max.y:.1f} "
                       f"z {box.min.z:.1f} {box.max.z:.1f}")


scope_material()
target_material()
guns()
unreal.log("SCOPE content done")
