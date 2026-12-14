"""Time transient LOD0 crowds in the live editor. Only transient actors, no level saves."""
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
    import statistics
    import time
    z0 = 48000
    mesh = ue.load_asset(report['ZombieGrey']['path'])
    skin = ue.load_asset('/Game/Authored/Characters/BodyWave2/MI_W2_Zombie')
    assert mesh and skin
    sun = spawn(ue.DirectionalLight,ue.Vector(0,0,z0+300))
    sun.set_actor_rotation(ue.Rotator(0,-36,-100),False)
    cam = spawn(ue.SceneCapture2D,ue.Vector(0,1540,z0))
    cam.set_actor_rotation(ue.Rotator(0,0,-90),False)
    comp = cam.get_component_by_class(ue.SceneCaptureComponent2D)
    comp.set_editor_property('capture_every_frame',False)
    comp.set_editor_property('capture_on_movement',False)
    comp.set_editor_property('fov_angle',80.)
    comp.set_editor_property('capture_source',ue.SceneCaptureSource.SCS_FINAL_COLOR_LDR)
    comp.set_editor_property('always_persist_rendering_state',True)
    rt = ue.RenderingLibrary.create_render_target2d(world,1920,1080,ue.TextureRenderTargetFormat.RTF_RGBA8)
    rt.set_editor_property('target_gamma',2.2)
    comp.set_editor_property('texture_target',rt)
    crowd = []
    for j in range(64):
        # Same projected size at each count, distribute each group of 8.
        i = (j*37+18)%64
        loc = ue.Vector(((i%12)-5.5)*193,0,z0+((i//12)-2.5)*218-91)
        a = spawn(ue.SkeletalMeshActor,loc)
        c = a.skeletal_mesh_component
        c.set_skeletal_mesh_asset(mesh)
        c.set_material(0,skin)
        assert len(report['ZombieGrey']['triangles'])==1
        c.set_visibility(False)
        crowd.append(c)
        if j%4==3: yield
    def batch():
        # Force completion of a batch before reading the clock. Includes
        # render submission, GPU time and one sync per four views.
        start = time.perf_counter()
        for _ in range(4):
            comp.capture_scene()
        ue.RenderingLibrary.read_render_target_pixel(world,rt,960,540)
        return (time.perf_counter()-start)*250
    results = {}
    for n in (0,8,16,24,32,48,64,0,64,48,32,24,16,8,0):
        for i,c in enumerate(crowd):
            c.set_visibility(i<n)
        for _ in range(6):
            yield
        for _ in range(2):
            batch()
            yield
        times = []
        for _ in range(7):
            times.append(round(batch(),3))
            yield
        results.setdefault(str(n),[]).extend(times)
        ue.log('W2_CROWD '+str((n,statistics.median(times))))
        if n==64:
            ue.RenderingLibrary.export_render_target(world,rt,str(GATE),'crowd64.png')
        (GATE/'crowd_ms.json').write_text(json.dumps(results,indent=2))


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



