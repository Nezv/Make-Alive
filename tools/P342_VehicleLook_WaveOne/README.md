# P342 · Vehicle look and weathering (Wave One)

What changed in `unreal/Source/MakeAlive/Vehicles/MAVehicleWeathering.{cpp,h}` (only runtime material parameters of the existing
masters; no material asset, texture, shader or mesh was edited, so draw count and GPU cost stay the same):

- **Paint palette** (`Palette`, 21 sRGB colours) with a weight per family (sedan / pickup / suv4x4 / van): vans lean dirty
  white / grey / tan, pickups work colours, 4x4s earth tones, sedans the widest spread (blues, teal, greens, reds, ochre…).
  Each car is then jittered in saturation, value and warm/cool (`JitterPaint`). Taxi, police, ambulance, firetruck, bus and
  army truck keep their factory colour (also jittered).
- **Weathering archetypes** (`WeatherRanges`, `WeatherWeights`): kept, dusty, sun-baked, mud-plugged, rust bucket, road-grimed,
  weighted per vehicle class, plus family bias (pickup/4x4 muddier, van dirtier, heavy dirtier) and wreck bias
  (crashed/rolled +mud/+dirt/+rust). Sets `Dirt`, `Mud`, `Rust`, `Fade` on `M_VehiclePaint` — from glossy clear-coat
  survivors (kept: Dirt .22–.38, Mud .16–.30, Rust .16–.30, Fade .10–.26) to mud-caked (Mud .86–1.18, splashes above the
  low band) and rust-eaten / peeling (Rust .95–1.25, Fade .72–1.0).
- **Glass MIDs** on `M_VehicleGlass`: per-car `Tint` (green / blue-grey / smoke / bronze / teal / charcoal × brightness),
  `Dirt` (intact .06–.90 ± archetype, wrecked/cracked .15–.85 so the film is thin enough to read as glass again),
  `Cracks` (.62–1.0 broken; 10 % of intact light cars get a cracked windscreen) and `Soot` (.62–.92 burned). Uses the existing
  `MI_VehicleGlass_Dirty` / `_Broken` parents, or the mesh's own `_Burned` instance.
- **Far glass (LOD1)** on `M_VehicleGlassFar`: `Tint` and `Rough` matched to the near glass (dark and smooth when clean,
  dust-brown and matte as the film thickens, soot-dark for burned).
- **Interior** on `M_VehicleInterior`: `Dirt` .25–.97 (+.10 wrecked); burned cabins keep `MI_VehicleInterior_Burned`.
- Burned cars keep their `MI_VehiclePaint_*_Burned` body (colour/Burn untouched). The first nine RNG draws are unchanged, so
  poses of existing seeds do not move; new draws are appended.

## Offline checks (no Unreal needed)

- `python tools\P342_VehicleLook_WaveOne\look_sim.py --stats` → `work/gated/P342/stats.{md,json}`: old vs new parameter
  distributions and archetype counts per family (1500 keys).
- `python tools\P342_VehicleLook_WaveOne\look_sim.py --render` → `work/gated/P342/look_01..05.png` + `preview_eval.json`:
  a numpy rasteriser evaluates the real `PAINT_CODE`, `GLASS_CODE`, `INTERIOR_CODE` (from
  `tools/P202_Vehicles_WaveOne/vehicles_unreal/vehicle_materials.py`) on the real `assets/vehicles` LOD0 meshes, atlases
  and vertex colours, old vs new rules for the same keys. Side view, simplified shading: shows relative change, not the
  engine's PBR.
- `powershell -ExecutionPolicy Bypass -File tools\P342_VehicleLook_WaveOne\stub_check\run_stub_check.ps1`: compiles the
  real `MAVehicleWeathering.cpp` with MSVC against stub UE headers (`stub_check/ue`) and runs logic checks on the palette,
  archetype weights, jitter, factory colours, `PickModel` share and ranges.

## Risks / limits

- Not compiled inside Unreal and not yet seen in the game (no editor / GPU work in this task): the stub build catches syntax
  and type errors only. `verify.py` pictures are the first real check.
- Parameter ranges above 1 (Mud/Rust/Dirt) rely on the masters not clamping scalar parameters — confirmed by reading the
  graphs in `vehicle_materials.py` (plain arithmetic, `saturate` inside). If a future master clamps, the extremes just
  saturate.
- Glass still uses the same `Crack.g` film pattern the shader always applied; clearer panes show more of the interior and
  reflection rather than a new glass model.
- Up to 3 extra MIDs per vehicle (glass, far glass, interior) — memory only, shader/draw count unchanged.
- Mesh state distribution (intact/crashed/burned) and collisions are untouched; "damaged variants" are cracked-intact
  windows, heavier wreck bias and burnt-glass variation.

## Orchestrator steps

1. `tools\unreal.ps1 -Compile` (C++ only; no asset import or material rebuild needed).
2. Check in game with `python tools\verify.py` (street shots show the wrecked cars) or fly a seeded city.
