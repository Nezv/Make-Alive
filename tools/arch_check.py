"""Counts what docs\\ARCHITECTURE.md forbids in the game's C++; a file's count may only go down.

    python tools\\arch_check.py            exit 1 when a file has more than in tools\\arch_baseline.json
    python tools\\arch_check.py --update   writes the baseline (refused while a count is higher)
"""
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
SOURCE = ROOT / "unreal" / "Source" / "MakeAlive"
BASELINE = ROOT / "tools" / "arch_baseline.json"
RULES = {
    "key polling (use IMAInteractable or an input action)": r"WasInputKeyJustPressed\(",
    "map name check (use MAWorld::KindOf)": r"Get(?:Map)?Name\(\)\.(?:Contains|EndsWith|StartsWith)\(TEXT\(\"(?:Street|RuntimeCity|Menu)",
    "hard-coded asset path (use settings or a DataAsset)": r"TEXT\(\"/Game/",
    "world scan (register with a subsystem)": r"TActorIterator<",
    "game code includes Dev": r"#include \"Dev/",
}


def count():
    found = {}
    for path in sorted(SOURCE.rglob("*")):
        name = path.relative_to(SOURCE).as_posix()
        if path.suffix not in (".cpp", ".h") or name.startswith("Dev/"):
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        for rule, pattern in RULES.items():
            hits = len(re.findall(pattern, text))
            if hits:
                found.setdefault(rule, {})[name] = hits
    return found


def main():
    now = count()
    base = json.loads(BASELINE.read_text(encoding="utf-8")) if BASELINE.exists() else None
    worse = [] if base is None else [
        f"{name}: {hits}, was {base.get(rule, {}).get(name, 0)} - {rule}"
        for rule, files in now.items() for name, hits in files.items() if hits > base.get(rule, {}).get(name, 0)]
    for rule in RULES:
        total, was = sum(now.get(rule, {}).values()), sum((base or {}).get(rule, {}).values())
        print(f"{total:4} (baseline {was:4})  {rule}")
    print("\n".join(["", "MORE THAN BEFORE:"] + worse) if worse else "ok")
    if "--update" in sys.argv and not worse:
        BASELINE.write_text(json.dumps(now, indent=1, sort_keys=True) + "\n", encoding="utf-8")
        print("baseline written")
    return 1 if worse else 0


if __name__ == "__main__":
    sys.exit(main())
