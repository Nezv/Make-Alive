# P336 Gear Wave One — `assets/garments/wave5/`

The six vests and the trekking backpack (and the field jacket once built) from the P332 reduced GLBs, fitted to the
survivor rigs and exported as skinned LOD0–3 GLB/FBX pairs with textures. Built by `tools/P336_Gear_WaveOne/build.py`;
summarised in `assets/garments/wave5/manifest.json`.

## Items

| id | title | kind | folder | textures |
|---|---|---|---|---|
| `vest_0_0` | Harness vest with pouch | vest | `vest_0_0/` | `_shared/vest_atlas/T_vest_{BC,N,ORM}.jpg` |
| `vest_0_1` | MOLLE tactical vest | vest | `vest_0_1/` | shared vest atlas |
| `vest_1_0` | Tactical vest with pouches | vest | `vest_1_0/` | shared vest atlas |
| `vest_1_1` | Plain plate carrier | vest | `vest_1_1/` | shared vest atlas |
| `vest_2_0` | POLICE vest | vest | `vest_2_0/` | shared vest atlas |
| `vest_2_1` | Vest with side pouches | vest | `vest_2_1/` | shared vest atlas |
| `backpack` | Trekking backpack | backpack | `backpack/` | `backpack/T_backpack_{BC,N,ORM}.jpg` |
| `jacket` | Military field jacket | jacket | `jacket/` | `jacket/T_jacket_{BC,N,ORM}.jpg` |

Each item folder has `<item>_<F|M>_master.blend` and, per sex, `SKM_<Cap>_<Sex>_LOD0..3.glb` and `.fbx` (metres GLB,
centimetres FBX like Wave 3/4). Vests are skinned to the survivor rig (`models/dice/her_rig.blend`,
`models/dice_male/his_rig.blend`; 341 bones, 285 groups) with weights transferred from the body skin. The backpack's
weights are 100 % on `spine_03` (its `offset` is in the fit json). Fit reports stay in `work/gated/P336/fit/<item>_<S>.json`.

## Rebuild

From the repository root (`$b = & tools\blender.ps1`):

```powershell
python tools\night\turn.py -- "$b" -b --factory-startup --python-exit-code 1 --python tools\P336_Gear_WaveOne\build.py -- vest_0_0 F
python tools\night\turn.py -- "$b" -b --factory-startup --python-exit-code 1 --python tools\P336_Gear_WaveOne\build.py -- all
python tools\glb_info.py assets\garments\wave5\*\SKM_*.glb
```

`build.py` accepts `<item> <F|M>` pairs or `all` (items: `jacket`, `vest_0_0` … `vest_2_1`, `backpack`). It extracts the
source GLBs from `work/gated/verify/P332/gear_review.zip` into `work/gated/P336/src/` on first use.

## Check and manifest

Plain Python, no Blender:

```powershell
python tools\P336_Gear_WaveOne\check.py                    # check everything
python tools\P336_Gear_WaveOne\check.py --item vest_0_0    # one item
python tools\P336_Gear_WaveOne\check.py --write-manifest   # regenerate manifest.json from fit jsons + GLBs, then check
```

`check.py` parses GLB JSON/BIN with `struct` and reads the rig bones from `work/gated/P336/npz/rig_<S>.npz` (cross-checked
with `dump_rig.log`). Per item and sex it verifies:

- fit json matches `gear.py` (id, sex, kind, title, files, master, 4 textures) and every file exists (FBX has the Kaydara
  binary header, textures are JPEG/PNG);
- `tools/glb_info.py` triangle count equals the fit json `lods[i]`, and the LOD chain strictly decreases (4 LODs);
- one skinned mesh with `JOINTS_0`/`WEIGHTS_0`; the skin's 341 joint names match the survivor rig exactly; every
  weighted joint exists in the rig; weights sum to 1; backpack uses only `spine_03`; vests use several survivor bones;
- one double-sided material `M_<Cap>` with BC/N/ORM slots; the three embedded images equal the texture files on disk
  (SHA-256);
- `manifest.json` lists the item with matching files, LODs, GLB tri counts and textures, and no pending item is listed.

Current result: 14 of 16 item-sex pairs pass, including `jacket` F and M (17986 → 8993 → 4496 → 2248 tris, 87 / 79
weighted bones). `vest_2_0` F and M fail at LOD1–3: the GLBs hold 1020 / 509 / 254 triangles while the fit json says
1021 / 510 / 255 (LOD0 matches at 2043; the Blender export dropped one triangle per decimated LOD). The fit json is
another worker's file (`work/gated/P336/fit/` is not edited here); either the fit json should be updated or build
re-exported. The manifest lists all 8 items and `pending` is empty.

Manifest fields: `items[]` with `id`, `title`, `kind`, `path`, `textures`, `bind` (`type` `skinned` for vests/jacket,
`rigid-bone` + `bone: spine_03` for the backpack, `skeleton: survivor rig (root)`), `sexes.<F|M>` with `master`, `files`,
`lods` (fit json), `glb_tris` (actual GLB counts), `fit_json`, `scale`/`ease` or `bone`/`offset`, and `weights`
(`used_bones`, `bone_count`). `shared_textures` records the vest atlas files with sizes and SHA-256; `pending` lists
unbuilt items. Regenerate with `--write-manifest` after a rebuild or when the jacket lands.

## Previews (Blender 5.3, on the survivor body)

```powershell
$b = & tools\blender.ps1
python tools\night\turn.py -- "$b" -b --factory-startup --python-exit-code 1 --python tools\P336_Gear_WaveOne\preview.py -- work/gated/P336/previews
python work\gated\P336\make_sheets.py
```

`preview.py` opens each survivor rig in rest pose, drops the item's LOD0 GLB on the body skin, lightens the plain body
material and renders Workbench textured `front`, `side`, `back`, `quarter` PNGs (640×800) per item and sex.
`make_sheets.py` (needs Pillow) makes `sheet_<item>.jpg` (F row over M row, 4 views). Outputs are in
`work/gated/P336/previews/` (64 PNGs + 8 sheets, including the jacket); `previews.log` / `previews_jacket.log` hold the
Blender runs. The Blender previews are only for looking: the game check is Unreal's.

Visual note from the previews: `vest_1_0` (both sexes) has a shoulder-strap flap sticking up/floating above the right
shoulder; the other five vests and the backpack sit on the body cleanly.

## Unreal import (orchestrator)

Not run by worker P336b (no Unreal slot/tools); the script below follows `tools/P258_Clothes_WaveFour/garment/import_skm.py`
(FBX skeletal import + LODs via `SkeletalMeshEditorSubsystem`) and `tools/unreal/city_land.py` (texture import), with a
two-sided gear material built like `import_skm.py`'s master:

```powershell
Get-ChildItem env: | Where-Object Name -match '^(CLAUDE|ANTHROPIC)|^TRACEPARENT$' | ForEach-Object { [Environment]::SetEnvironmentVariable($_.Name, $null) }
python tools\unreal\live.py run tools\P336_Gear_WaveOne\import_ue.py [ONLY=vest_0_0,backpack] [SEX=FM]
python tools\unreal\live.py stop
```

`import_ue.py` reads `gear.py` and the fit jsons, then per item imports BC/N/ORM into
`/Game/Authored/Gear/Wave5/<Cap>/T_<prefix>_{BC,N,ORM}` (BC sRGB; N `TC_NORMALMAP` with `flip_green_channel` for glTF's
OpenGL convention; ORM `TC_MASKS`), builds `M_Gear_Wave5` once (two-sided, opaque, skeletal), makes `MI_<Cap>`, and
imports `SKM_<Cap>_<Sex>` from the FBXs onto
`/Game/Characters/Hero/MetaHumans/Common/Female/Medium/NormalWeight/Body/metahuman_base_skel` (the same survivor
MetaHuman skeleton used by Wave Four; the rigs share its 341 bones), then imports LOD1–3 with
`SkeletalMeshEditorSubsystem.import_lod` and assigns `MI_<Cap>` to every slot. The backpack's weights are on `spine_03`,
so it follows the spine as a skeletal mesh; spawned separately, attach it to the `spine_03` socket.

After importing, the orchestrator still has to wire the gear into the survivor character/equipment (no gameplay code
uses `/Game/Authored/Gear/Wave5` yet) and verify in the running game with `python tools\verify.py` (per AGENTS.md:
Blender previews or a passing Python check are not proof; report `NOT IN GAME` until seen in the game). `tools/city.ps1`
rebuilds the seeded city and `unreal.ps1 -Dice` rebuilds the new-game screen's clothes; neither imports wave5 gear, so
run `import_ue.py` after those or before packaging.

## Known gaps

- `vest_2_0` LOD1–3 GLB triangle counts are 1 below the fit json values (check FAIL, see above).
- `jacket` is built and in the manifest/previews but has not been imported or spawned in Unreal.
- `vest_1_0` visual shoulder flap in previews.
- Unreal import script written but untested; no in-game verification or gameplay wiring in this worker's scope.
