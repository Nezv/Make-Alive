"""Unreal (commandlet, with -EnablePlugins=ProceduralVegetationEditor): lists Epic's sample conifer from the Procedural
Vegetation Editor plugin and exports its twig meshes (FBX) and textures (TGA) into work/gated/P325/epic/ (P325).

    tools\\P141_Foliage_WaveThree\\epic_twig.ps1      runs this under the Unreal slot
"""
import json
from pathlib import Path

import unreal

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "work/gated/P325/epic"
SRC = "/ProceduralVegetationEditor/SampleAssets/StarterContent/ConiferTree_01"
reg = unreal.AssetRegistryHelpers.get_asset_registry()


def export(asset, path):
    task = unreal.AssetExportTask()
    task.object, task.filename, task.automated, task.replace_identical, task.prompt = asset, str(path), True, True, False
    if isinstance(asset, (unreal.StaticMesh, unreal.SkeletalMesh)):
        task.options = unreal.FbxExportOption()
        task.options.collision = False
        task.options.level_of_detail = False
    ok = unreal.Exporter.run_asset_export_task(task)
    return ok and path.exists()


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    report = []
    reg.scan_paths_synchronous([SRC], True)  # a commandlet does not scan plugin content by itself
    for data in reg.get_assets_by_path(SRC, recursive=True):
        asset = data.get_asset()
        name, cls = str(data.asset_name), asset.get_class().get_name()
        row = {"name": name, "class": cls, "path": str(data.package_name)}
        if isinstance(asset, unreal.StaticMesh):
            row["lods"] = [asset.get_num_triangles(i) for i in range(asset.get_num_lods())]
            row["materials"] = [str(m.material_interface.get_path_name()) if m.material_interface else None for m in asset.static_materials]
            row["nanite"] = asset.get_editor_property("nanite_settings").enabled
            row["bounds_cm"] = [round(v, 1) for v in (asset.get_bounding_box().max - asset.get_bounding_box().min).to_tuple()]
            row["file"] = name + ".fbx" if export(asset, OUT / (name + ".fbx")) else None
        elif isinstance(asset, unreal.SkeletalMesh):
            row["materials"] = [str(m.material_interface.get_path_name()) if m.material_interface else None for m in asset.materials]
            row["bounds_cm"] = [round(v, 1) for v in (asset.get_bounds().box_extent * 2).to_tuple()]
            if name.startswith("SKM_") or name.startswith("PVE_"):
                row["file"] = name + ".fbx" if export(asset, OUT / (name + ".fbx")) else None
        elif isinstance(asset, unreal.Texture2D):
            row["size"] = [asset.blueprint_get_size_x(), asset.blueprint_get_size_y()]
            row["srgb"] = asset.srgb
            row["file"] = name + ".tga" if export(asset, OUT / (name + ".tga")) else None
        elif isinstance(asset, unreal.MaterialInstance):
            row["parent"] = asset.parent.get_path_name() if asset.parent else None
            row["scalars"] = {str(p.parameter_info.name): p.parameter_value for p in asset.scalar_parameter_values}
            row["vectors"] = {str(p.parameter_info.name): [round(c, 3) for c in (p.parameter_value.r, p.parameter_value.g, p.parameter_value.b, p.parameter_value.a)] for p in asset.vector_parameter_values}
            row["textures"] = {str(p.parameter_info.name): p.parameter_value.get_path_name() if p.parameter_value else None for p in asset.texture_parameter_values}
        report.append(row)
        unreal.log("P325EPIC %s" % json.dumps(row))
    (OUT / "epic.json").write_text(json.dumps(report, indent=1), encoding="utf-8")
    unreal.log("P325EPIC done: %d assets" % len(report))


main()
