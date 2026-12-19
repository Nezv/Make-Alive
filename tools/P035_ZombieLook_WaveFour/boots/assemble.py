"""Create skinned authoring scenes and game exports with a diagnostic stagger action."""
import bpy,bmesh,json,sys,numpy as np
from mathutils import Vector,Matrix,Quaternion
from math import pi,sin,cos,radians
from pathlib import Path
root=Path(__file__).resolve().parents[3]
tmp=root/'work/w4test'
out=tmp/'final'
out.mkdir(exist_ok=True,parents=True)
def material(label,color,normal=None):
 mat=bpy.data.materials.new(label)
 mat.use_nodes=True
 nodes=mat.node_tree.nodes
 link=mat.node_tree.links.new
 surf=nodes.get('Principled BSDF')
 surf.inputs['Roughness'].default_value=.74 if normal else .81
 def tex(img,x,y):
  t=nodes.new('ShaderNodeTexImage')
  t.image=bpy.data.images.load(str(tmp/(name+img+'.png')))
  if img=='Normal':t.image.colorspace_settings.name='Non-Color'
  t.image.pack()
  t.location=x,y
  return t.outputs['Color']
 link(tex(color,-640,360),surf.inputs['Base Color'])
 if normal:
  n=nodes.new('ShaderNodeNormalMap')
  n.location=-350,-40
  n.inputs['Strength'].default_value=.87
  link(tex(normal,-640,-40),n.inputs['Color'])
  link(n.outputs['Normal'],surf.inputs['Normal'])
 return mat
def create():
 data=np.load(tmp/(name+'Joined.npz'))
 v,loops,ends,uv=data['v'],data['loops'],data['ends'],data['uv']
 me=bpy.data.meshes.new('Walker_'+name)
 me.vertices.add(len(v))
 me.vertices.foreach_set('co',v.astype('f').ravel())
 me.loops.add(len(loops))
 me.loops.foreach_set('vertex_index',loops.astype('i'))
 me.polygons.add(len(ends))
 me.polygons.foreach_set('loop_start',np.r_[0,ends[:-1]].astype('i'))
 me.update(calc_edges=True)
 me.uv_layers.new(name='UVMap').data.foreach_set('uv',uv.astype('f').ravel())
 obj=bpy.data.objects.new(me.name,me)
 scene.collection.objects.link(obj)
 me.materials.append(material('Walker_Sculpt','Color','Normal'))
 me.materials.append(material('Walker_Workwear','Lower'))
 upper=int(data['upper'])
 for p in me.polygons:
  p.material_index=int(p.index>=upper)
  p.use_smooth=True
 bm=bmesh.new()
 bm.from_mesh(me)
 print(name,'nonmanifold',sum(not e.is_manifold for e in bm.edges),'flipped',sum(not e.is_contiguous for e in bm.edges),'degenerate',sum(f.calc_area()<1e-11 for f in bm.faces),flush=True)
 bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
 bm.to_mesh(me)
 bm.free()
 me.update()
 ad=bpy.data.armatures.new('Walker')
 rig=bpy.data.objects.new('Armature',ad)
 scene.collection.objects.link(rig)
 bpy.context.view_layer.objects.active=rig
 rig.select_set(True)
 ad.display_type='OCTAHEDRAL'
 bpy.ops.object.mode_set(mode='EDIT')
 def pt(v):return Vector(v)*.001+Vector((0,0,.615))
 bones=json.loads((tmp/'bones.json').read_text())
 for label,(parent,h,t) in bones.items():
  bone=ad.edit_bones.new(label)
  bone.head=pt(h)
  bone.tail=pt(t)
  if parent:
   bone.parent=ad.edit_bones[parent]
   bone.use_connect=(bone.head-bone.parent.tail).length<.00001 and parent!='root'
  bone.align_roll(Vector((0,1,0)))
 bpy.ops.object.mode_set(mode='OBJECT')
 ids=np.load(tmp/(name+'Skin.npz'))
 groups=[obj.vertex_groups.new(name=label) for label in bones]
 for i,(keys,vals) in enumerate(zip(ids['ids'],ids['weights'])):
  for j,w in zip(keys,vals):
   if w>0:groups[j].add([i],float(w),'REPLACE')
 obj.parent=rig
 obj.modifiers.new('Skin','ARMATURE').object=rig
 return rig,obj
def animate(rig):
 scene.frame_start=1
 scene.frame_end=49
 scene.render.fps=24
 def key(label,x=0,y=0,z=0):
  p=rig.pose.bones[label]
  rest=p.bone.matrix_local.to_quaternion()
  q=Quaternion((0,0,1),radians(z))@Quaternion((0,1,0),radians(y))@Quaternion((1,0,0),radians(x))
  p.rotation_quaternion=rest.inverted()@q@rest
  p.keyframe_insert('rotation_quaternion',frame=frame,group=label)
 for frame in range(1,50,3):
  a=pi*(frame-1)/24
  t=(1-cos(a))*.5
  k=t*t
  key('spine_01',-4*t,-3*t,-7*t)
  key('spine_02',-6*t,1*t,4*sin(a))
  key('spine_03',1*t,4*t,-4*t)
  key('head',6*t,-7*sin(a),12*t)
  key('neck_01',2*t,4*t,3*sin(a))
  key('thigh_r',-19*k)
  key('calf_r',34*k)
  key('foot_r',-20*k)
  key('ball_r',7*k)
  key('upperarm_l',-37*t,-6*t,6*t)
  key('lowerarm_l',-27*t)
  key('hand_l',10*t,-9*t)
  key('upperarm_r',14*t,-8*t,5*t)
  key('lowerarm_r',-18*t)
  key('hand_r',-13*t,4*t)
  for side in ('_l','_r'):
   for part in ['index','middle','ring','pinky']:
    for j in (1,2,3):key(part+'_0'+str(j)+side,-4*t,(-1 if side=='_l' else 1)*7*t)
 rig.animation_data.action.name='Stagger_Test'
 scene.frame_set(1)
def setup():
 scene.render.engine='CYCLES'
 scene.cycles.samples=3
 scene.cycles.max_bounces=2
 scene.cycles.use_denoising=True
 scene.render.film_transparent=True
 scene.world=bpy.data.worlds.new('Studio')
 scene.world.color=(.31,.34,.40)
 scene.view_settings.view_transform='AgX'
 scene.view_settings.look='AgX - Medium High Contrast'
 scene.view_settings.exposure=-.14
 def aim(o,at):o.rotation_euler=(Vector(at)-o.location).to_track_quat('-Z','Y').to_euler()
 for loc,power,size,color in [((-2,-3,3.9),285,2,(1,.9,.8)),((3,-2,2.5),130,2.2,(.68,.81,1)),((1,2,3.4),370,1.7,(.87,.95,1))]:
  bpy.ops.object.light_add(type='AREA',location=loc)
  l=bpy.context.object
  aim(l,(0,0,1))
  l.data.energy=power
  l.data.shape='DISK'
  l.data.size=size
  l.data.color=color
 bpy.ops.object.camera_add()
 cam=bpy.context.object
 scene.camera=cam
 cam.data.type='ORTHO'
 def draw(label,angle,frame=1,head=False):
  scene.frame_set(frame)
  target=Vector((-.01,-.225,1.509) if head else (.016,-.02,.872))
  cam.location=target+Vector((5*sin(angle),-5*cos(angle),.52 if not head else .2))
  aim(cam,target)
  scene.render.resolution_x=700 if head else 720
  scene.render.resolution_y=700 if head else 1216
  cam.data.ortho_scale=.54 if head else 1.89
  scene.render.filepath=str(tmp/('Final'+name+label+'.png'))
  bpy.ops.render.render(write_still=True)
 draw('Front',-.15)
 draw('Bend',1.07,25)
 draw('Face',.31,1,True)
 if name=='Play':draw('Back',-2.83)
for name in sys.argv[sys.argv.index('--')+1:]:
 bpy.ops.wm.read_factory_settings(use_empty=True)
 scene=bpy.context.scene
 bpy.context.preferences.filepaths.save_version=0
 rig,obj=create()
 animate(rig)
 obj.select_set(True)
 bpy.context.view_layer.objects.active=obj
 for screen in bpy.data.screens:
  for area in screen.areas:
   if area.type=='VIEW_3D':
    space=area.spaces.active
    space.region_3d.view_location=(0,0,.87)
    space.region_3d.view_distance=2.65
    space.region_3d.view_rotation=Quaternion((1,0,0),1.49)
    space.region_3d.view_perspective='ORTHO'
    space.shading.color_type='TEXTURE'
    space.overlay.show_overlays=False
 bpy.ops.wm.save_as_mainfile(filepath=str(out/(name+'.blend')))
 bpy.ops.export_scene.fbx(filepath=str(out/(name+'.fbx')),add_leaf_bones=False,object_types={'MESH','ARMATURE'},path_mode='COPY',embed_textures=True,bake_anim=False,use_armature_deform_only=True)
 bpy.ops.export_scene.gltf(filepath=str(out/(name+'.glb')),export_format='GLB',export_animations=True,export_animation_mode='ACTIVE_ACTIONS',export_frame_range=True,export_force_sampling=True)
for name in sys.argv[sys.argv.index('--')+1:]:
 bpy.ops.wm.open_mainfile(filepath=str(out/(name+'.blend')))
 scene=bpy.context.scene
 setup()

