# Does a shipped preset build without the cloud? Duplicates Aoi into /Game, asks can_build, builds it.
import unreal
sub = unreal.get_editor_subsystem(unreal.MetaHumanCharacterEditorSubsystem)
def log(*a):
    unreal.log('HERO ' + ' '.join(str(x) for x in a))
src = unreal.load_asset('/MetaHumanCharacter/Optional/Presets/Aoi')
log('preset hi-res textures', src.has_high_resolution_textures, 'synth', src.synthesized_face_textures_info if hasattr(src, 'synthesized_face_textures_info') else '?')
ch = unreal.EditorAssetLibrary.duplicate_asset('/MetaHumanCharacter/Optional/Presets/Aoi', '/Game/Characters/Scratch/AoiCopy')
log('copy', ch)
log('edit', sub.try_add_object_to_edit(ch))
log('can build', sub.can_build_meta_human(ch))
bp = unreal.MetaHumanCharacterEditorBuildParameters()
bp.pipeline_type = unreal.MetaHumanDefaultPipelineType.OPTIMIZED
bp.pipeline_quality = unreal.MetaHumanQualityLevel.LOW
bp.absolute_build_path = '/Game/Characters/Scratch/MetaHumans'
bp.common_folder_path = '/Game/Characters/Scratch/MetaHumans/Common'
bp.enable_wardrobe_item_validation = False
try:
    sub.build_meta_human(character=ch, params=bp)
    log('build returned')
except Exception as e:
    log('build failed', e)
sub.remove_object_to_edit(ch)
for a in unreal.EditorAssetLibrary.list_assets('/Game/Characters/Scratch/MetaHumans', recursive=True, include_folder=False)[:80]:
    log('asset', a)
unreal.log('HERO done')
