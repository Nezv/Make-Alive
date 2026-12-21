"""P348 static checks for the navigation load-time fix (no Unreal needed).

Run from the repository root:
    python tools/P348_Load_WaveOne/check.py
"""
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[2]
INI = ROOT / "unreal/Config/DefaultEngine.ini"
RUNTIME_CPP = ROOT / "unreal/Source/MakeAlive/City/Runtime/MACityRuntime.cpp"
RUNTIME_H = ROOT / "unreal/Source/MakeAlive/City/Runtime/MACityRuntime.h"
LOADING_CPP = ROOT / "unreal/Source/MakeAlive/UI/Loading/MALoadingScreenSubsystem.cpp"
LOADING_H = ROOT / "unreal/Source/MakeAlive/UI/Loading/MALoadingScreenSubsystem.h"


def text(path: Path) -> str:
    return path.read_text(encoding="utf-8-sig", errors="replace")


def check(name: str, ok: bool, detail: str, failures: list):
    print(("PASS " if ok else "FAIL ") + name + (": " + detail if detail else ""))
    if not ok:
        failures.append(name)


def brace_delta(src: str) -> int:
    # Strip strings and comments enough for a balance check.
    src = re.sub(r"//[^\n]*", "", src)
    src = re.sub(r"/\*.*?\*/", "", src, flags=re.S)
    src = re.sub(r'"(?:\\.|[^"\\])*"', '""', src)
    src = re.sub(r"'(?:\\.|[^'\\])*'", "''", src)
    return src.count("{") - src.count("}")


def main() -> int:
    failures: list[str] = []
    ini = text(INI)
    rcpp = text(RUNTIME_CPP)
    rh = text(RUNTIME_H)
    lcpp = text(LOADING_CPP)
    lh = text(LOADING_H)

    # In-game async gather stays on; the loading screen switches it off only while it waits.
    check("in-game async gather kept", "bDoFullyAsyncNavDataGathering=True" in ini, "DefaultEngine.ini [RecastNavMesh]", failures)
    check("invoker radius kept (95 m survivors / 15 m zombies)",
          "NavSurvivorRadiusM\"), 95.f" in rcpp and "NavZombieRadiusM\"), 15.f" in rcpp, "", failures)
    check("tile/cell sizes untouched (10 cm cell, 1000 cm tile)",
          "TileSizeUU=1000.000000" in ini and "CellSize=10.000000" in ini, "", failures)

    # Runtime nav boost exists, uses reflection on the engine bitfield and restores it in LeaveNavInvokerMode.
    check("SetNavLoadBoost declared", "bool SetNavLoadBoost(bool bOn);" in rh, "", failures)
    check("SetNavLoadBoost implemented", "bool UMACityRuntimeSubsystem::SetNavLoadBoost(bool bOn)" in rcpp, "", failures)
    check("boost toggles bDoFullyAsyncNavDataGathering",
          'TEXT("bDoFullyAsyncNavDataGathering")' in rcpp and "SetPropertyValue_InContainer(Recast, false)" in rcpp, "", failures)
    check("boost restores async gather", "SetPropertyValue_InContainer(Recast, bSavedAsyncGather)" in rcpp, "", failures)
    leave = rcpp[rcpp.find("void UMACityRuntimeSubsystem::LeaveNavInvokerMode()"):]
    check("LeaveNavInvokerMode restores async gather", "SetNavLoadBoost(false);" in leave[:400], "", failures)
    check("NavLoadBoost CVar", 'TEXT("MA.City.NavLoadBoost")' in rcpp, "", failures)

    # Loading condition no longer gates the whole ~300 tile queue by default.
    check("navigation condition not const", "bool Evaluate(EMALoadCondition What, FString& OutDetail);" in lh, "", failures)
    check("ready radius CVar (30 m)", 'TEXT("MA.Loading.NavReadyRadiusM"), 30.f' in lcpp, "", failures)
    check("backlog CVar (96 tasks)", 'TEXT("MA.Loading.NavBacklogTasks"), 96' in lcpp, "", failures)
    check("old whole-queue gate only when radius 0",
          "if (ReadyRadiusM <= 0.f && Tasks > FMath::Max(0, CVarNavSlack.GetValueOnGameThread()))" in lcpp, "", failures)
    check("spawn-area path check (16 points, non-partial)",
          "for (int32 I = 0; I < 16; ++I)" in lcpp and "R.IsPartial()" in lcpp and "MinPaths" in lcpp, "", failures)
    check("backlog wait gated by boost and capped",
          "bNavLoadBoosted && Tasks > Backlog && Now() - NavLocalReadySeconds < 12.0" in lcpp, "", failures)
    check("boost enabled while loading", "Runtime->SetNavLoadBoost(true)" in lcpp, "", failures)
    check("boost turned off on ready/release/deinitialize", lcpp.count("Runtime->SetNavLoadBoost(false)") >= 3, f"{lcpp.count('Runtime->SetNavLoadBoost(false)')} call(s)", failures)
    check("fallback: release when queue empty",
          "if (Tasks > 0 && Joined < MinPaths)" in lcpp, "", failures)

    for name, src in (("MACityRuntime.cpp", rcpp), ("MALoadingScreenSubsystem.cpp", lcpp)):
        d = brace_delta(src)
        check(f"{name} braces balanced", d == 0, f"delta {d}", failures)
    for path in (RUNTIME_CPP, RUNTIME_H, LOADING_CPP, LOADING_H):
        data = path.read_bytes()
        check(f"{path.name} no NUL", b"\x00" not in data, "", failures)
        check(f"{path.name} newline at EOF", data.endswith(b"\n"), "", failures)

    print("P348 check:", "OK" if not failures else f"{len(failures)} failure(s): {', '.join(failures)}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
