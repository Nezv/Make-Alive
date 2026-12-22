# Tripo garments to game meshes (P258, Wave Four)

From a Tripo garment in `library/references/` to `/Game/Authored/Clothes/<Item>/SM_<Item>`, four LODs. `items.py`
lists the garments and what differs between them; `P258_ITEM` picks one (default `jacket`).

| Item | Source | Inside that goes |
|---|---|---|
| `jacket` | `ref_3D_woman_jacket.glb` (4.86 M triangles, stands turned: `turn=-19.5`) | a dress form fused to it (`segment='form'`) |
| `sweatshirt` | `ref_3D_sweatshirt.glb` (2.45 M triangles, stands turned: `turn=-18.5`; Tripo's second take, at +x, cut out of the file) | the inner wall of a double-walled shell, and the cuff cups (`segment='shell'`) |
| `zippered` | `ref_3D_zippered.glb` (4.99 M triangles, facing -x: `turn=90`) | the lining of a double-walled shell (`segment='shell'`) |

Run in this order from the repository root (`B` = Blender 5.3, each through `tools/night/turn.py --`; set `P258_ITEM`
for every step, `P258_ITEM=sweatshirt` on the `live.py` line):

| Step | Command | Writes (`work/gated/P258_<item>/`) |
|---|---|---|
| 1 | `B -b --factory-startup --python prep.py` | `cache/source.blend`, `cache/mesh.npz` |
| 1b | `B ... --python sides.py` (shells only) | `cache/sides.npz`: how open each side of 200k faces is |
| 2 | `python segment.py` (numpy, scipy) | `cache/keep.npy`: the faces that stay, and the band of the inside behind the openings |
| 3 | `B ... --python reduce.py` | `cache/reduce.blend`: `closed` (all of it, textured), `lod0` (50,000 triangles), `grid` (the light outside `fit.py` works on) |
| 4 | `B ... --python bake.py` | `textures/<item>_{basecolor,normal,orm}.png` (2048 px), `cache/bake.blend` |
| 5 | `B ... --python lods.py` | `<item>_LOD0-3.glb`, `<item>_lods.txt`, `cache/gltf/` |
| 6 | `python tools/unreal/live.py run .../import_ue.py` | `SM_<Item>` with its LODs, `MI_<Item>`, three textures |
| 7 | `python tools/unreal/live.py run .../shots_ue.py`, `python sheet.py` | `shots/lod<n>_<angle>[_wire].png`, `<item>_lods_<angle>.jpg` |

`live.py` keeps the editor open headless (`-RenderOffScreen -unattended`, no window); the shots still draw, through
SceneCapture in Simulate. `--show` gives a window.

Then `python tools/publish.py P258` (into `library/outputs/P258_Clothes/WaveFour`).

**Where a garment stops looking like its source** is a question for the stage pictures: the same angle and light at every
step. `stages.py` (Blender: source, LOD0, clay, fitted, rest) and `shots_ue.py STAGES=1 SEX=F` (Unreal: static mesh,
skinned mesh, Mutable's result).

Why this way:

- `prep.py` turns the source to face the front (`turn`: the angle at which the garment fits its own mirror image best). Two of the
  three stood 18-20 degrees round: one sleeve pointed back, the other forward, and the straight arm came out through the
  front of the left sleeve on every body.
- What goes is found, not guessed. Faces joined across creases under 4 degrees make smooth regions.
  - Jacket: the region most of the sternum's frontmost faces fall on is the form; the flat downward discs closing the
    cuffs go too.
  - Sweatshirt: there is no form. The body and hood are cloth with two walls about 1 cm apart (at its size), the sleeves
    solid. For two faces back to back, the one more rays get away from is the outside (`sides.py`); regions add up
    these votes, undecided ones take the side of the nearest decided one across the fewest creases.
  - Zippered jacket: a shell like the sweatshirt.
- LOD0 is the source itself, reduced: `reduce.py` smooths off detail finer than a few millimetres (the normal map carries
  it) and collapses edges, which puts triangles where the cloth bends. Before 12-21 LOD0 was an even grid of about 26,000
  triangles laid over the garment (QuadriFlow): it rounded every fold, the ribs of the hem and cuffs and the zip, and that
  was the low-poly look.
- The bake reads the closed source, so rays at the rims never miss. The UV charts are the six axis directions,
  smoothed, so they follow the garment's panels; a chart that is not a disc, or that flattens folded over or out of
  scale, is halved until each flattens cleanly.
- Tripo painted light into its colour (white streaks along the folds: the silver look). `bake.py` takes it out (`delight`),
  moves the roughness into the cloth's range (`roughness`), caps the metal (`metallic`), and the zippered jacket's silver
  becomes charcoal leather (`albedo`). `specular` goes into the material instance: at the engine's 0.5 the New Game screen's
  lamps still drew cotton as satin.
- LOD1-3 take 40 %, 16 % and 6 % of LOD0's triangles and keep its UVs: one material for all four.
- The static meshes above (`/Game/Authored/Clothes/<Item>/SM_<Item>`) keep the shape Tripo gave them. The worn
  versions are fitted and skinned below.

## Worn by the survivors (fitted, skinned, layered, resized)

```
python tools/night/turn.py -- <blender> -b --python poses.py                     the ten melee poses, once
P258_ITEM=<item> SEX=F|M  ... --python fit.py                                    fit and skin one garment to one body
P258_ITEM=<item> SEX=F|M  ... --python fitview.py -- <stem> fit rest <pose>      check pictures (internal: Blender)
P258_ITEM=<item> SEX=F|M  ... --python export.py                                 FBXs and the hide volume
SEX=F|M  ... --python body_shapes.py [-- sheet]                                  the body shapes' field, once per sex
python tools/unreal/live.py run tools/P258_Clothes_WaveFour/garment/import_skm.py [ONLY=] [SEX=FM]
python tools/unreal/live.py run tools/P258_Clothes_WaveFour/garment/import_shapes.py [SEX=FM]     shapes on the body and the Wave Three clothes
python tools/unreal/live.py run tools/P258_Clothes_WaveThree/characters/mutable/build_pilot.py SEX=FM
python tools/unreal/live.py run tools/P258_Clothes_WaveThree/characters/mutable/compile_pilot.py
python tools/P258_Clothes_WaveFour/garment/verify_outer.py --garments            in the game: each garment on each shape, next to its source
python tools/P258_Clothes_WaveFour/garment/verify_outer.py                       in the game: the group, survivors 1-3 in the three garments
```

- `fit.py` fits the garment to the MetaHuman body of `her_rig.blend` / `his_rig.blend`: a scale and a height for the chest's
  girth with the item's ease (`items.FITS`; the hooded sweatshirt is hung by its armpit, `pit_below`, since its hood
  would rest on the shoulders), the body's arms turned into the sleeves (upper arm, then forearm, laid along the
  sleeve's centreline, from the shoulder joint, by least squares), then a smooth let-out (a membrane: one
  displacement field, no single-vertex pushes) until the cloth is 10 mm off the skin and 7 mm off the polo. The
  sleeves are let out in front of their own arm too: cloth beside an arm was clear of it and still did not cover it. The
  MetaHuman body stops at the neck, so a neck tube and a head ellipsoid stand in for the head. All of it is worked out
  on `grid` and carried to every LOD.
- Weights: each sleeve takes the weights of the skin with any share of its arm (the shoulder's mixed skin too, so the
  top of the sleeve turns as the shoulder under it does), the trunk the trunk's, neck and head; right round the armpit
  (`pit_reach`, 9 cm) the mix of the two is chosen per vertex over the ten New Game melee poses (`poses.py`), so that
  the armpit neither sinks into the chest nor the sleeve into the trunk's cloth. Which cloth is sleeve and which is trunk is
  one smooth field over the surface, so there is no jump between neighbours. The rest shape is the fitted shape with the
  pose taken off (inverse skinning).
- Tripo makes a loose sleeve and the garment's side one piece where they hang against each other. With the arm out, that
  bridge can become a frill under the arm. Where arm and trunk weights would pull a place more than 6 cm apart (`FIT['fused']`),
  `part.py` cuts every LOD along the border, joins the pieces of each opening's rim, draws it even and closes it with
  the least cloth. A garment that stands straight does not need it, so none of the three is cut now (the jacket's limit is
  12 cm: its cut left a ragged hole under the man's arm, and uncut it only stretches a little there). It stays for the next garment.
- `press.py` goes over each finished LOD once more, from the body's side: wherever skin or polo still stands through the cloth or is
  under 3 mm from it, the cloth is let out in a wide soft push (a breast came through between the grid's points).
- `export.py`'s hide volume fills everything from 12 mm inside the skin to 40 mm past the garment (`hide_over`: the
  polo's puffed sleeve came through the cloth at the shoulder). Trunk skin counts as covered
  under trunk cloth only (a sleeve hanging beside the hip is not over it), a hand never, only with the cloth straight out from it
  (`FACING`; the upper arm's inner side always: the sleeve and the side are one piece there, and the bare arm showed through an open
  front), and not within 25 mm of the hem, the cuffs, the neck or an open front (`hide_trim`; 60 mm for the open jacket, where the
  polo's large triangles were cut into view), so the cut never shows. In the Mutable objects it clips the
  skin, the polo (tagged `Under`) and the jeans' waist under the garment, so no layer underneath can come through the
  garment in any pose: layers never go inside one another, only the garment itself can fold through itself.
- The volume is remeshed into **one closed skin** (0 open or doubled edges, or `export.py` stops). Mutable counts the faces above
  a point to tell inside from outside: an open edge, or an arm's shell running through the trunk's, turned the count over in
  a column below or above it. That made the holes in the jeans' thighs, the polo's open chest and the specks on the cloth.
  Mutable says so in the log: `Mesh operation with a mesh that is not closed as required`.
- The hood is worn up: the dice screen hides the hair under it.
- `fit.py` logs, per pose: cloth vertices inside the body, the deepest, and the garment's own crossings.
  Skinning cannot keep a deep armpit fold apart in the strongest poses (axe and katana); a corrective shape per pose
  is the next step, if the dice screen shows it.

### One garment, any body

`body_shapes.py` makes one smooth field per sex for Slim, Heavy and Broad: how far any place on or near the skin moves. The body
and every garment take the same field as morph targets, so the cloth keeps its distance to the skin whatever the mix, and one
garment asset per sex fits them all. Mutable applies them through three float parameters (`BodySlim`, `BodyHeavy`,
`BodyBroad`, 0-1), at run time, in the packaged game; at 0 they cost nothing.

- `MA.Build` (`Own`, `Slim`, `Heavy` or `Broad`; several joined by `+` go to the survivors in turn) sets them. **`Own` is the default and draws the body as before**: the game's
  survivors have no body shape of their own yet, only sex and a uniform scale by height.
- Limits: the field covers the trunk, arms and legs. Head, neck, hands and feet keep their size, and it fades out over 9 cm at the seam
  with the head's mesh, which reaches down over the collarbones and is not reshaped; joints stay, so a different
  height is still the uniform scale.
- Not used, and why: Mutable's Mesh Reshape binds each vertex to the one nearest triangle (loose cloth breaks into facets);
  Chaos Outfit's and MetaHuman's outfit resizing work out their weights in the editor.
- `SKM_Body_<S>` (the body with the shapes) is a copy of a licensed asset: not in git, made by `import_shapes.py` on each PC.
  Without it the build stops with an error that names it.

### Traps

- `compile_pilot.py` compiles with full optimisation, as packaging does. Without it Mutable works out every clip (7 per look, each on 4 LODs) again for
  each survivor, instead of once when compiling. The uncooked game compiles for itself (`Dice.cpp`, `PrepareMutable`): fully optimised
  too, or it draws `compiled without optimization` and each update takes 3-10 s.
- Mutable keeps a CO's compiled data in the DDC by the CO's version id, and the game takes a stale one; `compile_pilot.py`
  therefore marks the COs modified and saves them.
