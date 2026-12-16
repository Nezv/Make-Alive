# The standard survivors (S098)

Man and woman on one mesh: the realistic base of Blender Studio's Human Base Meshes (CC0), whose man and woman
share points and faces. The body and the face are never cut apart and never decimated: the face (wave two, S061)
is blended into the body down the neck, and the detail levels are the mesh's own subdivision levels.

| Level | Triangles | For |
|---|---|---|
| 0 | about 21,000 | far away |
| 1 | about 85,000 | the game |
| 2 | about 339,000 | renders and baking |

Both sexes use the man's point numbers, so a rig, a skin weight or a texture made for one fits the other.

## Run order

From the project folder; `blender` is `tools\blender.ps1`'s Blender (`-b`, no window).

1. `blender -b models/base/<sex>_realistic.blend --factory-startup --python-exit-code 1 --python tools/P256_SurvivorBodies_WaveTwo/standard_survivor/dump.py -- models/standard_survivor/<sex>_base.npz`, once for each sex.
2. `blender -b models/base/female_realistic.blend --factory-startup --python-exit-code 1 --python tools/P256_SurvivorBodies_WaveTwo/standard_survivor/renumber.py -- models/standard_survivor`: the woman into the man's numbering (`female_to_male.npy`).
3. `python tools/P256_SurvivorBodies_WaveTwo/standard_survivor/shape.py [male] [female]`: the shaped level 2 (`<sex>_shaped.npz`). The numbers that matter are at its top: heads tall, the neck (chin to collar pit, in heads), the woman's crotch, pit and widths, each with where it was measured.
4. `blender -b models/base/male_realistic.blend --factory-startup --python-exit-code 1 --python tools/P256_SurvivorBodies_WaveTwo/standard_survivor/build.py -- <sex>`: `models/standard_survivor/<sex>.blend`.
5. `blender -b --factory-startup --python-exit-code 1 --python tools/P256_SurvivorBodies_WaveTwo/standard_survivor/shots.py -- models/standard_survivor/<sex>.blend <absolute out prefix> <shot>...`: pictures (shots are `level:view:frame[:wire]`; the header lists them).
6. `python tools/P256_SurvivorBodies_WaveTwo/standard_survivor/sheet.py compare|gif ...`: the sheets in `work/gated/S098/`.

`shape.py` reads S029's approved man from `models/standard_body/base_shaped.npz` and
S063's pair from `models/standard_pair/`, and the face sculpts from `tools/P256_SurvivorBodies_WaveOne/standard_face/`.

## Measures

| | Man | Woman |
|---|---|---|
| Reference | `ref_body_male_proportions_2.jpeg` (side) | `ref_body_female_proportions_2.jpg` (front) |
| Heads tall | 7.59 | 8.0, barefoot |
| Height | 1.82 m | 1.70 m |
| Chin to collar pit | 0.36 of a head | 0.435 of a head |

## Open

- In the game: rigging and export per level, as `tools/P256_SurvivorBodies_WaveOne/body_head/INTEGRATE.md` says (S098.4). S063's survivors stay in use until then.
- Her widths (hips under the skirt are a guess) and the feel (realistic or smoother): questions in PROGRESS, S098.
