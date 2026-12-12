import unreal, json
from pathlib import Path
ROOT = Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())).parent
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
res = {}
for sex in ("Female", "Male"):
    mesh = unreal.load_asset("/Game/Characters/Hero/MetaHumans/MHC_Hero%s/Body/SKM_MHC_Hero%s_BodyMesh" % (sex, sex))
    a = eas.spawn_actor_from_class(unreal.SkeletalMeshActor, unreal.Vector(0, 0, 0))
    c = a.skeletal_mesh_component
    c.set_skeletal_mesh_asset(mesh)
    d = {}
    for b in ("pelvis", "spine_01", "spine_03", "spine_05", "neck_01", "head", "clavicle_l", "clavicle_r", "upperarm_l", "upperarm_r", "lowerarm_l", "hand_l", "thigh_l", "thigh_r", "calf_l", "foot_l", "ball_l"):
        v = c.get_socket_location(b)
        d[b] = [round(v.x, 1), round(v.y, 1), round(v.z, 1)]
    res[sex] = d
    eas.destroy_actor(a)
(ROOT / "library/gated/characters/M1_pilot/bones.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
