"""P011 probe: the imported pose's local bone transforms against the skeleton's reference pose (live.py run)."""
import unreal
A = unreal.AnimationLibrary
anim = unreal.load_asset("/Game/Authored/Animations/MenuPoses/Her/AS_Melee_11_bat_shoulder")
mesh = unreal.load_asset("/Game/Characters/Hero/MetaHumans/MHC_HeroFemale/Body/SKM_MHC_HeroFemale_BodyMesh")
skel = mesh.get_editor_property("skeleton")
names = [str(n) for n in A.get_animation_track_names(anim)] if hasattr(A, "get_animation_track_names") else []
unreal.log("PROBE tracks %d %s" % (len(names), names[:12]))
ref = mesh.get_editor_property("ref_skeleton") if False else None
for b in ("root", "pelvis", "spine_01", "spine_05", "clavicle_r", "upperarm_r", "lowerarm_r", "hand_r", "thigh_l", "calf_l", "foot_l", "head"):
    try:
        t = A.get_bone_pose_for_time(anim, b, 0.0, False)
        unreal.log("PROBE %s loc=%s rot=%s scale=%s" % (b, t.translation, t.rotation.rotator(), t.scale3d))
    except Exception as e:
        unreal.log("PROBE %s err %s" % (b, e))
try:
    for b in ("pelvis", "spine_01", "upperarm_r", "hand_r", "thigh_l", "calf_l", "head"):
        i = skel.get_reference_pose  # placeholder
except Exception:
    pass
# reference pose through the mesh: bone transforms of a spawned component at rest are not needed: use the skeleton's ref pose
try:
    rp = unreal.AnimationLibrary.get_bone_pose_for_time  # noqa
    ref_anim = unreal.load_asset("/Game/Characters/Mannequins/Anims/Unarmed/MM_Idle")
    for b in ("pelvis", "spine_01", "upperarm_r", "hand_r", "thigh_l", "calf_l", "head"):
        t = A.get_bone_pose_for_time(ref_anim, b, 0.0, False)
        unreal.log("PROBE idle %s loc=%s rot=%s" % (b, t.translation, t.rotation.rotator()))
except Exception as e:
    unreal.log("PROBE idle err %s" % e)
