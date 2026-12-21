"""P344 static checks for building proximity culling in MACityRuntime.cpp/.h (no Unreal needed).

Verifies: brace/paren balance, the MA.City.BuildingCullM knob exists, SetCullDistances is applied to the
drawn and grey building HISMs only (never _col), the tree cull is untouched, and the spawn log line
carries the cull label. Exit 0 = OK.
"""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "unreal" / "Source" / "MakeAlive" / "City" / "Runtime"
CPP = SRC / "MACityRuntime.cpp"
HDR = SRC / "MACityRuntime.h"


def strip_code(text: str) -> str:
    """Drop // comments, /* */ comments, string and char literals so braces can be counted safely."""
    out = []
    i, n = 0, len(text)
    while i < n:
        c = text[i]
        if c == "/" and i + 1 < n and text[i + 1] == "/":
            j = text.find("\n", i)
            i = n if j < 0 else j
        elif c == "/" and i + 1 < n and text[i + 1] == "*":
            j = text.find("*/", i + 2)
            i = n if j < 0 else j + 2
        elif c in "\"'":
            q = c
            i += 1
            while i < n and text[i] != q:
                i += 2 if text[i] == "\\" else 1
            i += 1
        else:
            out.append(c)
            i += 1
    return "".join(out)


def main() -> int:
    errors = []
    cpp_raw = CPP.read_text(encoding="utf-8", errors="replace")
    hdr_raw = HDR.read_text(encoding="utf-8", errors="replace")

    for name, raw in (("MACityRuntime.cpp", cpp_raw), ("MACityRuntime.h", hdr_raw)):
        code = strip_code(raw)
        for a, b in (("{", "}"), ("(", ")"), ("[", "]")):
            if code.count(a) != code.count(b):
                errors.append(f"{name}: {a}{b} unbalanced ({code.count(a)} vs {code.count(b)})")

    # knob declared and read
    for needle in ("MA.City.BuildingCullM", "140.f", "BuildingCullCm()", "CVarBuildingCullM"):
        if needle not in cpp_raw:
            errors.append(f"MACityRuntime.cpp: missing knob token {needle!r}")

    # SpawnBuildings body
    start = cpp_raw.find("void UMACityRuntimeSubsystem::SpawnBuildings()")
    end = cpp_raw.find("void UMACityRuntimeSubsystem::SpawnForest()", start)
    if start < 0 or end < 0:
        errors.append("SpawnBuildings / SpawnForest not found")
        body = ""
    else:
        body = cpp_raw[start:end]

    cull_calls = body.count("SetCullDistances(0, CullCm);")
    if cull_calls != 2:
        errors.append(f"SpawnBuildings: expected 2 SetCullDistances(0, CullCm) calls (Drawn + Grey), found {cull_calls}")

    # the drawn call must sit before AddInstances on Drawn_, the grey one on Grey_
    for comp in ("Drawn_%s", "Grey_%s"):
        idx = body.find(comp)
        if idx < 0:
            errors.append(f"SpawnBuildings: {comp} HISM missing")
            continue
        window = body[idx: idx + 700]
        if "SetCullDistances(0, CullCm);" not in window:
            errors.append(f"SpawnBuildings: {comp} HISM has no cull distance")
        if "AddInstances" not in window:
            errors.append(f"SpawnBuildings: {comp} HISM lost AddInstances")

    if "Col_%s" in body:
        col_idx = body.find("Col_%s")
        col_window = body[col_idx: col_idx + 500]
        if "SetCullDistances" in col_window:
            errors.append("Col_ HISM must NOT set cull distances (invisible; collision is never distance-culled)")
    else:
        errors.append("SpawnBuildings: Col_ HISM missing")

    # trees and other stages keep their own counts
    if "Comp->SetCullDistances(0, (int32)TreeCullCm);" not in cpp_raw:
        errors.append("tree cull distance call changed/missing")
    if "CullCm > 0" not in body:
        errors.append("cull distance is not gated on > 0 (knob 0 must disable culling)")

    # log line still names the stage and reports the cull
    if "CITYRUNTIME stage Buildings:" not in body or "cull=%s" not in body:
        errors.append("Buildings stage log line missing cull label")

    # header documentation
    if "MA.City.BuildingCullM" not in hdr_raw:
        errors.append("MACityRuntime.h: knob not documented")

    # no accidental changes to spawn flow
    for needle in ("SpawnBuildings();", "SpawnForest();", "MACityValidator::Run(Layout, Water, Terrain);"):
        if needle not in cpp_raw:
            errors.append(f"spawn flow token missing: {needle}")

    if errors:
        print("P344 STATIC CHECK FAIL")
        for e in errors:
            print("  -", e)
        return 1
    print("P344 STATIC CHECK OK: braces balanced; knob MA.City.BuildingCullM (default 140 m, 0=off); "
          "cull distance on Drawn_ + Grey_ HISMs, not on _col; trees/spawn flow intact")
    return 0


if __name__ == "__main__":
    sys.exit(main())
