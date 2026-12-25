#!/usr/bin/env python3
"""P375: the part of MetaHuman's optional content the game needs, brought into the engine the project uses.

The survivors' hair, beards, brows and lashes are Epic's grooms: `Engine/Plugins/MetaHuman/MetaHumanCharacter/Content/
Optional`, a part of the engine the launcher installs only when it is ticked ("MetaHuman Creator Core Data"). Without it
the game shows bald heads and the cook fails. This finds every package of it that the project's assets and tools name,
follows what those need in turn, and copies them. Epic's files: never into git.

    python tools/P375_Port_WaveOne/optional_content.py --from <folder>             what is needed, and what is missing
    python tools/P375_Port_WaveOne/optional_content.py --from <folder> --copy      copies it into the engine
<folder>: an engine (its Engine folder's parent) that has the optional content, or a folder kept from one with --to.
"""
import argparse
import re
import shutil
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
from exe_paths import unreal_dir  # noqa: E402

CONTENT = Path("Engine/Plugins/MetaHuman/MetaHumanCharacter/Content")
NAME = re.compile(rb"/MetaHumanCharacter/([A-Za-z0-9_/\-]+)")


def named_in(path):
    return {m.decode() for m in NAME.findall(path.read_bytes())}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--from", dest="source", required=True)
    ap.add_argument("--to", default="", help="another folder than the project's engine")
    ap.add_argument("--also", action="append", default=[], help="another folder of assets that needs it (a test project's Content)")
    ap.add_argument("--copy", action="store_true")
    args = ap.parse_args()
    source, target = Path(args.source) / CONTENT, Path(args.to or unreal_dir()) / CONTENT
    places = [ROOT / "unreal/Content"] + [p / "Content" for p in (ROOT / "unreal/Plugins").iterdir() if p.name != "NVIDIA"]
    places += [Path(p) for p in args.also]
    files = [f for p in places for f in p.rglob("*") if f.suffix in (".uasset", ".umap")]
    files += [f for f in (ROOT / "tools").rglob("*") if f.suffix in (".py", ".json", ".ps1") and "P375" not in str(f)]
    files += list((ROOT / "unreal/Config").glob("*.ini"))
    with ThreadPoolExecutor(8) as pool:
        wanted = set().union(*pool.map(named_in, files))
        seen, ring = set(), wanted
        while ring:
            seen |= ring
            ring = set().union(*pool.map(named_in, [source / (n + ".uasset") for n in ring if (source / (n + ".uasset")).is_file()])) - seen
    have = sorted(n for n in seen if (source / (n + ".uasset")).is_file())
    missing = [n for n in have if not (target / (n + ".uasset")).is_file()]
    parts = [p for n in missing for p in (source / n).parent.glob((source / n).name + ".*")]
    print(f"OPTIONAL {len(wanted)} packages named by the project, {len(have)} with what they need, {len(missing)} missing in {target}: "
          f"{sum(p.stat().st_size for p in parts) / 2**20:.0f} MB")
    for n in missing:
        if not n.startswith("Optional/"):
            print("  outside Optional:", n)
    if args.copy:
        for p in parts:
            to = target / p.relative_to(source)
            to.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(p, to)
        print(f"OPTIONAL copied {len(parts)} files")
    return 0 if args.copy or not missing else 1


if __name__ == "__main__":
    sys.exit(main())
