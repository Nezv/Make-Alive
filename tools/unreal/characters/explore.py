# First look at what a MetaHuman Character offers from a script (no window). Prints HERO lines into the log.
import unreal

sub = unreal.get_editor_subsystem(unreal.MetaHumanCharacterEditorSubsystem)
tools = unreal.AssetToolsHelpers.get_asset_tools()
PRE = '/MetaHumanCharacter/Optional/Presets/'

def log(*a):
    unreal.log('HERO ' + ' '.join(str(x) for x in a))

ch = tools.create_asset(asset_name='Explore', package_path='/Game/Characters/Scratch',
                        asset_class=unreal.MetaHumanCharacter, factory=unreal.new_object(type=unreal.MetaHumanCharacterFactoryNew))
log('asset', ch)
log('editing', sub.try_add_object_to_edit(ch))
co = sub.get_face_model_coefficients(ch)
log('face coefficients', len(co), list(co[:12]))
for c in sub.get_body_constraints(ch):
    log('constraint', c.name, c.is_active if hasattr(c, 'is_active') else '?', c.target_measurement, c.min_measurement, c.max_measurement)
log('fixed_body_type', ch.fixed_body_type)
col = ch.internal_collection
log('slots', list(col.get_slot_names()))
for s in col.get_slot_names():
    log('slot', s, [str(k) for k in col.get_item_keys_for_slot(s)][:5])
for n in ['Aoi', 'Sook-ja', 'Tuya', 'Lani', 'Celeste']:
    p = unreal.load_asset(PRE + n)
    log('preset', n, p, p.fixed_body_type if p else None)
    if p and sub.try_add_object_to_edit(p):
        pc = sub.get_face_model_coefficients(p)
        log('  coefficients', len(pc), [round(x, 2) for x in pc[:6]])
        log('  slots', list(p.internal_collection.get_slot_names()))
        sub.remove_object_to_edit(p)
# the cloud: persisted sign-in only (the run has -NoMetaHumanAccountPortalLoginFallback, so no browser opens)
try:
    rp = unreal.MetaHumanCharacterAutoRiggingRequestParams()
    rp.blocking = True
    rp.report_progress = False
    rp.rig_type = unreal.MetaHumanRigType.JOINTS_ONLY
    sub.request_auto_rigging(ch, rp)
    log('autorig returned')
except Exception as e:
    log('autorig failed', e)
log('can build', sub.can_build_meta_human(ch))
sub.remove_object_to_edit(ch)
unreal.log('HERO done')
