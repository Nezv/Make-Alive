# P339 · Ground & road surface look

Makes the street stop reading as flat grey asphalt, using the P333 CC0 layers already imported into
`/Game/CityKit/Ground/T_Ground_{Colour,Normal,Rough}` (no new textures, no new import step).

## What changed

- **`tools/unreal/city_land.py`**
  - **New `M_CityRoad`** (`/Game/CityKit/Materials/M_CityRoad`), built by `road(textures)` from the same 10-slice
    arrays: slice 8 (`asphalt_worn`) + slice 9 (`asphalt_damaged`) colour/normal/roughness = **6 samples**.
    World-space turned/elongated tile (400×520 cm) so segments never line up; broad dark/bleached wear noise;
    cracked/damaged patches gathered along edges and wheel tracks; polished/damp wheel tracks from local Y;
    pale edge dust; stronger relief (1.35–1.9) and roughness contrast (std ~0.14); dark sides.
  - **`M_CityLand`**: `Park` scalar parameter (`MI_CityLawn` = 1) blends park greensward slabs with leaf-litter
    forest floor (layer 7) and worn dirt/gravel footpaths from world-space noise; forest-floor threshold under
    the wood widened (0.20–0.55); normal relief ×1.35; roughness contrast ×1.18.
- **`tools/unreal/city_kit.py`** (ground part only): `M_CityGround` (pavements, plazas, lots, concrete) gains broad
  weathering/tint drift, damp glossy patches, stronger slab tone variation, mossy/dirtier seams, deeper cracks
  and stronger roughness contrast — still **zero texture samples**. `GROUNDS`/`GROUND_EXTRAS` values updated.
- **`MACityRuntimeParts.cpp`**: `Dress("Asphalt")` now prefers `M_CityRoad`, falls back to `M_Road` then CityKit;
  `GroundLooks` kept in step with `GROUNDS`/`GROUND_EXTRAS`.
- **`MACityGroundMap.{h,cpp}`**: wider gravel shoulders / farm-track shoulders (1.0–2.8 m, +0.9 tracks), wider
  worn/damaged asphalt lips (kerb 0.4–0.95 m, edge 1.6–3.4 m, lots 0.55–1.9 m), broader damaged patches,
  forest floor reaches further from trees, grass kept off the worn kerb lip too.

## Checks

```powershell
python -I tools\P333_Ground_WaveTwo\check.py
python -I tools\P339_Surface_WaveOne\check.py
```

`work/gated/P339/` gets `road_preview.png` (worn layer alone vs M_CityRoad mirror), `park_preview.png`,
`stats.json`, `stats.md`. `check.py` verifies the material code, sample count, tint wiring, C++/Python
`GroundLooks` sync, widened C++ constants and renders the CPU previews from the real 2K textures.

## Orchestrator Unreal steps (one slot)

```powershell
tools\unreal.ps1 -Compile
python tools\night\turn.py --ue --no-watch -- powershell -File tools\city.ps1 -Only kit,maps,audit
tools\unreal.ps1 -Package
python tools\verify.py
```

`-Only kit` rebuilds the arrays, `M_CityLand` + instances, `M_CityGround` and the new `M_CityRoad`; `maps`
regenerates the ground map with the new C++ widths; `-Package` installs what Nez plays.

## Not checked here

No Unreal editor, `city.ps1`, `verify.py` or C++ compile was run by this worker (orchestrator owns the slot).
Shader compile of the new `M_CityRoad` Custom node, the `Park` pin, the C++ compile and in-game look /
frame cost (6 array samples on road pixels vs 4 in `M_Road`) remain to be confirmed in the editor/game.
