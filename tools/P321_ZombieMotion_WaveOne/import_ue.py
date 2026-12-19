"""Run through tools/unreal/live.py. All packages are cookable under Authored."""
import unreal as u
from pathlib import Path
src=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).parent/'work/gated/slow_walkers'
dest='/Game/Authored/Characters/SlowWalker'
lib=u.EditorAssetLibrary
tools=u.AssetToolsHelpers.get_asset_tools()
m=u.MaterialEditingLibrary
lib.make_directory(dest)
def fetch(name,opts=None):
 task=u.AssetImportTask()
 task.filename=str(src/name)
 task.destination_path=dest
 task.destination_name=Path(name).stem
 task.automated=True
 task.replace_existing=True
 task.replace_existing_settings=True
 task.save=True
 if opts:task.options=opts
 tools.import_asset_tasks([task])
 u.log('SLOW IMPORT '+str(task.imported_object_paths))
 got=u.load_asset(dest+'/'+Path(name).stem)
 assert got,name
 return got
def material(name,tex,normal=None):
 path=dest+'/'+name
 mat=u.load_asset(path) if lib.does_asset_exist(path) else tools.create_asset(name,dest,u.Material,u.MaterialFactoryNew())
 mat.set_editor_property('used_with_skeletal_mesh',True)
 m.delete_all_material_expressions(mat)
 for i,t in enumerate([tex,normal]):
  if not t:continue
  sample=m.create_material_expression(mat,u.MaterialExpressionTextureSample,-540,i*290)
  sample.set_editor_property('texture',t)
  if i:sample.set_editor_property('sampler_type',u.MaterialSamplerType.SAMPLERTYPE_NORMAL)
  m.connect_material_property(sample,'RGB',u.MaterialProperty.MP_NORMAL if i else u.MaterialProperty.MP_BASE_COLOR)
 r=m.create_material_expression(mat,u.MaterialExpressionConstant,-270,280)
 r.set_editor_property('r',.76)
 m.connect_material_property(r,'',u.MaterialProperty.MP_ROUGHNESS)
 m.recompile_material(mat)
 lib.save_loaded_asset(mat,False)
 return mat
def opts(is_mesh):
 o=u.FbxImportUI()
 o.set_editor_property('automated_import_should_detect_type',False)
 o.import_mesh=is_mesh
 o.import_as_skeletal=is_mesh
 o.import_materials=False
 o.import_textures=False
 o.import_animations=not is_mesh
 o.mesh_type_to_import=u.FBXImportType.FBXIT_SKELETAL_MESH if is_mesh else u.FBXImportType.FBXIT_ANIMATION
 return o
def run():
 color,lower,norm=[fetch('T_Walker'+t+'.png') for t in ('Color','Lower','Normal')]
 norm.set_editor_property('compression_settings',u.TextureCompressionSettings.TC_NORMALMAP)
 norm.set_editor_property('srgb',False)
 norm.set_editor_property('flip_green_channel',True)
 lib.save_loaded_asset(norm,False)
 top=material('M_Walker',color,norm)
 pants=material('M_Boots',lower)
 o=opts(True)
 o.create_physics_asset=True
 o.skeletal_mesh_import_data.set_editor_property('normal_import_method',u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS)
 mesh=fetch('SK_SlowWalker.fbx',o)
 slots=list(mesh.get_editor_property('materials'))
 assert len(slots)==2
 for s in slots:
  slot=str(s.get_editor_property('material_slot_name'))
  u.log('SLOW SLOT '+slot)
  s.set_editor_property('material_interface',pants if 'Workwear' in slot else top)
 mesh.set_editor_property('materials',slots)
 lib.save_loaded_asset(mesh,False)
 sk=mesh.get_editor_property('skeleton')
 physics=mesh.get_editor_property('physics_asset')
 assert sk and physics
 for asset in [sk,physics]:
  assert lib.save_loaded_asset(asset,False),asset
  u.log('SLOW AUX '+asset.get_path_name())
 u.log('SLOW MESH '+str(mesh.get_bounds())+' '+str(sk))
 for name in ('Idle','Roaming','Chasing','GettingUp','GettingUpSit'):
  o=opts(False)
  o.skeleton=sk
  data=o.anim_sequence_import_data
  data.set_editor_property('import_bone_tracks',True)
  data.set_editor_property('use_default_sample_rate',True)
  data.set_editor_property('animation_length',u.FBXAnimationLengthImportType.FBXALIT_EXPORTED_TIME)
  a=fetch('AS_'+name+'.fbx',o)
  duration=a.get_editor_property('sequence_length')
  pose=u.AnimationLibrary.get_bone_pose_for_time(a,'pelvis',0.,False)
  u.log('SLOW CLIP %s duration=%.3f hip=%s bones=%d'%(name,duration,pose.translation,len(u.AnimationLibrary.get_animation_track_names(a))))
  assert a.get_skeleton()==sk and duration>1.5
 import runpy
 runpy.run_path(str(src.parents[2]/'tools/P321_ZombieMotion_WaveOne/lods_ue.py'))  # P324: LOD1-3
 lib.save_directory(dest,only_if_is_dirty=False,recursive=True)
 u.log('SLOW IMPORT COMPLETE')
flag='Interchange.FeatureFlags.Import.FBX'
initial=u.SystemLibrary.get_console_variable_int_value(flag)
u.SystemLibrary.execute_console_command(None,flag+' 0')
try:run()
finally:u.SystemLibrary.execute_console_command(None,flag+' '+str(initial))

