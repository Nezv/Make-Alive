"""Imports T_Survivor_Noise.png as /Game/Authored/Characters/Mutable/T_Survivor_Noise (linear, mask compression). Live editor script."""
import unreal
from pathlib import Path
src = Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())).parent / "tools/P258_Clothes_WaveThree/characters/mutable/T_Survivor_Noise.png"
t = unreal.AssetImportTask(); t.filename = str(src); t.destination_path = "/Game/Authored/Characters/Mutable"; t.destination_name = "T_Survivor_Noise"
t.automated = True; t.replace_existing = True; t.save = False
unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t])
tex = unreal.load_asset("/Game/Authored/Characters/Mutable/T_Survivor_Noise")
tex.set_editor_property("srgb", False)
tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_MASKS)
tex.set_editor_property("mip_gen_settings", unreal.TextureMipGenSettings.TMGS_FROM_TEXTURE_GROUP)
unreal.EditorAssetLibrary.save_loaded_asset(tex)
unreal.log("NOISE imported %s" % tex)
