#!/usr/bin/env python3
"""P353: imports the sampler WAVs that a sound slot names into /Game/Audio/Sampler/<Category>/.

    python tools\\P353_SoundSlots_WaveOne\\import_sounds.py [--check]

The slots are unreal/Config/DefaultGame.ini [/Script/MakeAlive.MASoundSettings]; the WAVs are
assets/sounds/sampler/<Category>/<name>.wav. Only those a slot names are kept there: one no slot names is deleted.
/Game/Audio is not in git (the WAVs are under the Fab Standard License, and so are the assets made from them): run
this after a fresh checkout or tools\\unreal.ps1 -CleanAll, with the WAVs on disk. The package cooks all of /Game/Audio.
Runs headless in the one Unreal slot (tools/night/turn.py) and can be run again. --check only lists what would be
imported, without Unreal.
"""
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
from exe_paths import unreal_dir  # noqa: E402
FOLDER = "/Game/Audio/Sampler"
SAMPLER = ROOT / "assets" / "sounds" / "sampler"


def wanted():
    """{(category, name)} of every sampler sound the slots name."""
    text = (ROOT / "unreal" / "Config" / "DefaultGame.ini").read_text(encoding="utf-8-sig")
    section = text.partition("[/Script/MakeAlive.MASoundSettings]")[2].split("\n[", 1)[0]
    slots = [line for line in section.splitlines() if not line.startswith(";")]
    return sorted(set(re.findall(rf"{FOLDER}/(\w+)/(\w+)\.", "\n".join(slots))))


def in_editor():
    import unreal

    keep = wanted()
    failed = 0
    for category, name in keep:
        task = unreal.AssetImportTask()
        for key, value in (("filename", str(SAMPLER / category / f"{name}.wav")), ("destination_path", f"{FOLDER}/{category}"),
                           ("destination_name", name), ("automated", True), ("replace_existing", True), ("save", True)):
            task.set_editor_property(key, value)
        unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
        ok = unreal.EditorAssetLibrary.does_asset_exist(f"{FOLDER}/{category}/{name}")
        failed += not ok
        unreal.log(f"P353SOUNDS {'imported' if ok else 'FAILED'} {category}/{name}")
    paths = {f"{FOLDER}/{category}/{name}" for category, name in keep}
    for asset in unreal.EditorAssetLibrary.list_assets(FOLDER, recursive=True):
        path = asset.split(".")[0]
        if path not in paths:
            unreal.EditorAssetLibrary.delete_asset(path)
            unreal.log(f"P353SOUNDS deleted {path}, no slot names it")
    unreal.log(f"P353SOUNDS done: {len(keep) - failed} of {len(keep)}")


def main():
    keep = wanted()
    missing = [f"{c}/{n}" for c, n in keep if not (SAMPLER / c / f"{n}.wav").exists()]
    print(f"{len(keep)} sounds named by the slots, {len(missing)} without a WAV: {', '.join(missing) or '-'}")
    if missing or "--check" in sys.argv:
        return 1 if missing else 0
    if "--in-slot" not in sys.argv:
        return subprocess.run([sys.executable, str(ROOT / "tools" / "night" / "turn.py"), "--ue", "--",
                               sys.executable, __file__, "--in-slot"], cwd=ROOT).returncode
    engine = unreal_dir()
    log = ROOT / "work" / "gated" / "P353" / "import.log"
    log.parent.mkdir(parents=True, exist_ok=True)
    # one string: Unreal wants the quotes inside -script=, around the path alone; forward slashes, or \t becomes a tab
    command = (f'"{engine / "Engine" / "Binaries" / "Win64" / "UnrealEditor-Cmd.exe"}" "{ROOT / "unreal" / "MakeAlive.uproject"}" '
               f'-run=pythonscript -script="{Path(__file__).resolve().as_posix()}" -unattended -nosplash -nullrhi -NoSound -abslog="{log}"')
    code = subprocess.run(command, cwd=ROOT, stdout=subprocess.DEVNULL).returncode
    lines = [line for line in log.read_text(encoding="utf-8", errors="replace").splitlines() if "P353SOUNDS" in line]
    for line in lines:
        print("  " + line[line.index("P353SOUNDS"):])
    done = f"P353SOUNDS done: {len(keep)} of {len(keep)}"
    ok = any(done in line for line in lines)
    print(f"import_sounds: {'ok' if ok else 'FAILED'} (Unreal exit {code}, log {log})")
    return 0 if ok else 1


if __name__ == "__main__":
    try:
        import unreal  # noqa: F401  only inside the editor
    except ImportError:
        sys.exit(main())
    else:
        in_editor()
