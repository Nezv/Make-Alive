# The pose dictionary

One file is one pose, `dictionary\<name>.json`, for her and for his body. It is written by Motion (Shell's package: Photos, "Save to the
dictionary") or by `tools\P363_Poses_WaveOne\make.mjs`, and read by `tools\P363_Poses_WaveOne\build_poses.py`. The photo is never in it.

## Add a pose

1. Motion, Photos: drop a picture, correct it, name it, Save. It lands here.
2. `python tools\P363_Poses_WaveOne\build_poses.py` (all, about a minute; names as arguments try only those).
3. `python tools\unreal\live.py run tools\P363_Poses_WaveOne\import_poses.py ONLY=<name>`: its two clips and the pose set.
4. `python tools\unreal\live.py run tools\P363_Poses_WaveOne\shots.py ONLY=<name>`, then look at `work\gated\P363\game\`.

Somebody who sits needs something under them: `SEATS` in `build_poses.py`.

## Axes

Metres. X is the person's left, -Y the front, Z up. Turns are quaternions, w x y z. Unreal has the Y axis the other way:
a place (x, y, z) is (x, -y, z) * 100, a turn (w, x, y, z) is (w, -x, y, -z).

## Fields

| Field | What |
|---|---|
| `format` | 1 |
| `name` | file name and asset name (`AS_<name>`): letters, digits, `_` |
| `title`, `why` | what it is, and the reason to stand like that |
| `mood` | one or more of calm, watchful, tired, wounded, guarding, threatening, leading. The dice screen picks by it |
| `stance` | standing, leaning, crouched, sitting |
| `source` | photo (file name), by, licence, url |
| `weapon`, `hands` | the weapon's id as in `DA_Weapon_<id>` (also `pipe`, `sledgehammer`) or `none`; how many hands are on it |
| `turn` | degrees the whole body is turned so that the front faces the camera |
| `feet` | per side: `flat`, `toe`, `free` (kneeling) |
| `support` | `feet`, `seat`, `wall`: what carries the weight |
| `contact` | per side: what the hand rests on: none, hip, pocket, thigh, knee, face, head, arm, hand, belly, back |
| `grips` | per hand on the weapon, the one that carries it first: `side`, `at` (on the weapon, metres), `axis`, `radius` of the handle |
| `bodies.her`, `bodies.his` | `pelvis`: where it is. `rot`: per bone its turn against the rest pose, in the bone's own axes; a bone not named is at rest. `prop`: the weapon against the hand that carries it |
| `motion` | the solver's numbers, so that Motion can open the pose again |

The same numbers on the other side's bone are the mirrored pose. Weapons have the butt at the origin and the handle along +Z; guns keep their
own frame (muzzle +Y, up +Z). `skeleton.json` has both bodies' rest poses, made by `export_body.py` from the survivors' rigs.
