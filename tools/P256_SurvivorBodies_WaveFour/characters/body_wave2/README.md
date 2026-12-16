# Make Alive · Wave 2 bodies

Three independent MetaHuman-derived defaults live in `/Game/Authored/Characters/BodyWave2`. Drag a skeletal mesh into a review scene to inspect it. These are opt-in assets. Existing characters, Mutable graphs, game defaults, shared skeleton settings and other workers' files remain unchanged.

| Mesh | Blender master | Height in UE | LOD0 tris in UE | Morph at 1 |
|---|---|---:|---:|---|
| SKM_W2_Female | Female.blend | 169.86 cm | 71,000 | OriginalBuild returns towards the Dice shape |
| SKM_W2_Male | Male.blend | 179.94 cm | 71,000 | OriginalBuild returns towards the Dice shape |
| SKM_W2_Zombie | Zombie.blend | 185.18 cm | 20,500 | CloseJaw closes the scream |

The Blender files, FBXs, 2K color maps and fitting data are under `assets/characters/body_wave2`. Preview captures and verification JSON are under `work/gated/characters/body_wave2`. The full masters have 92,494 triangles each. The reference sheets use the four supplied images for comparison only.

## Animation and fit

- All three assemblies use one welded head and body, one material slot, the existing MetaHuman body skeleton and a neutral arm pose. Each master has a hidden armature named `root`. Use Alt+H in Object Mode to reveal it. The separate hair and layered wardrobe are intentionally absent. The base coverage, eyebrows, irises and catchlights are painted on UV1. UV0 retains the source mesh coordinates. A single section or draw call has not been measured.
- Survivor joints retain the Dice positions. The zombie uses P037's male proportions with longer arms, fingers and neck. Preserve those segment lengths when retargeting. Its forward hunch and claw pose live in `preview.py` only. The head follows the body rig, without facial DNA controls or independent gaze. These meshes are ready for animation trials. No locomotion or facial animation has been wired.
- Each `*_fit.npz` stores `rest` and `target` in metres, +Z up, facing -Y. Both arrays follow the 32,334 original Dice body vertices in order. Use `target - rest` for fitting by source surface correspondence. Use the male source for Zombie. The survivor displacements reach 14 mm and 26 mm respectively, so check garments at shoulders, chest and waist. Existing garments have not been refit. The zombie needs its own sleeve lengths. The `source_id` array indexes the original combined Dice mesh for each welded master vertex. It does not index the reduced FBX. `bone_names` and `bone_heads` describe the Blender rest joints.
- Import uses centimetres, up to eight normalized weights per vertex, and the project's `metahuman_base_skel`. UE Interchange warned of invalid bind poses and rebound to time zero. The exporter resets the pose after unit conversion. The final Blender FBX reimport verified evaluated height, both UV channels, the morph, and all 341 joint positions within 0.003 mm. In Unreal the head, pelvis, both wrists, feet and distal middle fingers matched within 0.006 mm. Test representative animations before promoting these assets.

## Weekly plan cross-check

The weekly ledger is historical. For example, Git commit `7acf286` already includes P037 and P038 even though the earlier weekly table calls P037 uncommitted. The new direction is three defaults. This pass does not mark whole plan prompts done.

| Items | What this handoff covers |
|---|---|
| P001–P006, P013 | Existing Mutable outfit and skin pilot preserved. UV1 supplies a standalone smooth painted look for review. |
| P010, P017–P019, P074–P075, P079–P080, P090 | Shared body skeleton for future pose, physics and animation work. No physics asset or retargeter changes. |
| P035–P041 | Reuses the P037 male rest, jaw, tooth and gaunt fields. Wound inserts, stumps, occupations, P036 skin and zombie hair stay separate. |
| P042–P045, P047, P086–P089 | One LOD0 zombie base. The complete clothed and wounded crowd budget, other LODs, Mutable graphs, dismemberment, pool and motion still need separate integration and testing. |
| P155–P164 | Fitting data provided. Existing hair and wardrobe builds unchanged. |
| P165–P166 | One survivor identity per sex and reversible shape adjustments. The original MetaHuman sources remain intact. Eight DNA presets and runtime MeshReshape are outside this three-body pass. |
| P067, P170–P172, P195, P199–P200 | No game promotion, network schema change, packaging, cloth benchmark or crowd FPS claim. |

## Rebuild from the repository root

Use the original Dice pairs in `models/dice` and `models/dice_male` plus the P037 NPZs in `assets/zombies/body`. Run these in order. On a memory-constrained machine finish the Blender work before opening Unreal.

```powershell
$blender = (Get-Content .ws/tools.json | ConvertFrom-Json).blender
$src = 'tools/P256_SurvivorBodies_WaveFour/characters/body_wave2'
python tools/night/turn.py -- $blender -b --factory-startup --python-exit-code 1 --python "$src/build.py" -- Female Male Zombie
python tools/night/turn.py -- $blender -b --factory-startup --python-exit-code 1 --python "$src/export.py" -- Female Male Zombie
python tools/night/turn.py -- $blender -b --factory-startup --python-exit-code 1 --python "$src/preview.py" -- Female,Male,Zombie face,front,back,pose 1
python tools/unreal/live.py run "$src/import_ue.py"
python tools/unreal/live.py run "$src/capture_ue.py"
python "$src/verify.py"
python "$src/sheets.py"
```

Use `CHECK_ONLY=1` on the importer for the saved asset checks alone. Use `KEEP_MASTER=1` to reuse the existing Wave 2 material during reimport. The capture script creates temporary actors and removes them after capture.


## Skin variants

Use material slot 0. The unsuffixed Female and Male instances are White. Assign MI_W2_Female_Black or MI_W2_Male_Black for Black. MI_W2_Zombie is Deceased. All five use the same UV1 master with 2048 × 2048 sRGB base color. Briefs and the female top are baked into the maps. Keep the sex-specific maps paired with their corresponding mesh.

Reference samples from library/references are approximate displayed RGB medians under the original lighting. The chosen base colors compensate for shadows and let scene lights supply highlights.

| Reference | Samples | Base RGB |
|---|---|---|
| ref_female_2.jpg | thigh 227/195/190, knee 210/154/150 | 232/196/189 |
| ref_skin_tone_2.jpg | shaded face 95/72/64 | 106/75/63 |
| ref_body_zombie.jpg | scalp 184/153/135, rib area 81/71/59 | 159/137/119 |

After build.py, refresh only textures and instances with the existing master and render the comparison views from the Blender sources.

```powershell
python tools/unreal/live.py run "$src/import_ue.py" KEEP_MASTER=1 SKINS_ONLY=1
& $blender -b --factory-startup --python-exit-code 1 --python "$src/preview.py" -- Female,Male,Female_Black,Male_Black,Zombie front,face 1
```

## ZombieGrey facial review

This opt-in sculpt derives from Zombie.blend and uses the same body rig. Rebuild from the project root with system Python (Pillow, NumPy, SciPy) and Blender. The reference pass uses manual landmarks for the original 736 by 905 pixel image. It estimates local slopes under upper-left illumination. The skull silhouette measurements are for comparison only. Deep occlusions, mouth, ears and hidden surfaces require anatomical judgement.

```powershell
$src = 'tools/P256_SurvivorBodies_WaveFour/characters/body_wave2'
$blender = (Get-Content .ws/tools.json | ConvertFrom-Json).blender
python "$src/reference.py"
& $blender -b --factory-startup --python-exit-code 1 --python "$src/grey.py"
& $blender -b --factory-startup --python-exit-code 1 --python "$src/export.py" -- ZombieGrey
& $blender -b --factory-startup --python-exit-code 1 --python "$src/preview.py" -- ZombieGrey_LOD0_Deceased,ZombieGrey_LOD0 closed,face,profile,rest,roar 1
python tools/unreal/live.py run "$src/import_ue.py" KEEP_MASTER=1 GREY=1
```

The Deceased preview binds T_W2_Zombie.png on Wave2 UVs in memory. Unreal keeps the clay material for shape review. CloseJaw is 1 for closed and rest, 0 for face and roar. The hunched pose is preview only.

### 90k review and crowd test

The grey LOD0 is 89,980 triangles. oral.py replaces the disconnected source parts and the old bag with a lining attached to the 128-vertex lip loop, individual crowns, upper and lower gums, a tongue, and two separate folds. New vertices have source_id -1. Follow reference.py, grey.py and export.py above, then run the following commands for the posed comparison.

```powershell
& $blender -b --factory-startup --python-exit-code 1 --python "$src/preview.py" -- ZombieGrey_LOD0_Deceased study,bite,roar,rest,face,closed 1
python tools/unreal/live.py run "$src/import_ue.py" KEEP_MASTER=1 GREY=1
python tools/unreal/live.py run "$src/crowd_ue.py" GREY=1
```

ZombieGrey_LOD0_Deceased.blend is a posed review copy with the Wave2 skin packed. The Blender shader uses corner colors for the oral islands. The default skeletal mesh in Grey still has a clay material. The extended neck pose, clavicle rotation and camera framing are for visual inspection. They are not a new rest pose or an animation clip.

The crowd test uses a transient 1920 by 1080 SceneCapture2D in the Unreal editor with the existing MI_W2_Zombie material, one directional light and a grid of static skeletal actors. Each body is about 150 pixels tall. No LOD reduction. The test warms up each count, times four captures per batch with a synchronous pixel read, and records seven batches at each count in each direction. The mean time per capture for each batch is in grey/crowd_ms.json. The output image grey/crowd64.png checks visibility. The timings include submission and synchronization. They are not isolated GPU timestamps or gameplay FPS.

| Visible | Median ms per capture | Added ms over empty |
|---:|---:|---:|
| 0 | 25.81 | 0 |
| 8 | 27.11 | 1.30 |
| 16 | 29.00 | 3.19 |
| 24 | 29.85 | 4.04 |
| 32 | 30.25 | 4.44 |
| 48 | 32.83 | 7.02 |
| 64 | 34.60 | 8.79 |

Local RTX 3050 Laptop 6 GB. The pilot measured 33.36 ms at 32 and 39.00 ms at 64, so allow for variation. Use 16 to 24 full-detail bodies as an initial 30 FPS planning budget if there is 3 to 4 ms of rendering headroom. Test the target map, clothing, animation, AI and shadows separately before setting a cap. Additional crowd LODs are not part of this export.

### Multi-angle revision

The head now starts with the male rest surface from ZombieBody_M.npz. The displacement fields for the resting mouth and the scream are separate. Posed previews use rotations alone. The prior build and source scripts are in work/gated/characters/body_wave2/grey/previous90. The crowd timings above apply to that earlier build.

After rebuilding, run the checks on the reduced mesh. These commands refresh both the neutral comparison and the forward-leaning pose, in clay and with the deceased material.

```powershell
& $blender -b --factory-startup --python-exit-code 1 --python "$src/jaw_check.py"
& $blender -b --factory-startup --python-exit-code 1 --python "$src/preview.py" -- ZombieGrey_LOD0,ZombieGrey_LOD0_Deceased validate,study,bite,rest,roar,face,closed,profile 0.8
& "$src/validation.ps1"
& "$src/validation.ps1" -Suffix _Deceased
```

Anatomy shows the face at zero yaw, true profile, and an orthographic isometric view. Posture adds eye-level three-quarter and two posed views. Each column keeps the camera fixed while CloseJaw changes from 1 to 0. Inspect the nose bridge against the brow, lip contact, lower teeth, submental crease and the transition from the skull into the shoulder. The automated check measures unintended movement from the jaw morph on the neutral rig. It does not test animation playback or assert that the sculpt matches a reference.
