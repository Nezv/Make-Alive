# P337 — Zombie animation retarget (Wave One)

Retarget harness from a humanoid skeleton (UE5 Manny-named GLB/FBX, Mixamo FBX, or a `.blend` with actions) onto the
SlowWalker rig (`SK_SlowWalker`, 53 bones), and eight ready attack / hit / get-up / notice / death clips in
`assets/zombies/anim/` (`AS_*.fbx` + `clips.json`).

Status: clips regenerated, validated in Blender 5.3 (`validate.py`: OK, 8/8). **Not imported into Unreal and not checked
in the game** (this worker was not allowed Unreal tools) — see *Gaps / risks*.

## Files

| Path | What |
|---|---|
| `tools/P337_ZombieAnim_WaveOne/retarget.py` | The retargeter (Blender 5.3 headless): imports the source, maps bones, solves the pose per frame, bakes actions onto the SlowWalker rig, exports `AS_<Clip>.fbx`, merges `clips.json`, saves `Retarget.blend` and `map.json`. |
| `tools/P337_ZombieAnim_WaveOne/validate.py` | Validation: clips.json ↔ baked actions ↔ FBX, skeleton coverage, key layout, FBX round-trip joint error (mm), floor / loop seam on the dumped skin. Writes `work/gated/P337/validate.json`. |
| `tools/P337_ZombieAnim_WaveOne/dump.py` | Evaluates the skinned mesh and joints of every clip into `work/gated/P337/dump/*.npy` (for `validate.py` and `sheet.py`). |
| `tools/P337_ZombieAnim_WaveOne/sheet.py` | Stick-figure contact sheets (`work/gated/P337/sheet_<Clip>.png`, `sheet.png`), floor line drawn at z = 0. |
| `tools/P337_ZombieAnim_WaveOne/import_ue.py`, `import.ps1` | Unreal import of the 8 clips into `/Game/Authored/Characters/SlowWalker/` (mirrors `tools/P321_ZombieMotion_WaveTwo/import_ue.py` + `import.ps1`). **Not run yet.** |
| `tools/P337_ZombieAnim_WaveOne/fetch_source.py` | Downloads the source pack from itch.io (pay-what-you-want $0, no account) into `work/gated/P337/sources/`. |
| `probe_source.py`, `source_metrics.py`, `diag.py`, `debug_*.py` | Probes / diagnostics kept from the first pass (`probe.txt`, `source_metrics.json`). Not part of the pipeline. |
| `assets/zombies/anim/AS_*.fbx` (8), `clips.json` | The clips and their metadata. |
| `work/gated/P337/` | `sources/` (pack + `License.txt`), `Retarget.blend`, `map.json`, `validate.json`, `run_ual1.log`, `run_validate.log`, `run_dump.log`, `run_test.log`, `test/`, `dump/`, `sheet*.png`, `probe.txt`, `itch_dl_page.html`. |

## Source and licence

* **Pack:** Quaternius — *Universal Animation Library [Standard]*, page <https://quaternius.itch.io/universal-animation-library>.
  Downloaded with `fetch_source.py` into `work/gated/P337/sources/pack.zip`
  (15,904,933 bytes, SHA-256 `CC73FC4E495B82958207316596317A3F40B9FA38065BDE1027937452DA537724`).
* **File used:** `Universal Animation Library[Standard]/Unreal-Godot/UAL1_Standard.glb`
  (7,618,436 bytes, SHA-256 `69591853D817488EDAA8FD9BF8FC1D821EAEAF789F8627B3CD23B41C4ED67997`) — the root-motion-disabled
  variant (`README.txt`: the `_RM` file has root motion baked in; `UAL1_Standard_RM.glb` is not used). The Unity
  `UAL1_Standard.fbx` was not used.
* **Licence:** **CC0 1.0 Universal** (public-domain dedication), per
  `work/gated/P337/sources/Universal Animation Library[Standard]/License.txt`: “License: CC0 1.0 Universal (CC0 1.0)
  Public Domain Dedication … Models by @Quaternius”. No attribution required; credit Quaternius.
* **Source actions used** (43 actions in the GLB; 65-bone rig, Manny-like names): `Punch_Cross`, `Punch_Jab`,
  `Spell_Simple_Shoot`, `Hit_Chest`, `Hit_Head`, `Death01`, `Sitting_Exit`, `Idle_Talking_Loop`.
* **Target rig:** `work/gated/slow_walkers/SlowWalker.blend` → armature `Armature`, mesh `Walker_Play`, 53 bones, 30 fps,
  unit scale 0.01 (cm), existing actions `Idle`, `Roaming`, `Chasing`, `GettingUp`, `GettingUpSit` (kept in Retarget.blend).

## Usage

Blender 5.3 through the shared Blender slot (`turn.py` waits for a free slot):

```powershell
$b = & tools\blender.ps1
$src = 'work/gated/P337/sources/Universal Animation Library[Standard]/Unreal-Godot/UAL1_Standard.glb'

# all eight clips of the ual1 preset -> assets/zombies/anim, Retarget.blend, map.json  (the run in run_ual1.log)
python tools\night\turn.py -- "$b" -b --factory-startup --python-exit-code 1 --python tools\P337_ZombieAnim_WaveOne\retarget.py -- --source $src

# one or more chosen clips: SourceAction=OutName[:loop]  (also: --outdir <dir> --save <blend> --no-export)
python tools\night\turn.py -- "$b" -b --factory-startup --python-exit-code 1 --python tools\P337_ZombieAnim_WaveOne\retarget.py -- --source $src --clip Hit_Chest=HitFront --outdir work/gated/P337/test --save work/gated/P337/test/Test.blend

# list the source's bones and actions
python tools\night\turn.py -- "$b" -b --factory-startup --python-exit-code 1 --python tools\P337_ZombieAnim_WaveOne\retarget.py -- --source $src --list

# after baking: dump the skin, remake the sheets, validate
python tools\night\turn.py -- "$b" -b --factory-startup --python-exit-code 1 --python tools\P337_ZombieAnim_WaveOne\dump.py
python tools\P337_ZombieAnim_WaveOne\sheet.py
python tools\night\turn.py -- "$b" -b --factory-startup --python-exit-code 1 --python tools\P337_ZombieAnim_WaveOne\validate.py
```

Options: `--source <glb|gltf|fbx|blend>` (required), `--preset ual1` (default; the 8-clip table), `--clip Src=Out[:loop]`
(repeatable, comma-separated), `--outdir` (default `assets/zombies/anim`), `--blend` (target .blend, default SlowWalker.blend),
`--save` (default `work/gated/P337/Retarget.blend`, empty string skips saving), `--no-export`, `--list`.
`clips.json` is merged (`update` per clip) and `map.json` is rewritten on every run.

What it does per clip:

* Imports the source (meshes dropped), maps bones by normalised name (Manny names exact, Mixamo aliases), prints
  `MAP 53/53 target bones; missing=[]`.
* Rest poses differ (SlowWalker A-pose vs source T-pose, different bone roll), so each bone copies its posed **world
  direction** in its parent's rest-aligned frame plus the twist about its own axis (`solve_pose`). With identical rest poses
  this reduces to the world delta `D_t = D_s`.
* `root` stays at rest (clips are in place; travel is the capsule's). `pelvis` translation = scaled source pelvis displacement
  from rest; scale `k = target leg length / source leg length = 0.9537` (79.08 / 82.92 cm).
* Feet/toes (`DELTA_BONES = foot_l, foot_r, ball_l, ball_r`) copy pitch only, keeping each rig's own foot vector and flat
  sole (`flat_foot`); leg IK (`leg_ik`, ankle follows the scaled source ankle, `REACH_SLACK = 0.9998`) keeps planted feet on
  the floor. **Fixed this pass:** `leg_ik` used to re-parent the foot through the IK's calf correction (`Dt[fo] = Dt[ca] @
  (old[ca]^-1 @ old[fo])`), which rotated the boots with the shin and pushed toes up to 10.6–15.1 cm under the floor; it now
  keeps `flat_foot`'s world delta for `foot`/`ball`.
* **Floor clamp (`FLOOR_CLAMP`, this pass):** after baking, every frame's skinned mesh is evaluated; if its lowest vertex is
  below z = 0 (tolerance 0.05 cm) the pelvis is lifted by that amount (never lowered). Only `Death` needs a real lift
  (15.08 cm while lying); the other clips lift ≤ 0.06 cm.
* Bakes `rotation_quaternion` on all 53 bones + `location` on `pelvis`, 30 fps, one key per frame, no simplification;
  FBX export is exactly P321's `export_fbx` (armature only, deform bones only, `FBX_SCALE_UNITS`, `-Z` forward / `Y` up).
* Per-clip checks printed/stored: `aim_error_deg` (max target vs source bone direction error, root removed) and `leg_ik_deg`
  (max thigh/calf direction change from IK), `max_turn_deg_per_frame`, `floor_lift_max_cm`.

## Bone map

`53/53` target bones mapped for UAL1 (0 missing); full table in `work/gated/P337/map.json`
(`mapped`, `missing`, `direction_ref`, `pelvis_scale`). Names are normalised (`normalize`: strip `mixamorig:`/`|`, lower-case,
drop `_ - . space`), Manny names match directly; `ALIASES` adds Mixamo names (`Hips→pelvis`, `Spine/Spine1/Spine2→spine_01..03`,
`LeftShoulder→clavicle_l`, `LeftArm/LeftForeArm/LeftHand`, `LeftUpLeg/LeftLeg/LeftFoot/LeftToeBase`, and the five fingers × 3
joints per side). `SKIP_SUFFIX = leaf, end, nub`; source leaf/extra bones (12 of 65) are ignored.
Direction reference child (`PRIORITY`): pelvis→spine_01, spine_03→neck_01, hands→middle_01 (else index_01), else the first
mapped child alphabetically, else the bone's tail. `DELTA_BONES`: `foot_l`, `foot_r`, `ball_l`, `ball_r`.
Target bone list (53): root, pelvis, spine_01..03, neck_01, head, clavicle/upperarm/lowerarm/hand × l/r, thumb/index/middle/
ring/pinky × 01..03 × l/r, thigh/calf/foot/ball × l/r.

## Clips

`clips.json` keys are the clip names without the `AS_` prefix. All 30 fps, in place.

| Clip (`AS_…fbx`) | Source action (UAL1_Standard.glb) | Frames (keys) | Seconds | Loop | Floor lift max (cm) | Max turn °/frame (bone) | Suggested use |
|---|---|---|---|---|---|---|---|
| AttackSwipe | `Punch_Cross` | 31 | 1.0000 | no | 0.05 | 57.83 (lowerarm_r) | Claw swipe (right arm / alternating) |
| AttackJab | `Punch_Jab` | 27 | 0.8667 | no | 0.05 | 78.96 (lowerarm_l) | Claw swipe (left arm / alternating) |
| AttackLunge | `Spell_Simple_Shoot` | 16 | 0.5000 | no | 0.05 | 24.30 (pinky_01_l) | Grapple lunge |
| HitFront | `Hit_Chest` | 11 | 0.3333 | no | 0.05 | 16.66 (pinky_01_l) | Torso / arm / light leg hit flinch |
| HitHead | `Hit_Head` | 14 | 0.4333 | no | 0.05 | 11.81 (pinky_01_l) | Head hit (helmet / deflected / fist) |
| Death | `Death01` | 73 | 2.4000 | no | 15.08 | 133.94 (foot_l) | Death (fall + lie; see risks) |
| GetUp | `Sitting_Exit` | 32 | 1.0333 | no | 0.06 | 17.35 (hand_l) | Rising (starts seated; see risks) |
| Notice | `Idle_Talking_Loop` | 89 | 2.9333 | yes | 0.05 | 11.42 (middle_03_l) | Alert “spotted” loop |

Aim error 0.030–0.033°; leg IK correction 18.84–24.55° (target A-pose legs are swung from the source's narrow stance by IK,
intentionally keeping the SlowWalker rest stance). `Notice` is the only loop; its skin loop seam is 0.00 cm.

## Measured validation (Blender 5.3, `validate.py`, `work/gated/P337/validate.json`)

Re-ran the full preset (`run_ual1.log`: `MAP 53/53`, 8 clips in 5.4 s), rebuilt `dump/` and sheets from the new
`Retarget.blend`, then `validate.py` → **`VALIDATE OK`**. `clips.json` is consistent with both the baked actions and the FBX
files: same 8 keys as the `AS_*.fbx` files, frames/seconds match (|Δseconds| < 1e-4), 215 scalar curves = 53 bones × 4
quaternion channels + 3 pelvis location channels, one key per frame on every curve.

| Clip | FBX frames / clips.json | FBX seconds | Skeleton | Round-trip max joint error (mm) | RMS (mm) | Worst joint, frame | Root travel | Lowest skin vertex | Loop seam |
|---|---|---|---|---|---|---|---|---|---|
| AttackSwipe | 31 / 31 | 1.0000 | 53/53 | 0.115 | 0.052 | index_03_l, 16 | 0.0000 cm | -0.00 cm | — |
| AttackJab | 27 / 27 | 0.8667 | 53/53 | 0.125 | 0.052 | index_03_l, 13 | 0.0000 cm | -0.00 cm | — |
| AttackLunge | 16 / 16 | 0.5000 | 53/53 | 0.207 | 0.085 | pinky_01_l, 5 | 0.0000 cm | -0.00 cm | — |
| HitFront | 11 / 11 | 0.3333 | 53/53 | 0.094 | 0.042 | ball_r, 11 | 0.0000 cm | -0.00 cm | — |
| HitHead | 14 / 14 | 0.4333 | 53/53 | 0.130 | 0.068 | pinky_02_r, 11 | 0.0000 cm | -0.00 cm | — |
| Death | 73 / 73 | 2.4000 | 53/53 | 0.193 | 0.079 | index_02_r, 38 | 0.0000 cm | -0.00 cm | — |
| GetUp | 32 / 32 | 1.0333 | 53/53 | 0.205 | 0.043 | ball_r, 31 | 0.0000 cm | -0.00 cm | — |
| Notice | 89 / 89 | 2.9333 | 53/53 | 0.127 | 0.051 | ring_03_r, 66 | 0.0000 cm | -0.00 cm | 0.05 mm FBX / 0.00 cm skin |

* **Bone coverage:** every FBX armature has all 53 SlowWalker bones with the same parent hierarchy, no extra bones, no
  meshes; 53 rotation channels keyed on every bone; the only moving location channel is `pelvis` (Blender's FBX importer
  adds constant-zero location keys on the other 52 bones); `root` stays at the origin every frame.
* **Round-trip:** each FBX was imported and its pose compared, frame by frame against the baked action in `Retarget.blend`
  (all 53 bone heads, all frames; imported action frames line up with baked frames shifted by +1: baked 1..N ↔ imported
  2..N+1). Max error over all clips **0.094–0.207 mm** (RMS 0.042–0.085 mm).
* **Floor:** lowest skinned vertex over every frame and vertex is 0.00 cm (within 0.01 cm) for all 8 clips, versus
  7.4–15.1 cm below the floor before this pass's foot fix + floor clamp. Sheets `sheet_*.png` show the floor line at z = 0.
* **Re-run single-clip smoke test:** `run_test.log` (HitFront into `work/gated/P337/test/`) now matches the final code
  (frames=11, turn 16.66° pinky_01_l, aim_err 0.033, leg_ik 22.94).

## C++ wiring note (read-only reference; `unreal/` was not edited)

File: `unreal/Source/MakeAlive/Zombies/Body/MAZombieCharacter.cpp` (header changes noted where replication needs them).
Existing layout: `WalkerClips` holds indices 0–4 = Idle, Roaming, Chasing, GettingUp, GettingUpSit
(loaded at lines 1573–1579), 5–10 = CrawlIdle, CrawlCrawl, CrawlGallop, CrawlPounce, CrawlGetUp, CrawlDrop
(constants line 75, loaded lines 1580–1585, `CrawlEnd = 11`). The walker branch is lines 1656–1679; the walker plays
through `Body->PlayAnimation(Clip, bLoop)`, `Body->SetPosition(...)`, `Body->SetPlayRate(...)` on a
`UAnimSingleNodeInstance`; `GetCurrentClipName()` (line 1373) returns the asset name (`AS_<Clip>`).

### 1. Clip indices and loading (lines 74–75 and 1580–1586)

```cpp
// after CrawlDrop = 10, CrawlEnd = 11
constexpr int32 HitFrontClip = 11, HitHeadClip = 12, AttackJabClip = 13, AttackSwipeClip = 14,
    AttackLungeClip = 15, NoticeClip = 16, GetUpClip = 17, DeathClip = 18, ZExtraEnd = 19;
```

Append to the load block after the crawler names loop (same folder `/Game/Authored/Characters/SlowWalker/`, order must match
the indices):

```cpp
// P337: attack / hit / death set (assets/zombies/anim, tools/P337_ZombieAnim_WaveOne).
for (const TCHAR* Name : { TEXT("HitFront"), TEXT("HitHead"), TEXT("AttackJab"), TEXT("AttackSwipe"),
    TEXT("AttackLunge"), TEXT("Notice"), TEXT("GetUp"), TEXT("Death") })
{
    const FString Path = FString::Printf(TEXT("/Game/Authored/Characters/SlowWalker/AS_%s.AS_%s"), Name, Name);
    WalkerClips.Add(LoadObject<UAnimSequence>(nullptr, *Path));
}
```

Guard every use with `WalkerClips.Num() >= ZExtraEnd && WalkerClips[Clip]` (a missing uasset is null and must not crash);
the crawler `bQuadruped` loop over `CrawlIdle..CrawlEnd` is unaffected.

### 2. Walker branch: hold one-shots and trigger attacks (lines 1656–1679)

Keep the walker's per-zombie state next to `FCrawlerClipStates` (file-local in the anonymous namespace, lines 77–83, so no
new replicated members are required for attacks), e.g. `struct FWalkerClipState { int32 SeenAttackSerial = 0; int32 Pending = INDEX_NONE; };`
with `TMap<TObjectKey<AMAZombieCharacter>, FWalkerClipState> GWalkerClipStates;`. Reset it when `WalkerClip == INDEX_NONE`
and in `ResetToClean()`/`ReturnToPool()` (remove the map entry).

* **Hold one-shots:** mirror the crawler's `bHolding` (lines 1621–1622): a clip in
  `HitFrontClip..ZExtraEnd-1` (except `NoticeClip`) plays to its end; while
  `Node && Node->GetCurrentAsset() == WalkerClips[WalkerClip] && Body->IsPlaying()` keep `Next = WalkerClip`, do not
  rewind, set rate 1.0. Note the existing `Next < 3` loop test and the `WalkerClip == 1` speed threshold must exclude the
  new indices (`bLoop = Next < 3 || Next == NoticeClip`; one-shots always `SetPosition(0, false)`).
* **Attacks (all machines, no header change):** `UMAZombieCombatComponent::AttackSerial` is replicated and
  `GetLastAttack()` returns `Claw` / `AnkleBite` / `Grapple`. In the walker branch read `Serial = AttackSerialOf(Combat)`;
  when it differs from `State.SeenAttackSerial`, set `State.Pending`:
  `Claw` → `AttackJabClip` if only the left arm is left (`CanClaw(true) && !CanClaw(false)`), `AttackSwipeClip` if only the
  right is left, else alternate by `Serial & 1` (source: `Punch_Jab` is the left-arm jab, `Punch_Cross` the right cross);
  `Grapple` → `AttackLungeClip`; `AnkleBite` stays with the crawler's `CrawlPounce`. Then
  `Next = State.Pending` for one play, clear `State.Pending` when starting it, rate 1.0, loop false.
  **Timing caveat:** the serial increments *after* the hit resolves (`MAZombieCombatComponent.cpp` lines 443–444 Claw,
  603–604 Grapple), so this starts the clip on the hit frame (a reaction). For a wind-up before the sweep, call a new
  `AMAZombieCharacter::PlayWalkerOneShot(int32 Clip)` into `State.Pending` from `HandleTargetInAttackRange` / the `Try*`
  entry before the sweep (and replicate the chosen clip if clients must anticipate too; else serial-driven is enough).
* **GetUp:** in `BeginWalkerRise` (`bSeatedRise == false`, line 1524) prefer `GetUpClip` instead of index 3 when
  `WalkerClips[GetUpClip]` exists; rate `Clip->GetPlayLength() / FMath::Max(.05f, GetUpSeconds)`; one-shot, loop false.
  Keep index 4 for `bSeatedRise`.
* **Notice:** optional loop; play `NoticeClip` (loop true, rate ~1.0) when the brain first acquires a target before
  `Chasing`, or as the idle clip while alert; `Next = NoticeClip`, `bLoop = true`, `SetPosition` phase as for the other
  loops. There is no existing “spotted” event in this file — hook the brain/controller callback or replace Idle while
  `bChasing` and `WalkerSpeed <= 12`.

### 3. Hit reactions (lines 1294–1365 `ReactToZoneHit`)

`ReactToZoneHit` runs on the authority only (`if (!HasAuthority()) return;`). Play the flinch clips there:
Head branch (helmet/deflected/fist, line 1320) → `HitHeadClip`; default torso/arm branch (line 1350) and the light-leg branch
(line 1344) → `HitFrontClip`; skip while `bIsCrawler` (the crawler keeps its own set) or already holding a higher-priority
one-shot. Because clients do not run `ReactToZoneHit`, make the trigger visible on every machine: add in the header
`UPROPERTY(ReplicatedUsing = OnRep_HitAnim) uint8 HitAnimSerial = 0; uint8 HitAnimClip = 0;` + `void OnRep_HitAnim();`
(+ `DOREPLIFETIME(AMAZombieCharacter, HitAnimSerial)`), set `HitAnimClip` (`HitHeadClip`/`HitFrontClip`) and `++HitAnimSerial`
in `ReactToZoneHit`, and have `OnRep_HitAnim` set `State.Pending` (authority also sets it directly / through the rep callback);
or use a multicast RPC instead. `Flinch()` (physics hit reaction) can stay alongside.

### 4. Death (lines 1947–1988 `Die`)

Currently death is the ragdoll: `Die()` immediately calls `Ragdoll->StartRagdoll(...)` (line 1985), and `Tick` returns early
when `IsDead()` or the mesh is simulating physics (line 1538), so `AS_Death` would never show as-is. Two options:
* **Keep ragdoll (current look):** leave `Die()` alone; `AS_Death` stays unused/fallback.
* **Show the 2.4 s death clip:** before `Ragdoll->StartRagdoll`, play `WalkerClips[DeathClip]` non-looping at rate 1.0 on
  every machine and delay `StartRagdoll` by `Clip->GetPlayLength()` (2.4 s) with a timer/state replicated like
  `bKnockdownRagdoll` (authority timer, `OnRep` or replicated flag for clients; `Tick` must keep running while the clip plays,
  so exempt the death-clip phase from the line-1538 early return). `AS_Death` ends lying with the pelvis ≈58 cm forward of the
  origin (in place, root at origin) and lifted to rest on the floor; the capsule does not follow it, so a ragdoll hand-off
  after the clip (or at the moment of death) is recommended.

## Unreal import step

`import.ps1` + `import_ue.py` mirror `tools/P321_ZombieMotion_WaveTwo/import.ue.py`/`import.ps1`, only changing `src` to
`assets/zombies/anim`, destination to `/Game/Authored/Characters/SlowWalker` (not `.../Crawler`), skeleton
`/Game/Authored/Characters/SlowWalker/SK_SlowWalker_Skeleton`, the 8 asset names, and the log markers (`ZOMBIE CLIP …`,
`ZOMBIE IMPORT COMPLETE`, `ZOMBIE PACKAGES OK`). Same `FbxImportUI`: animation-only (`FBXIT_ANIMATION`, `import_mesh=False`,
`import_animations=True`, `import_bone_tracks=True`, `use_default_sample_rate=True`, `FBXALIT_EXPORTED_TIME`), same
`Interchange.FeatureFlags.Import.FBX 0` toggle, asserts skeleton match, `|duration − clips.json seconds| < 0.05`, tracks ≥ 50,
then `save_directory`. Run through the Unreal slot (not run by this worker):

```powershell
python tools\night\turn.py --ue -- powershell -NoProfile -File tools\P337_ZombieAnim_WaveOne\import.ps1
```

Expected packages: `unreal/Content/Authored/Characters/SlowWalker/AS_{AttackJab,AttackLunge,AttackSwipe,Death,GetUp,HitFront,HitHead,Notice}.uasset`.
The C++ changes above must land with (or after) the import, because `LoadObject` returns null for missing assets.

## Gaps / risks / ambiguities

1. **Not in Unreal / not in game.** No Unreal tools or `verify.py` were allowed for this worker: the FBX files were only
   round-tripped in Blender, `import.ps1`/`import_ue.py` were **not run**, and the C++ note was **not compiled**. Import and
   an in-engine check (skeleton tracks, duration, pelvis height, capsule alignment) remain to be done.
2. **FBX rest pose.** Blender's export writes the rig's frame-1 pose as the FBX rest/bind pose (imported rest pelvis
   78.26 cm vs SlowWalker rest 84.0 cm); animation world poses still match the baked action to ≤0.21 mm. P321's crawler clips
   used the exact same `export_fbx` and were imported onto `SK_SlowWalker` successfully, but watch the first import on a
   standing clip: if the pelvis sits offset in engine, re-export with the rig reset to rest pose before export.
3. **Fast turns.** Max relative turn per frame exceeds the source's own worst in places (AttackJab 78.96° lowerarm_l vs
   source Punch_Jab 63.6°; AttackSwipe 57.83° lowerarm_r; Death 133.94° foot_l at the fall). The contact sheets show coherent
   poses with no visible flips; confirm in motion in the engine. `Death`'s foot spike existed before (thigh_l 132.42°) and
   is from the source's fall, not the foot fix.
4. **GetUp** is `Sitting_Exit` (source starts seated/chairs-height, pelvis ~48 cm, 1.03 s) — not a rise from a lying ragdoll.
   The existing game blends the knockdown pose snapshot into `AS_GettingUp`; a single-node `AS_GetUp` has no snapshot blend.
5. **Attack clips are stand-ins**: `AttackLunge` is `Spell_Simple_Shoot` (one arm thrust, 0.5 s), not a body lunge;
   attacks have no anim notifies — damage timing stays the combat component's.
6. **Hit clips replication** requires the new replicated trigger described above; `ReactToZoneHit` alone is authority-only.
7. **Mixamo path untested** (aliases exist but only UAL1's Manny-like skeleton was exercised); blend/FBX sources share the
   importer branch but weren't tested.
8. **Death floor lift** moves the pelvis up to 15.08 cm during the fall so the mesh rests on z = 0; it also ends ~58 cm ahead
   of the origin (in-place root). Fine for a corpse/ragdoll hand-off; note for capsule alignment if played as an animation.
