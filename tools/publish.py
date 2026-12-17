"""P311: library/outputs/<tag>_<thread>/<wave>/ is filled from the folders the tools write into.

    python tools\\publish.py              link everything new or changed into library/outputs
    python tools\\publish.py P168         one thread only
    python tools\\publish.py --check      only report: unknown folders, anything that breaks the library's layout

tools/threads.json says which folders belong to which thread and wave. Whatever a tool leaves in them is picked up,
however it wrote it. The library holds hard links, not copies: no disk space, and deleting an entry there never
deletes the file the tools work with. Nothing is removed from the library by this script."""
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MAP = ROOT / "tools" / "threads.json"
LIBRARY = ROOT / "library"
# Where tools drop results: each child folder has to belong to a thread, or be listed under "not_published".
WATCHED = ("work/gated", "assets")
SKIP_SUFFIXES = (".log", ".jsonl", ".blend1", ".pyc")


def is_log(name):
    low = name.lower()
    return low.endswith(SKIP_SUFFIXES) or (low.endswith(".txt") and ("compile" in low or "_out" in low or "build" in low))


def under(path, folder):
    return path == folder or path.startswith(folder + "/")


def files_of(source, claimed):
    """The files of one source, without the parts another source claims more precisely."""
    base = ROOT / source
    if base.is_file():
        yield source, base.name
        return
    inner = [c for c in claimed if c.startswith(source + "/")]
    for folder, folders, names in os.walk(base):
        folders[:] = [d for d in folders if d not in ("__pycache__", "cache")]      # a tool's own intermediates
        for name in names:
            rel = (Path(folder) / name).relative_to(ROOT).as_posix()
            if not is_log(name) and not any(under(rel, c) for c in inner):
                # The wave folder is flat: the old folders become part of the name.
                yield rel, "_".join([base.name, *Path(rel).relative_to(source).parts])


def unknown_folders(claimed, quiet):
    out = []
    for watched in WATCHED:
        base = ROOT / watched
        for child in sorted(base.iterdir()) if base.is_dir() else []:
            rel = f"{watched}/{child.name}"
            if child.is_dir() and any(f.is_file() for f in child.rglob("*")) and not any(under(rel, c) for c in quiet)                     and not any(under(c, rel) or under(rel, c) for c in claimed):
                out.append(rel)
    return out


def layout_problems():
    out = [f"library/ may hold only outputs/ and references/, found: {p.name}"
           for p in LIBRARY.iterdir() if p.name not in ("outputs", "references")]
    for folder, folders, _ in os.walk(LIBRARY / "outputs"):
        depth = len(Path(folder).relative_to(LIBRARY / "outputs").parts)
        if depth >= 2:
            out += [f"folder inside a wave: {Path(folder, d).relative_to(ROOT).as_posix()}" for d in folders]
    out += [f"folder inside references: {p.name}" for p in (LIBRARY / "references").iterdir() if p.is_dir()]
    return out


def main(args):
    plan = json.loads(MAP.read_text(encoding="utf-8"))
    claimed = [s for thread in plan["threads"].values() for wave in thread["waves"].values() for s in wave["sources"]]
    check = "--check" in args
    only = [a for a in args if not a.startswith("-")]
    linked = same = 0
    missing = []
    for thread, info in plan["threads"].items():
        if check or (only and not any(thread == o or thread.startswith(o + "_") for o in only)):
            continue
        for wave, content in info["waves"].items():
            target = LIBRARY / "outputs" / thread / wave
            for source in content["sources"]:
                if not (ROOT / source).exists():
                    missing.append(source)
                    continue
                for rel, name in files_of(source, claimed):
                    target.mkdir(parents=True, exist_ok=True)
                    destination = target / name
                    if destination.exists():
                        if os.path.samefile(destination, ROOT / rel):
                            same += 1
                            continue
                        destination.unlink()
                    os.link(ROOT / rel, destination)
                    linked += 1
    if not check:
        print(f"library/outputs: {linked} linked, {same} already there")
    for source in missing:
        print("listed in threads.json but not on disk:", source)
    unknown = unknown_folders(claimed, plan["not_published"])
    for folder in unknown:
        print("NOT PUBLISHED, add it to tools/threads.json:", folder)
    problems = layout_problems() if LIBRARY.is_dir() else []
    for problem in problems:
        print("LAYOUT:", problem)
    return 1 if unknown or problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
