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
> 2026-12-22 · #195

Measured, each alone against the unchanged game before and after it; noise 0.4 – 1.0 ms.

### Details

| # | Fix | Saves | Quality lost | Where |
|---|---|---|---|---|
| 1 | Physics tree: `p.Chaos.AccelerationStructureCacheOverlappingLeaves 0`, or `p.Chaos.AccelerationStructureUseDynamicTree 0` | the wait for physics 9.1 → 4.1 or 4.9 ms; the frame only 0.6 – 0.8 ms, inside the noise | none seen; touching many bodies at once may cost more | `DefaultEngine.ini`, `[SystemSettings]` |
| 1b | One physics step a frame: `bSubstepping=False` | the wait 9.1 → 5.9 ms; the frame 1.2 ms, inside the noise | ragdolls less steady at low frame rates | `DefaultEngine.ini:63` |
| 2 | No stray groups far away (tested with `MA.NPC.Groups 0`) | the frame about 2.5 ms, and the 0.53 s freeze | none, if they appear when the player comes near | `MANPCGroupSubsystem.cpp:304` |
| 3 | `r.InstanceCulling.OcclusionCull 1` | card: street 4.2, overview 1.1, farm 7.8, supermarket 1.8 ms | none in stills; not checked in motion (it uses the last frame, so things may pop in for one frame) | `Speed.cpp:21` |
| 4 | Light Lumen: `sg.GlobalIlluminationQuality 1` (best look) | card: street 7.6, overview 4.9, farm 3.7, supermarket 8.3 ms; 370 – 420 MB | none seen | `Options.cpp:1209` |
| 5 | Old shadows instead of virtual ones (best look) | 2.5 – 6 ms of frame, 600 MB | shaded walls a little lighter | `Options.cpp:1209` |
| 6 | Clouds: `r.VolumetricCloud.DistanceToSampleMaxCount 45`; `r.AmbientOcclusionMaxQuality 20` | card: 1.8 ms | none seen | `Speed.cpp:21` |

Not worth it: DLSS below "Performance" (it costs 2.7 – 3.2 ms itself; "Quality" and "Balanced" are slower than now), TSR (+3.5 ms), shorter view distance (0 ms), grass, hair, decals, mesh detail (0 ms). Cutting distant buildings saves 3.3 ms but removes the skyline.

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
> 2026-12-23 · #200

Two builds can only be compared in the same city, one right after the other: the laptop's speed changes with heat and from day to day.

### Details

**Speed**, the same street in Valanstead (seed 2611), start look, measured the same evening (editor build). The laptop's card changes its clock with heat, so the card's work is also given as time × clock:

| | Frame | Card's work | Triangles in view | Video memory |
|---|---:|---:|---:|---:|
| Old city, 2,011 buildings | 18.7 ms | 22.2 M cycles | 490,000 | 2,642 MB |
| New placement, still the old models, 1,437 buildings | 19.4 ms | 23.0 M cycles | 708,000 | 2,675 MB |
| Now, 1,996 buildings | 17.5 ms | 18.7 M cycles | 588,000 | 2,934 MB |

New Game gives control after 28 – 34 s instead of 45 – 61 s (editor build, three seeds).

### Open

- The packaged game's street check cannot tell whether the game got slower. It starts a new game without a seed, so every package is timed in another random city with other people: 18.8 ms, 24.5 ms and 28.9 ms are three different streets. (The building counts once noted beside them are of the walk check, which is always city 2611.) It needs a fixed seed in `tools\unreal.ps1`.
- The laptop's processor slows down under load on some days, and then every build is slow. The same editor build, city and view took 17.5 ms on 12-23 at 02:53 and 35.3 ms at 12:42: the card did its part as fast as before, the processor took twice as long. Time a build only together with a control run of a known one.
- The packaged game in city 2611 has not been timed at the processor's full speed since the new buildings. On 12-23, slowed: 29.8 ms with a quiet street, 42.6 ms in play (before the new buildings, not slowed: 17.8 and 23.5 ms). The editor build was no faster in that hour. Video memory went from 2,457 to 2,692 MB.
