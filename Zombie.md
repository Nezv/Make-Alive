# Zombie

Each worker keeps its own `##` section. Re-read this file before writing, and edit only your own section.

## Dismemberment & Gore

Owner: P047 Wave Two (Thread #177, Worker 20). Status: **working in game** (12-20, run3). The plan written before coding is kept below the results.

### Result (12-20): working in game

Checked in the game (`-game` on `/Game/Maps/Street`, editor build, offscreen) by `MADismemberTest`. Run: `work/gated/dismember/run3/` (`sheet.png`, a GIF per hit, `game.log`). Not checked in the packaged game.

| Hit | Result in game (run3) |
|---|---|
| `upperarm_l` 60 | Arm cut mid upper arm, jagged body stump, the piece ragdolls to the ground (17 cm up at 339 cm/s, then at rest 20 cm up), blood spray |
| `upperarm_r` 60 (same zombie) | Second arm cut, 2 stumps. The zombie dies of health (100 HP) and ragdolls |
| `thigh_l` 70 (fresh zombie) | Leg cut, `crawler=1` (the existing `SeverLimb` → `BeginLegFall` → `ApplyPosture` → `OnBecameCrawler`), still alive, the leg piece lands (15 cm up) |
| `head` 95 (fresh zombie) | Head pop: `HeadLoss=Exploded`, head hidden, 46 droplets and 9 chunks (73 particles), neck stump, dead and ragdolled |
| `neck_01` 45 | Decapitation: `HeadLoss=Decapitated`, the head flies as a piece at 828 cm/s and lands |
| `head` 18 × 7 (a shotgun volley) | The first pellets kill, the rest pop the head within `HeadPopAfterDeathSeconds` (`HeadLoss=Exploded`) |
| `head` 28 (a pistol) | Dead, the head stays on |
| 25 s later | `pieces=0 particles=0`: everything despawned |

### What was built

- **`UMAZombieDismemberComponent`** (`Zombies/Body/MAZombieDismemberComponent.h/.cpp`), created in the zombie's constructor:
  - Cuts mid upper arm, mid thigh and mid neck (cut bone → child joint → end → tip capsule chain, radii measured in Blender, `rig.json`).
  - On the first cut it swaps the body's materials for `M_WalkerCut`/`M_BootsCut` dynamic instances and feeds them the cut planes (`Cut0A..Cut4D`, `Jag`). It hides the child bone, attaches the body-side stump (`SK_GoreStump_*`, leader pose) and throws the piece.
  - It turns off the cut-off part's physics bodies (responses ignored, mass ×0.02) and re-applies that after the ragdoll starts or unfreezes (`OnDied`, `MARagdollComponent::OnFrozen`), so the hidden limb does not tug the ragdoll.
  - The head loss (`None/Decapitated/Exploded`) is replicated. `ResetAll` restores everything for the pool.
  - Events: `OnLimbCut(Limb, CutBone, Impulse)` and `OnHeadDestroyed(Impulse)`. The character's own `OnLimbSevered` and `OnBecameCrawler` still fire.
- **`UMADismemberFxSubsystem`** (`Zombies/Body/MADismemberFxSubsystem.h/.cpp`), one per world:
  - The severed pieces (`AMADismemberPieceActor`): `SK_GorePiece_*` on the zombie's skeleton and physics asset. The chain bodies are teleported to the body's bone transforms of the moment (no T-pose, no snap back), then simulate with the bullet impulse.
  - Blood droplets and gore chunks are 4 instanced static meshes per world (one drop, three chunks) with simple ballistic motion over one ground trace. The blood decals on the ground come from the existing `UMAGoreSubsystem`, unchanged.
- **`MAZombieDamageComponent`**:
  - The head's threshold kills (`bHeadshotKillsAtThreshold`). Only a pop (raw ≥ `HeadPopSingleHitDamage` 70, or accumulated raw ≥ `HeadPopAccumulatedDamage` 90) removes the head. Hits within `HeadPopAfterDeathSeconds` of the kill still count toward the pop.
  - `neck_01` has its own meter (the head's threshold × `NeckSeverThresholdScale`): it decapitates.
  - Melee past the head threshold decapitates.
- **Assets** in `/Game/Authored/Characters/SlowWalker/Gore/`:
  - `M_WalkerCut`, `M_BootsCut` (masked, two-sided, a Custom HLSL clip on the pre-skinned position, a blood-dark rim and dark flesh behind) and `M_GoreFlesh` (vertex colour).
  - `SK_GorePiece_{ArmL,ArmR,LegL,LegR,Neck}` and `SK_GoreStump_*`: an irregular, jagged black-red cap with a pale bone core.
  - `SM_GoreChunk_0..2` and `SM_GoreDrop`.
- **Physics asset:** unchanged. There are no lowerarm bodies: forearm hits count on `upperarm` (the existing zone map), so none were needed.

### Tuning values

| Value | Where | Default |
|---|---|---|
| Limb thresholds (head, L/R arm, L/R leg) | `UMAZombieArchetypeData::LimbSeverDamageThresholds` (unchanged) | Shambler `[40,45,45,55,55]` |
| `HeadPopSingleHitDamage` / `HeadPopAccumulatedDamage` | damage component | 70 / 90 (raw) |
| `bHeadshotKillsAtThreshold` | damage component | true |
| `HeadPopAfterDeathSeconds` | damage component | 0.15 s |
| `NeckSeverThresholdScale` | damage component | 1 (0 = no neck meter) |
| `CutJaggednessCm` | dismember component | 1.6 |
| `SeverDroplets` / `HeadPopDroplets` / `HeadPopChunks` | dismember component | 18 / 46 / 9 |
| `bEnabled` | dismember component | true (false = the old whole-limb fallback) |
| `MaxPieces`, `PieceLifeSeconds`, `PieceSleepSeconds` | FX subsystem | 10 (oldest recycled), 25 s, 7 s (then put to sleep) |
| `MaxDrops`, `MaxChunks` | FX subsystem | 384, 72 (hard caps) |
| Capsule radii (cut, next, end; cm) | `MAZombieDismemberComponent.cpp` `MakeCut` | neck 18/17.6/15.7, arm L 8.6/6.9/12, arm R 12.4/10.3/12.8, leg L 12/12.2/10.7, leg R 12.4/12.2/9.7 |

### Hook in `MAZombieCharacter.cpp` (minimal, no animation code)

- One include and `CreateDefaultSubobject<UMAZombieDismemberComponent>(TEXT("Dismember"))` in the constructor.
- In `ApplySeveredLimbs`: the component's `ApplySevered(...)` goes first. When it handled the cut, the old `SpawnFlyingLimb`, `UpdateCutMesh` and whole-limb `HideBits` are skipped. The crawler transition and the `OnLimbSevered` broadcast are unchanged.

### Files and tools

- C++: `Zombies/Body/MAZombieDismemberComponent.*`, `MADismemberFxSubsystem.*`, `MADismemberTest.*` (not shipped), `MAZombieDamageComponent.*`, and the hook above.
- `tools/P047_Dismember_WaveTwo/`:
  - `measure_rig.py`, `measure_detail.py`: the radii, read-only, in Blender.
  - `bake_gore.py`: the pieces, stumps and chunks, in Blender, into `work/gated/dismember/bake`.
  - `gore_ue.py`: import and materials, as a commandlet; its log is `work/gated/dismember/gore_ue.log`.
  - `run_test.py`: the in-game check.
- The test: `python tools/P047_Dismember_WaveTwo/run_test.py --out work/gated/dismember/<run>`. It runs `-game -MADismemberTest=<dir>` through the Unreal slot, waits for the gore shaders (about 3 s warm, about 23 s cold), shoots each case on its own zombie, and writes the pictures, GIFs and `sheet.png`.

### Known issues

- The arm piece is one rigid body from the upper arm to the hand (no lowerarm body). It falls and lands, but the elbow does not bend.
- On a client, the head's look can race the `HeadLoss` replication for a frame. The re-dimming of ragdoll bodies runs on the authority only (`OnDied` is authority-only).
- The wound material instances on the old materials are orphaned after the swap to the cut materials, so wound decals on a cut zombie are lost.
- By design, a pistol headshot kills but no longer removes the head.
- A re-import of `SK_SlowWalker` with `create_physics_asset=True` would rebuild its physics asset. Pieces and stumps would then need a re-import (`gore_ue.py`).
- The leg stump's cap is hard to see under the trouser edge (`03_E_legL_stump.png`). The cut material's rim carries most of the look there.
- Test only: the offscreen test runs at about 3 fps, and one stump close-up (`02_A_armR_stump`) was framed inside the dead body (a black frame).
- Not checked in the packaged game, and not checked over the network.
- UnrealEditor PID 31276 (another session) was running throughout. It did not lock the binaries: every compile succeeded.

### Before P047 (checked in the code, 12-20)

- **One zombie mesh:** `/Game/Authored/Characters/SlowWalker/SK_SlowWalker`. The pool puts it on every variant as a placeholder (`Game/Modes.cpp:555`).
  - It has 53 bones: root, pelvis, spine_01-03, neck_01, head, clavicle, upperarm, **lowerarm** (the bone exists), hand, five fingers × 3, thigh, calf, foot, ball. There are no twist bones and no sockets.
  - Its physics asset `SK_SlowWalker_PhysicsAsset` has bodies on pelvis, spine_01-03, neck_01, head, clavicle, upperarm, hand, thigh, calf and foot. There are none on lowerarm.
  - The bind pose is a hunched zombie, not a T-pose: the right arm hangs near the torso.
- **Damage → sever:** `Zombies/Body/MAZombieDamageComponent.cpp`.
  - Lines 377-381: an unarmoured bullet to the head sets `bPopHead` when the hit's raw damage is ≥ `HeadPopSingleHitDamage` (70), or the head's accumulated raw damage is ≥ `HeadPopAccumulatedDamage` (90).
  - Lines 430-440: each limb zone adds the hit's *final* damage. Once it reaches `UMAZombieArchetypeData::LimbSeverDamageThresholds` (`Data/MAZombieData.h:96`; Shambler `[40,45,45,55,55]` for head, L/R arm, L/R leg), it calls `AMAZombieCharacter::SeverLimb`.
  - The head zone uses the same rule. So any pistol headshot (28 × 3 = 84 ≥ 40) "severs" the head.
- **Sever → visuals:** `Zombies/Body/MAZombieCharacter.cpp`.
  - `SeverLimb` (1489-1514) sets the replicated `SeveredLimbsMask`. A head kills, and a leg starts `BeginLegFall`.
  - `ApplySeveredLimbs` (1104-1189) runs on every machine. It hides the **whole limb from the shoulder or hip** (`HideBoneByName(upperarm/thigh/head, PBO_None)`). Hidden vertices collapse to the parent bone.
  - It spawns `AMASeveredLimbActor` through `SpawnFlyingLimb` (1018-1090). That actor is an **engine cylinder or sphere**, because no authored pieces exist.
  - `ApplyStumps` (955-1016) attaches static meshes from `StumpMeshesFemale/Male`, which are **empty**.
  - A lost leg sets `bIsCrawler` (`ApplyPosture`) and broadcasts `OnBecameCrawler`.
- **Gore FX:** `UMAGoreSubsystem` (`Zombies/Body/MAGoreSubsystem.h`) pools emitters and decals, but its Niagara soft pointers are **empty**, so no blood plays. The project has no Niagara system of its own.
- **Result in game today:** a shot limb vanishes whole, a grey cylinder flies off, and there is no stump and no blood.

### Approach

1. **Cut at fixed cross-sections** instead of hiding the whole limb:
   - Cuts are mid upper arm (`upperarm_l/r`), mid thigh (`thigh_l/r`) and mid neck (`neck_01`).
   - Each cut plane passes through the midpoint of the cut bone and its child joint, with the normal along the bone. It is computed at runtime from the reference skeleton, so it matches any mesh on this skeleton.
2. **Body side (the zombie keeps walking with a stump):**
   - Each material slot is swapped for a masked, two-sided "cut" copy of its material (`M_WalkerCut`, `M_BootsCut`).
   - The copy discards pixels whose **pre-skinned (bind-pose) position** lies beyond the plane and inside the limb's capsule chain (cut → next joint → end → tip). A little 3D noise on the plane distance makes the edge jagged and not straight. Back faces seen through the hole are dark flesh.
   - Capsule radii were measured against the skin weights in Blender (`tools/P047_Dismember_WaveTwo/measure_rig.py` → `work/gated/dismember/rig.json`).
   - The child bone (lowerarm, calf, head) is hidden as well, so the cut-off part's vertices collapse and cost nothing.
   - Only maimed zombies pay for the masked material. Intact ones keep the opaque material.
3. **Stump caps:**
   - Small skeletal meshes on the same skeleton, skinned 100 % to the cut bone. They are baked in Blender from the real cross-section of the mesh at the cut plane, with a jagged, bulged, irregular cap. Vertex colours give black-red flesh and a pale bone core.
   - Body-side caps follow the body via leader pose, so they move with the animation and the ragdoll at no extra animation cost.
   - The severed piece carries its own cap.
4. **Severed piece:**
   - A per-limb skeletal mesh is baked from the same mesh (only the limb's vertices beyond the cut, plus its cap), on the same skeleton and the same physics asset.
   - It spawns at the body's transform. Its chain bodies are teleported to the body's current bone transforms (it keeps the pose of the moment and never shows a T-pose). The cut joint's constraint is broken, and the chain simulates with the bullet impulse.
   - The other bodies have no collision, and the piece has no vertices on them.
   - Pooled with a cap on the number alive (oldest recycled), despawned after N seconds.
5. **Head:**
   - **HeadPop** (raw single hit ≥ 70 or accumulated raw ≥ 90): the head explodes. The head bone is hidden, the cut material removes the upper neck, a neck stump cap goes on, pooled chunks and a blood burst are thrown, the zombie dies and ragdolls, and `OnHeadDestroyed` fires.
   - A **neck cut** (accumulated damage on `neck_01`, or a melee blow to the head past the threshold) decapitates: the head flies off as a piece.
   - A **headshot** that passes the head threshold without a pop still kills, but no longer removes the head.
6. **Blood:** a cheap pooled spray of instanced droplets and chunks (one instanced mesh per world, simple ballistic motion with a ground plane from one trace, hard cap on live particles). No Niagara authoring is needed, and it is the same everywhere in the horde.
7. **Events:**
   - `UMAZombieDismemberComponent::OnLimbCut(Limb, CutBone, Impulse)` and `OnHeadDestroyed(Impulse)`.
   - The character's existing `OnLimbSevered` and `OnBecameCrawler` keep firing. A severed leg still goes through `SeverLimb` → `BeginLegFall` → `ApplyPosture` → `OnBecameCrawler`.
8. **Hook in `MAZombieCharacter.cpp` (minimal, outside the animation path):**
   - `ApplySeveredLimbs` asks the dismember component first.
   - When the component cuts the mesh, the old whole-limb hide, stumps and cylinder limb are skipped. For meshes it cannot cut (no cut material), they stay as the fallback.

### Risks (from the plan)

- `SK_SlowWalker.uasset` belongs to P324. It is not edited: pieces, stumps and cut materials are separate assets. A re-import with `create_physics_asset=True` would rebuild the physics asset, so any change to it is made by a re-runnable script.
- The masked, two-sided material costs more than the opaque one (no early-Z). It is only on maimed zombies.
- Capsule radii are a compromise where the right hand hangs next to the torso. A few torso pixels can be cut, or a few finger pixels kept. Radii come from the measured table.
- Vertices with mixed weights near a hidden child bone can stretch. The cut material hides them.
- Another worker is editing `MAZombieCharacter.cpp` (the crawler clips in Tick). The hook stays in `ApplySeveredLimbs` only.
- UnrealEditor PID 31276 (another session) may lock the editor binaries during compile.

## AI & Archetypes

Owner: P063 · Thread #180 (Worker 24). Updated 12-20 06:57 after the in-game check. Nothing is committed: the contract line is in `CONTRACTS.md`.

### Status per task

| Task | Status | Evidence |
|---|---|---|
| 1. Seed the six `DA_Zombie_*` | **Done, seen in game** | Headless commandlet run → `ZOMBIE DATA 6 archetypes in /Game/Authored/Data/Zombies` (`work/gated/P063/seed.log`). A second run gave the same result (`seed2.log`). A read-back of all six from disk matches the table below (`readback.log`). The game logged `DATA loaded: ... 6 zombie archetypes ...` (verify run `work/gated/verify/12-20_034516_67532/game.log`; before seeding it said `0`) |
| 2. AI brain | **Native brain chosen and hardened** | Warning → one `Log` line (`MAZombieAIController.cpp:136`, seen in the game log). Re-path after a failed or aborted move in Investigating (`:563`) and Pursuing (`:631`). Include at `:14` |
| 3. Horde mix | **Fixed** | Runtime walkers now roll the street mix instead of all Shamblers (`MAHordeDirectorSubsystem.cpp:573`). Reinforcements in the runtime city use the Town row, not the deleted street's district anchors (`:1104`). Game log: `CITY WALKERS seeded 18 ...`, 63 tracked over the four teleports, 0 director warnings or errors |
| 3b. Bushes | **Not done**: no bush exists to register | Details under the horde section |
| 4. Compile | **Passes** | `Build.bat MakeAliveEditor Win64 Development -WaitMutex -NoUBA -NoHotReloadFromIDE` → compiled `MAZombieAIController.cpp` and `MAHordeDirectorSubsystem.cpp`, linked `UnrealEditor-MakeAlive.dll`, `Result: Succeeded` |

`python tools\verify.py` (headless): 6 of 6 pictures, 0 error lines in `game.log`. `3_street.png` shows the runtime walkers on the street with different hunches. Editor PID 31276 (the `live.py` headless editor, `NOT ready/alive`) was left running. The Unreal slot was free, so `turn.py --ue --wait-only` never asked it to stop.

### 1. Seeding the archetypes (headless)

`seed_zombie_data.py` loads an asset if it exists and creates it otherwise, then sets every field and saves. Running it again changes nothing. The command is also in its docstring (`seed_zombie_data.py:4-12`):

```powershell
python tools\night\turn.py --ue --wait-only -- "C:\Program Files\Epic Games\UE_5.8\Engine\Binaries\Win64\UnrealEditor-Cmd.exe" "C:\Users\Nez\Desktop\GitHub\Make Alive\unreal\MakeAlive.uproject" -run=pythonscript "-script=C:/Users/Nez/Desktop/GitHub/Make Alive/tools/P035_ZombieLook_WaveOne/zombies/seed_zombie_data.py" -unattended -nosplash -nopause -NoSound
```

- The folder is `/Game/Authored/Data/Zombies` (`seed_zombie_data.py:21`). That is the path the registry (`Data/MADataRegistry.cpp:152`) and the asset manager (`Config/DefaultGame.ini:76`, `AlwaysCook`) scan. The brief's `/Game/Authored/Zombies/Data/` would still give `0`.
- The six new `.uasset` files are in `unreal/Content/Authored/Data/Zombies/`.
- What Nez plays needs a `-Package` to include them. This run did not package.

### Archetypes (`seed_zombie_data.py:57-94`, read back from the saved assets)

Speeds are in cm/s. Damage is on the survivor's 100-point scale. Limb thresholds are in the order Head, L arm, R arm, L leg, R leg. Occupation weights are in the order Civ/Off/Work/Sec/Med.

| Asset | HP | Head x | Limb sever | Poise | Walk/Chase | Hearing | Anger gain / half-life | Bite/Claw/Infect | Armour | Gaunt/Hunch | Pre-severed | Occupation weights |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `DA_Zombie_Shambler` | 100 | 3.0 | 40/45/45/55/55 | 25 | 90/150 | 1.0 | 1.0 / 14 s | 15/10/10 | – | 0.7/25° | 0.08 | 5/2/2/1/1 |
| `DA_Zombie_FreshRunner` | 70 | 3.0 | 30/35/35/40/40 | 18 | 130/**480** | 1.4 | 1.5 / 8 s | 18/12/12 | – | 0.25/12° | 0 | 5/2/2/1/1 |
| `DA_Zombie_Crawler` | 60 | 2.5 | 30/30/30/20/20 | 15 | 45/110 | 0.8 | 0.8 / 16 s | 12/8/10 | – | 0.8/0° | **0.85** | 6/2/2/0.5/1 |
| `DA_Zombie_HeavyBloated` | **300** | 2.0 | 120/100/100/130/130 | 80 | 70/140 | 0.9 | 0.7 / 18 s | **30/22/18** | – | 0/15° | 0.02 | 6/0/3/0/1 |
| `DA_Zombie_ArmoredSecurity` | 180 | 1.5 | 90/80/80/90/90 | 60 | 85/220 | 1.1 | 1.0 / 12 s | 20/14/12 | helmet+vest (3) | 0.3/10° | 0.03 | 0/0/0/1/0 |
| `DA_Zombie_Screamer` | 65 | 3.0 | 30/30/30/35/35 | 15 | 100/200 | **2.0** | **1.8** / 10 s | 8/6/8 | – | 1.0/35° | 0.05 | 4/3/1/0/2 |

Where the data is read: speeds in `MAZombieCharacter.cpp:568-569`, Mass parameters in `MAZombieMassTrait.cpp:19`, spawn armour in `MAHordeDirectorSubsystem.cpp:490`. Before seeding, every class used the `MAZombieData.h` defaults (100 HP, 90/180).

**How to tune:** edit `ARCHETYPES` in the script and re-run the command above. Don't edit the assets by hand: the next seed overwrites them.

### 2. AI brain: native, not `ST_ZombieBrain`

**Why native:**
- UE 5.8 has no Python authoring API for StateTree editor data (`build_zombie_statetree.py:5-10`). Building the tree would mean manual GUI work in an editor that isn't answering.
- A half-built tree would freeze every zombie: a running tree switches the native brain off (`MAZombieAIController.cpp:419-426`).
- The native brain already runs the same states from the same anger snapshot (`:409-700`), and it compiles today.

**States and transitions.** The anger state comes from P056: Suspicious at 15, Hunting at 45, Frenzied at 80, with 2 points of hysteresis (`MAZombieAngerProcessor.cpp:38-42`).

| Root (anger) | Activities | Moves on when |
|---|---|---|
| Dormant (<15) | IdleTwitch (2-4 s) → Feeding (3-6 s) → Wandering (nav point ≤15 m, arrive within 80 cm or 25 s; a Mass pawn's slice is 10 s) → IdleTwitch | the anger rises |
| Suspicious (15-45) | Investigating (MoveTo the last stimulus, 150 cm acceptance; re-paths to a newer sound >150 cm away; **new:** re-asks every 0.5 s when the move ends short; 30 s cap) ↔ LookingAround (±70° sweep) | arrives, or loses the stimulus |
| Hunting/Frenzied (≥45) | Pursuing (ring slot, else the target, else the stimulus; re-paths every 0.5 s if the goal moved >120 cm; **new:** also when the path went idle more than 150 cm from the goal) → **Attacking** when the target is ≤155 cm flat and vertical (`OnTargetInAttackRange` every 1.1 s) → **BashingDoor** when a closed door within 120 cm stands between the zombie and its goal (`:900`) | Attack outranks the door. Back to Pursuing when the target leaves range or the door opens or breaks |

`SetChasing(true)` in Hunting and Frenzied switches the archetype from WalkSpeed to ChaseSpeed.

**Tuning:** the controller's `AttackRangeCm` 155, `AttackCooldownSeconds` 1.1, `DoorSearchRadiusCm` 300, `DoorBashReachCm` 120 and `SnapshotSearchIntervalSeconds` 0.25 (`MAZombieAIController.h:147-181`). Anger CVars: `MA.Zombie.AngerSuspicious|AngerHunting|AngerFrenzied|AngerHysteresis|HalfLife|SoundGain|SightGain|SightRange|SightFov`.

**Not done (optional):** a stuck guard (less than 30 cm moved in 3 s → re-path with jitter).

### 3. Horde director

**Heat and reinforcements:**
- Heat is kept on a 50 m grid and halves every 20 s (`MA.Zombie.HeatHalfLife`).
- At heat 3 (`MA.Zombie.HeatPull`), dormant zombies are pulled in at anger 30.
- At heat 6 (`MA.Zombie.HeatReinforce`, about 6 rifle shots), one Hunting reinforcement (anger 55) arrives every 1.5 s from 35-90 m away, out of camera view. A dormant zombie in that ring is woken first; otherwise a fresh one spawns.

**Caps:** `MA.Zombie.ActiveCap` 20 (0-128), 220 tracked in total, 160 runtime walkers at most 18 per area. Gun weights are at `MAHordeDirectorSubsystem.cpp:196-212`, and the mix table is at `:123-134` (in order: Shambler, Runner, Crawler, Bloated, Armored, Screamer).

**What changed:**
- Runtime walkers roll the MainStreet row: 70/18/6/3/0/3 (`:573`).
- Fresh reinforcements in the runtime city roll the Town row: 72/15/6/3/1/3 (`:1104`). The old fixed-street anchors (`:80-99`) still serve only a non-runtime map.
- Side effect: a given city seed now rolls different classes for its walkers than before.
- With Crawler `PreSeveredSpawnChance` at 0.85, about 5% of walkers spawn legless.
- To change the mix, edit those rows.

**Bushes, not done:**
- Perception already has `SetBushStealth/ClearBushStealth`, which scales sight range by 0.30 (`MAZombiePerception.h:159-170`). Foliage only overlaps the `ZombieSight` channel and never blocks it.
- Nothing calls the hook: there is no bush component or bush actor in the code.
- Needed, outside this item: a `UMABushStealthComponent` (an overlap volume → `SetBushStealth(Survivor, 0.30)` / `ClearBushStealth`), placed with the city kit's bushes (`tools/unreal/city_kit.py`, P325's area).

### Not verified

- **Mix:** which class each runtime walker rolled. There is no per-class log line; the picture only shows different hunches.
- **Re-path:** that it fires in play. No test drove a failed path.
- **Door bash and attack:** not re-exercised in this run. The code paths are unchanged.
- **Package:** no `-Package` was made, so Nez's installed game doesn't have the assets or code yet.

## Hit Reactions & Crawler

Owner: P321 W2 hit reactions · Thread #179 (Worker 21, sub). Status (12-20): **compiled and checked in the game** (editor build, `-game` on the Street map, `tools/P321_ZombieMotion_WaveTwo/hitreact_test.py`); not packaged, not committed.

### What it does

| Hit | What happens | Values (`AMAZombieCharacter`, category `MakeAlive|Zombie|HitReaction`) |
|---|---|---|
| **Leg** (leg not severed, standing) | Falls: a ragdoll knockdown with a short floor time, then the normal get-up clip. A lighter hit (or during the knockdown cooldown) buckles it instead: an arm-sized stagger + the slow. | `LegKnockdownMinDamage` 10 raw per 100 max HP · `LegKnockdownSeconds` 1.4 · `LegKnockdownImpulseScale` 1.5 · get-up `GetUpSeconds` 6.5, cooldown `KnockdownCooldownSeconds` 2.5 (unchanged) |
| **Leg severed** | #177's sever → `BeginLegFall` → crawler. `OnBecameCrawler` now arms the **Drop** clip directly, then Idle / Crawl. | — |
| **Chest / arm** | An inertia stagger backwards along the round's flat direction: a root-motion push (`FRootMotionSource_ConstantForce`, override, priority 50) whose speed scales with the raw damage, ending at a share of that speed so it stumbles on. P018's physics flinch plays on the same hit. Then a **movement slow**. | speed = clamp(raw x `StaggerSpeedPerDamage` 7 x (arm: `ArmStaggerScale` 0.6) x (vest: 0.5) x (crawler: 0.6), `StaggerMinSpeed` 100, `StaggerMaxSpeed` 420) cm/s for `StaggerSeconds` 0.22 s, exit speed x `StaggerCarryShare` 0.4; a second push while reeling adds 0.4 of the first. **Slow: `HitSlowPercent` 40 % for `HitSlowSeconds` 1.2 s** (a new hit restarts the 1.2 s) |
| **Head** | An unarmoured bullet headshot kills (`Die` on the head bone: ragdoll). Above #177's head threshold #177's own logic already kills/pops/decapitates first; this covers the lighter rounds below it. A helmet or a melee blow only flinches. | `bBulletHeadshotKills` true |
| Blast | Unchanged (the damage component's blast knockdown). | — |

Not on: a dead or pooled zombie, a crowd-tier zombie (no movement tick: no push, the slow still applies), one in the air, knocked down or getting up (flinch only).

**Crawler animation** (#18's clips in `/Game/Authored/Characters/SlowWalker/Crawler/`, on `SK_SlowWalker_Skeleton`, wired in `Tick`): Idle at rest · Crawl when moving (>12 cm/s, rate speed/50) · **Gallop** when chasing above 75 cm/s (rate speed/135) · **Pounce** on each new attack (`AttackSerial`) · **Drop** from standing (now also on `OnBecameCrawler`) · GetUp while rising. Only the Crawler class reaches the gallop: a legless Shambler crawls at 20 cm/s (its speed x the 0.3 leg-loss scale).

**Death ragdolls:** `Die` evaluates this frame's pose before the ragdoll starts, and `UMARagdollComponent::BeginRagdollLocal` now refreshes the bones and puts every body on that pose before it simulates (an off-screen or crowd-tier mesh had a stale or reference pose: T-pose, bodies flying apart). `EnsureFreshBonesForTrace` no longer re-poses a ragdolled or frozen corpse. Settling and the cap are the existing ones: settle → freeze after `FreezeAfterSettledSeconds` 3.5 s still, 15 s hard freeze, 8 live ragdolls at most (`MA.Ragdoll.MaxSimulating`), corpses back to the pool after 180 s or 90 m (`MAZombieRepresentationProcessor`, not changed).

**Events:** `OnBecameCrawler` → `HandleBecameCrawler` (the drop cue); `UMAZombieDismemberComponent::OnLimbSevered` → `HandleDismemberLimb` (log; an arm's loss also pushes it back a step at 210 cm/s); `OnHeadDestroyed` → `HandleHeadDestroyed` (log, stops a push). Bound in `BeginPlay`, on every machine.

### Measured in the game (runs `work/gated/hitreact/run2` and `run3`, identical, fixed 25 Hz steps)

- Leg shot, thigh 28 raw: ragdoll 1.4 s (pelvis 90 → 14 cm), get-up clip from t+1.5 s, standing (pelvis 89) at t+8 s.
- Chest, spine_03 45 raw, walking at 65: pushed at 315 cm/s, 76 cm back in 0.22 s, then max speed 39 (−40 %) until t+1.2 s, then 65 again.
- Arm, upperarm_r 28 raw: 118 cm/s, 27 cm back, the same slow.
- Headshot, 10 raw (30 after x3, under the 40 threshold): dead at once, ragdoll; pelvis still (≤3 cm/s) after 2 s, frozen at t+9 s; no jitter.
- Thigh 70 raw: severed → `became a crawler` → `AS_CrawlerDrop` → `AS_CrawlerIdle` → `AS_CrawlerCrawl` at 20 cm/s.
- Crawler class, chasing: `AS_CrawlerGallop` at 110 cm/s, `AS_CrawlerPounce` on the attack cue.
- Float/sink: the lowest hand/knee/foot bone sits 3.9 cm above the capsule's bottom in idle, crawl and pounce, the same as a standing walker's balls of the feet; the crawler's capsule (38 cm half-height) and mesh offset are right, **no change made**. The gallop lifts off between strides (up to ~18 cm), as the clip does.
- GIFs: `work/gated/hitreact/run3/` (`01_leg_knockdown`, `02_chest_stagger`, `03_arm_stagger`, `04_headshot_death`, `05_sever_drop`, `05_sever_crawl`, `06_crawler_gallop`, `06_crawler_pounce`).

### Files

- `unreal/Source/MakeAlive/Zombies/Body/MAZombieCharacter.h/.cpp`: `ReactToZoneHit`, `KnockDownFor` (`KnockDown` wraps it), `StartStagger`/`StopStagger`, `ApplyHitSlow`/`EndHitSlow` (`ComputeMoveSpeed` x `HitSlowScale`), `IsStaggered`, `GetHitSlowScale`, `GetCurrentClipName`, the three event handlers, `bPendingCrawlerDrop` in the Tick's crawler branch, the cleanup in `ResetToClean`/`EndPlay`, the pose refresh in `Die`, the guard in `EnsureFreshBonesForTrace`.
- **Hook (minimal, in #177's file):** `unreal/Source/MakeAlive/Zombies/Body/MAZombieDamageComponent.cpp`, one line before the last `return Taken;` of `ApplyZombieDamage`: `Zombie->ReactToZoneHit(Zone, Bone, Impulse, Damage, Taken, bDeflected, Kind);`. No gore logic touched.
- `unreal/Source/MakeAlive/Physics/MARagdollComponent.cpp`: the pose refresh in `BeginRagdollLocal`.
- Test: `unreal/Source/MakeAlive/Zombies/Body/MAHitReactTest.h/.cpp` (dev builds only, `-MAHitReactTest=<dir>`), `tools/P321_ZombieMotion_WaveTwo/hitreact_test.py` (`--show` for a window, `--gifs-only --out <run>`).

### Known issues

- `bBulletHeadshotKills` makes any unarmoured bullet headshot lethal: a balance change for the Bloated (and any archetype with a high head threshold). Turn it off per class if they should soak headshots.
- A legless Shambler never gallops (20 cm/s); only the Crawler class does.
- The stagger is a server-side root motion: clients see it through replicated movement (fine for the AI zombies); the capsule shrink on the leg loss can show a brief sink on clients until the next position update (not checked in a networked session).
- There are no hit-reaction clips: the chest/arm stagger is the root-motion push (the walk clip keeps playing while it slides back) + P018's physics flinch, and the headshot death is a pure ragdoll. A W3 stagger clip would read better.
- Not packaged (`-Package` not run), not committed (as briefed).

## Playtest & Packaging

Test map `/Game/Maps/Test/ZombieTest` (P321 playtest, Thread #181). Built from `tools\zombie_playtest\make_test_map.py`; cheats in `unreal\Source\MakeAlive\Dev\MAZombieCheats.cpp` (compiled out of Shipping).

### Open the map
- Packaged: run `work\playtest\build\PlayZombieTest.cmd` (windowed 1600x900), or `MakeAlive.exe /Game/Maps/Test/ZombieTest -windowed -ResX=1600 -ResY=900`.
- Editor: `UnrealEditor.exe <uproject> /Game/Maps/Test/ZombieTest -game`.
- Wait a few seconds: the zombie pool (56 actors) warms first and StreetMode shows its black gate (up to 60 s on a non-city map: "STREET ready after 60.0 s... gave up waiting" is normal).
- The map: 80x80 m flat floor, PlayerStart at (-25 m, 0), barriers/crates/low walls as cover, a hut with two `AMADoorActor` doors (north, south), six `ZombieSpawn` target points on the east side. StreetMode also adds its 2 ambient walking survivors and the horde director adds ambient zombies.
- Navigation: the project default (`DynamicModifiersOnly`) keeps no geometry, so on this map `MAZombieCheats.cpp` makes the nav data dynamic at world start, gives the scripted `NavMeshBoundsVolume` an extent (box component, 90x90 m) and builds it. Log line: `ARENA NAV: ... built`.

### Console commands (`~`)
| Command | What |
|---|---|
| `MA.SpawnZombies <n 1..64> [shambler\|runner\|crawler\|bloated\|armored\|screamer\|mix] [hunt]` | Spawns through the pool + Mass promotion (same path as plague reanimation). Default `mix`. At the `ZombieSpawn` points, or a ring 20-35 m round you if there are none. `hunt` = anger 55 + gunshot noise at you every 0.7 s so they path to you |
| `MA.KillAllZombies` | `Die()` on every active zombie |
| `MA.ZombieList` | Alive by class, dead count, pool free/misses, nearest distance, mean speed, nav tiles |
| `MA.ZombieNoise [metres]` | One gunshot at you, heard by zombies within the radius |
| existing | `MA.Dev.ZombiesOff`, `MA.Dev.FreezeZombies`, `MA.Dev.GodMode` |

Command line (smoke tests, no typing): `-MAZombieSpawn="8 hunt" -MAZombieListAfter=<s> -MAZombieQuitAfter=<s>`.

### Repackage (one command)
```
tools\package_playtest.ps1 [-SkipBuild] [-Run] [-Archive <dir>]
```
- Development, Win64, cook + stage + pak, `-NoUBA -WaitMutex`.
- **EXE:** `work\playtest\build\Windows\MakeAlive\Binaries\Win64\MakeAlive.exe` (the script prints it and `LAUNCHER:`).
- Logs: `work\gated\playtest\package_<time>.log` and `.issues.txt` (only errors/warnings).
- The map is in `Config\DefaultGame.ini` (`+MapsToCook=...ZombieTest`).
- It never touches running editors; it refuses only if the playtest build itself is running. It does not install to `%LOCALAPPDATA%` (that is `tools\unreal.ps1 -Package`).
- Rebuild the map after editing the script: `UnrealEditor-Cmd <uproject> -run=pythonscript -script="<forward-slash path>/tools/zombie_playtest/make_test_map.py"` (behind `tools\night\turn.py --ue`).

### Known cook issues
- **Mutable crash (intermittent):** `Assertion failed: !HasWork() [Pipe.h:42]`, thread `MutableCompile-002`, while splitting `CO_Survivor_Pilot_F` (other workers' uncommitted `Mutable/Wave4` clothing). Exit 25. Happened once on a cold full build; re-running with `-SkipBuild` resumed the cook and succeeded. Low memory warnings (`AssetCompile memory estimate is greater than available`) were present, so close other heavy apps.
- `LogMutableCore: Warning: Mesh operation with a mesh that is not closed` (clothing, not zombies or the map): harmless.
- `SkipPackage: /Game/Authored/AI/ST_ZombieBrain`: by design, the native brain is used.
- `UnexpectedLoad ... MPC_Props` during cook, DDC/ShaderCompilers warnings, a Streamline NGX "newer GPU arch" line: harmless.
- UBT mutex conflict (`Global\UnrealBuildTool_Mutex`) when another worker builds at the same time: handled by `-WaitMutex`.
- Hung editor PID 31276 did not block compile, cook or staging in these runs.
