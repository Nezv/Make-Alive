"""S118 cloth test: gives the imported coat its Chaos Cloth data. In the editor, once -Dice has put the coat in:

    python tools/unreal/live.py run tools/P258_Clothes_WaveTwo/cloth_compare/coat_in.py

The coat is imported like any garment (/Game/Dice/Clothes/SK_coat2): a newer coat goes in with -Dice, then this again.
The cloth collides with her body's own physics shapes (a copy of her mesh is given some only if she has none), so
nothing of hers is changed.
"""
import os

import unreal

COAT = "/Game/Dice/Clothes/SK_coat2"
BODY = "/Game/Characters/Hero/MetaHumans/MHC_HeroFemale/Body/SKM_MHC_HeroFemale_BodyMesh"
COPY = "/Game/Dice/Cloth/SKM_ClothBody"
# cm: held on the bones above PIN, free to move REACH by FREE and below; nothing beyond HALF from her middle (the sleeves)
PIN, FREE, HALF, REACH = (float(os.environ.get("CLOTH_" + name, value)) for name, value in
                          (("PIN", 100), ("FREE", 55), ("HALF", 30), ("REACH", 30)))

assets = unreal.EditorAssetLibrary
coat = assets.load_asset(COAT)
body = assets.load_asset(BODY)
if not coat or not body:
    raise RuntimeError("CLOTH the coat or her body is not in the project: %s, %s" % (COAT, BODY))
physics = body.get_editor_property("physics_asset")
if not physics:
    copy = assets.load_asset(COPY) or assets.duplicate_asset(BODY, COPY)
    physics = copy.get_editor_property("physics_asset")
    if not physics:
        physics = unreal.get_editor_subsystem(unreal.SkeletalMeshEditorSubsystem).create_physics_asset(copy)
    assets.save_loaded_asset(copy)
    assets.save_loaded_asset(physics)
unreal.log("CLOTH collides with %s" % physics.get_path_name())
if not unreal.ClothCompareLibrary.make_coat_cloth(coat, physics, PIN, FREE, HALF, REACH):
    raise RuntimeError("CLOTH the engine made no cloth of the coat")
assets.save_loaded_asset(coat)
unreal.log("CLOTH done")
