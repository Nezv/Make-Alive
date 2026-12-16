"""The contact-sheet pictures of the generated people (S100): head and shoulders and full bodies, same light, no window.

    tools/unreal.ps1 -Hero -HeroRender -HeroScript pool_sheet.py          (env below)  then:  python tools/P256_SurvivorBodies_WaveThree/characters/compose_sheet.py <out dir>

It makes its own population (generate.py with SHEET_SEED, not the pool), builds each person as the editor's preview (no
cloud: the preview skin, eyes and groom are the real ones), spawns 16 at a time in a grid, waits for the hair to build, and
writes one PNG per face and per body into SHEET_OUT, plus people.json (what each person is).
Env: SHEET_SEED (default 101), SHEET_COUNT (64), SHEET_BODIES (16: the first N also get a full-body picture),
SHEET_OUT (default work/gated/S100/_work), SHEET_ONLY (P001,P007: just those, for a re-look after a change), SHEET_WAIT (seconds for the hair to build, 90)."""
import json
import os
import runpy
import sys
import time
import traceback
from pathlib import Path

import unreal

HERE = Path(os.path.dirname(os.path.abspath(__file__)))
ROOT = Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())).parent
sys.path.insert(0, str(HERE))
import generate  # noqa: E402  (plain Python: the ranges)

SEED = int(os.environ.get('SHEET_SEED', '101'))
COUNT = int(os.environ.get('SHEET_COUNT', '64'))
BODIES = int(os.environ.get('SHEET_BODIES', '16'))
OUT = Path(os.environ.get('SHEET_OUT', str(ROOT / 'work/gated/S100/_work')))
ONLY = [x for x in os.environ.get('SHEET_ONLY', '').split(',') if x]
OUT.mkdir(parents=True, exist_ok=True)
SPECS = ROOT / 'unreal/Saved/sheet_specs'
SPECS.mkdir(parents=True, exist_ok=True)
BATCH, WARMUP, SETTLE, SPACING = 16, 1200, 30, 260.0
WAIT_S = float(os.environ.get('SHEET_WAIT', '90'))   # seconds the hair gets to build after a batch is spawned


def log(*a):
    unreal.log('HERO ' + ' '.join(str(x) for x in a))


os.environ['HERO_SPECS'] = ''
os.environ.setdefault('HERO_STAGES', 'create,face,body,skin,eyes,groom')
lib = runpy.run_path(str(HERE / 'build_hero.py'), run_name='hero_lib')  # the build functions, nothing run

people = generate.generate(SEED, COUNT, '/Game/Characters/Sheet', 'Sheet_')
if ONLY:
    people = [p for p in people if p['id'] in ONLY]
(OUT / 'people.json').write_text(json.dumps([{k: p[k] for k in ('id', 'sex', 'age')} | {'height': p['body']['constraints']['Height'], 'bmi': p['body']['bmi'],
                                                                                     'skin': [p['skin']['u'], p['skin']['v']], 'face': p['face']['presets'],
                                                                                     'hair': p['groom']['hair'], 'beard': p['groom'].get('beard', {}).get('item'),
                                                                                     'eye': [p['eyes']['primary_color_u'], p['eyes']['primary_color_v'], p['eyes']['iris_pattern']]}
                                                  for p in people], indent=1))

les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
# a level that does not exist yet (an existing one is opened, or the editor stays in the street): the old ones go first
for old in (ROOT / 'unreal/Content/Maps').glob('SheetPreview*.umap'):
    old.unlink()
LEVEL = '/Game/Maps/SheetPreview_%d' % os.getpid()
if not les.new_level(LEVEL):
    unreal.log_error('HERO no new level')
    unreal.SystemLibrary.quit_editor()
world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
sub = unreal.get_editor_subsystem(unreal.MetaHumanCharacterEditorSubsystem)


def spawn(cls, loc, rot=None, scale=None, mesh=None):
    a = eas.spawn_actor_from_class(cls, loc)
    if rot is not None:
        a.set_actor_rotation(rot, False)
    if scale is not None:
        a.set_actor_scale3d(scale)
    if mesh:
        a.static_mesh_component.set_static_mesh(unreal.load_asset(mesh))
    return a


# the same light for everyone: a key from front-left above, a weaker fill from the right, a sky
key = spawn(unreal.DirectionalLight, unreal.Vector(0, 0, 500), unreal.Rotator(0, -38, -70))
fill = spawn(unreal.DirectionalLight, unreal.Vector(0, 0, 500), unreal.Rotator(0, -15, -120))
key.get_component_by_class(unreal.DirectionalLightComponent).set_editor_property('intensity', 7.0)
fill.get_component_by_class(unreal.DirectionalLightComponent).set_editor_property('intensity', 2.5)
sky = spawn(unreal.SkyLight, unreal.Vector(0, 0, 300))
sky.get_component_by_class(unreal.SkyLightComponent).set_editor_property('intensity', 1.5)
spawn(unreal.StaticMeshActor, unreal.Vector(), scale=unreal.Vector(60, 60, 1), mesh='/Engine/BasicShapes/Plane')

FACE_PX, BODY_W, BODY_H = 720, 600, 1200
face_rt = unreal.RenderingLibrary.create_render_target2d(world, FACE_PX, FACE_PX, unreal.TextureRenderTargetFormat.RTF_RGBA8)
body_rt = unreal.RenderingLibrary.create_render_target2d(world, BODY_W, BODY_H, unreal.TextureRenderTargetFormat.RTF_RGBA8)
cap = spawn(unreal.SceneCapture2D, unreal.Vector())
comp = cap.get_component_by_class(unreal.SceneCaptureComponent2D)
comp.set_editor_property('capture_source', unreal.SceneCaptureSource.SCS_FINAL_COLOR_LDR)
comp.set_editor_property('capture_every_frame', False)
comp.set_editor_property('capture_on_movement', False)


def shoot(rt, name, eye, look, fov):
    e, l = unreal.Vector(*eye), unreal.Vector(*look)
    cap.set_actor_location_and_rotation(e, unreal.MathLibrary.find_look_at_rotation(e, l), False, False)
    comp.set_editor_property('texture_target', rt)
    comp.set_editor_property('fov_angle', float(fov))
    comp.capture_scene()
    unreal.RenderingLibrary.export_render_target(world, rt, str(OUT), name + '.png')


def run():
    done = 0
    for b0 in range(0, len(people), BATCH):
        batch = people[b0:b0 + BATCH]
        actors = []
        for i, spec in enumerate(batch):
            path = SPECS / (spec['id'] + '.json')
            path.write_text(json.dumps(spec))
            failed = lib['run_one'](str(path))  # builds the MHC asset (saved)
            if failed:
                log('BUILD FAILED', spec['id'])
            ch = unreal.load_asset('%s/MHC_%s' % (spec['package'], spec['name']))
            assert sub.try_add_object_to_edit(ch)
            sub.assemble_for_preview(character=ch)
            x, y = (i % 4) * SPACING, (i // 4) * SPACING
            actor = sub.spawn_meta_human_actor(character=ch)
            actor.set_actor_location(unreal.Vector(x, y, 0), False, False)
            actors.append((spec, ch, actor, x, y))
        log('batch spawned', b0, len(actors), '- waiting for the hair')
        t0, n = time.time(), 0
        while n < WARMUP or time.time() - t0 < WAIT_S:  # the hair builds in the background: ticks AND seconds
            n += 1
            yield
        for spec, ch, actor, x, y in actors:
            h = float(spec['body']['constraints']['Height'])
            for _ in range(SETTLE):
                yield
            z = h - 14.0
            shoot(face_rt, spec['id'] + '_face', (x, y + 125, z), (x, y, z), 27)
            if b0 + actors.index((spec, ch, actor, x, y)) < BODIES:
                shoot(body_rt, spec['id'] + '_body', (x, y + 400, h * 0.5), (x, y, h * 0.5), 15.5)
            done += 1
            log('SHOT', spec['id'], done, '/', len(people))
        for spec, ch, actor, x, y in actors:
            sub.remove_object_to_edit(ch)
            actor.destroy_actor()
        yield
    log('SHEET done')


gen = run()


busy = False


def tick(_dt):
    global handle, busy
    if busy:  # building a character pumps the editor's ticks: this tick is inside the generator already
        return
    busy = True
    try:
        next(gen)
    except StopIteration:
        unreal.unregister_slate_post_tick_callback(handle)
        unreal.SystemLibrary.quit_editor()
    except Exception:
        unreal.log_error(traceback.format_exc())
        unreal.unregister_slate_post_tick_callback(handle)
        unreal.SystemLibrary.quit_editor()
    finally:
        busy = False


handle = unreal.register_slate_post_tick_callback(tick)
