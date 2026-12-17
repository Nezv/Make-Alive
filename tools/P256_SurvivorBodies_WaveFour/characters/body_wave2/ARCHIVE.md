# Archive: wave-2 simplified body with the MetaHuman head (12-14 to 12-15)

Archived on 12-17 (Nez): survivors are on the MetaHuman bodies again, with Astra's parametric hair. Nothing here was deleted;
the wave-2 body is still in the project and in the code, off by default.

## Switch
`MA.BodyW2` (console variable, `Survivor/Creation/Dice.cpp`): `0` (default) is the MetaHuman body and face, wave 3's wardrobe;
`1` puts wave 2's body on every survivor (`SKM_W2_Female` / `SKM_W2_Male`, skins `MI_W2_*` and `MI_W2_*_Black`, from
`DA_Survivor_Female/Male` `Wave2Body` and `Wave2BodySkins`). The new-game screen's preview (`Modes.cpp`) flips it to 0 itself.

## What is kept
- Assets: `unreal/Content/Authored/Characters/BodyWave2/`; sources and fit data in `assets/characters/body_wave2/`; the build
  chain in this folder (`build.py`, `export.py`, `import_ue.py`, see `README.md`).
- Data: `Wave2Body`, `Wave2BodySkins`, `Wave2BlackFromSkin` on the survivor data assets (`MASurvivorData.h`, `seed_authored_data.py`).
- Code: the `bW2Body` branch of `UDiceWardrobe::Dress`, which now wears wave 2 **whole** (its welded head and painted skin; the
  MetaHuman face, brows, lashes and stubble hidden). This is the 12-15 form (commit `8dd04074`, Nez: "worn whole").

## The MetaHuman-head-on-simplified-body solution (12-14, commit `b710ddee`)
Removed from `Dress` by `8dd04074`; the full diff is `mh_head_on_w2_body.patch` here. How it worked:
1. `Torso->SetSkeletalMesh(Kit.Wave2Body)` on the Body part, then `Torso->HideBoneByName("head", PBO_None)` hid wave 2's welded
   head; the MetaHuman Face part stayed visible on top (both share the MetaHuman skeleton, so the head lines up at the neck).
2. Followers of the old torso (clothes) get `SetLeaderPoseComponent(Torso, true)` again, because their bone map was made for the old mesh.
3. Skin match at the neck: the body takes the White or Black map (`Wave2BlackFromSkin`) times the rolled tone in
   `Basecolor Global Multiply Post-Bake`. On the Black map the multiplier is eased (`Ease(tone / mapTone, 0.5)`) and the face
   gets `Ease(tone, 0.5)`, so face and body meet in the same brown instead of the face going black.
4. Hair: Astra's parametric hair hangs on the Face's `head` socket (still how it works today, on either body).

Known when it was parked: men's garments clip the wave-2 body; face and body tones still differed on the darkest and lightest
rolls; the hair's sway bones are not driven.

To bring it back: re-apply step 1 and 3 from the patch to `Dress` (the bW2Body branch), keep `Face->SetVisibility(true)`
and skip the "Wave 2 is worn whole" block, and run with `MA.BodyW2 1`.
