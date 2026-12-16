# ZombieFaceRef — Wave-1 head+bust proof (separate from BodyWave2)

Attempt at the reference zombie face (`library/references/ref_body_zombie.jpg`, user's
head crop) after repeated weak results from analytic Gaussian displacement. This folder
is self-contained: it **reads** `assets/characters/body_wave2/ZombieGrey.blend` as a
template and writes only into `assets/characters/zombie_face_ref/` and
`work/gated/characters/zombie_face_ref/`. No existing file is modified.

## Deliverable

- `assets/characters/zombie_face_ref/ZombieFaceRef.blend` — head+bust (crop at z=1180mm,
  capped), main mesh **69,306 tris** (hero 50–70k), `Basis` = scream matching the
  reference, `CloseJaw` shape key = closed mouth on the same topology (max delta 64mm).
- Feature geometry as separate objects: pointed `Ear_L/R`, upper/lower fangs, recessed
  dark eyes, dark mouth cavity. Not yet merged, skinned or weighted for Unreal.
- Skin: procedural grey-brown material (vertex-colour darkening in sockets/mouth/nostrils,
  noise mottle + bump). No painted texture yet.

## Rebuild / render / verify (from repo root)

```powershell
$blender = (Get-Content .ws/tools.json | ConvertFrom-Json).blender
& $blender -b --factory-startup --python-exit-code 1 --python "tools/P035_ZombieLook_WaveTwo/characters/zombie_face_ref/build_head.py"
& $blender -b --factory-startup --python-exit-code 1 --python "tools/P035_ZombieLook_WaveTwo/characters/zombie_face_ref/render_match.py" -- 1
& $blender -b --factory-startup --python-exit-code 1 --python "tools/P035_ZombieLook_WaveTwo/characters/zombie_face_ref/verify.py"
python tools/P035_ZombieLook_WaveTwo/characters/zombie_face_ref/make_sheet.py   # contact sheet for Nez's gate
python tools/P035_ZombieLook_WaveTwo/characters/zombie_face_ref/make_refcrop.py # reference head crop
```

Gate images: `work/gated/characters/zombie_face_ref/contact_sheet.png`
(reference | roar | front | closed | profile), plus individual `match_*.png`.
Numbers: `verify.json` (main mesh in 50–70k, CloseJaw present, 0 boundary edges;
2 non-manifold cap edges remain). Landmarks/inference notes: `refs/landmarks.json`.

## Anatomy pass (vs human male references)

Compared against `ref_male_buzz_haircut.jpg` (front/¾ head), `ref_face_male.jpg`,
`ref_body_male_proportions_1/2/3` and the statue. Full audit:
`work/gated/characters/zombie_face_ref/refs/anatomy_report.md`; exact numbers in
`refs/anatomy_measurements.json` (`measure.py`); overlay renders `anatomy_front_closed.png`
(thirds/fifths) and `anatomy_profile_closed.png`. Closed-jaw thirds measured
83.1/83.1/80.9mm (≈equal), interpupillary 61.5mm, bizygomatic/head-height 0.557,
ears rebuilt as human pinnae at brow-to-nosebase span, canines near-human elongated.
See the report for flagged deviations (eye-line midpoint, wide closed grin 70.8mm,
7.0-heads body ratio).

Note: an early bug discarded all sculpt fields (`foreach_set` on the Basis keyblock
does not update `mesh.vertices`; `shape_key_clear()` reverted to the template).
Fixed by also setting mesh verts — v1–v4 renders were template + accessories only.

## Known limits

- Single-view reference: far side is mirrored, profile/back invented. Judged only
  against the matched 3/4 roar view.
- Fangs/eyes/ears/cavity are separate unmerged objects, positioned for the scream;
  in CloseJaw they stay put (upper/lower fangs end up hidden behind the closed lips).
- Ears are ellipsoid human pinnae with a concha dent and tapered helix — no inner-ear sculpt detail; the statue's horn-like ears were deliberately humanized in the anatomy pass.
- Bust only: no armature weights, no UE import, no LODs. Integration into the
  BodyWave2 zombie is a later, gated step.
