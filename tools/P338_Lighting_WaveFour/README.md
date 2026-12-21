# P338 — Cinematic daylight (lighting & atmosphere look, Wave Four)

The RuntimeCity map spawns `AMALightingRig` (tools/unreal/make_runtime_city_map.py), and its daytime look was the
P-Northwest overcast of 12-18: `OvercastAmount=1` made the sky light the main light (`OvercastSkyBoost=1.65`),
shrank the sun (`OvercastSunShare=0.7`, 3.4° disc, shadow amount 0.85), added bright grey-white mist
(density 0.03, colour ~0.82, starting at 32 m) and desaturated the grade (0.81). Result in the packaged game:
flat grey street, uniform light fog, no sun/shadow contrast, hazy sky.

P338 retunes that same daytime layer (weight `Day = OvercastAmount * (1 - Lamps)^2`, so **night is untouched**:
at night Day = 0 and every new value collapses to the pre-P338 neutral value) into a crisp cinematic sunlit day.
All changes are parameters on the existing rig components — **no new passes, lights, cascades or grid sizes**.

## Changed files
- `unreal/Plugins/MALighting/Source/MALighting/Public/MALightingRig.h` — retuned the 9 existing `Overcast*` defaults,
  added 27 `Overcast*` float properties (all loadable from `[MALighting.Chosen]` / `MA.Set`).
- `unreal/Plugins/MALighting/Source/MALighting/Private/MALightingRig.cpp` — `Apply()`:
  - **Key light**: sun intensity `SunLux * OvercastSunShare` (1.12 → 6.72 vs old 4.2), warm tint (1.0, 0.89, 0.76),
    disc 0.9° (old 3.4°), full shadow strength 1.0, sun volumetric scattering 1.8, movable shadow distance
    18000 cm (90 m in game under Speed.cpp's `r.Shadow.DistanceScale=0.5`, editor 180 m; was 12000 → 60 m).
  - **Fill**: sky light `SkyIntensity * OvercastSkyBoost` (0.78 → 0.86 vs old 1.82): noon key/fill goes from
    2.3:1 to 7.8:1. Sky cubemap is now blue (below); lower hemisphere tint is warm ground bounce (0.17, 0.135, 0.10)
    and contact AO `MinOcclusion` 0.24 so shadows read cool against the warm sun.
  - **Haze with depth**: fog density 0.014 added (total 0.02 vs 0.036), start 16 m (old 32 m), height falloff 0.16
    (old 0.05 → haze hugs the ground, upper floors and sky stay clear), inscattering colour cool blue
    (0.16, 0.24, 0.38; old bright grey 0.80, 0.84, 0.87), warm directional sun glow (0.55 × (1.0, 0.62, 0.34),
    exponent 6, start 8 m). Volumetric fog stays on its existing 16 px / 64 slice grid: extinction 1.35, scattering
    distribution 0.55, albedo (235, 240, 250), sun scattering 1.8. Transmittance at 50/150/300 m: 0.95/0.81/0.63
    (old 0.94/0.67/0.41) — thinner, coloured, far buildings layer instead of dissolving in white.
  - **Sky**: Rayleigh 0.045 (old overcast 0.012, clear 0.0331), Mie 0.008 (old 0.05), anisotropy 0.78, sky luminance
    tint (1.06, 1.01, 0.96), `AerialPespectiveViewDistanceScale` 1.5 (stronger depth gradient on distant geometry),
    clouds: cover 0.42 (old 1.0 full deck), warm-white albedo, layer 2.1 / 4.4 km.
  - **Grade** (post process, Day-weighted): saturation 1.12 (old 0.81), contrast 1.09, `ColorGainShadows`
    (0.90, 0.97, 1.10) cool teal shadows, `ColorGainHighlights` (1.07, 1.01, 0.93) warm highlights, shadow lift
    0.0006, bloom intensity 0.42 / threshold 0.85 (less wash), exposure bias −0.08 stops day-only.
- `unreal/Config/DefaultGame.ini` — `[MALighting.Chosen]` carries all 36 `Overcast*` values; old keys unchanged.

## Why this is cheap on GPU (already ~30 ms)
Same sun (1 directional light, same 2-cascade CSM cap), same sky light (DFAO on, no realtime capture), same
volumetric fog grid (16 px, 64 slices, distance clamp 3500–6000 cm), same volumetric clouds, same post-process
(just extra grading fields, no new LUT). The only cost delta is the longer sun shadow reach (more shadow-casting
geometry up to 90 m instead of 60 m in game). Set `OvercastShadowDistance=12000` in the ini to drop that too.

## Tuning / rollback
Everything is live-tunable with `MA.Set <Name> <value>` and persisted in `[MALighting.Chosen]`.
`MA.Set OvercastAmount 0` returns the old plain clear noon; `OvercastAmount=1` is the new look.

## Checks
- `python tools\P338_Lighting_WaveFour\check.py` — pure-Python static/math check: every ini key is a rig float
  property, header defaults match the ini, night Day-weight is 0 and all day terms are neutral there, noon
  key/fill, shadow reach, fog transmittance/colour, sky and grade ranges. Report: `work/gated/P338/check.txt`.
- **Not checked in Unreal** (per brief: orchestrator compiles/packages/verifies): C++ not compiled and the new
  look not yet seen in the packaged runtime city. Confirm there: `tools\unreal.ps1 -Compile`, `-Package`, then
  `python tools\verify.py` (daytime RuntimeCity street views) and a night check (`MA.Time night`) for regression.

## Risks
- Packaged vs editor exposure: sun +64% and sky −53% is a large swing; with fixed day exposure (−0.08 stop extra)
  sunlit light facades may be bright or shadowed alleys darker than desired. Tune `OvercastSunShare`,
  `OvercastSkyBoost`, `OvercastExposureBias` (or clamp: −0.2..0.1) from `verify.py` pictures.
- Sky light recaptures only on `SetTime`/BeginPlay; blue sky capture relies on existing `RecaptureSky()` call.
- Longer sun shadow distance draws more shadow casters; if frame time rises, set `OvercastShadowDistance=12000`.
- `Cloud_GlobalCoverage` / `Cloud_AlbedoColor` are the engine simple-cloud material's parameter names as already
  used by the rig; if a name is ignored the clouds simply keep the engine default cover (no error).
- Engine names `SetVolumetricFogAlbedo`, `SetDirectionalInscattering*`, `SetAerialPespectiveViewDistanceScale`,
  `SetDynamicShadowDistanceMovableLight` were checked in the UE 5.8 headers; compile will confirm.
