# P348: navigation build / load time

## Root cause (evidence)

1. `P338_fixed/game.log`: `LOADING release t=75.40 s ... navigation=74.19`. The city is built and the survivors spawn at
   `t=14.03`; the spawn frame itself stalls the game thread until `t=20.06` (MAFRAME wall=6029 ms). From `t=20.1` the
   navigation condition blocks for ~54 s: `navmesh building (299 tasks)` at `t=25.1` draining to `8` at `t=74.2`
   (~6 tiles/s), while `world=14.03 streaming=0.01 shaders=0.26 survivors=14.03` are already ready.
2. The loading condition (`MALoadingScreenSubsystem.cpp`, `EMALoadCondition::Navigation`) waited for
   `GetNumRemainingBuildTasks() <= MA.Loading.NavSlackTasks` (8). With the P298 invoker mode, the three survivors standing
   together request every 10 m tile in a 95 m circle at once (~283 tiles) plus active-zombie tiles (15 m): ~300 tasks.
3. Why only ~6 tiles/s: UE 5.8 `FRecastNavMeshGenerator::TickAsyncBuild` has
   `// this is a temp solution to enforce only one worker thread if GatherGeometryOnGameThread == false`
   and submits `(bDoAsyncDataGathering ? 1 : MaxTileGeneratorTasks) - NumRunningTasks` tasks. P332 set
   `bDoFullyAsyncNavDataGathering=True` in `DefaultEngine.ini` so geometry is gathered off the game thread (combat
   frame time 10 -> 35 FPS), which caps tile generation at **one tile task at a time**. Pre-P332 (`P332/named/game.log`,
   sync gather) built 199 tiles in ~4.2 s on all workers and loaded in 27.79 s.
4. Tile/cell config is not the problem: 10 cm cells with 38 cm step height are tuned so 1.04 m doorways and 30 cm sills
   get navmesh (`DefaultEngine.ini`); changing them risks doors/stairs. Trees/decor are lazily gathered per tile already.

## Changes

- `unreal/Source/MakeAlive/City/Runtime/MACityRuntime.h/.cpp` (nav functions only; P344's culling untouched):
  - `SetNavLoadBoost(bool)` (cpp lines 1926-1963, header lines 122-125 and fields 176-178; cvars lines 66-70):
    while the loading screen is up, sets the runtime `ARecastNavMesh`'s `bDoFullyAsyncNavDataGathering` bit to false by
    property reflection (game-thread gather -> `MaxTileGeneratorTasks = workers * 2` parallel tile tasks), and restores it
    when the spawn area is ready. Also restored in `LeaveNavInvokerMode()` (line 1887). CVar `MA.City.NavLoadBoost`
    (default 1) disables it; the radius/backlog live in the loading subsystem.
  - Survivor 95 m / zombie 15 m invoker radii and tile/cell sizes are unchanged.
- `unreal/Source/MakeAlive/UI/Loading/MALoadingScreenSubsystem.h/.cpp` (navigation condition parts only):
  - Navigation condition (cpp lines 198-320) no longer waits for the whole ~300-tile queue. It requires the navmesh under
    the player and every companion, plus complete (non-partial) paths at `MA.Loading.NavReadyRadiusM` (default 30 m, the
    CITYPROBE spawn check: 16 directions, directions without a navmesh point skipped, `MA.Loading.NavMinPaths` default 4).
    When the queue is empty the condition passes anyway, so a spawn with fewer navigable directions cannot stall it.
  - While the local boost is on, it waits only until the backlog is `<= MA.Loading.NavBacklogTasks` (default 96) or 12 s
    after the spawn area became ready (cpp lines 291-319); if the boost is unavailable it releases at the spawn-area check.
  - `Tick` turns the boost on before the conditions (cpp 455-463) and off as soon as navigation is ready (489-501), so the
    stable-frame check and all gameplay run with async gather back on; `Release`/`Deinitialize` also restore it.
  - `MA.Loading.NavReadyRadiusM 0` restores the old whole-queue gate (`MA.Loading.NavSlackTasks`).
- `unreal/Config/DefaultEngine.ini`: unchanged; `bDoFullyAsyncNavDataGathering=True` stays for gameplay.

## Expected load time

- Parallel boost gathers ~21 ms of collision per tile on the game thread (from the P332 named run); 300 tiles = ~6.3 s
  of gather, spread over frames while the loading screen is up. The spawn-area tiles (first batch, nearest the player)
  are ready in ~1 s after nav starts.
- With backlog 96 the boost stops after ~6 batches (~4 s after nav starts, t~24 s), then async takes over for the ~90
  remaining tiles in the background (~15 s). Stable frames (~1.2 s) -> expected `navigation` ready ~24.5-25.5 s and
  `LOADING release` ~25-26 s (from 74-75 s; pre-P332 was 28-29 s). Fallback without boost (async only): local 30 m disc
  ~28 tiles at ~6 tiles/s -> navigation ~25-26 s, release ~27 s.
- In-game: async gather restored before the fade, so no game-thread gather hitches during gameplay; the remaining ~90
  tiles drain one worker task at a time (~6/s) behind the first seconds. `CITYPROBE nav final` waits for
  `IsNavigationBeingBuilt` to clear (<=240 s) before testing the 16 x 60 m paths; the full 95 m region still finishes in
  ~40 s from spawn, so 16/16 should pass as before.

## Risks / not verified

- NOT VERIFIED IN GAME (per brief: no Unreal/compile/verify run here). Compile and run `tools\unreal.ps1 -Compile`,
  `python tools\verify.py` and the packaged city check later, and confirm `LOADING release`, `CITYPROBE nav final` 16/16
  and combat FPS.
- Toggling `bDoFullyAsyncNavDataGathering` at runtime via reflection: the generator reads it every tick and at tile task
  creation (no rebuild needed); the boost is switched on before the survivors spawn/request tiles, and off while up to
  `workers * 2` sync-gather tasks may still be running (engine handles `NumTasksToSubmit <= 0` safely).
- Sync gather runs only while the loading screen covers the world (`SkipWorldDraw`), so its game-thread gather hitches
  (hundreds of ms per batch) are hidden; the 12 s cap prevents waiting on the boost if it does not drain as expected.
- If a seed's spawn has fewer than 4 navigable directions at 30 m, the condition waits for the queue to empty instead
  (bounded by the existing 120 s timeout clock and 900 s hard cap); backlog wait is capped at 12 s.
- Background drain after release means the horde director's `IsNavigationBeingBuilt` seed wait lasts ~15 s instead of
  ~45 s previously; zombies already spawned are unaffected.

## Static check

`python tools/P348_Load_WaveOne/check.py` (no Unreal needed) checks the ini settings, boost toggling/restoration, the
spawn-area condition, fallback paths, brace balance and file sanity. Output saved in `work/gated/P348/check.log`.
