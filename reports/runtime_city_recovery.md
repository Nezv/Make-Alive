# Runtime City Recovery

*2026-12-20 — P332, Codex (gpt-6.3-astra). Finishing note added by the 2026-12-20 wrap-up.*

The packaged city passed the rifle test with **one round, one dead zombie and active gunshot audio**.
The street camera averaged **37.3 FPS at 1920 x 1080** on the laptop RTX 3050, up from **7.9 FPS** before the
fixes — still below the 80 FPS target (see *Open*).

## What was wrong

1. **Shots never reached zombie hitboxes.** NightGuns fired its trace on `ECC_Visibility`. The zombie capsule
   and the hitbox both `Ignore` Visibility and only block `Bullet` (`ECC_GameTraceChannel1`).
   Fixed to trace on `Bullet` (`NightGunsEvents.h`: `NightGuns::BulletChannel`).
2. **Weapon sounds were only wired on the old Street map.** `UNightJoin::ShouldCreateSubsystem` created the
   gun-audio bridge only for worlds named `Street`; RuntimeCity got none, and creating it on the Street map
   forced night. Now RuntimeCity joins too, without forcing night on it.
3. **Per-frame cost:**
   - Recast gathered navigation tile geometry synchronously on the game thread (Unreal Insights: 3.47 s of
     5 s in `GatherGeometry`): `bDoFullyAsyncNavDataGathering=True` in `DefaultEngine.ini`.
   - `MA.City.GameplayRadiusM` default 200 -> 90 m: 200 m spawned >30k searchable actors up front
     (post-fix packaged log: containers 7993, door slots 2219, windows 329 at spawn).
   - `MACityGameplay::StreamFor` early-out while `bFarOnly` and the player has not moved toward the frontier
     (no more rescanning 1,848 far buildings at rest).
   - Loot containers and furniture: cull distance 5500 cm, `CastShadow` off (sheltered interiors).
   - Spent casings: simple collision fix (`NightGunFx.cpp`, `NightGunsEvents.h`).
4. **Placeholder art:** the street pickup was a grey blockout mesh. `PlaceVehiclesAndCover` now uses the
   existing `/Game/Vehicles` pickup/sedan crash meshes at those positions (fallbacks kept).
   Runtime roads: world-space scanned asphalt `M_Road` (ambientCG Asphalt021, CC0) in
   `unreal/Content/Authored/Environment/Road332/`, procedural material kept as fallback.

## Evidence (city seed 2611, group seed 7, 1920 x 1080, packaged build `MakeAlive.P332.1220_203205`)

`work/gated/verify/P332/installed/game.log`:

```
MACOMBAT start gun=t5000 rounds=5 health=100.0
MACOMBAT playing SW_t5000_shot_1
MACOMBAT PASS spent=1 dead=1 shot_playing=1
LOADING release t=56.66 s ... navigation=55.98
CITYRUNTIME summary seed=2611 buildings=2033 roads=1558 pavements=3719 trees=916
CITYGAMEPLAY stream done: buildings=38 door_slots=2219 door_leaves=2290 windows=329 containers=7993
MAFRAME mean (3081 frames): wall 26.8 ms (37.3 FPS), game 17.8 ms, render 22.4 ms, gpu 22.6 ms
```

Editor game runs in the same review (`work/gated/verify/P332/`):

| Run | What | wall mean | game | gpu | Combat |
|---|---|---|---|---|---|
| `run1` | first build, combat fired during the loading freeze | 55.7 ms (17.9 FPS) | 49.9 ms | 24.4 ms | FAIL spent=0 |
| `run2` | probe waits for unfreeze + rifle draw | 126.0 ms (7.9 FPS) | 125.1 ms | 27.9 ms | PASS |
| `trace`/`named` | Insights captures locating the nav cost | 135–137 ms (7.3 FPS) | 135–136 ms | 28–30 ms | PASS |
| `async` | Recast background gathering | 29.3 ms (34.2 FPS) | 22.4 ms | 21.8 ms | PASS |
| `installed` | packaged Windows build | 26.8 ms (37.3 FPS) | 17.8 ms | 22.6 ms | PASS |

`verify.py` gained `--combat` (opt-in `-MACombatProbe`): waits for the player to unfreeze and the rifle to draw,
fires the real trigger path, and prints `MACOMBAT PASS spent=.. dead=.. shot_playing=..`; the unit tests cover
the new flags (`python -m unittest tools.tests.test_verify`).

## Assets checked (P332 review)

- You already own 342 weapon audio WAVs (`assets/sounds/weapons/`), 342 imported sound assets, and the
  342-file count was confirmed in the review.
- Three user GLBs (`Downloads/backpack.glb`, `1e407d81-….glb`, `d5202a68-….glb`) are ~4.9–5.0 M triangles each.
  Originals left untouched; reduced review copies (no rigging, no collision) in
  `work/gated/verify/P332/gear_review.zip` — Backpack 1.18 MB, Jacket 1.45 MB, six vests 0.79–0.94 MB —
  with fit renders `fit_side1.png`, `fit_side-1.png`.
- Downloaded but not yet integrated: Poly Haven pine forest/trees/ground 4K sets, ambientCG
  Asphalt021 (used by `M_Road`) and AsphaltDamage001, free sound sampler (300 WAV, Fab Standard Licence).
- Fab packs (City Sample Buildings/Vehicles, Megascans, Soul City) were not downloaded.

## Open

- **80 FPS not reached.** The game is now GPU-bound (gpu 22.6 ms + render 22.4 ms, game 17.8 ms).
- **Load time 28 s -> 56.7 s** as a side effect of async nav gathering, navigation alone 55.98 s.
- **Gear not rigged or imported.**
- **The saved spot was not swapped**: the desktop shortcut still pointed to `MakeAlive.20261220_1523`
  when this report was written; the wrap-up commit repoints it to `MakeAlive.P332.1220_203205`.
- Screenshot of the packaged street: `reports/images/runtime_city_recovery/street.png`.
