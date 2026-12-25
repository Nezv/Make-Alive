"""P375 (runs in Unreal, saves nothing): loads every asset of the game and its plugins, so that the log names what this
engine cannot load. After an engine change:

    python tools\\night\\turn.py --ue -- <engine>\\Engine\\Binaries\\Win64\\UnrealEditor-Cmd.exe <project> -run=pythonscript
        -script=tools\\P375_Port_WaveOne\\load_all.py -unattended -nosplash -abslog=<log>
"""
import time
import unreal

ROOTS = ["/Game", "/NightGuns", "/GunSounds", "/MakeAliveScope", "/GroundWater", "/NightRain", "/NightGlass", "/MALighting"]
registry = unreal.AssetRegistryHelpers.get_asset_registry()
registry.search_all_assets(True)
seen, failed, classes, began = set(), [], {}, time.time()
for root in ROOTS:
    for data in registry.get_assets_by_path(root, recursive=True) or []:
        package = str(data.package_name)
        if package in seen:
            continue
        seen.add(package)
        kind = str(data.asset_class_path.asset_name)
        asset = unreal.load_asset(package) if kind != "World" else unreal.load_package(package)
        classes[kind] = classes.get(kind, 0) + 1
        if asset is None:
            failed.append(package)
            unreal.log_error("P375LOAD cannot load %s (%s)" % (package, kind))
        del asset
        if len(seen) % 150 == 0:
            unreal.SystemLibrary.collect_garbage()
            unreal.log("P375LOAD %d loaded, %.0f s" % (len(seen), time.time() - began))
unreal.log("P375LOAD done: %d packages, %d failed, %.0f s, %s" % (len(seen), len(failed), time.time() - began, sorted(classes.items(), key=lambda c: -c[1])))
