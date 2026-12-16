# Bodies with heads, wave two (S063): what is where, and bringing it into the game

## Commands (main checkout)
- Build: `blender -b --factory-startup --python tools/P256_SurvivorBodies_WaveOne/body_head/build.py -- <manny.fbx> <out> [male female] [0 1 2]`
  (`manny.fbx` is the game tree's `unreal/Source_models/survivors/manny.fbx`; out: `models/body_head/S063`).
- Walk and idle for the checks: `export_anims.py`, run by UnrealEditor-Cmd in a throwaway project
  (`models/body_head/S063/ue_export`: a `.uproject` with the Python plugin and a copy of `Content/Characters/Mannequins`).
- Check: `blender -b --factory-startup --python-exit-code 1 --python tools/P256_SurvivorBodies_WaveOne/body_head/check.py -- <out> <anim folder>`
- Pictures: `python tools/P256_SurvivorBodies_WaveOne/body_head/sheet.py` into `work/gated/S063/`.

## Into the game (branch ue5, when its builder is free)
1. Merge or copy `tools/P256_SurvivorBodies_WaveOne/body_head/` into the game tree.
2. In `tools/unreal.ps1` (`-Survivors`), run `tools\P256_SurvivorBodies_WaveOne\body_head\build.py` where it runs `tools\P256_SurvivorBodies_WaveTwo\survivors\rig.py`:
   same two arguments, same file names (`SK_<sex>_<part>_L<n>.fbx`). `import_survivors.py` is unchanged; all twelve
   files imported with it in the throwaway project.
3. `-Survivors`, `-Check`, `-Package`; look at both walking.
Wave one's `rig.py` stays until Nez passes wave two.

## The head, for hair, beards and hats (S069)
Standing bodies' space (metres, before the rig). The face file is not edited; scale is 1.

| | head origin (face file -> body) | wave one's `HEAD_AT` |
|---|---|---|
| male | (0, 0.012, 0.102) | (0, 0.012, 0.132): 3.0 cm lower now |
| female | (0, 0.008, 0.019) | (0, 0.008, 0.055): 3.6 cm lower now |

The neck and head are then bound leaning back (`LEAN` in `build.py`: neck 11.5, head 14 degrees about the mannequin's
joints) so Unreal's walk brings them upright. Anything rigid on the head must go through the same step: skin it wholly
to the `head` bone with `build.restance`, then take off the same `drop` as the body. New head joints are in
`build.JOINTS` (`neck_01`, `neck_02`, `head` moved).

Garments: the bodies below the neck are as in `standard_pair`; within about 5 cm of the neck's base the skin is
smoothed, so check collars against the built body.

## Known limits
- Lowering the head past 30 degrees brings the man's chin into his chest (no animation of the game does).
- Not yet seen in the running game.
