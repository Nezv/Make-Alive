# MetaHuman hero (S099): what was found, how it runs

Method (Nez's brief, `docs/prompts/characters_A_metahuman_hero.md`): the playable woman is a MetaHuman Character
made in Unreal 5.8 from a script and a parameter file. Nothing here moves a vertex by coordinates. The old Blender
sculpts (`tools/P256_SurvivorBodies_WaveOne/standard_face`, `standard_survivor`, `body_head`, `wardrobe`, `agy_female_bust/`) stay as they are.

## State, 2026-12-06: blocked on one thing of Nez's
MetaHuman makes two things in Epic's cloud: the face rig (auto-rig) and the skin texture sources. Both need an Epic
account signed in on this PC; none is, so `request_auto_rigging` answers `Login Failed` and the build refuses ("Character
is not rigged"). This holds even for the 29 shipped presets. Everything before that works with no cloud and is built.

### What Nez must do (once, about two minutes)
Close Unreal if it is open, then press:

```powershell
& "C:\Users\Nez\Desktop\GitHub\Make Alive\tools\unreal.ps1" -HeroSignIn
```

The editor opens in a window and Epic's sign-in page opens in the browser. Sign in with the Epic account. If a MetaHuman
licence (EULA) page appears, read it and accept it: it is also the text that says whether a sold game is allowed (see
REPORT.md). The editor closes by itself. The sign-in is kept on this PC. The agent then runs `tools\unreal.ps1 -Hero`
with no window. Nobody needs to type a password into a chat or a file.
If no browser page opens: open `unreal\MakeAlive.uproject`, open `/Game/Characters/Hero/MHC_HeroFemale` (double-click) and
use the sign-in button at the top right of the MetaHuman window.
(`-HeroSignIn` is untested: it needs a person at the screen.)

## What runs
| Command | What |
|---|---|
| `tools\unreal.ps1 -Compile` | needed once after the project file gained `MetaHumanCharacter`, `MetaHumanSDK`, `HairStrands` |
| `tools\unreal.ps1 -Hero` | `build_hero.py`: reads `hero_female.json`, builds `/Game/Characters/Hero/MHC_HeroFemale` and, with the sign-in, the assembled MetaHuman into `/Game/Characters/Hero/MetaHumans`. About 2 minutes, no window |
| `HERO_STAGES=create,face,body,skin,eyes,groom` | env var: runs only those stages (no cloud, no build) |
| `preview.py` | the unrigged character drawn off screen into `work/gated/S099/preview/` (see its header for the run line) |
| `probe_api.py`, `explore.py`, `explore2.py` | how the API was found; left as the record |

`unreal\Content` is generated and wiped by `unreal.ps1 -Build`; run `-Hero` after it.

## The API (Python, editor only: `unreal.MetaHumanCharacterEditorSubsystem`)
Listing of every MetaHuman class: `probe_api.py` writes `unreal\Saved\metahuman_api.txt`. The plugin's own examples:
`Engine\Plugins\MetaHuman\MetaHumanCharacter\Content\Python\examples\*.py`.
- Asset: `AssetTools.create_asset(... asset_class=unreal.MetaHumanCharacter, factory=MetaHumanCharacterFactoryNew)`.
  Edit it only between `try_add_object_to_edit` and `remove_object_to_edit`.
- **Face**: no preset-blend call exists. `get_face_model_coefficients` / `set_face_model_coefficients` (1397 numbers, the
  editor's own face model) and `commit_face_state`. `build_hero.py` mixes the coefficient vectors of shipped presets
  (`/MetaHumanCharacter/Optional/Presets/<Name>`: Ada Aera Aoi Asha Bo Bruce Cameron Celeste Dominic Etta Grace Isaiah
  Jelena Jorge Kelvin Lani Lorenzo Mateo Mikel Omari Orlando Sook-ja Sunita Tuya Trey Victor Vivian Walter Zuri) by weight.
  This is the way to make "different faces" later. Also `translate_face_landmarks` for single features.
- **Body**: `get_body_constraints` / `set_body_constraints` / `commit_body_state`. 35 named measurements with ranges
  (Height 135-220 cm, Waist 55-160, Hip 76-165, Fat, Masculine/Feminine, Muscularity ...); set `is_active` and
  `target_measurement`. Out of range is refused by the script.
- **Skin**: `MetaHumanCharacterSkinSettings` and `commit_skin_settings`. `u`,`v` are the tone chart (0-1; raising `v` lightens);
  roughness only 0.85-1.15; face texture set 0 or 1 (1 looks middle-aged); body texture set 0-8; freckles; accents.
- **Eyes, lashes, teeth**: `commit_eyes_settings`, `commit_head_model_settings`, `commit_makeup_settings`.
- **Grooms**: wardrobe items under `/MetaHumanCharacter/Optional/Grooms/Bindings/<Slot>/WI_*` (Hair, Eyebrows, Beards,
  Mustaches, Peachfuzz, Eyelashes). Add through the **preview** collection (`get_preview_collection`) then
  `on_edit_preview_collection`; colour parameters (Melanin, Redness, Whiteness, Roughness, Lightness, DyeColor, Ombre, Highlights)
  appear after `assemble_for_preview`.
- **Cloud** (need the sign-in): `request_auto_rigging` (JOINTS_ONLY or JOINTS_AND_BLEND_SHAPES), `request_texture_sources`.
  Then `can_build_meta_human` is true and `build_meta_human(params)` builds, with pipeline CINEMATIC / OPTIMIZED / UEFN and
  quality LOW / MEDIUM / HIGH / CINEMATIC.

## Learned the hard way
- Run the stages together from `create`: a character edited twice keeps the first run's grooms beside the second's and the
  hair disappears. `create` deletes and recreates the asset.
- Hair is a groom binding built against her head: after any face change it appears only when that finishes (about 1000
  editor ticks), so `preview.py` waits 1200 ticks before drawing.
- The new level for a picture run must not exist (`preview.py` makes `/Game/Maps/HeroPreview`; delete the file before a re-run or the editor opens the street instead).
- She faces +Y in the editor's world.
- `-NoMetaHumanAccountPortalLoginFallback` keeps a headless run from opening a browser page; without a saved sign-in it fails at once.

## Still to do after the sign-in (S099.3 to .5)
1. `-Hero` with the cloud stages, OPTIMIZED / MEDIUM first; look at what lands in `/Game/Characters/Hero/MetaHumans`.
2. Into the game: the MetaHuman body is on its own skeleton, not the mannequin the animations use. Unreal ships the
   retarget: `/MetaHumanCharacter/Animation/Retargeting/IK_MH_IKRig` and `RTG_MH_IKRig`; the mannequin's IK rig is in the
   Third Person template content. Plan: retarget `ABP_Unarmed`'s animations once (offline) rather than at run time.
   `Walker` and `Survivor` (`unreal\Source\MakeAlive`) set body and head as two skeletal meshes with a leader pose; a
   MetaHuman is body + face + groom components, so they need a small second path, left until the build exists to test against.
3. LODs and cards: the OPTIMIZED pipeline makes game LODs; use card hair (groom LOD settings) beyond the close-up.
4. Pictures: studio sheet (`preview.py` already does the framing) and the street at night and in rain with `Modes`'s lighting.
5. Frame time at 1080p for close, mid, far: the game's existing tooling (S035).

# Clothes and wear (S100): method, state

## Outfit system: Chaos Outfit Asset, not Mutable (decided from the engine, 2026-12-06)
`Engine\Plugins\ChaosOutfitAsset` ships `MakeResizableOutfitTemplate` / `ResizeOutfitTemplate` (nodes `MakeSizedOutfit`,
`GenerateRBFResizingWeights`, `ApplyResizing`, skin-weight transfer) and MetaHuman's own wardrobe (`OA_DefaultGarment`,
`WI_DefaultGarment`) is an Outfit Asset. So: a garment is simulated on several bodies (the "sized sources", our builds),
Unreal resizes between them by RBF and transfers skin weights from the target body. Mutable would need a separately compiled
customizable object and run-time compile, and its clothing modules are experimental. The Unreal side needs S099's MetaHuman
body: **not done, waits for S099's sign-in**.

## What exists (tools/P258_Clothes_WaveThree/characters/garments/)
- `body.py` measures a body (girths, landmark heights); `arrange.py` poses the arms out and lays the flat panels around it;
  `panels.py` + `<name>.json` are the patterns (panels, sewn edge pairs, sizes = measures + ease, `extends`); `fabrics.json`.
- `xpbd.py`: the cloth solver (own position-based solver; spring rest lengths come from the flat panels). Blender's cloth
  was tried first and collapsed in long sewing runs. It simulates at 1.6 cm, then refines twice (to 4 mm, 100k+ triangles).
- `garment.py` (one garment, with pictures), `produce.py` (every pattern on woman, man, broad woman into `models/garments/`).
- Patterns: tee, shirt, jeans, skirt (A-line), hoodie (no hood yet), jacket_work, jacket_leather. `boots.py`: rigid boots
  (the body's lower leg and foot, hull-smoothed, offset, thick sole): toe box and heel are crude.
- `fetch_fabrics.py`: the CC0 fabric sets (see CREDITS.md).

## Not done (state when the usage limit hit)
Finishing (weld, thickness, atlas UVs, decimated game mesh, normal/AO bake, skin weights), the `wear` material and masks,
skin/hair wear, the pictures of every garment on three builds, wear 0/0.5/1, the street at night in rain, frame cost, the
Unreal import. Known flaws: no hood or collar, no kick pleat on the skirt, sleeve-cap seams close to only 1 to 2 cm on some
builds, boots have no heel. `produce.py` may still be running in the background; re-run it, it skips finished garments.
