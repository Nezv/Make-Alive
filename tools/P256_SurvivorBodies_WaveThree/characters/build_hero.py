# Builds the hero woman (S099) from hero_female.json, as a MetaHuman Character in Unreal 5.8. No window.
#   tools\unreal.ps1 -Hero            (runs this in the editor's Python)
# Stages (env HERO_STAGES, comma separated; default all but build): create face body skin eyes groom cloud build
# Every number about her is in hero_female.json. The two cloud steps (auto-rig and texture download, in `cloud`) need
# an Epic sign-in on this PC: see NOTES.md. Without it the run says so and stops before `build`.
import json
import os
import unreal

HERE = os.path.dirname(os.path.abspath(__file__))
# HERO_SPECS: parameter files to build, one after another, separated by ';' (S100's pool: pool/P001.json ...). Default: the hero.
SPEC_PATHS = [p for p in os.environ.get('HERO_SPECS', os.path.join(HERE, 'hero_female.json')).split(';') if p]
SPEC = None
STAGES = [s for s in os.environ.get('HERO_STAGES', 'create,face,body,skin,eyes,groom,cloud,build').split(',') if s]
PRESETS = '/MetaHumanCharacter/Optional/Presets/'
GROOMS = '/MetaHumanCharacter/Optional/Grooms/Bindings/'

sub = unreal.get_editor_subsystem(unreal.MetaHumanCharacterEditorSubsystem)
tools = unreal.AssetToolsHelpers.get_asset_tools()
ar = unreal.AssetRegistryHelpers.get_asset_registry()


def log(*a):
    unreal.log('HERO ' + ' '.join(str(x) for x in a))


def asset_path():
    return '%s/MHC_%s' % (SPEC['package'], SPEC['name'])


def get_character():
    # `create` starts her from nothing every time: a character edited twice keeps the first run's grooms beside the second's.
    if 'create' in STAGES and unreal.EditorAssetLibrary.does_asset_exist(asset_path()):
        unreal.EditorAssetLibrary.delete_asset(asset_path())
    ch = unreal.EditorAssetLibrary.load_asset(asset_path()) if unreal.EditorAssetLibrary.does_asset_exist(asset_path()) else None
    if ch is None:
        ch = tools.create_asset(asset_name='MHC_' + SPEC['name'], package_path=SPEC['package'],
                                asset_class=unreal.MetaHumanCharacter,
                                factory=unreal.new_object(type=unreal.MetaHumanCharacterFactoryNew))
    return ch


def stage_face(ch):
    """The face: the presets' coefficient vectors mixed by weight (the editor's own face model)."""
    w = SPEC['face']['presets']
    total = float(sum(w.values()))
    mix = None
    for name, wt in w.items():
        p = unreal.load_asset(PRESETS + name)
        assert p, 'no preset ' + name
        assert sub.try_add_object_to_edit(p), 'cannot open preset ' + name
        co = list(sub.get_face_model_coefficients(p))
        sub.remove_object_to_edit(p)
        if mix is None:
            mix = [0.0] * len(co)
        assert len(co) == len(mix)
        for i, v in enumerate(co):
            mix[i] += v * wt / total
    sub.set_face_model_coefficients(ch, mix)
    sub.commit_face_state(ch)
    fe = ch.face_evaluation_settings
    fe.head_scale = SPEC['face'].get('head_scale', 1.0)
    log('face mixed', w, len(mix), 'coefficients')


def stage_body(ch):
    want = SPEC['body']['constraints']
    cons = list(sub.get_body_constraints(ch))
    for c in cons:
        if str(c.name) in want:
            c.is_active = True
            c.target_measurement = float(want[str(c.name)])
            if not (c.min_measurement <= c.target_measurement <= c.max_measurement):
                if 'id' not in SPEC:  # a generated person (S100) is cut to what the editor allows; the hero must be in range
                    raise AssertionError('%s out of range' % c.name)
                clamped = min(c.max_measurement, max(c.min_measurement, c.target_measurement))
                log('CLAMP', SPEC['name'], c.name, c.target_measurement, '->', clamped)  # the pool's draws are cut to what the editor allows
                c.target_measurement = clamped
    sub.set_body_constraints(ch, cons)
    sub.commit_body_state(ch)
    log('body', want)


def stage_skin(ch):
    s = SPEC['skin']
    sp = unreal.MetaHumanCharacterSkinProperties()
    sp.u, sp.v, sp.roughness = s['u'], s['v'], s['roughness']
    sp.face_texture_index, sp.body_texture_index = s['face_texture_index'], s['body_texture_index']
    sp.show_top_underwear = SPEC.get('sex', 'female') == 'female'
    fr = unreal.MetaHumanCharacterFrecklesProperties()
    fr.density, fr.strength = s['freckles']['density'], s['freckles']['strength']
    fr.saturation, fr.tone_shift = s['freckles']['saturation'], s['freckles']['tone_shift']
    acc = unreal.MetaHumanCharacterAccentRegions()
    for region, (light, red, sat) in s['accents'].items():
        r = unreal.MetaHumanCharacterAccentRegionProperties()
        r.lightness, r.redness, r.saturation = light, red, sat
        setattr(acc, region, r)
    ss = unreal.MetaHumanCharacterSkinSettings()
    ss.skin, ss.freckles, ss.accents = sp, fr, acc
    ss.enable_texture_overrides = False
    ch.preview_material_type = unreal.MetaHumanCharacterSkinPreviewMaterial.EDITABLE
    sub.commit_skin_settings(ch, ss)
    log('skin', s['u'], s['v'])


def stage_eyes(ch):
    e = SPEC['eyes']
    es = ch.eyes_settings
    for eye in (es.eye_left, es.eye_right):
        iris = eye.iris
        iris.pattern = getattr(unreal.MetaHumanCharacterEyesIrisPattern, e['iris_pattern'])
        iris.primary_color_u, iris.primary_color_v = e['primary_color_u'], e['primary_color_v']
        iris.limbal_ring_size = e['limbal_ring_size']
        eye.sclera.vascularity_intensity = e['sclera_vascularity_intensity']
    sub.commit_eyes_settings(ch, es)
    hm = ch.head_model_settings
    h = SPEC['head_model']
    hm.eyelashes.type = getattr(unreal.MetaHumanCharacterEyelashesType, h['eyelashes_type'])
    hm.eyelashes.melanin = h['eyelashes_melanin']
    hm.eyelashes.enable_grooms = h['eyelashes_enable_grooms']
    sub.commit_head_model_settings(meta_human_character=ch, head_model_settings=hm)
    log('eyes and head model')


def add_groom(ch, folder, item):
    """Through the preview collection (the instance parameters live there), then handed back to the asset's own.
    The wardrobe folder is not always the slot's name ('Beards' holds the 'Beard' slot): both are tried."""
    wi = unreal.load_asset(GROOMS + folder + '/' + item)
    assert wi, 'no wardrobe item ' + folder + '/' + item
    col = sub.get_preview_collection(ch)
    for slot in dict.fromkeys([folder, folder.rstrip('s')]):
        try:
            key = col.try_add_item_from_wardrobe_item(slot_name=slot, wardrobe_item=wi)
        except Exception as e:  # noqa: BLE001
            log('  slot', slot, 'refused', item, '-', str(e)[:80])
            continue
        if key is None:
            continue
        ok = col.default_instance.try_add_slot_selection(
            selection=unreal.MetaHumanPipelineSlotSelection(slot_name=slot, selected_item=key))
        assert ok, 'cannot select ' + item
        return key
    raise AssertionError('cannot add ' + item)


def set_params(ch, key, values):
    path = unreal.MetaHumanPaletteItemPath(item_key=key)
    done = []
    for p in sub.get_preview_collection(ch).default_instance.get_instance_parameters(item_path=path):
        n = str(p.name)
        log('  param', n)
        if n in values:
            p.set_float(value=float(values[n]))
            done.append(n)
    return done


def stage_groom(ch):
    g = SPEC['groom']
    hair = add_groom(ch, 'Hair', g['hair'])
    brow = add_groom(ch, 'Eyebrows', g['eyebrows'])
    add_groom(ch, 'Peachfuzz', g['peachfuzz'])
    beard = add_groom(ch, g['beard']['slot'], g['beard']['item']) if 'beard' in g else None
    sub.on_edit_preview_collection(ch)  # the preview's choices into the asset, so they are saved
    sub.assemble_for_preview(character=ch)  # the parameters exist only once the instance is assembled
    log('hair params set', set_params(ch, hair, g['hair_params']), 'eyebrow', set_params(ch, brow, g['eyebrow_params']),
        'beard', set_params(ch, beard, g['beard']['params']) if beard else '-')
    sub.on_edit_preview_collection(ch)  # again: the parameter values too


def stage_cloud(ch):
    """Epic's cloud: the face rig and the texture sources. Needs the Epic sign-in (NOTES.md)."""
    rp = unreal.MetaHumanCharacterAutoRiggingRequestParams()
    rp.blocking, rp.report_progress = True, False
    rp.rig_type = unreal.MetaHumanRigType.JOINTS_ONLY
    sub.request_auto_rigging(ch, rp)
    tp = unreal.MetaHumanCharacterTextureRequestParams()
    tp.blocking, tp.report_progress = True, False
    sub.request_texture_sources(ch, tp)
    log('cloud done: can build', sub.can_build_meta_human(ch), 'hi-res textures', ch.has_high_resolution_textures)


def stage_build(ch):
    if not sub.can_build_meta_human(ch):
        raise RuntimeError('not ready to build: the cloud steps did not run (no Epic sign-in? NOTES.md)')
    b = SPEC['build']
    bp = unreal.MetaHumanCharacterEditorBuildParameters()
    bp.pipeline_type = getattr(unreal.MetaHumanDefaultPipelineType, b['pipeline'])
    bp.pipeline_quality = getattr(unreal.MetaHumanQualityLevel, b['quality'])
    bp.absolute_build_path, bp.common_folder_path = b['path'], b['common']
    bp.enable_wardrobe_item_validation = False
    sub.build_meta_human(character=ch, params=bp)
    # (the last build's folder is deleted on disk before the run, by the one who runs it: deleting 234 loaded packages in the editor crashed it)
    # the build makes its assets in memory; a commandlet leaves without saving them, so the next picture run found the old files
    unreal.EditorAssetLibrary.save_directory(b['path'], only_if_is_dirty=False, recursive=True)
    unreal.EditorAssetLibrary.save_directory(b['common'], only_if_is_dirty=False, recursive=True)
    log('built into', b['path'])


def run_one(path):
    global SPEC
    SPEC = json.load(open(path))
    ch = get_character()
    log('character', ch.get_path_name(), 'stages', STAGES)
    assert sub.try_add_object_to_edit(ch), 'cannot open the character for editing'
    failed = False
    try:
        for st in STAGES:
            if st == 'create':
                continue
            try:
                globals()['stage_' + st](ch)
                log('stage ok', st)
            except Exception as e:  # keep going: later stages that do not depend on this one still tell something
                failed = True
                log('stage FAILED', st, '-', e)
    finally:
        sub.remove_object_to_edit(ch)
        unreal.EditorAssetLibrary.save_asset(asset_path())
    return failed


if __name__ == '__main__':  # also imported by build_pool.py and pool_sheet.py, which run nothing
    any_failed = False
    for sp in SPEC_PATHS:
        any_failed = run_one(sp) or any_failed
    unreal.log('HERO done' + (' with failures' if any_failed else ''))
