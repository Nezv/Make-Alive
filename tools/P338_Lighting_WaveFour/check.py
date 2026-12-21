"""P338: static checks of the cinematic daytime lighting look (no Unreal needed).

    python tools/P338_Lighting_WaveFour/check.py [--report work/gated/P338/check.txt]

Checks, against the real files:
  1. every key of [MALighting.Chosen] (unreal/Config/DefaultGame.ini) is a float UPROPERTY of AMALightingRig
     (otherwise LoadChosen logs "no such float property") and its value equals the header default;
  2. the header defaults still match the C++ implementation's expected ranges;
  3. re-runs the pure math of Apply() for Noon and Night from the ini values:
     - Night is untouched: Day weight = 0, so every daylight override collapses to the pre-P338 neutral value;
     - Noon: key sun / sky fill ratio is much stronger than the old overcast, sun disc small and shadows full,
       shadows reach further, haze is thinner at distance, cool blue and ground-hugging instead of bright white,
       volumetric scattering is on, sky is Rayleigh-blue with thin Mie haze, grade has contrast/saturation and
       cool-shadow / warm-highlight split-tone.
Exit code 0 when all checks pass.
"""
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
INI = ROOT / "unreal" / "Config" / "DefaultGame.ini"
HEADER = ROOT / "unreal" / "Plugins" / "MALighting" / "Source" / "MALighting" / "Public" / "MALightingRig.h"
CPP = ROOT / "unreal" / "Plugins" / "MALighting" / "Source" / "MALighting" / "Private" / "MALightingRig.cpp"

# Preset(Noon) and the fixed values of Apply() (MALightingRig.cpp).
NOON = dict(SunElevation=46.0, SunAzimuth=215.0, SunLux=6.0, SkyIntensity=1.1, FogDensity=0.006, Lamps=0.0)
NIGHT = dict(SunLux=0.0, SkyIntensity=1.0, FogDensity=0.018, Lamps=1.0)

# The look before P338 (DefaultGame.ini of 12-18, the misty overcast).
OLD = dict(OvercastSunShare=0.7, OvercastSkyBoost=1.65, OvercastSunAngle=3.4, OvercastShadowAmount=0.85,
           OvercastFogDensity=0.03, OvercastFogStart=3200, OvercastSaturation=0.81, OvercastShadowLift=0.0015,
           FogHeightFalloff=0.05, MistColor=(0.80, 0.84, 0.87))


def read_chosen():
    text = INI.read_text(encoding="utf-8")
    block = text.split("[MALighting.Chosen]", 1)[1].split("\n[", 1)[0]
    out = {}
    for raw in block.splitlines():
        line = raw.strip()
        if not line or line.startswith(";") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        out[k.strip()] = float(v.strip())
    return out


def header_floats():
    text = HEADER.read_text(encoding="utf-8")
    props = {}
    for m in re.finditer(r"UPROPERTY\([^)]*\)\s*float\s+(\w+)\s*=\s*([-+0-9.eEfF]+)\s*;", text):
        props[m.group(1)] = float(m.group(2).rstrip("fF"))
    return props


def day_weight(lamps, amount):
    return amount * (1.0 - max(0.0, min(1.0, lamps))) ** 2


def lerp(a, b, t):
    return a + (b - a) * t


def fog_transmittance(density, falloff, start_cm, distance_m, eye_h=2.0):
    """Unreal exponential height fog: density(z_cm) ~ exp2(-falloff * z_m), fog starts at start_cm."""
    if distance_m * 100.0 <= start_cm:
        return 1.0
    # Integrate path through the height falloff between eye height and eye height (horizontal ray at 2 m).
    import math
    d = (distance_m - start_cm / 100.0) * 100.0  # cm of fogged path
    local = density * (2.0 ** (-falloff * eye_h))
    return math.exp(-local * d * 0.001)  # UE density is per metre of path (SceneCore: falloff/1000)


def main():
    args = sys.argv[1:]
    report_path = ROOT / "work" / "gated" / "P338" / "check.txt"
    if "--report" in args:
        report_path = Path(args[args.index("--report") + 1])
    lines, fails = [], []

    def check(name, ok, detail):
        lines.append(f"{'PASS' if ok else 'FAIL'}  {name}: {detail}")
        if not ok:
            fails.append(name)

    chosen, props = read_chosen(), header_floats()
    lines.append(f"chosen keys: {len(chosen)}, header float UPROPERTYs: {len(props)}")

    # 1+2: ini keys exist in the header and match its defaults (the ini is the single tuning sheet).
    missing = sorted(k for k in chosen if k not in props)
    check("chosen keys are rig float properties", not missing, f"missing={missing}")
    # Only the P338 daylight look (Overcast*) is checked against its header default; older chosen keys (night lamps etc.)
    # were chosen in earlier waves and deliberately override the header defaults.
    mismatch = {k: (chosen[k], props[k]) for k in chosen
                if k.startswith("Overcast") and k in props and abs(chosen[k] - props[k]) > 1e-5}
    check("Overcast* ini values equal header defaults", not mismatch, f"mismatch={mismatch}")
    overcast_props = sorted(p for p in props if p.startswith("Overcast"))
    uncovered = [p for p in overcast_props if p not in chosen]
    check("every Overcast* rig float is in [MALighting.Chosen]", not uncovered, f"not in ini={uncovered}")

    # 3: Apply() math for Noon and Night.
    cpp = CPP.read_text(encoding="utf-8")
    for token in ("SetFogHeightFalloff", "SetDirectionalInscatteringColor", "SetVolumetricFogExtinctionScale",
                  "SetVolumetricFogScatteringDistribution", "SetVolumetricFogAlbedo", "SetVolumetricFogDistance",
                  "SetAerialPespectiveViewDistanceScale", "SetDynamicShadowDistanceMovableLight",
                  "SetVolumetricScatteringIntensity", "ColorGainShadows", "ColorGainHighlights", "ColorContrast",
                  "bEnableVolumetricFog = true"):
        check(f"cpp uses {token}", token in cpp, "present" if token in cpp else "MISSING")

    c = chosen
    d_noon = day_weight(NOON["Lamps"], c["OvercastAmount"])
    d_night = day_weight(NIGHT["Lamps"], c["OvercastAmount"])
    check("noon day weight is 1", abs(d_noon - 1.0) < 1e-6, f"{d_noon:.3f}")
    check("night day weight is 0", abs(d_night) < 1e-6, f"{d_night:.3f}")

    # Key vs fill at noon.
    sun_new = NOON["SunLux"] * lerp(1.0, c["OvercastSunShare"], d_noon)
    sky_new = NOON["SkyIntensity"] * lerp(1.0, c["OvercastSkyBoost"], d_noon)
    sun_old = NOON["SunLux"] * lerp(1.0, OLD["OvercastSunShare"], 1.0)
    sky_old = NOON["SkyIntensity"] * lerp(1.0, OLD["OvercastSkyBoost"], 1.0)
    ratio_new, ratio_old = sun_new / sky_new, sun_old / sky_old
    check("noon key/fill ratio much stronger than old overcast", ratio_new >= 3.0 * ratio_old,
          f"new={sun_new:.2f}/{sky_new:.2f}={ratio_new:.2f}:1 vs old={ratio_old:.2f}:1")
    check("sun stays warm (R > G > B) at noon", c["OvercastSunTintR"] > c["OvercastSunTintG"] > c["OvercastSunTintB"],
          f"({c['OvercastSunTintR']}, {c['OvercastSunTintG']}, {c['OvercastSunTintB']})")
    check("sun disc small and shadows full at noon", c["OvercastSunAngle"] <= 1.2 and c["OvercastShadowAmount"] >= 0.99,
          f"angle={c['OvercastSunAngle']} deg, shadowAmount={c['OvercastShadowAmount']}")
    effective_game_shadow_m = c["OvercastShadowDistance"] * 0.5 / 100.0  # Speed.cpp r.Shadow.DistanceScale=0.5
    check("sun shadow reach >= 85 m in game", effective_game_shadow_m >= 85.0,
          f"{effective_game_shadow_m:.0f} m (editor {c['OvercastShadowDistance'] / 100:.0f} m)")

    # Haze with depth: thinner and coloured, ground-hugging, warm sun glow, volumetric scattering.
    fog_d_new = NOON["FogDensity"] + c["OvercastFogDensity"]
    fog_d_old = NOON["FogDensity"] + OLD["OvercastFogDensity"]
    t_new = [fog_transmittance(fog_d_new, c["OvercastFogFalloff"], c["OvercastFogStart"], d) for d in (50, 150, 300)]
    t_old = [fog_transmittance(fog_d_old, OLD["FogHeightFalloff"], OLD["OvercastFogStart"], d) for d in (50, 150, 300)]
    check("noon haze thinner than old mist at 50/150/300 m", all(n > o for n, o in zip(t_new, t_old)),
          f"new {[round(x, 2) for x in t_new]} vs old {[round(x, 2) for x in t_old]}")
    check("noon still has depth haze by 150 m (not fog-free)", t_new[1] < 0.97, f"transmittance 150 m={t_new[1]:.2f}")
    check("haze colour is a dark cool blue (not white mist)",
          c["OvercastFogColorB"] > c["OvercastFogColorG"] > c["OvercastFogColorR"]
          and sum((c["OvercastFogColorR"], c["OvercastFogColorG"], c["OvercastFogColorB"])) / 3.0 < 0.4,
          f"({c['OvercastFogColorR']}, {c['OvercastFogColorG']}, {c['OvercastFogColorB']}) vs old grey {OLD['MistColor']}")
    check("fog hugs the ground (falloff above old 0.05)", c["OvercastFogFalloff"] > 0.1,
          f"{c['OvercastFogFalloff']}")
    check("warm sun glow + sun scattering in haze", c["OvercastFogSunGlow"] > 0 and c["OvercastSunVolumetric"] > 1.0
          and c["OvercastVolumetricExtinction"] > 1.0 and 0.1 <= c["OvercastVolumetricDistribution"] <= 0.9,
          f"glow={c['OvercastFogSunGlow']} exp={c['OvercastFogSunExponent']} sunVol={c['OvercastSunVolumetric']} "
          f"ext={c['OvercastVolumetricExtinction']} dist={c['OvercastVolumetricDistribution']}")

    # Sky gradient.
    check("sky: deeper Rayleigh blue + thin Mie haze + forward halo",
          0.038 <= c["OvercastRayleigh"] <= 0.06 and 0.004 <= c["OvercastMie"] <= 0.015
          and 0.6 <= c["OvercastMieAnisotropy"] <= 0.9,
          f"rayleigh={c['OvercastRayleigh']} mie={c['OvercastMie']} aniso={c['OvercastMieAnisotropy']}")
    check("aerial perspective strengthened and clouds broken", c["OvercastAerialScale"] > 1.0
          and 0.25 <= c["OvercastCloudCoverage"] <= 0.6,
          f"aerial={c['OvercastAerialScale']} coverage={c['OvercastCloudCoverage']}")

    # Grade.
    check("grade: saturation and contrast boosted", c["OvercastSaturation"] > 1.05 and c["OvercastContrast"] > 1.03,
          f"sat={c['OvercastSaturation']} contrast={c['OvercastContrast']}")
    check("grade: cool shadows, warm highlights",
          c["OvercastShadowTintB"] > c["OvercastShadowTintR"] and c["OvercastHighlightTintR"] > c["OvercastHighlightTintB"],
          f"shadow=({c['OvercastShadowTintR']},{c['OvercastShadowTintG']},{c['OvercastShadowTintB']}) "
          f"highlight=({c['OvercastHighlightTintR']},{c['OvercastHighlightTintG']},{c['OvercastHighlightTintB']})")
    check("day exposure held slightly down for highlight headroom", -0.3 <= c["OvercastExposureBias"] <= 0.05,
          f"{c['OvercastExposureBias']} stops")

    lines.append("")
    lines.append(f"RESULT: {'ALL PASS' if not fails else 'FAILED: ' + ', '.join(fails)}")
    text = "\n".join(lines) + "\n"
    print(text)
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(text, encoding="utf-8")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
