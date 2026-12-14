"""Verify the assembled meshes in the live editor. Only transient actors, no level saves."""
import json
import os
import traceback
from pathlib import Path
import unreal as ue

ROOT = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir())).parent
GATE = ROOT/'library/gated/characters/body_wave2'
if os.environ.get('GREY')=='1':
    GATE = GATE/'grey'
report = json.loads((GATE/'unreal.json').read_text())
world = ue.get_editor_subsystem(ue.UnrealEditorSubsystem).get_editor_world()
actors = ue.get_editor_subsystem(ue.EditorActorSubsystem)
spawned = []


def spawn(cls,loc):
    a = actors.spawn_actor_from_class(cls,loc,transient=True)
    spawned.append(a)
    return a


def capture():
    z0 = 45000
    for power,pitch,yaw in [(7,-35,-125),(4,-12,-52),(7,-20,70),(2,22,-92)]:
        a = spawn(ue.DirectionalLight,ue.Vector(0,0,z0+250))
        a.set_actor_rotation(ue.Rotator(0,pitch,yaw),False)
        a.get_component_by_class(ue.DirectionalLightComponent).set_editor_property('intensity',power)
    cam = spawn(ue.SceneCapture2D,ue.Vector(0,0,z0))
    comp = cam.get_component_by_class(ue.SceneCaptureComponent2D)
    for k,v in [('capture_source',ue.SceneCaptureSource.SCS_FINAL_COLOR_LDR),
                ('capture_every_frame',False),('capture_on_movement',False),
                ('always_persist_rendering_state',True)]:
        comp.set_editor_property(k,v)
    pp = comp.get_editor_property('post_process_settings')
    for p,n in [('auto_exposure_min_brightness',1.),('auto_exposure_max_brightness',1.),('auto_exposure_bias',0.)]:
        pp.set_editor_property('override_'+p,True)
        pp.set_editor_property(p,n)
    comp.set_editor_property('post_process_settings',pp)
    rt = ue.RenderingLibrary.create_render_target2d(world,640,800,ue.TextureRenderTargetFormat.RTF_RGBA8)
    rt.set_editor_property('target_gamma',2.2)
    comp.set_editor_property('texture_target',rt)
    joints = {}
    for index,(name,data) in enumerate(report.items()):
        x = index*500
        mesh = ue.load_asset(data['path'])
        actor = spawn(ue.SkeletalMeshActor,ue.Vector(x,0,z0))
        c = actor.skeletal_mesh_component
        c.set_skeletal_mesh_asset(mesh)
        assert c.get_material(0).get_name()==('M_W2_GreyClay' if name=='ZombieGrey' else 'MI_W2_'+name)
        for _ in range(8):
            yield
        bones = {}
        for b in ('head','pelvis','hand_l','hand_r','foot_l','foot_r','middle_03_l','middle_03_r'):
            p = c.get_socket_location(b)
            bones[b] = [round(p.x-x,3),round(p.y,3),round(p.z-z0,3)]
        assert 145<bones['head'][2]<175 and 4<bones['foot_l'][2]<12, bones
        joints[name] = bones
        for shot,z,dist in [('front',92,460),('face',{'Female':158,'Male':167,'Zombie':170,'ZombieGrey':169}[name],90)]:
            eye = ue.Vector(x,dist,z+z0)
            cam.set_actor_location_and_rotation(eye,ue.MathLibrary.find_look_at_rotation(eye,ue.Vector(x,0,z+z0)),False,False)
            comp.set_editor_property('fov_angle',20.)
            for _ in range(28):
                comp.capture_scene()
                yield
            ue.RenderingLibrary.export_render_target(world,rt,str(GATE),'UE_'+name+'_'+shot+'.png')
    (GATE/'unreal_joints.json').write_text(json.dumps(joints,indent=2))


done = LIVE.defer()
gen = capture()
def tick(dt):
    try:
        next(gen)
        return
    except StopIteration:
        error = None
    except Exception:
        error = traceback.format_exc()
    ue.unregister_slate_post_tick_callback(handle)
    for actor in reversed(spawned):
        actors.destroy_actor(actor)
    if error:
        done(error)
    else:
        done()


handle = ue.register_slate_post_tick_callback(tick)

