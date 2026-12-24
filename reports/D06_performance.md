# D06 · Quality & Performance

## S01 · Frame Time
> 2026-12-22 · #195

**In normal play the processor is the limit, at about 41 FPS with the start look. The changes below reached about 49 FPS together; 60 FPS (16.7 ms) in play needs the code changes at the end.** In a quiet view the graphics card is the limit. There the set brings the card under 16.7 ms even at full resolution, except on the farm and, with the best look, the overview.

### Details

Installed build of 12-21 15:44, 1920 x 1080, city 2611, noon, plugged in, Balanced power plan. "Start look" is the lighting a new player gets (no Lumen, drawn at 73 % and scaled up); "best" is Lumen with virtual shadows at the same 73 %.

| Quiet view, no zombies | Start look: frame / graphics card | Best: frame / graphics card |
|---|---|---|
| Street | 16.4 – 18.6 / 15.9 – 16.6 ms | 28.4 – 31.9 / 27.0 – 28.7 ms |
| Overview | 14.2 – 15.9 / 13.1 – 13.5 ms | 24.7 – 27.1 / 21.8 – 23.1 ms |
| Farm | 24.3 – 25.4 / 24.0 – 24.9 ms | 32.0 – 32.7 / 30.9 – 31.8 ms |
| Supermarket | 15.6 – 17.6 / 11.4 – 11.5 ms | 24.2 – 26.8 / 20.0 – 21.6 ms |
| **Street in normal play** (zombies, survivor groups) | **23.5 – 25.9** / 15.7 – 16.2 ms, game code 22.8 – 25.3 | not measured |

The laptop slows down as it heats up (the same quiet street went from 7.9 to 13.1 ms of game code in one session), and other jobs kept the processor full during the play sessions. Compare only runs made next to each other.

## S02 · Where the Time Goes
> 2026-12-22 · #195

In play the processor is the limit: physics upkeep and characters take most of it. In a quiet view it is the card, with surfaces and clouds.

### Details

| Side | Cost | Cause |
|---|---|---|
| Physics (game waits for it) | 8 – 13 ms in play | About 7 ms is upkeep of the physics search tree. All 321,800 bodies of the city are marked movable (231,505 are furniture), so they sit in the tree that is copied again and again: `MACityGameplay.cpp:149`, `MACityRuntimeParts.cpp:52`. Over 16.7 ms a frame does it twice (`bSubstepping`) |
| Characters | 9 – 14 ms in play | Ticks 4.4 – 7, movement 3 – 4, animation 2.4 – 3.5. The stray survivor groups stand far away and run in full: about 2.5 ms |
| Surfaces and depth pass | 5.5 ms street, 10 ms farm | Repeated meshes hidden behind buildings are drawn anyway |
| Clouds | 2.1 ms street, 4.3 ms farm | Sampled more finely than the picture shows |
| Lumen, best look | 5 – 8 ms | Full quality; the light version looks the same here |
| Virtual shadows, best look | 0.7 – 1.7 ms card, 3 – 6 ms processor, 600 MB | Drawing calls and page upkeep |
| Nanite on buildings | 0.6 – 0.8 ms, 460 MB; best look 3 ms of processor | It saved nothing in either look: off since P370 (12-23), with two lighter far versions instead |

## S03 · What to Fix First
> 2026-12-24 · #231

The best look keeps virtual shadows. With the old shadows the windows on the right and the crossing behind the pickup get brighter. Both pictures use the same camera at noon with Lumen quality 1.

![Virtual shadows on the crossing and shop windows](pictures/street_shadows_virtual.jpg)

![Old shadows on the same crossing and windows](pictures/street_shadows_old.jpg)

### Details

The estimates below come from testing one switch at a time against the unchanged game before and after it. Variation between controls was 0.4 to 1.0 ms. The pictures use the staged build with the facade material fallback, so they show the shadow difference before the next cook.

| # | Fix | Saves | Quality lost | Where |
|---|---|---|---|---|
| 1 | Physics tree: `p.Chaos.AccelerationStructureCacheOverlappingLeaves 0`, or `p.Chaos.AccelerationStructureUseDynamicTree 0` | the wait for physics 9.1 → 4.1 or 4.9 ms; the frame only 0.6 – 0.8 ms, inside the noise | none seen; touching many bodies at once may cost more | `DefaultEngine.ini`, `[SystemSettings]` |
| 1b | One physics step a frame: `bSubstepping=False` | the wait 9.1 → 5.9 ms; the frame 1.2 ms, inside the noise | ragdolls less steady at low frame rates | `DefaultEngine.ini:63` |
| 2 | No stray groups far away (tested with `MA.NPC.Groups 0`) | the frame about 2.5 ms, and the 0.53 s freeze | none, if they appear when the player comes near | `MANPCGroupSubsystem.cpp` |
| 3 | `r.InstanceCulling.OcclusionCull 1` | card: street 4.2, overview 1.1, farm 7.8, supermarket 1.8 ms | none in stills; not checked in motion (it uses the last frame, so things may pop in for one frame) | `Speed.cpp:21` |
| 4 | Light Lumen: `sg.GlobalIlluminationQuality 1` (best look) | card: street 7.6, overview 4.9, farm 3.7, supermarket 8.3 ms; 370 – 420 MB | none seen | `Options.cpp` |
| 5 | Old shadows instead of virtual ones (best look) | 2.5 – 6 ms of frame, 600 MB | brighter windows, road and shaded walls | `Options.cpp` |
| 6 | Clouds: `r.VolumetricCloud.DistanceToSampleMaxCount 45`; `r.AmbientOcclusionMaxQuality 20` | card: 1.8 ms | none seen | `Speed.cpp:21` |

DLSS Quality and Balanced, TSR, shorter view distance, grass, hair, decals and lower mesh detail gave no useful saving. Cutting distant buildings saves 3.3 ms but removes the skyline.

### Open

- Check each change against the current game and a repeat control. Look for unsteady bodies with several ragdolls and missing objects while turning the camera.
- Keep the stray groups available as the player approaches. Disabling them was a measurement only.

## S04 · The Fixes Together
> 2026-12-22 · #195

Rows 3 and 6 for the start look, rows 3 to 6 plus `sg.ReflectionQuality 2` for the best look, measured together. The card then has room for full resolution instead of 73 %.

![Street: the best look today and with the set at full resolution](pictures/performance_street_best.jpg)

![Farm: the start look today and with the set at full resolution](pictures/performance_farm.jpg)

### Details

| Quiet view | Start look, card | same at 100 % | Best look, card | same at 100 % | Best look, frame |
|---|---|---|---|---|---|
| Street | 15.8 → **10.4** ms | 13.6 | 28.4 → **12.0** ms | 15.3 | 21.8 |
| Overview | 13.3 → **11.6** ms | 16.1 | 22.2 → **12.9** ms | 18.4 | 19.8 |
| Farm | 24.4 → **14.4** ms | 20.3 | 31.3 → **15.1** ms | 20.3 | 22.5 |
| Supermarket | 11.5 → **9.3** ms | 11.9 | 20.8 → **10.3** ms | 13.0 | 20.4 |

**In normal play, street, start look** (`UseDynamicTree 0`, 1b, 2, 3 and 6 together): 24.1 → **20.2 ms, 41 → 49 FPS**; game code 23.5 → 17.2 ms, card 16.1 → 10.6 ms (13.9 ms at full resolution). The render thread then limits, at 20 ms. Fights differ between sessions, so trust this to about 2 ms. The best look with virtual shadows and all of this ran at 25 – 28 ms; old shadows were not tried in play.

## S05 · Fixes That Need Code
> 2026-12-22 · #195

Read from the function times, not measured; do not add them up.

### Details

| Change | Files | Expected | Risk |
|---|---|---|---|
| City parts `Static` instead of `Movable`, set before they are registered; furniture bodies only near the player | `MACityGameplay.cpp:149`, `MACityRuntimeParts.cpp:52` | about the 4 – 5 ms of physics wait of row 1, and seconds of loading | a static part cannot be moved or change its mesh later |
| Far zombies and survivors skip physics bones (`SkipAllBones`) | `MAZombieCharacter.cpp:1800`, `MASurvivorCharacter.cpp:410` | 1 – 2 ms | shots at far bodies need the refresh that `EnsureFreshBonesForTrace` already does |
| Pathfinding asked for asynchronously | `MAZombieMovementProcessor.cpp:453`, the zombie AI's path calls | about 1 ms, and no 10 – 36 ms peaks | paths arrive a frame later |

## S06 · Hitches & Loading
> 2026-12-22 · #195

One freeze of about half a second after a new game starts, short pathfinding peaks, and 31 – 45 s from New Game to control.

### Details

| What | Cost | Fix |
|---|---|---|
| Stray groups placed 15 – 20 s after control | one freeze of about 0.53 s | `MANPCGroupSubsystem.cpp:304`: one survivor per frame, or behind the loading screen |
| Pathfinding peaks | 10 – 36 ms | asynchronous paths |
| New Game to control | 31 – 45 s | navigation geometry 9 s, city actors 9 s, physics bodies 5 s, physics tree 4.5 s of game code: fewer bodies help all of them |

Video memory: 2.4 – 2.6 GB in the start look, 3.6 – 3.8 GB in the best one, of 6 GB; the installed game never reported "Video memory has been exhausted".

New Game crashed once in about 25 sessions (city 61485276) in `FRollCity::Arch`: a building type that was no longer in the list, because a refused swap removed the entry of a type still in use. The code that swapped types is gone (P370), and 200 cities in a row were generated without a crash.

## S07 · Timing a Build
> 2026-12-24 · #231

The package street check and play profiler use group 7 in Valanstead, city 2611. The package script warns when the timer catches the loading screen or loading times out. There is no reliable fight comparison for this build yet.

![The fixed street in Valanstead after loading, with the start look](pictures/performance_control.jpg)

### Details

| Check | Result |
|---|---|
| Staged game, 1920 x 1080 | The dice log confirms both seeds. The city has 2,023 buildings. |
| Street timer | The loading screen was still visible with 3,484 graphics pipelines pending. Discard this sample. |
| Play | Loading timed out with 3,288 pipelines pending. Two captures recorded 102 and 220 frames in equal windows. Neither supplies a stable control. |
| Frame statistics | The profiler reports the mean and the mean of the slowest 1% of frames, rounding the frame count up. It keeps the median and 95th percentile too. |
| Building materials | T_FacadeNoise and T_FacadePattern are back under CityLib/Textures. A fresh editor session resolved all five texture inputs on M_Building and both on M_Glass. The importer checks for missing files before reusing materials and checks each texture save. |

### Open

- On the next package check that M_Building and M_Glass compile and load without an uncooked shader map, missing texture or default material warning. Inspect the walls and windows in the same street.
- With shader work complete and the installed game, Blender and other editor sessions closed, time each change between two runs of the previous build. Report average and slowest 1% frame times. A gain smaller than the control difference is inconclusive.
- The switches and code changes still need in-game verification, including distant hits, doors, cars, gaits, companions and save/load.
