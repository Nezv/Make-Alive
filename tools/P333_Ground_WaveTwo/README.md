# P333 · Ground layers, wave two

Adds four CC0 ground layers after the six P320/P326 ones, so the land and the city's roads can show more than
grass / dirt / rock:

| index | layer | 2K files in `assets/textures/ground/` | source | used for |
|---|---|---|---|---|
| 6 | `gravel` | `gravel_{colour,normal,rough}.jpg` | Poly Haven `gravel_road` | dirt-road slabs (`MI_CityDirt` = Only 6), farm tracks, gravel shoulders |
| 7 | `forest_floor` | `forest_floor_*` | Poly Haven `forest_floor` | under the wood (vertex colour G), instead of layer 3; layer 3 remains for Only = 3 |
| 8 | `asphalt_worn` | `asphalt_worn_*` | Poly Haven `worn_asphalt` | worn asphalt lips: kerbs, pavement-less road edges, house-level lot pads |
| 9 | `asphalt_damaged` | `asphalt_damaged_*` | Poly Haven `AsphaltDamage001` | broken/cracked patches inside the worn asphalt |

All JPGs are 2048×2048: colour sRGB, normal DirectX (green down), roughness grey. `sources.json` keeps the original
six sets and adds `sets`/`pages`/`md5` entries plus a `wave_two` block (zip, member and the opaque crop for
`AsphaltDamage001`). `fetch.py` rewrites `sources.json` from scratch, so after running it restore the wave-two entries
with `python -I tools/P333_Ground_WaveTwo/convert.py --sources-only`.

## Files

- `convert.py` — builds the 4 new sets from the zip archives in `%USERPROFILE%/Downloads` (only the needed members are
  extracted to `work/gated/P333/src/`). EXR normals/roughness are decoded headlessly by Blender through
  `tools/night/turn.py` and `exr_to_npy.py`; `convert.py` flips GL→DX normals, renormalises, halves 4096→2048, crops
  `AsphaltDamage001` to its fully opaque plate interior `(60, 116, 1940, 1975)`, writes the JPGs and merges
  `sources.json`. `--only gravel,forest_floor`, `--force`, `--keep`, `--sources-only`, `--downloads DIR`.
- `exr_to_npy.py` — headless Blender helper: loads Poly Haven EXR maps (Non-Color) and saves raw float `.npy`.
- `check.py` — verifies textures (size/mode/md5/normal sanity/tinted albedo), `sources.json`, `city_land.py` layers,
  parameters, slabs and shader thresholds, C++ constants/lerp chain, and runs a CPU mirror of
  `FMACityGroundMap::Blend` packing + `M_CityLand` decoding (plateaus, continuity, random weights). Writes
  `work/gated/P333/{contact_sheet.png, ground_preview.png, stats.json, stats.md}`.
- `tools/unreal/city_land.py` — 10 layers, `Tile0..9`/`Tint0..9`, `W[10]`, vertex alpha bare-ground axis, forest floor
  under wood, `MI_CityDirt` now `Only = 6` (gravel).
- `unreal/Source/MakeAlive/City/Generate/MACityGroundMap.{h,cpp}` — packs the bare-ground axis in vertex alpha:
  0–0.70 earth (as before), then a lerp chain to 0.80 gravel, 0.90 worn asphalt, 0.98 damaged asphalt; gravel
  shoulders on dirt roads/farm tracks, worn asphalt along kerbs / pavement-less edges / house-level lot lips;
  grass cells are cleared under 75 % of those fades so blades do not stand on gravel or asphalt.

No separate `import_ue.py` is needed: `tools/unreal/city_kit.py` (`city.ps1` step `kit`) already calls
`city_land.build()`, which imports the 10×3 JPGs into `/Game/CityKit/Ground/Source/`, rebuilds the three 10-slice
texture arrays `/Game/CityKit/Ground/T_Ground_{Colour,Normal,Rough}`, rebuilds `M_CityLand` and its instances.

## Run

```powershell
# 1. checks (plain CPython + numpy/PIL; no Unreal, no Blender unless textures are rebuilt)
python -I tools/P333_Ground_WaveTwo/check.py

# 2. only if the textures must be rebuilt from the Downloads zips (needs Blender 5.3)
python -I tools/P333_Ground_WaveTwo/convert.py
python -I tools/P333_Ground_WaveTwo/check.py
```

## Import into Unreal (orchestrator, one Unreal slot)

```powershell
tools\unreal.ps1 -Compile
python tools\night\turn.py --ue --no-watch -- powershell -File tools\city.ps1 -Only kit,maps,audit
tools\unreal.ps1 -Package
```

`-Only kit` runs the full editor (`city_kit.py`), imports the textures, rebuilds the arrays and material/instances and
adds `flags` automatically; `maps` regenerates the runtime city inputs with the new C++ ground map; `audit` checks
everything is present. `-Package` installs what Nez plays. Then verify in game with `python tools\verify.py` (the
orchestrator's slot/queue rules apply).

## Not checked here

This worker did not run Unreal, `city.ps1`, `verify.py` or a C++ compile. So the C++ edit, the `VertexColor` `A` pin
wire (same pattern as `P245_Lighting_WaveOne/S089/materials.py`), the 10-slice texture array rebuild and the shader
compile are verified statically / by CPU mirror only (`check.py`), not yet in the editor or the game.
