# P346: GPU shader diet + shadow cost

## Changes

- `tools/unreal/city_land.py`
  - `M_CityLand`: removed the second "wide" colour sample and the per-layer roughness sample. Each active layer now
    takes 2 texture-array samples (colour + bump) instead of 4. Rock keeps triplanar colour+bump behind `i == 5`; the
    flat ground layers take a branch-free single-plane path. Roughness is derived from each sampled colour's
    luminance (plus the existing broad/wet handling) and the shore tweak `i == 4 ? lerp(0.78, 0.88, Ri)` is kept.
    `M_CityLand` drops from up to 4 samples/layer to 2 (typical 2-3 visible layers: ~12 -> ~4-6 samples).
  - `M_CityRoad`: 4 always-on samples (worn colour/bump/rough + damaged colour); the two damaged bump/rough samples
    stay in the shader inside `[branch] if (Dmg > 0.05)`, so only damaged-patch pixels pay them. P339's textual
    "6 SampleGrad" contract is kept, ~4.2 executed per pixel instead of 6. Oil/fine roughness noise now reuse `Broad`
    (11 -> 9 value-noise evaluations, ~8 fewer hashes per pixel).
  - 10 layers, `Tile0..9`, `Tint0..9`, `Only`, `Park`, texture arrays and MI wiring are unchanged (all 10 assets kept,
    P333/P339 checks pass untouched). `city_kit.py` and `MACityRuntimeParts.cpp` needed no edits.
- Shadow/fog cost (owned lighting rig + `[MALighting.Chosen]`):
  - `DefaultGame.ini`: `OvercastShadowDistance` 12000 -> 9000 (game `DistanceScale 0.5` => 60 m -> 45 m reach);
    header default aligned to 9000.
  - `MALightingRig.cpp::Apply`: daytime `r.Shadow.MaxCSMResolution = 1024` (4x less CSM fill); restores the engine's
    original 2048 at night so the moon's corridor shadows do not leak. Halves `r.VolumetricFog.GridSizeZ` 64 -> 32
    (Speed.cpp's 16 px grid, 2 cascades, CSM caching and the options-page `r.VolumetricFog` toggle are untouched).
    No edits to `DefaultEngine.ini` (P348) or `Speed.cpp`.

## Expected savings (packaged RTX 3050, baseline GPU 41.6 ms / render 41.1 ms)

- `M_CityLand` (largest screen coverage): roughly 0.8-2.0 ms GPU depending on blended layers; the ground fill
  shader is sample-bound on the 10-slice arrays.
- `M_CityRoad`: ~0.2-0.5 ms (4 vs 6 samples, 2 fewer noise octaves; damaged branch skips ~70-80% of road warps).
- Day CSM 2048 -> 1024 at 45 m reach: ~0.5-1.5 ms GPU (shadow render fill + PCF cache pressure), plus fog slices
  64 -> 32: ~0.3-0.8 ms.
- Total expected: ~2-4 ms GPU, likely bringing GPU below the 33 ms frame budget on the packaged run.

## Risks

- `M_CityLand`: losing the wide second-scale colour sample and the roughness map slightly flattens close-up ground
  contrast/gloss variation; broad noise tint + luminance-derived roughness compensate. Needs a look check in game.
- `M_CityRoad`: damaged patches use worn bump/rough fallback only below `Dmg <= 0.05` (blend is negligible there);
  oil/dust noise is lower-frequency (reusing `Broad`), slightly softer oil patches.
- CSM 1024 by day is softer at 45 m; shadow edge crispness (SunAngle 2.4) hides most of it. If day/night transition
  flickers at `Day` 0.5, hysteresis can be added.
- Fog Z 32 can show faint slice banding in strong sun shafts; if visible, `GridSizeZ=48` is a middle ground.
- Not compiled or seen in game by this worker (orchestrator rebuilds/packages); checks are static + Python.
