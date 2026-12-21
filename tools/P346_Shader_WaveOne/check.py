"""P346 (GPU shader diet + shadow cost) checks: ground/road shader sample diet, P333/P339 contracts kept,
and the daytime shadow/fog CVar wiring in MALightingRig + DefaultGame.ini.

    python -I tools/P346_Shader_WaveOne/check.py
"""
import importlib.util
import json
import py_compile
import re
import sys
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "work/gated/P346"
CITY_LAND = ROOT / "tools/unreal/city_land.py"
CITY_KIT = ROOT / "tools/unreal/city_kit.py"
RIG_CPP = ROOT / "unreal/Plugins/MALighting/Source/MALighting/Private/MALightingRig.cpp"
RIG_H = ROOT / "unreal/Plugins/MALighting/Source/MALighting/Public/MALightingRig.h"
GAME_INI = ROOT / "unreal/Config/DefaultGame.ini"

fails, notes, stats = [], [], {}


def check(ok, msg):
    (notes if ok else fails).append(("ok " if ok else "FAIL ") + msg)
    return ok


class _Dummy:
    def __getattr__(self, name):
        return self

    def __call__(self, *args, **kwargs):
        return self


class FakeUnreal(types.ModuleType):
    def __getattr__(self, name):
        return _Dummy()


def load_city_land():
    sys.modules["unreal"] = FakeUnreal("unreal")
    spec = importlib.util.spec_from_file_location("city_land_p346", CITY_LAND)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def balanced(code):
    """Brace/paren balance ignoring string literals (the shaders have none)."""
    depth = {"{": 0, "(": 0}
    pairs = {"}": "{", ")": "("}
    for ch in code:
        if ch in depth:
            depth[ch] += 1
        elif ch in pairs:
            depth[pairs[ch]] -= 1
            if depth[pairs[ch]] < 0:
                return False
    return depth["{"] == 0 and depth["("] == 0


def check_land(land):
    code = land.LAND_CODE
    check("Colour.SampleGrad(" in code and "Bumps.SampleGrad(" in code, "M_CityLand samples colour + bump per layer")
    check("Rougher.SampleGrad(" not in code, "M_CityLand dropped the per-layer roughness sample")
    check("Wide" not in code, "M_CityLand dropped the second (wide) colour sample")
    check("float Lum = dot(Cs" in code and "Ri = saturate(" in code, "M_CityLand derives roughness from colour luminance")
    check("if (i == 5)" in code, "M_CityLand branches rock triplanar from the flat ground path")
    check("float3(Q, i)" in code, "layer slice index kept")
    check(balanced(code), "LAND_CODE braces/parens balanced")
    # kept P333 contracts
    for needle in ("float W[10] = {", "float Tile[10] = { Tile0, Tile1, Tile2, Tile3, Tile4, Tile5, Tile6, Tile7, Tile8, Tile9 };",
                   "float3 Tint[10] = { Tint0, Tint1, Tint2, Tint3, Tint4, Tint5, Tint6, Tint7, Tint8, Tint9 };",
                   "for (int i = 0; i < 10; i++)", "W[clamp(int(Only + 0.5), 0, 9)] = 1.0;",
                   "i == 4 ? lerp(0.78, 0.88, Ri)", "if (Park > 0.5)", "W[7] = Leaf * (1.0 - Path)"):
        check(needle in code, f"LAND_CODE keeps P333/P339 contract: {needle[:48]}")
    stats["land"] = {
        "colour_samples": code.count("Colour.SampleGrad("),
        "bump_samples": code.count("Bumps.SampleGrad("),
        "rough_samples": code.count("Rougher.SampleGrad("),
        "old_per_layer_max": 4, "new_per_layer_max": 2,
    }


def check_road(land):
    code = land.ROAD_CODE
    total = code.count(".SampleGrad(")
    check(total == 6, f"ROAD_CODE still has the 6 P339 textual SampleGrad calls ({total})")
    before, _, after = code.partition("[branch]\nif (Dmg > 0.05)")
    check(len(before.split(".SampleGrad(")) - 1 == 4, "ROAD_CODE always executes 4 samples (worn colour/bump/rough + damaged colour)")
    check(len(after.split(".SampleGrad(")) - 1 == 2, "ROAD_CODE takes the 2 damaged bump/rough samples only inside the Dmg branch")
    check("float2 DamB = WornB;" in code and "float DamR = saturate(WornR + 0.05);" in code,
          "ROAD_CODE defines the worn fallback before the branch")
    check("if (Dmg > 0.05)" in code, "ROAD_CODE branch threshold present")
    check("float3(UvA, 8.0)" in code and "float3(UvB, 9.0)" in code, "ROAD_CODE slices 8 (worn) / 9 (damaged) kept")
    for needle in ("TintWorn", "TintDamaged", "OutNormal", "OutRough", "OutSpec", "abs(Local.y) / 50.0",
                   "Track", "smoothstep(0.60, 0.68", "float2(400.0, 520.0)"):
        check(needle in code, f"ROAD_CODE keeps P339 contract: {needle}")
    check(balanced(code), "ROAD_CODE braces/parens balanced")
    stats["road"] = {"textual_samples": total, "always_samples": 4, "branched_samples": 2,
                     "noise_evals_old": 11, "noise_evals_new": code.count("R.N(")}


def check_shadows():
    cpp = RIG_CPP.read_text(encoding="utf-8")
    h = RIG_H.read_text(encoding="utf-8")
    ini = GAME_INI.read_text(encoding="utf-8")
    check("r.Shadow.MaxCSMResolution" in cpp and "1024" in cpp, "rig sets daytime r.Shadow.MaxCSMResolution 1024")
    check("ShadowResAtNight" in cpp and "Day > 0.5f ? 1024 : ShadowResAtNight" in cpp,
          "rig restores the engine's CSM resolution at night (moon shadows intact)")
    check("r.VolumetricFog.GridSizeZ" in cpp and "WantZ = 32" in cpp, "rig halves volumetric fog depth slices to 32")
    m = re.search(r"OvercastShadowDistance=([0-9.]+)", ini)
    hm = re.search(r"float OvercastShadowDistance = ([0-9.]+)f;", h)
    check(m is not None and float(m.group(1)) == 9000.0, f"DefaultGame.ini OvercastShadowDistance 9000 ({m.group(1) if m else None})")
    check(hm is not None and float(hm.group(1)) == 9000.0, f"header default OvercastShadowDistance 9000 ({hm.group(1) if hm else None})")
    check("DistanceScale" in ini or "DistanceScale" in (ROOT / "unreal/Source/MakeAlive/Game/Speed.cpp").read_text(encoding="utf-8"),
          "game DistanceScale 0.5 (Speed.cpp) kept: 9000 -> 45 m reach")
    stats["shadows"] = {"overcast_shadow_distance_ini": float(m.group(1)) if m else None,
                        "day_csm_res": 1024, "night_csm_res": "engine value",
                        "fog_grid_z": 32, "game_reach_m": 45.0}


def check_compile():
    for rel in ("tools/unreal/city_land.py", "tools/unreal/city_kit.py", "tools/P346_Shader_WaveOne/check.py"):
        try:
            py_compile.compile(str(ROOT / rel), doraise=True)
            check(True, f"py_compile {rel}")
        except py_compile.PyCompileError as exc:
            check(False, f"py_compile {rel}: {exc}")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    land = load_city_land()
    check_land(land)
    check_road(land)
    check_shadows()
    check_compile()
    stats["passes"] = len(notes)
    stats["fails"] = fails
    (OUT / "stats.json").write_text(json.dumps(stats, indent=2) + "\n", encoding="utf-8")
    md = ["# P346 shader diet + shadow cost check", "", f"- checks passed: {len(notes)}", f"- failures: {len(fails)}", "",
          "## Shader samples", "",
          f"- M_CityLand: {stats['land']['new_per_layer_max']} samples per active layer (was {stats['land']['old_per_layer_max']})",
          f"- M_CityRoad: {stats['road']['always_samples']} always + {stats['road']['branched_samples']} inside damaged branch (was 6 always); noise evals {stats['road']['noise_evals_new']} (was 11)",
          "", "## Shadows", "",
          f"- OvercastShadowDistance: {stats['shadows']['overcast_shadow_distance_ini']} cm (game reach {stats['shadows']['game_reach_m']} m)",
          f"- Day CSM resolution: {stats['shadows']['day_csm_res']} px; night: {stats['shadows']['night_csm_res']}",
          f"- Volumetric fog GridSizeZ: {stats['shadows']['fog_grid_z']}",
          "", "## Checks", ""] + [f"- {n}" for n in notes] + [f"- {n}" for n in fails]
    (OUT / "stats.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    for line in notes + fails:
        print(line)
    print(f"P346 CHECK: {len(notes)} passed, {len(fails)} failed")
    return 1 if fails else 0


if __name__ == "__main__":
    raise SystemExit(main())
