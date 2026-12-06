# Characterization, wave one: the shared brief (S065 to S068)

Nez · chat 2026-12-05: "clothing models should fit body models and resize accordingly. I'd like them with hard edges like the male reference."

## Look
- `library/reference/ref_body_male_clothed.jpeg`: the style for **everything**, women's too. Study its wireframe: long clean quad loops, big flat planes, crisp creases, sharp lapel and hem edges, shoes as simple wedges, hair and beard as a few thick pointed locks. Not smooth blobs, not noise.
- `library/reference/ref_body_female_clothed.jpeg`: what the women wear and how their hair falls.
- Semirealistic, cartoonish. Grey clay or a few flat greys by material slot; no textures.

## Inputs (read only, never change them)
- Bodies, no heads, about 1.60 m (male) and 1.46 m (female) to the neck cut: `library/gated/S029/standard_pair/{male,female}_smooth.glb`.
- Faces: `.worktrees/game/models/standard_face/baseline/{male,female}_face.blend`.
- Joint positions measured on both bodies, and where each head sits: `JOINTS` and `HEAD_AT` in `.worktrees/game/tools/unreal/survivors/rig.py`. Use them as landmarks. Another builder works in that tree: only read.
- Blender: `& tools\blender.ps1` gives the path. Always `-b` (no window).

## The head standard comes first (S069)
Nez · chat 2026-12-05: "I'd like to standardize the head first, they should use the scalp as a reference for placement and size, so we don't need to rework anything."

- **S069 builds it** in `tools/wardrobe/head/`, before any hair or beard (S066, S068) starts. Per sex: the scalp surface and the beard surface (the `scalp` and `beard` vertex groups `tools/standard_face/build.py` already puts on the heads), the hairline, the head's width, depth and height measured on the scalp, and one function that places a piece made on the standard head onto any head of the same topology.
- **Hair, beards and hats take placement and size only from it.** Never from world coordinates, the neck or numbers of their own. Each point is stored relative to the scalp or beard surface (nearest triangle, barycentric position, offset along the normal scaled by head size).
- **No rework when heads change.** Face sliders, the baseline and wave-two faces (`models/standard_face/wave2/`), and the head resize coming in S063 must all be followed by rebuilding with no edits. S069 proves it on both face waves, the extreme sliders and a head scaled 15% down.

## Method: measure the body, then loft. Do not sculpt by hand or push primitives around.
1. **Clothes are rings.** Slice the body at stations along each part (torso, each arm, each leg) with a plane across the bone. Take each slice's outline, resample it to a fixed count of points at fixed angles (torso 16 to 24, limb 8 to 12), push them out by an `ease` value per station, and bridge ring to ring. This gives the reference's clean loops and refits any body by itself.
2. **A variant is data.** One builder, and each variant a small table: where it starts and ends, ease per station, collar, opening, cuffs, hem. Collars, lapels, pockets, hoods, belts are small separate lofts placed from the same rings.
3. **Hard edges** are chosen on purpose: mark the hem, cuff, collar, lapel, seam and crease loops sharp; give thickness at every opening; flatten planes between creases.
4. **Hair and beards:** a tight cap grown from the head's scalp or jaw faces, plus 8 to 30 thick tapered locks lofted along curves that start on the cap. Hairline and parting as data. No strands, no particles.
5. Mirror where the design is symmetric.

## Budgets (the game wants about 20,000 triangles a character)
Upper or bottom: 3,000 each at most. Hair: 2,500. Beard: 1,000. A garment stays a separate object from the body.

## Prove it, with your own `check.py`
- Fit: no body vertex pokes through where the piece covers it (ray or BVH test). Beards and hair do not cut into the face.
- Resize: stretch the body (12% wider, 8% shorter, and the reverse), rebuild with no edits, and the fit check still passes.
- Budgets met, no stray or non-manifold geometry beyond intended openings.
- Uppers fit over every bottom of the same body: show one sheet of mixed pairs, or note the other worker has not shipped yet.

## Look at your own work
Passing checks is not looking good. Finish **one** variant well before starting the next (start with the reference's). For each: render front, three-quarter, side and back on the body with the head, set beside the reference, open the picture, write down the three worst defects, fix them. Up to six rounds, then take the best and say what is still wrong. Commit after every finished variant, so a usage limit loses nothing. Be economical: small renders while iterating, don't reread files you have.

## Where your files go (S### is your item). Four workers share this folder.
- Scripts: `tools/wardrobe/S###/` (committed). Built models: `models/wardrobe/S###/` (not in git).
- Pictures: `library/gated/S###/`: one sheet of all variants beside the reference, and one turntable GIF.
- Do not edit PROGRESS.md, VERIFY.md, FIXES.md, CLAUDE.md or another item's folder. Commit with explicit paths only (`git add <paths>` then `git commit -m "..." -- <paths>`); if git reports a lock, wait and retry.
- The Godot project checks do not apply to this work; your `check.py` is the test.
