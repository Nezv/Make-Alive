"""P345: enable (or disable) Nanite on the imported drawn building meshes in /Game/CityLib.

Run in the open Unreal editor through live.py (the static mesh editor subsystem is needed to rebuild the
Nanite render data; a -run=pythonscript commandlet has no such subsystem):

    python tools\\unreal\\live.py run tools\\P345_DrawCall_WaveOne\\enable_nanite.py

or, with city_library.py (tools\\unreal.ps1 -CityLib), Nanite is built during import instead
(MA_CITYLIB_NANITE=1, the default; MA_CITYLIB_NANITE=0 keeps the old Nanite-off import).

What it does, per drawn mesh /Game/CityLib/lib_###/lib_### (never the _col collision mesh, never CityLibrary):
    subsys = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)      # UE 5.8 editor only
    settings = subsys.get_nanite_settings(mesh)                                  # FMeshNaniteSettings
    settings.set_editor_property("enabled", True)
    settings.set_editor_property("generate_fallback", unreal.NaniteGenerateFallback.ENABLED)
    settings.set_editor_property("fallback_target", unreal.NaniteFallbackTarget.PERCENT_TRIANGLES)
    settings.set_editor_property("fallback_percent_triangles", 1.0)             # full LOD0 stand-in for SM5/DX11
    subsys.set_nanite_settings(mesh, settings, True)                             # bApplyChanges=True rebuilds Nanite
    unreal.EditorAssetLibrary.save_loaded_asset(mesh)

Set MA_NANITE_OFF=1 to turn Nanite off again (settings.enabled False).

Runtime requirement: Nanite renders only on SM6/D3D12 (RHI feature level >= ERHIFeatureLevel::SM6; see
unreal/Source/MakeAlive/Game/Options.cpp HasSM6). The packaged game ships both PCD3D_SM6 and SM5
(DefaultEngine.ini: DefaultGraphicsRHI=DX12, +D3D12TargetedShaderFormats=PCD3D_SM6); the game's *look* defaults
to the SM5 lighting preset (r.Shadow.Virtual.Enable=0, Lumen off; Options Apply's "Lighting" row switches
Lumen/virtual shadows on only when HasSM6()), but that preset choice is independent of Nanite: on an SM6/DX12
capable card Nanite draws whatever the Lighting row says. On an SM5/DX11 machine the mesh draws its fallback
mesh (kept at 100% of LOD0 triangles), which costs as much as Nanite off. Nanite does NOT need the High
lighting preset; Lumen/virtual shadows do.
"""
import os

import unreal


def main():
    assets = unreal.EditorAssetLibrary
    subsys = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem) if hasattr(unreal, "StaticMeshEditorSubsystem") else None
    want = os.environ.get("MA_NANITE_OFF", "").strip().lower() not in ("1", "true", "on", "yes")
    if subsys is None:
        unreal.log_warning("P345 NANITE no StaticMeshEditorSubsystem (commandlet?): settings can be written but "
                           "Nanite data is NOT rebuilt; run this script in the editor via live.py")
    done, skipped, failed = [], [], []
    paths = assets.list_assets("/Game/CityLib", recursive=True, include_folder=False)
    for path in paths:
        pkg = path.split(".")[0]
        parts = pkg.split("/")
        name = parts[-1]
        # only the drawn lib_### mesh directly in its own folder; skips lib_###_col and _Import leftovers
        if len(parts) < 4 or parts[-2] != name or not name.startswith("lib_"):
            continue
        mesh = assets.load_asset(pkg)
        if not isinstance(mesh, unreal.StaticMesh):
            skipped.append(pkg)
            continue
        if subsys is not None:
            settings = subsys.get_nanite_settings(mesh)
        else:
            settings = mesh.get_editor_property("nanite_settings")
        settings.set_editor_property("enabled", want)
        if want:
            for prop, value in (("fallback_percent_triangles", 1.0), ("fallback_relative_error", 1.0)):
                try:
                    settings.set_editor_property(prop, value)
                except Exception as err:  # noqa: BLE001
                    unreal.log_warning(f"P345 NANITE {name}: cannot set {prop}: {err}")
            for prop, enum, member in (("generate_fallback", "NaniteGenerateFallback", "ENABLED"),
                                       ("fallback_target", "NaniteFallbackTarget", "PERCENT_TRIANGLES")):
                try:
                    settings.set_editor_property(prop, getattr(getattr(unreal, enum), member))
                except Exception as err:  # noqa: BLE001
                    unreal.log_warning(f"P345 NANITE {name}: cannot set {prop}: {err}")
        try:
            if subsys is not None:
                subsys.set_nanite_settings(mesh, settings, True)
            else:
                mesh.set_editor_property("nanite_settings", settings)
            assets.save_loaded_asset(mesh)
            now = (subsys.get_nanite_settings(mesh) if subsys is not None
                   else mesh.get_editor_property("nanite_settings"))
            ok = bool(now.get_editor_property("enabled")) == want
            (done if ok else failed).append(name)
            unreal.log(f"P345 NANITE {name}: enabled={now.get_editor_property('enabled')} "
                       f"fallback={now.get_editor_property('fallback_percent_triangles')} ok={ok}")
        except Exception as err:  # noqa: BLE001
            failed.append(name)
            unreal.log_error(f"P345 NANITE {name}: failed: {err}")
    unreal.log(f"P345 NANITE done: {len(done)} drawn meshes {'enabled' if want else 'disabled'}, "
               f"{len(failed)} failed, {len(skipped)} non-mesh assets skipped")
    if failed:
        raise RuntimeError(f"P345 NANITE failed on {len(failed)} meshes: {failed[:8]}")


main()
