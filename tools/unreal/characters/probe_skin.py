"""Lists what the editor's skin classes hold (S099): which properties a skin tone has beyond u and v."""
import unreal
for cls in ('MetaHumanCharacterSkinSettings', 'MetaHumanCharacterSkinProperties', 'MetaHumanCharacterAccentRegions',
            'MetaHumanCharacterFrecklesProperties', 'MetaHumanCharacter', 'MetaHumanCharacterBodyTextureProperties'):
    c = getattr(unreal, cls, None)
    if c is None:
        unreal.log('PROBE %s: none' % cls)
        continue
    unreal.log('PROBE %s: %s' % (cls, [n for n in dir(c) if not n.startswith('_')][:80]))
sub = unreal.get_editor_subsystem(unreal.MetaHumanCharacterEditorSubsystem)
unreal.log('PROBE subsystem: %s' % [n for n in dir(sub) if 'skin' in n.lower() or 'texture' in n.lower() or 'tone' in n.lower()])
ch = unreal.load_asset('/Game/Characters/Hero/MHC_HeroFemale')
if ch:
    ss = ch.skin_settings
    unreal.log('PROBE hero skin_settings: %s' % ss)
if 'LIVE' not in globals():  # the editor kept open (tools/unreal/live.py) stays open
    unreal.SystemLibrary.quit_editor()
