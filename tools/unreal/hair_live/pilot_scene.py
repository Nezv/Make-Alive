"""P156: build the hair material + import the pilot hair, then photograph it on the two MetaHumans (one non-live editor run).

  bash tools/unreal/hair_live/run_ue.sh tools/unreal/hair_live/pilot_scene.py [SHOTS=all|len|dbg|views|col] [BUILD=1]

Pictures land in library/gated/S109/_work/shots/<name>.png; the log in library/gated/S109/_work/pilot_scene_log.txt.
The editor quits itself at the end (or on any error / after a long timeout)."""
import os
import sys
import time
import traceback
from pathlib import Path

import unreal

ROOT = Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())).parent
SHOTS = ROOT / 'library/gated/S109/_work/shots'
B_MASTER = '/Game/Authored/Characters/Hair/M_MAHair_Parametric'
LOGF = ROOT / 'library/gated/S109/_work/pilot_scene_log.txt'
SHOTS.mkdir(parents=True, exist_ok=True)
LEVEL = '/Game/Maps/P156_HairLive'
HEROES = {
    'F': '/Game/Characters/Hero/MetaHumans/MHC_HeroFemale/BP_MHC_HeroFemale',
    'M': '/Game/Characters/Hero/MetaHumans/MHC_HeroMale/BP_MHC_HeroMale',
}
PILOTS = {
    'F': '/Game/Authored/Characters/Hair/Pilot/SKM_Hair_bob_sweep_F',
    'M': '/Game/Authored/Characters/Hair/Pilot/SKM_Hair_quiff_short_M',
}
MI = '/Game/Authored/Characters/Hair/MI_MAHair_Parametric'
WHAT = os.environ.get('SHOTS', 'all')
BUILD = os.environ.get('BUILD', '1') == '1'
YAW = float(os.environ.get('HAIR_YAW', '0'))
LINES = []


def trace(msg):
    with open(LOGF.with_name('tick_trace.txt'), 'a') as f:
        f.write(f"{time.time():.3f} {msg}\n")


def log(*a):
    s = ' '.join(str(x) for x in a)
    LINES.append(s)
    unreal.log('P156 ' + s)
    try:
        LOGF.write_text('\n'.join(LINES), encoding='utf-8')
    except Exception:
        pass


class Scene:
    def __init__(self):
        les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
        les.new_level(LEVEL)
        self.world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
        self.eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
        self.lights = []
        for a in list(self.eas.get_all_level_actors()):     # a kept-open editor may still hold an earlier run's actors
            try:
                a.destroy_actor()
            except Exception:
                pass
        shape = unreal.load_asset('/Engine/BasicShapes/Cube')
        for loc, sc in ((unreal.Vector(0, 0, -5), unreal.Vector(30, 30, 0.1)), (unreal.Vector(0, -260, 150), unreal.Vector(30, 0.1, 6))):
            a = self.eas.spawn_actor_from_class(unreal.StaticMeshActor, loc)
            a.set_actor_scale3d(sc)
            a.static_mesh_component.set_static_mesh(shape)
            try:
                m = a.static_mesh_component.create_dynamic_material_instance(0, unreal.load_asset('/Engine/BasicShapes/BasicShapeMaterial'))
                m.set_vector_parameter_value('Color', unreal.LinearColor(0.06, 0.06, 0.065, 1))
            except Exception as e:
                log('paint', e)
        for cmd in ('r.Streaming.FullyLoadUsedTextures 1', 'r.ForceLOD 0', 'r.HairStrands.Strands 1'):
            unreal.SystemLibrary.execute_console_command(self.world, cmd)
        self.rt = unreal.RenderingLibrary.create_render_target2d(self.world, 1080, 1440, unreal.TextureRenderTargetFormat.RTF_RGBA8)
        cap = self.eas.spawn_actor_from_class(unreal.SceneCapture2D, unreal.Vector())
        self.cap = cap
        self.comp = cap.get_component_by_class(unreal.SceneCaptureComponent2D)
        self.comp.set_editor_property('texture_target', self.rt)
        self.comp.set_editor_property('capture_source', unreal.SceneCaptureSource.SCS_FINAL_COLOR_LDR)
        self.comp.set_editor_property('capture_every_frame', False)
        self.comp.set_editor_property('capture_on_movement', False)
        try:
            self.comp.set_editor_property('always_persist_rendering_state', True)
        except Exception as e:
            log('persist state', e)
        pp = self.comp.get_editor_property('post_process_settings')
        pp.override_auto_exposure_method = True
        pp.auto_exposure_method = unreal.AutoExposureMethod.AEM_MANUAL
        pp.override_auto_exposure_bias = True
        pp.auto_exposure_bias = 12.0
        self.comp.set_editor_property('post_process_settings', pp)
        self.set_lights()
        self.hero = None
        self.groom = []
        self.body = None
        self.hair = None
        self.mid = None

    def set_lights(self, key=6.0, fill=2.0, rim=5.0, sky=0.15):
        def rect(loc, intensity, w, h):
            a = self.eas.spawn_actor_from_class(unreal.RectLight, unreal.Vector(*loc))
            a.set_actor_rotation(unreal.MathLibrary.find_look_at_rotation(unreal.Vector(*loc), unreal.Vector(0, 0, 150)), False)
            c = a.get_component_by_class(unreal.RectLightComponent)
            c.set_editor_property('source_width', w)
            c.set_editor_property('source_height', h)
            c.set_editor_property('intensity', intensity)
            c.set_editor_property('attenuation_radius', 900.0)
        rect((-170, 260, 260), key, 160, 160)
        rect((230, 230, 170), fill, 120, 120)
        rect((60, -190, 240), rim, 100, 100)
        s = self.eas.spawn_actor_from_class(unreal.SkyLight, unreal.Vector(0, 0, 300))
        s.get_component_by_class(unreal.SkyLightComponent).set_editor_property('intensity', sky)

    def put_hero(self, sex):
        if self.hero:
            if self.hair:
                self.hair_actor.destroy_actor()
            self.hero.destroy_actor()
        bp = unreal.EditorAssetLibrary.load_blueprint_class(HEROES[sex])
        self.hero = self.eas.spawn_actor_from_class(bp, unreal.Vector())
        self.hero.set_actor_location(unreal.Vector(0, 0, 0), False, False)
        self.groom, self.body, self.hair, self.mid = [], None, None, None
        for c in self.hero.get_components_by_class(unreal.SceneComponent):
            log(sex, 'component', c.get_name(), c.get_class().get_name(), 'parent', c.get_attach_parent().get_name() if c.get_attach_parent() else '-')
            cname = c.get_class().get_name()
            if cname == 'GroomComponent':
                self.groom.append(c)
            if cname == 'SkeletalMeshComponent':
                c.set_forced_lod(1)
                if c.get_name().lower().startswith('body'):
                    self.body = c
        if self.body is None:
            for c in self.hero.get_components_by_class(unreal.SkeletalMeshComponent):
                self.body = c
                break
        try:
            hb = self.body.get_socket_location('head')
            log(sex, 'head bone at', hb)
        except Exception as e:
            log('head socket', e)
        # the pilot hair, on the body's skeleton
        sk = unreal.load_asset(PILOTS[sex])
        self.hair_actor = self.eas.spawn_actor_from_class(unreal.SkeletalMeshActor, unreal.Vector())
        self.hair_actor.set_actor_location(unreal.Vector(0, 0, 0), False, False)
        self.hair = self.hair_actor.skeletal_mesh_component
        try:
            self.hair.set_skinned_asset_and_update(sk)
        except Exception:
            self.hair.set_editor_property('skeletal_mesh_asset', sk)
        self.hair_actor.attach_to_actor(self.hero, '', unreal.AttachmentRule.KEEP_WORLD, unreal.AttachmentRule.KEEP_WORLD, unreal.AttachmentRule.KEEP_WORLD, False)
        self.hair.set_relative_rotation(unreal.Rotator(0, 0, YAW), False, False)
        # no leader pose: the hair keeps its own reference pose (standing character coordinates, crown z ~170 cm)
        self.hair.set_forced_lod(1)
        self.hair.set_cast_shadow(True)
        trace('B shadow')
        self.mid = self.hair.create_dynamic_material_instance(0, unreal.load_asset(MI))
        trace('C mid')
        log(sex, 'pilot hair', sk.get_name(), 'bounds', sk.get_bounds())

    def groom_vis(self, on):
        for g in self.groom:
            g.set_visibility(on, True)

    def pilot_vis(self, on):
        self.hair.set_visibility(on, True)

    def param(self, **kw):
        for k, v in kw.items():
            self.mid.set_scalar_parameter_value(k, float(v))

    def shoot(self, name, eye, look, fov=26.0):
        e, l = unreal.Vector(*eye), unreal.Vector(*look)
        self.cap.set_actor_location_and_rotation(e, unreal.MathLibrary.find_look_at_rotation(e, l), False, False)
        self.comp.set_editor_property('fov_angle', float(fov))
        return name

    def export(self, name):
        self.comp.capture_scene()
        unreal.RenderingLibrary.export_render_target(self.world, self.rt, str(SHOTS), name + '.png')
        log('SHOT', name)


def wait(n):
    for _ in range(int(n)):
        yield


# 3/4 camera spots (hero faces +Y). Head centre ~ (0,0,155); the bob hangs to ~ z 130.
def cam(kind, sex):
    z = 150 if sex == 'F' else 158
    look = (0, 0, z)
    d = 95
    return {
        'front34': ((-d * 0.62, d * 0.78, z + 8), look),
        'back34': ((d * 0.62, -d * 0.78, z + 8), look),
        'side': ((-d, 0, z + 4), look),
        'front': ((0, d, z + 6), look),
        'back': ((0, -d, z + 6), look),
    }[kind]


def steps(sc):
    for sex in ('F', 'M'):
        sc.put_hero(sex)
        yield from wait(200)       # textures, hair, shaders
        if sex == 'F':
            try:
                st = unreal.MaterialEditingLibrary.get_statistics(unreal.load_asset(B_MASTER))
                log('STATS', 'vs', st.num_vertex_shader_instructions, 'ps', st.num_pixel_shader_instructions, 'samplers', st.num_samplers)
            except Exception as e:
                log('stats', e)
        eye, look = cam('front34', sex)
        # --- stock cards / strands (the MetaHuman grooms) --------------------------------------------------------------
        if WHAT in ('all', 'len'):
            sc.pilot_vis(False)
            sc.groom_vis(True)
            sc.shoot(f'{sex}_stock_strands', eye, look)
            yield from wait(60)
            sc.export(f'{sex}_stock_strands')
            unreal.SystemLibrary.execute_console_command(sc.world, 'r.HairStrands.Strands 0')
            yield from wait(60)
            sc.export(f'{sex}_stock_cards')
            unreal.SystemLibrary.execute_console_command(sc.world, 'r.HairStrands.Strands 1')
            yield from wait(20)
        sc.groom_vis(False)
        sc.pilot_vis(True)
        sc.param(DebugView=0, DecodeVC=0, HairLength=1.0, hairMelanin=0.55, hairRedness=0.22, WhiteAmount=0)
        # --- the lengths ------------------------------------------------------------------------------------------------
        if WHAT in ('all', 'len'):
            for tag, val in (('L100', 1.0), ('L075', 0.75), ('L050', 0.5), ('L030', 0.3), ('L012', 0.12)):
                sc.param(HairLength=val)
                sc.shoot(f'{sex}_new_{tag}', eye, look)
                yield from wait(40)
                sc.export(f'{sex}_new_{tag}')
            sc.param(HairLength=1.0)
        # --- views ------------------------------------------------------------------------------------------------------
        if WHAT in ('all', 'views'):
            for kind in ('front', 'back34', 'back', 'side'):
                e2, l2 = cam(kind, sex)
                sc.shoot(f'{sex}_new_{kind}', e2, l2)
                yield from wait(40)
                sc.export(f'{sex}_new_{kind}')
        # --- debug: vertex colour channels ------------------------------------------------------------------------------
        if WHAT in ('all', 'dbg'):
            sc.shoot(f'{sex}_dbg', eye, look)
            for tag, dv, dec in (('R', 1, 0), ('G', 2, 0), ('B', 3, 0), ('A', 4, 0), ('Gband', 5, 0), ('GbandDec', 5, 1)):
                sc.param(DebugView=dv, DecodeVC=dec)
                yield from wait(40)
                sc.export(f'{sex}_dbg_{tag}')
            sc.param(DebugView=0, DecodeVC=0)
        # --- colour roll (Dice.cpp's three parameters) -------------------------------------------------------------------
        if WHAT in ('all', 'col'):
            sc.shoot(f'{sex}_col', eye, look)
            for tag, kw in (('mel10', dict(hairMelanin=0.1, hairRedness=0.0, WhiteAmount=0)), ('mel50', dict(hairMelanin=0.5, hairRedness=0.0, WhiteAmount=0)),
                            ('mel90', dict(hairMelanin=0.9, hairRedness=0.0, WhiteAmount=0)), ('red80', dict(hairMelanin=0.4, hairRedness=0.8, WhiteAmount=0)),
                            ('white60', dict(hairMelanin=0.6, hairRedness=0.0, WhiteAmount=0.6))):
                sc.param(**kw)
                yield from wait(40)
                sc.export(f'{sex}_col_{tag}')
            sc.param(hairMelanin=0.55, hairRedness=0.22, WhiteAmount=0)
        # --- zombie ---------------------------------------------------------------------------------------------------------
        if WHAT in ('all', 'zom'):
            sc.shoot(f'{sex}_zom', eye, look)
            sc.param(ZombieRagged=0.8)
            yield from wait(40)
            sc.export(f'{sex}_zom_80')
            sc.param(ZombieRagged=0.0)


def main():
    if BUILD:
        sys.path.insert(0, str(ROOT / 'tools/hair'))
        import importlib
        import build_hair_material as B
        importlib.reload(B)
        B.build_all()
        log('build done', B.LOG_LINES)
    sc = Scene()
    gen = steps(sc)
    st = {'t0': time.time(), 'busy': False}

    def tick(_dt):
        if st['busy']:
            return
        st['busy'] = True
        try:
            if time.time() - st['t0'] > 1500:
                raise TimeoutError('p156 scene timeout')
            st['n'] = st.get('n', 0) + 1
            with open(LOGF.with_name('tick_trace.txt'), 'a') as f:
                f.write(f"{time.time():.3f} tick {st['n']}\n")
            next(gen)
        except StopIteration:
            log('ALL DONE')
            finish()
        except Exception:
            log('FAILED', traceback.format_exc())
            finish('FAILED')
        finally:
            st['busy'] = False

    def finish(err=None):
        unreal.unregister_slate_post_tick_callback(handle)
        if 'LIVE' in globals():
            if DONE_CB:
                DONE_CB[0](err)
            return
        unreal.SystemLibrary.quit_editor()
    handle = unreal.register_slate_post_tick_callback(tick)
    if 'LIVE' in globals():
        DONE_CB.append(LIVE.defer())


DONE_CB = []
try:
    main()
except Exception:
    log('FAILED at start', traceback.format_exc())
    if 'LIVE' in globals():
        (DONE_CB or [lambda e=None: None])[0]('FAILED')
    else:
        unreal.SystemLibrary.quit_editor()
