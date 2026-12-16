# Flash QA review — zombie AI, spawn, spatial audio, city

Date: 2026-12-14. Checkout: `C:\Users\Nez\Desktop\GitHub\Make Alive` (current `main` + uncommitted work).

## Scope and method

- **Scope:** zombie AI (Mass anger/sight/movement/representation, StateTree controller, acoustic hearing bus), spawn (horde director seeding/reinforcement, zombie pool, reanimation, survivor/Dev spawn paths), spatial audio (StreetAcoustics playback plugin + `AcousticsJoin`, `GunSoundSubsystem` hand-off), city (Barkhead `city_layout.py` / `build_street.py` / `place_barricades.py`, `world_roll.py`, barricades).
- **Inspected first:** `SPECS.md`, `SPECIFICATION.md`, `CONTRACTS.md`, `PROGRESS.md`, current uncommitted diff, relevant C++ and Python sources, and the existing check scripts.
- **Edit ownership respected:** only new files were added by this review:
  - `tools/tests/test_flash_ai.py`
  - `tools/tests/test_flash_spawn.py`
  - `tools/tests/test_flash_audio.py`
  - `tools/tests/test_flash_city.py`
  - `unreal/Source/MakeAlive/Tests/MAFlashAutomationTests.cpp`
  - `FLASH_REVIEW.md`
The initial review used source inspection and automated tests. Integration checks followed in Unreal Engine 5.8. The findings describe the reviewed checkout, with source locations that may shift as fixes land.

## Severity summary

**0 Critical, 3 High, 7 Medium open.** The three High findings concern hearing through walls, tracking after lost sight and reanimated survivors. The Python suite documents 11 expected failures across these 10 findings. Several tests inspect source contracts, so these results still need gameplay reproduction.

Two initial findings were closed during integration. FLASH-07 was a false positive. UE 5.8 multiplies the base volume by the component fader in Engine/Private/ActiveSound.cpp line 1788. FLASH-08 was fixed by placing generated barricades before navigation in build_street.py. The placement hook passed its source check. The map has yet to be rebuilt.

| ID | Severity | Area | Title |
|---|---|---|---|
| FLASH-01 | **High** | Zombie AI / spatial hearing | Indoor/outdoor wall dampening and openings are dead in gameplay |
| FLASH-02 | **High** | Zombie AI | Zombies track the survivor's live position through walls after losing sight |
| FLASH-03 | **High** | Spawn / zombie AI | P107 turned survivors are inert standalone pawns (Anger 0, no hearing/sight loop) |
| FLASH-04 | **Medium** | Spawn | Reanimation treats an empty actor pool as a bad actor class: drops gear, consumes the rise |
| FLASH-05 | **Medium** | Spawn / Dev | `MA.Dev.ZombiesOff` parks actors while representation still links them, resetting/stranding entities |
| FLASH-06 | **Medium** | Spawn / pool | One failed Mutable variant leaves mesh pool permanently not-ready; stale body can be reused |
| FLASH-09 | **Medium** | City world roll | Farm fields overlap roads on every rolled seed (and bridge POIs can land on farm cells) |
| FLASH-10 | **Medium** | City world roll | Settlements can overlap each other (seed 3 and seed 9) |
| FLASH-11 | **Medium** | City world roll | Duplicate POI labels for 3+ POIs of the same name in one settlement |
| FLASH-12 | **Medium** | Zombie AI | World origin `(0,0,0)` is used as "no stimulus": noises at the origin are forgotten/never investigated |

No Critical-severity issue was found in the reviewed scope.

---

## Findings

### FLASH-01 · High · Indoor/outdoor wall dampening and openings are dead in gameplay

**Area:** Zombie AI hearing / acoustic bus (also affects spatial gameplay cues).

**Evidence**
- `unreal/Source/MakeAlive/Zombies/AI/MAAcousticSubsystem.cpp:145-167` (`UMAAcousticSubsystem::Hear`): wall cut only runs when `Event.bIndoorOrigin != bListenerIndoor` (line 154), then `RadiusCm *= WallDampening` (line 156). Openings are tested via `AnyOpeningOnSegment` (line 131/154).
- `unreal/Source/MakeAlive/Zombies/AI/MAAcousticSubsystem.h:89-94`: `SetIndoorResolver` and `RegisterOpening` are the only way to populate indoor state/openings.
- Grep of the whole tree finds **no production call** to `SetIndoorResolver`: the only call is in `MAZombieAngerProcessor.cpp:686` inside `UMAZombieAngerTools::RunAngerSelfTest()`.
- **No** production caller of `RegisterOpening` / `UnregisterOpening` exists (`MADoorActor`, `MABreakableWindowActor`, etc. never register).
- Every emitter passes `Bus && Bus->IsIndoor(...)` (`NightJoin.cpp:103,142`, `MADoorActor.cpp:281,285`, `MABreakableWindowActor.cpp:298`, `MAFootstepComponent.cpp:726`, `MAPhysicsClutterActor.cpp:430`, `MAVehicleLoot.cpp:296,300`, `MAMeleeCombatComponent.cpp:765`, `MAZombieSpecialAbilities.cpp:769`), and `IsIndoor` returns `false` when `IndoorResolver` is null (`MAAcousticSubsystem.h:94`). `UMAAcousticSubsystem::Hear` is also called by `MAZombieAngerProcessor.cpp:440-444` with `Bus->IsIndoor(Entry.FeetCm)`.
- `MAAcousticSubsystem.cpp:154` therefore never takes the damp branch: `false != false` is always false. The self-test installs a fake `X > 1500` resolver and passes because the test world is the only place a resolver exists.

**Repro**
1. In a built city, stand inside a closed building and fire an unsuppressed assault rifle; a zombie outside under the `MA.Zombie.HordeDebug 1` heat/anger view hears at the full 125 m radius instead of the `0.45x` wall-cut radius.
2. Static test: `python -m unittest tools.tests.test_flash_audio -v` → `test_indoor_resolver_is_installed_in_gameplay` and `test_openings_are_registered_in_gameplay` (expected failures).

**Impact**
The whole wall-muffled hearing feature (SPECS 4.9 / P055 design) is disabled in real play. Interiors offer no acoustic protection; zombies hear gunfire, doors, glass, clutter and footsteps through closed walls at full range; opening/breaking doors or windows cannot restore sound because no openings are registered. The anger equation's `Heffective` wall term never applies.

**Fix**
- Install a real indoor resolver on the world's `UMAAcousticSubsystem` in gameplay initialization (e.g. a small `UWorldSubsystem` or `AStreetMode::BeginPlay`, or inside `MAAcousticSubsystem::OnWorldBeginPlay`) using building footprints/vertical bounds or a cached indoor-volume query (the lighting rig already has an `IsIndoors`/room concept that can be generalized to arbitrary points). Cache per-cell/point if hot.
- Have `AMADoorActor` register an opening while open/broken and unregister when closed (or when broken permanently), and `AMABreakableWindowActor` register while shattered; store handles and clean up in `EndPlay`.
- Alternatively, if gameplay intentionally wants no indoor model yet, remove the dead path and update SPECS/tests; as written the API and documentation promise a feature that never runs.
- Add an automation test using `Hear` with `Event.bIndoorOrigin=true`, listener outdoor, and an opening on the segment.

**Test coverage:** `tools/tests/test_flash_audio.py::test_indoor_resolver_is_installed_in_gameplay`, `test_openings_are_registered_in_gameplay` (expected failures); pure `test_acoustic_bus_hear_dampens_opposite_spaces` passes.

---

### FLASH-02 · High · Zombies track the survivor's live position through walls after losing sight

**Area:** Zombie AI (anger memory -> movement/AI controller).

**Evidence**
- `unreal/Source/MakeAlive/Zombies/Mass/MAZombieAngerProcessor.cpp:563-571`: when `Entry.bSees` is true it sets `Anger.TargetActorWeak = Sights[i].Target`; when sight is false there is no `else` that clears `TargetActorWeak`. The only reset is the forgetting branch at lines 573-578, which requires `AngerLevel < ForgetAnger` (default 10) and 5 s quiet.
- `unreal/Source/MakeAlive/Zombies/AI/MAZombieAIController.cpp:283` reads `Snapshot.TargetActor = Anger->TargetActorWeak.Get()`; `RefreshBrainSnapshot` uses the target's live `GetActorLocation()` for attack range/pursuit goal regardless of current visibility (lines 352-380, e.g. `Target->GetActorLocation()` at 355 and 374).
- `unreal/Source/MakeAlive/Zombies/Mass/MAZombieMovementProcessor.cpp:845-852`: while `Anger.State >= Hunting`, `Prey = Anger.TargetActorWeak.Get()` and `Entry.Target = Prey->GetActorLocation()`; the last stimulus location is only used when no actor target exists (line 859).
- `unreal/Source/MakeAlive/Zombies/AI/MAHordeDirectorSubsystem.cpp:718`: `RefreshStimulus` returns early for any valid `TargetActorWeak` in Hunting, so the director does not redirect either.

**Repro**
1. Aggro a zombie (gunshot/sight), keep it Hunting/Frenzied, then run behind a building or to another floor without being seen.
2. For the remaining Hunting/Frenzied decay period (tens of seconds: 80->45 at 18 s half-life is ~15 s, plus hysteresis down to 43), observe the zombie pathing directly to the survivor's current moving position with no sight trace. Its `LastStimulusLocation` is still at the last-seen spot, but pursuit uses the live actor.
3. Static test: `test_flash_ai.py::test_target_cleared_when_sight_is_lost` (expected failure).

**Impact**
Line-of-sight and stealth are bypassed while Hunting: zombies have live wall-piercing knowledge of the survivor's current position instead of searching last-seen/stimulus locations. This also masks the intended suspense/search loop (P058/P056 design: `LastStimulusLocation` is the memory; `TargetActorWeak` should only represent currently observed prey or should be explicitly converted to its last seen position on sight loss).

**Fix**
- In `RunStep`, when `Entry.bSees` transitions to false, store the last observed location (already in `LastStimulusLocation` from the last visible step) and `Anger.TargetActorWeak.Reset()` (or keep a separate weak target only while visible). Make forgetting clear `LastStimulusLocation` only, or keep both in sync.
- Ensure `MAZombieAIController`/movement fall back to `LastStimulusLocation` on sight loss; keep `TargetActorWeak` invalid for dead/destroyed targets.
- Add an automation test: seen then unseen entity must have invalid `TargetActorWeak` while `LastStimulusLocation` remains the last-seen point.

**Test coverage:** `tools/tests/test_flash_ai.py::test_target_cleared_when_sight_is_lost` (expected failure). Regression guards for concurrent fixes (`VerticalCm`, sight/trace budget, ring-slot clear) pass.

---

### FLASH-03 · High · P107 turned survivors are inert standalone pawns (Anger 0, no hearing/sight loop)

**Area:** Spawn + zombie AI integration.

**Evidence**
- `unreal/Source/MakeAlive/Survival/MAPlagueReanimationSubsystem.cpp:474-544` (`RisePending`): acquires a pooled actor (`Pool->AcquireZombie`, line 498) and calls `Zombie->ActivateFromPool(Spec)` (line 531). It does **not** create a Mass entity, add the `FMAZombieMassTag`, or link the actor with `UMAZombieRepresentationProcessor`.
- `unreal/Source/MakeAlive/Zombies/MAZombieCharacter.cpp:262`: `SeedAttributes` initialises `Anger = 0`.
- All perception/hearing/movement/anger processors query Mass entities tagged `FMAZombieMassTag`:
  - `MAZombieAngerProcessor.cpp:204-211` (ConfigureQueries, tag line 206),
  - `MAZombiePerception.cpp:99-105` (tag line 101),
  - `MAZombieMovementProcessor.cpp:59-73` (tag line 61),
  - `MAZombieRepresentationProcessor.cpp:57-65` (tag line 59).
- `AMAZombieAIController::RefreshBrainSnapshot` fallback for a pawn with no fragment reads only `Attributes->GetAnger()` (`MAZombieAIController.cpp:331-344`) and has no path that raises it from acoustic events or sight; only `UMAZombieSpecialAbilities::AddShriekAnger` (`MAZombieSpecialAbilities.cpp:787-883`) bumps activated actors' Anger attribute (Screamer shriek only).
- The native fallback controller added concurrently (`MAZombieAIController.cpp:448+`) can drive a standalone pawn's movement/attack states, but the pawn still never leaves Anger 0/Dormant unless a shriek hits it, so the fallback is never triggered by normal hearing or sight.

**Repro**
1. Force a survivor's Infection to 100 (or let fever/bite death schedule reanimation), wait `ReanimationDelaySeconds` (12 s) with the zombie pool ready.
2. A turned `AMAZombieCharacter` stands at the corpse; walk in front of it, fire a gun, throw noise. Its Anger stays 0 and it remains Dormant/Wandering; it never engages.
3. Static test: `test_flash_spawn.py::test_turned_survivors_enter_the_ai_loop` (expected failure).

**Impact**
The P107 permadeath/reanimation feature produces harmless zombies. A turned survivor never hunts the living, never attacks, and never cools/heats through the normal anger model. This breaks the intended loop ("dead survivors rise with their gear") and makes one of the game's core threats non-functional.

**Fix**
Pick one architecture and wire it explicitly:
1. **Mass-backed turned zombies:** create a Mass entity with the zombie trait/fragments (combat/anger/steer) at the corpse, register it in the horde director's tracked list, and link it to the acquired actor in `UMAZombieRepresentationProcessor` (or promote through the representation processor like seeded zombies). Ensure `Turned` lifecycle (`CanRecycleTurnedZombie`, gear drop) works with the entity/destroy path.
2. **Standalone fallback:** in `AMAZombieAIController` (or a new actor-side perception/anger component) subscribe standalone zombies to `UMAAcousticSubsystem`, update `Anger` through the same `FMAZombieAngerTuning`/`Hear` model, perform sight traces and attack/pursuit. This needs to be tested separately for performance and correctness.
- Add an automation test spawning a turned survivor, emitting a loud event (and placing a survivor in view), and asserting Anger > 0, non-Dormant state, and target acquisition.

**Test coverage:** `tools/tests/test_flash_spawn.py::test_turned_survivors_enter_the_ai_loop` (expected failure); `test_reanimation_waits_for_pool_ready` passes.

---

### FLASH-04 · Medium · Reanimation treats an empty actor pool as a bad actor class: drops gear, consumes the rise

**Area:** Spawn (plague reanimation).

**Evidence**
- Contract in `unreal/Source/MakeAlive/Survival/MAPlagueReanimationSubsystem.h:345-347`: `RisePending` returns "false while waiting on the pool (retry in 1 s)" and only drops gear "when the actor is unusable".
- `MAPlagueReanimationSubsystem.cpp:483-493` correctly retries when the pool is missing/not ready.
- But at lines 496-521: `Acquired = Pool->AcquireZombie(...)`; `Zombie = Cast<AMAZombieCharacter>(Acquired)`; `++NextTurnedZombieIndex` (line 502) happens before validation. If `Acquired == nullptr` (documented normal empty-pool result; `MAZombiePoolSubsystem.h:138-142` "Null when the pool is empty"), `!Zombie` is true; code logs `"pool actor (none) is not an AMAZombieCharacter; gear dropped at corpse instead"`, pushes inventory into `DroppedGear`, and returns `true` (pending removed).
- `MAZombiePoolSubsystem::AcquireZombie` returns null when all `ActorPoolSize` actors are active (or pool warm-up produced none), incrementing `ActorPoolMisses`.

**Repro**
1. Lower `MA.Zombie.PoolSize`/`Config.ActorPoolSize` (or occupy the pool with active/turned zombies) so `GetActorPoolFree() == 0` when a survivor dies.
2. Wait for the reanimation timer. No turned zombie rises; the log shows an error naming `(none)` as a non-zombie actor; gear is immediately moved to `DroppedGear`; `NextTurnedZombieIndex` is consumed.
3. Static test: `test_flash_spawn.py::test_reanimation_retries_when_actor_pool_is_empty` (expected failure).

**Impact**
A valid reanimation is permanently lost under a transient pool-exhaustion condition (configurable pool size, burst of active zombies + turned survivors, dev/test setups). Gear is dropped early and the deterministic turned-zombie index is skipped. Even with default ActorPoolSize 56 it is reachable with lower settings or after repeated turned/dead actors.

**Fix**
- Check `if (!Acquired)` immediately after `AcquireZombie` and before incrementing `NextTurnedZombieIndex`: log a throttled warning, set `Pending.DueTimeSeconds = Now + 1.0`, return `false` so the pending entry stays queued. Do not drop gear.
- Only treat a non-null actor of the wrong class as the unusable-actor drop path; optionally add a retry cap before dropping gear.
- Move `++NextTurnedZombieIndex` after successful activation and only use it consistently for the acquired actor.

**Test coverage:** `tools/tests/test_flash_spawn.py::test_reanimation_retries_when_actor_pool_is_empty` (expected failure).

---

### FLASH-05 · Medium · `MA.Dev.ZombiesOff` parks actors while representation still links them, resetting/stranding entities

**Area:** Spawn / DEV cheats (P274).

**Evidence**
- `unreal/Source/MakeAlive/DevSpace.cpp:294-317` (`DespawnZombiesNow`): collects activated `AMAZombieCharacter`s, calls `Zombie->ReturnToPool()` and `Pool->ReleaseZombie(Zombie)` directly. It never notifies/clears `UMAZombieRepresentationProcessor::Links`.
- `ReturnToPool` (`MAZombieCharacter.cpp:227-247`) calls `ResetToClean` (health/anger/limbs/armour reset) and clears `bActivated`; `ResetToClean` calls `SeedAttributes` (Anger 0, fresh health).
- `UMAZombieRepresentationProcessor::Execute` (`MAZombieRepresentationProcessor.cpp:449-455`): for a linked actor it calls `SyncEntityFromActor(*Zombie, ...)` when `Lod == High` or when dead. `SyncEntityFromActor` copies `FeetOf(Zombie)` (now the park location) plus health/anger/limb/armour masks back to the entity. Medium links also call `SyncEntityFromActor` and copy stored position (park) while advancing; then `RunLodPass` demotes non-wanted links.
- Result: active entities are teleported to `ParkLocation` (default Z -50000) with reset masks/health/anger in the fragments, then demoted; when ZombiesOff is switched back off (cap restored), those entities are gone from the street and the horde population is reduced.

**Repro**
1. In a game with several active zombie actors, enable `MA.Dev.ZombiesOff 1` (or DEV page) so `DespawnZombiesNow` returns them; wait a few processor ticks; disable it (`0`).
2. Observe that returned actors stay parked and the previously active entities are at the park location/reset in Mass; `MA.Zombie.HordeDebug 1` shows them gone from the street; active population does not return to its previous count.

**Impact**
DEV toggle corrupts live horde state (positions, wounds, health, anger) and permanently removes entities from the playable area until level reload; `Tracked` count/active tokens can be left inconsistent with the representation links. It also risks pool re-use conflicts if the processor still holds links temporarily.

**Fix**
- Route despawn through `UMAZombieRepresentationProcessor`: add a public method that demotes/unlinks the entity without syncing the parked actor back (or calls `DemoteEntity` first, then `ReturnToPool`/`ReleaseZombie`), or have the representation processor subscribe to a pool release event and remove/demote the link.
- Ensure plague turned zombies and representation links are also handled; clear `Links` entry before `ReturnToPool` so no processor touches parked state.
- Add a unit/automation test around `DespawnZombiesNow` + representation pass.

**Test coverage:** `tools/tests/test_flash_spawn.py::test_dev_zombies_off_unlinks_representation_before_parking` (expected failure).

---

### FLASH-06 · Medium · One failed Mutable variant leaves the mesh pool permanently not-ready; stale body can be reused

**Area:** Spawn / `UMAZombiePoolSubsystem`.

**Evidence**
- `unreal/Source/MakeAlive/Zombies/MAZombiePoolSubsystem.cpp:411-426` (`CheckMeshPoolDone`): sets `bMeshPoolReady = BaseFailures == 0` (line 418), then gates `QueueSeverPrewarm()`, `RefreshActiveActorMeshes()`, and `OnMeshPoolReady.Broadcast()` inside `if (bMeshPoolReady)` (lines 420-425). If any base Mutable job fails (e.g. one sex's CO missing/not compiled, `StartMutablePool` enqueues every variant, `PumpJobs` fails it), `BaseJobsLeft` reaches 0, `BaseFailures > 0`, `bMeshPoolReady` stays false forever and no ready event ever fires.
- `GetSeveredVariantMesh` (lines 447-479) only queues on-demand work when `bMeshPoolReady` is true; so the sever cache never builds and cut meshes are never requested after a partial failure.
- `ApplyVariantMesh` (lines 581-605) returns early when `GetVariantMesh` is null (line 588-591), leaving the actor's previous skeletal mesh in place on `AcquireZombie`; combined with a permanently not-ready pool, a reused actor can wear the previous zombie's body.
- `StartMutablePool` (lines 291-304) loads one CO per sex synchronously; configuring only `ObjectFemale` (or one CO failing to compile) makes all male variants fail, triggering the above. The current game uses placeholder meshes (`Modes.cpp WarmZombiePool`), so this is an edge/future-P042 path, but the subsystem API explicitly allows either sex's CO to be null.

**Repro**
1. Configure the pool with `ObjectMale = nullptr` and a valid `ObjectFemale` (or make one variant fail), `PoolSize >= 2`, and `WarmUp()`.
2. Wait for all jobs; log `Mesh pool (Mutable): N variants, N/2 failed`; `IsMeshPoolReady()` remains false, `OnMeshPoolReady` never fires, `IsSeverCacheReady()` never true.
3. Acquire the same actor twice with two different indices; if the second variant failed, its body remains the first variant's mesh.

**Impact**
Zombies can be missing bodies or wear the wrong variant; on-demand limb-sever meshes never get built after one failure; systems waiting on `OnMeshPoolReady` stay blocked. Future Mutable integration will hit this when either sex's asset is missing temporarily or a single variant update fails.

**Fix**
- Treat the pool as settled once all base jobs finish: verify every failed variant gets a fallback mesh (other sex/placeholder) or mark it unavailable; broadcast `OnMeshPoolReady` even with per-variant fallbacks (include failures in log/count). Do not gate sever prewarm/refresh on zero failures — queue only valid variants.
- `ApplyVariantMesh` should clear the body or apply a documented fallback when `GetVariantMesh` is null so stale meshes are never shown.
- Consider requiring both COs or falling back to placeholder lists per sex; add a test for single-sex CO config.

**Test coverage:** `tools/tests/test_flash_spawn.py::test_mesh_pool_completes_even_if_one_variant_fails` (expected failure).

---

### FLASH-09 · Medium · Farm fields overlap roads on every rolled seed (and bridge POIs can land on farm cells)

**Area:** City world roll (`tools/P242_City_WaveFour/world/world_roll.py`).

**Evidence**
- `tools/P242_City_WaveFour/world/world_roll.py:2819` builds roads (`roads, bridges = build_roads(...)`) before `build_farms(...)` at line 2825. `build_farms` (`:1980+`) and its inner `try_fields` (`:2057+`) filter `water_kind == "."`, settlement cells, claimed cells, and the playable margin (`:1991`, `:2086-2093`), but never reject road cells. `dist_road` is only used as a distance preference/limit, not exclusion.
- `build_pois` adds bridge POIs first (`:2269-2282`) with only `cell in used` / margin checks and `add_poi`, bypassing `can_place` (which rejects `farm_claimed` at `:2227`); so a bridge's dry landing cell can also sit inside a farm field even though normal POIs avoid farms.
- `check_world` (`:2851+`) has no farm-vs-road or POI-vs-farm check, so `--check` reports "OK" on these worlds (seed 1 passes its own check).
- Measured with `roll_world` (50 m cells):
  - Seed 1: 51 farm cells overlap road cells (`farm01` overlaps `r03`/`r02`, etc.) and `farm02` shares cell 13342 with `poi06` (bridge).
  - Seed 10: 98 farm road cells; seeds 2-20 all show 3-98 overlapping cells (e.g., seed 3: 54; seed 6: 64; seed 15: 76).

**Repro**
```python
import json, sys; sys.path.insert(0, 'tools/P242_City_WaveFour/world')
import world_roll as W
rules = json.load(open('tools/P242_City_WaveFour/world/world_rules.json'))
w = W.roll_world(1, rules)
road = {c for rd in w['roads'] for c in rd['cells']}
cols = w['map']['cols']
farm = {r*cols + c for f in w['farms'] for r in range(f['rect_cells'][1], f['rect_cells'][3]+1)
        for c in range(f['rect_cells'][0], f['rect_cells'][2]+1)}
print(len(road & farm))  # 51 on seed 1
```
Automated: `test_flash_city.py::test_farm_fields_do_not_cover_roads_seed_1` (expected failure).

**Impact**
On every generated world, farm polygons are drawn/exported across roads (the HTML preview draws roads on top, hiding it visually, but hover classification/tooltips and any future engine import treat those road cells as fields). The bridge POI exception can place a bridge marker/landing on farmland. Farmsteads (centres of the first field) can also end up on road corridors. This will produce crops/fields overlaying roads once world roll data is consumed by the game.

**Fix**
- Build a `road_cells` set from all exported roads (especially highway/main/local) and pass it into `build_farms`; reject cells in `road_cells` during eligibility and `try_fields`, and ensure `farmstead_cell` is not on a road (or move it to a non-road cell within the field).
- Route bridge POIs through the same `can_place(cell)` gate (or explicitly reject `farm_claimed` / `road_cells` for dry landing cell).
- Add `check_world` assertions: no farm cell in road cells and no non-bridge POI in farms (and bridge landing not in farm).

**Test coverage:** `test_flash_city.py::test_farm_fields_do_not_cover_roads_seed_1` (expected failure); `test_seed_1_passes_the_generators_own_checks` passes because `check_world` does not cover this.

---

### FLASH-10 · Medium · Settlements can overlap each other (seed 3 and seed 9)

**Area:** City world roll (`place_settlements`).

**Evidence**
- `world_roll.py:1500-1540` spacing checks use nominal radii and only consider sector factors in `edge_ok` (`:1293-1304`) and footprint later; the actual `footprint()` uses random `sector_factors` 0.78-1.22 (`:1464` and `footprint` `:1237+`).
- For suburbs, the parent is explicitly skipped in the second loop (`:1516`: `if is_suburb and suburb_ctx is not None and other is suburb_ctx[0]: continue`), and the remaining check is `dist < (other["_radius_m"] + radius_m) * 0.9` (`:1518`), using nominal radii without sector inflation. A suburb can therefore overlap its parent's irregular footprint, and a non-suburb can overlap another settlement's irregular arms because the pre-check uses `(r1+r2)*1.15 + 400` but actual cells use up to 1.22 * radius (and the second loop's 0.9 check can pass).
- `check_world` never checks that settlement cell sets are pairwise disjoint; it only checks each district's cells are inside its own settlement and non-empty.
- Measured:
  - Seed 3: `Valiastead` (river_town) and `Gariaton` (suburb) share 3 cells: `(col 53, row 128)`, `(53, 129)`, `(53, 130)` (cells 20533, 20693, 20853); `Asheshaw` (industrial_town) and `Gariaton` share 1 cell: `(col 63, row 123)` (cell 19743). Valiastead and Gariaton centres are 813.9 m apart while their irregular arms reach into each other.
  - Seed 9: `Alenbrook`/`Halangate` share 2 cells (6014, 6175).

**Repro**
```python
import json, sys; sys.path.insert(0, 'tools/P242_City_WaveFour/world')
import world_roll as W
rules = json.load(open('tools/P242_City_WaveFour/world/world_rules.json'))
w = W.roll_world(3, rules)
owner = {}
for s in w['settlements']:
    for c in s['cells']:
        if c in owner: print(owner[c], s['name'], c)
        owner[c] = s['name']
```
Automated: `test_flash_city.py::test_settlements_are_pairwise_disjoint_seed_3` (expected failure).

**Impact**
Overlapping settlement cells get assigned to two settlements' districts and road/POI placement logic; map display layers overlapping boundaries; a future engine import would place two sets of lots/city areas on the same cells. The size-order check and area summaries count shared cells twice. `--check` still passes, hiding the defect.

**Fix**
- After computing each candidate's `cells` in `place_settlements`, reject it if `set(cells)` intersects any already placed settlement's cell set (or shrink to non-overlap; better reject and try next candidate/config).
- Include worst-case `sector_factors` (or actual footprint radius) in the spacing pre-checks; for suburbs allow touching their parent but require disjoint cell sets (e.g., min gap 1 cell between footprints).
- Add a `check_world` pairwise-disjoint settlement assertion; regenerate affected seeds.

**Test coverage:** `test_flash_city.py::test_settlements_are_pairwise_disjoint_seed_3` (expected failure).

---

### FLASH-11 · Medium · Duplicate POI labels for 3+ POIs of the same name in one settlement

**Area:** City world roll (`build_pois.label_for`).

**Evidence**
- `world_roll.py:2246-2254`:
  ```python
  same = sum(1 for p in pois if p["name"] == name)
  if same:
      name = "%s %s" % (name, "II" if same == 1 else "III" if same == 2 else str(same + 1))
  ```
  `name` is the base label before suffix. Once the second POI is named `"Name II"`, a third POI still counts only the exact `"Name"` (1), so it also becomes `"Name II"`; a fourth repeats `"Name II"` again. The suffix never checks whether the generated name already exists.
- `check_world` does not assert unique POI names.
- Observed duplicates: seed 2 (`poi09`, `poi10` = "Brenilton Gas Station II"); seed 3 ("Selaholme Campground II"); seed 5 ("Alurthorpe Campground II"); seed 6 ("Pelilwick Campground II"); seed 10 ("Selorshaw Cabins II"); seed 12 ("Peliashaw Campground II"); seed 15 ("Fenihaven Cabins II").

**Repro**
```python
import json, sys; sys.path.insert(0, 'tools/P242_City_WaveFour/world')
import world_roll as W
rules = json.load(open('tools/P242_City_WaveFour/world/world_rules.json'))
w = W.roll_world(2, rules)
names = [p['name'] for p in w['pois']]
print([n for n in set(names) if names.count(n) > 1])  # ['Brenilton Gas Station II']
```
Automated: `test_flash_city.py::test_poi_labels_are_unique_seed_2` (expected failure).

**Impact**
Map markers/tooltips and any future world UI show two or more POIs with the same display name, making them indistinguishable; saving/looking up POIs by name becomes ambiguous and the generated world data fails a basic uniqueness invariant.

**Fix**
- Keep a `used_names` set for POIs and generate suffixes in a loop (`II`, `III`, `IV`, ... or numeric) until a name is unused; or include a unique qualifier (district + ordinal). Add `check_world` uniqueness assertion.

**Test coverage:** `test_flash_city.py::test_poi_labels_are_unique_seed_2` (expected failure).

---

### FLASH-12 · Medium · World origin `(0,0,0)` is used as "no stimulus": noises at the origin are forgotten/never investigated

**Area:** Zombie AI (`FMAZombieAngerFragment::LastStimulusLocation`).

**Evidence**
- `unreal/Source/MakeAlive/Zombies/AI/MAZombieAIController.cpp:281`: `Snapshot.bHasStimulus = !Anger->LastStimulusLocation.IsZero();`
- `unreal/Source/MakeAlive/Zombies/Mass/MAZombieMovementProcessor.cpp:859`: `if (!Entry.bHasTarget && Anger.State >= EMAZombieAngerState::Suspicious && !Anger.LastStimulusLocation.IsNearlyZero())`.
- `unreal/Source/MakeAlive/Zombies/Mass/MAZombieAngerProcessor.cpp:570` sets `LastStimulusLocation = StimulusLocation[i]` with no separate "has memory" flag; `FMAZombieAngerFragment` (`MAZombieMassFragments.h:81-95`) has only the vector, with comment `ZeroVector = "no memory"` in `MAZombieAIController.h:73`.
- The mass self-test explicitly avoids this by firing at `FVector(-500,-300,0)` ("not the world origin: a stimulus location of exactly zero means 'no memory'", `MAZombieAngerProcessor.cpp:725`), confirming the sentinel is deliberate but fragile.
- The city's Main Street runs through world X=0, and Unreal Y(ground Z)=0 at the road surface; an event at exactly `(0,0,0)` (or a negative/positive coordinate that rounds to zero) produces `LastStimulusLocation == ZeroVector`. `Hear` computes energy from origin; anger rises and State becomes Suspicious, but `bHasStimulus`/movement treat the location as absent: `FMAZombieMoveToStimulusTask` fails enter (`!Snapshot.bHasStimulus`), movement falls back to wander instead of investigating; `RefreshStimulus` sets the goal to zero and it is ignored.

**Repro**
1. Place a noise source at world origin `(0,0,0)` on Main Street (e.g., fire/step/clutter emit at that exact transform, or scripted `Emit(..., FVector::ZeroVector)`), with a dormant zombie 20-30 m away.
2. It gains anger / turns Suspicious, but has `LastStimulusLocation == (0,0,0)`; `bHasStimulus` is false and it does not path to the origin; debug `HordeDebug` shows no stimulus goal. Static test: `test_flash_ai.py::test_world_origin_is_a_valid_stimulus_location` (expected failure).

**Impact**
An exact-origin noise (rare but a valid coordinate on the main street, and common in scripted/tests/teleports) is treated as "no memory": Suspicious zombies fail to investigate, StateTree `MoveToStimulus` enter fails, AI/native fallback lacks a goal; forgetting/`LastStimulus` checks can treat the event as absent. The sentinel also makes it impossible to distinguish "forgotten/no stimulus" from a real stimulus at the origin.

**Fix**
- Add an explicit `bool bHasLastStimulus`/`bHasStimulus` to `FMAZombieAngerFragment` (and snapshot), set it on any stimulus/sight, clear it on forgetting/reset, and gate AI/movement/StateTree/tests on the flag instead of `IsZero()`/`IsNearlyZero()`. Alternatively use a sentinel outside the map (`FVector(1e9)`) but an explicit flag is safer and self-documenting.
- Keep the self-test able to place a stimulus at origin too (add a regression case).

**Test coverage:** `tools/tests/test_flash_ai.py::test_world_origin_is_a_valid_stimulus_location` (expected failure).

---

## Test execution results

### Repository and integration checks

- `python tools/P242_City_WaveFour/buildings/check_spec.py` → **OK** (500 seeds, 2700 forced categories, 200 blocks, 172809 checks).
- `python tools/P242_City_WaveFour/buildings/check_city.py --seeds 1 --first 2611` → **PASS** (22 archetypes, 78 buildings, 21 provisions, 25 door checks, 275 wave 3 lots, 30 farm plots, 2506 trees, 42 lamps).
- `python tools/P242_City_WaveFour/buildings/test_barricades.py` → **PASS** (20 seeds deterministic, connected, keep-outs held; `make_city(2611)` matches dict path; 66 clusters / 222 items on seed 2611; all 10 vehicle models used).
- `python tools/P242_City_WaveFour/world/world_roll.py --seeds 1-3 --check --out %LOCALAPPDATA%\Temp\opencode\flash_world` → **check OK** for seeds 1, 2, 3 (wrote only temp output; no repo writes).
- `python tools/quick_check.py` → **6 of 6 checks passed in 131.0 s** (`check_city.py --seeds 10`, `check_collision_boxes.py`, `check_interior.py`, `check_openings.py`, `check_spec.py`, `check_street.py`).
- The final Python run executed 22 tests. 11 passed and 11 reproduced known failures.
- MakeAliveEditor Win64 Development compiled. All four MakeAlive.Flash automation tests passed in headless Unreal. The existing anger and steering self-tests recorded 28 successful checks.
- The original Barkhead layout passed 20 seeds. The new generator passed seeds 1, 2, 3 and 2611. Seed 2611 produced 236 buildings and 188 validated barricade items. The city agent disconnected before its final report. Integration checks used the files on disk. The weight trace confirms Muse and S132 inputs. Opus authorship of the weights remains unverified.

### Concurrent fixes observed during review (not owned/edited by this review)

These were present in the working tree at the time of writing and have passing regression guards in `tools/tests/`:
- `MAZombiePerception::ReadFlashlightOn` checks `Rig->GetFlashlight()` (dark torch no longer doubles sight range / triggers beam spike).
- `GatherSurvivors` skips survivors with Health <= 0 (dead bodies no longer keep zombies Frenzied).
- `MAZombieAIController`/`MAZombieAngle...`: vertical attack-range check, vertical door band, sight trace budget, ring-slot clear on state exit, `LastStates` hysteresis map.
- `MAZombiePoolSubsystem`: deinit guards, actor mesh refresh when pool completes, invalid-actor-free counting, `Ensure`/actor-pool retry fix.
- `StreetAcousticsSubsystem`: dry-toggle LPF/volume restore path; `AcousticsJoin` now creates in all non-menu game worlds and adds procedural spatial foley.
- `AMAZombieAIController` native fallback for worlds without `/Game/Authored/AI/ST_ZombieBrain`.

## Coverage limits and integration needs

- **Assets/blueprints not inspected in engine:** the StateTree asset `/Game/Authored/AI/ST_ZombieBrain` was not found in `unreal/Content`; `Modes` placeholder path and current generated map were not opened. Blueprint-side bindings for special abilities, animations, voices and material assets are outside this scope.
- **Spatial audio not listened to:** findings come from source/UAudioComponent semantics and static contracts; no audio device output, concurrency/virtualization, loudness or mix verification was performed. The new procedural foley code added concurrently (`AcousticsJoin.cpp`) was reviewed only for obvious lifecycle issues and not exercised.
- **City checks are pure Python:** `build_street.py`, `place_barricades.py`, `setup_navmesh.py`, Unreal imports, navmesh bake and rendered city geometry were not executed. World-roll tests use seeds 1-3 for the defect repros; broader seed sweeps and all map edge/shape checks (`--check` seeds 1-3 and `quick_check`'s city checks) passed their own definitions, but those checks miss the defects above.
- **Intentional scope exclusions:** no security testing, no fuzzing of hostile save/network inputs, no editor/asset validation, no performance/GPU/FPS testing, no gameplay balance evaluation.

---

## Status update (P295, 2026-12-15)

Status column for the four Medium findings below (the review text above is left as written). Checked by the source-contract tests (`python -m unittest discover -s tools/tests -p "test_flash_*.py"`: OK, 2 expected failures left, none of them these four) and a `MakeAliveEditor` compile (Result: Succeeded). Not exercised in PIE.

| ID | Status | What changed |
|---|---|---|
| FLASH-04 | **Fixed (P283)**, verified in P295 | `RisePending` checks `if (!Acquired)` right after `AcquireZombie`: warns (throttled), `DueTimeSeconds = Now + 1.0`, returns false; gear stays on the corpse, `NextTurnedZombieIndex` is not consumed. `test_reanimation_retries_when_actor_pool_is_empty` passes. |
| FLASH-05 | **Fixed (P295)** | `UMAZombieRepresentationProcessor::DemoteAllActors` (new) calls `DemoteEntity` on every link: the live actor state is read back into the entity, then the actor is returned and released. `DespawnZombiesNow` (DevSpace.cpp) runs it first and parks only the actors with no link. No link is left pointing at a parked actor, so the entity keeps its position, health, wounds and anger. |
| FLASH-06 | **Fixed (P295)** | `CheckMeshPoolDone` settles on every finished base job: `FillFallbackMeshes` (new) gives each failed variant another variant's body (same sex first), `bMeshPoolReady` becomes true, and the sever prewarm, the actor refresh and `OnMeshPoolReady` all run (a failed variant is marked `bMeshFallback` and skipped for cut builds; `GetSeveredVariantMesh` returns its uncut body). The placeholder path got the same treatment. `ApplyVariantMesh` clears the body when the pool is settled and no mesh exists at all (never on a dedicated server), so no stale body stays on a reused actor. If no variant builds, an Error is logged. |
| FLASH-12 | **Fixed (P295)** | `FMAZombieAngerFragment::bHasStimulus` (new): every writer of `LastStimulusLocation` (anger processor, horde director x3, shriek ability, movement self-test spawn, reinforcement spawn) sets it; forgetting clears it. `AIController` snapshot, the movement processor and the anger self-test read the flag instead of `IsZero()`/`IsNearlyZero()`. A noise at the world origin is now a real stimulus. |

