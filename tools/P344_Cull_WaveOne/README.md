# P344 — Building proximity culling (Wave One)

## What changed

`unreal/Source/MakeAlive/City/Runtime/MACityRuntime.cpp` / `MACityRuntime.h` only.

- New console variable **`MA.City.BuildingCullM`** (float, default **140** m, read on game thread at spawn; `0` = culling off, all 2 033 buildings drawn as before).
- `SpawnBuildings()` now calls `Comp->SetCullDistances(0, CullCm)` on each archetype's **drawn HISM** (`Drawn_<id>`) and on the fallback **grey box HISM** (`Grey_<id>`), before `AddInstances`. This is the same per-instance cull distance mechanism the city's trees already use (`SpawnForest`, `SetCullDistances(0, 42000)`).
- The invisible collision HISM (`Col_<id>`, `_col` mesh, `NoCollision`/`MA_SimpleWorld`, not visible, no shadows) is deliberately left without cull distances: the engine never distance-culls collision, so collision, footstep traces, door/stair/fire-escape gameplay and navmesh gathering are unchanged regardless of distance.
- Stage log now reads `CITYRUNTIME stage Buildings: ... doors=N cull=140m ... ms`.
- Radius rationale: `MA.City.GameplayRadiusM` (MACityGameplay.cpp) streams doors, windows, loot, furniture and interiors within **90 m** of the player. A 140 m render radius keeps every dressed building and its bulk (footprint ~20–35 m) fully visible, with margin while moving; buildings beyond 140 m are culled and cast no shadows.

## Why cull distance and not streamed spawning

Cull distance is per-instance, render-thread culling applied by the engine to every view (base pass, shadow passes and reflections) with zero gameplay risk: the HISM components are one per archetype (~25–60 components total for 2 033 instances), so the remaining CPU cost is just a few component transforms. Hiding/re-adding instances as the player moves would need a ticker, cause HISM rebuild hitches, and could desync with the gameplay streamer and nav invoker tiles (CITYPROBE doors/stairs/fire escapes/loot/nav). Not done in Wave One; cull distance alone gets the draw-call/shadow win.

## Expected effect

- City footprint ~1–2 km across; the 140 m circle covers ~0.06 km² of it (order 3–10 % of buildings visible at any time). So ~90–97 % of drawn building instances (≈1 850–1 970 of 2 033) are culled in the base pass and shadow pass.
- Draw calls / material sections: buildings are P345's main target (many slots per mesh); removing ~90–95 % of building instances cuts building draw calls, material sections and shadow-pass draws by roughly the same order of magnitude, to be measured by P345's stat/trace runs.
- Game thread: HISM components stay registered (few components), so game-thread gain is small; render-thread/RHI gain is the main win.

## Knobs

| CVar | Default | Meaning |
|---|---|---|
| `MA.City.BuildingCullM` | `140` | Metres from camera beyond which building drawn meshes + their shadow casters are culled. Read at spawn (`MA.City.SpawnFromJson`/spawn check). `0` disables. Keep ≥ `MA.City.GameplayRadiusM` (90). |

## Risks / notes

- Changing `MA.City.BuildingCullM` takes effect on the next city spawn, not live.
- Distant skyline: buildings beyond 140 m disappear entirely (no far proxy/LOD). This matches the request ("only proximate buildings"), but if a skyline silhouette is wanted later, add a cheap far-proxy (e.g. grey boxes beyond 140 m) as a follow-up.
- HISM per-instance culling is well supported for the tree pattern; if P345 turns on Nanite for `CityLib` meshes, re-verify culling in game (Nanite honours instance cull distance, but check the packaged build).
- Fog/haze hiding of the pop at 140 m is assumed; tune the knob upward if the pop is visible in-game.
- Could not compile or run Unreal here (orchestrator compiles/packages/verifies). Static checks only: `python tools/P344_Cull_WaveOne/check.py`.
