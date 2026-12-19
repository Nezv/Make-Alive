"""Slow walkers, in-place FK bake with two-bone leg solves. Blender 5.3."""
import bpy,math,json
from mathutils import Vector as V, Quaternion as Q, Matrix
from math import pi,sin,cos,radians,sqrt
from pathlib import Path
root=Path(__file__).resolve().parents[2]
out=root/'work/gated/slow_walkers'
out.mkdir(parents=True,exist_ok=True)
bpy.ops.wm.open_mainfile(filepath=str(root/'library/outputs/P035_ZombieLook/WaveFour/zombie_w4_Boots_Play.blend'))
scene=bpy.context.scene
rig=bpy.data.objects['Armature']
mesh=next(o for o in scene.objects if o.type=='MESH')
rig.animation_data_clear()
for a in list(bpy.data.actions):bpy.data.actions.remove(a)
bpy.context.preferences.filepaths.save_version=0
scene.render.fps=30
scene.unit_settings.scale_length=.01
scene.unit_settings.system='METRIC'
for obj in [rig,mesh]:
 obj.data.transform(Matrix.Scale(100,4))
 obj.select_set(True)
bpy.context.view_layer.objects.active=rig
bpy.context.view_layer.update()
for b in rig.pose.bones:b.matrix_basis=Matrix.Identity(4)
for image in bpy.data.images:
 for k in ['Color','Lower','Normal']:
  if image.name.startswith('Play'+k):
   (out/('T_Walker'+k+'.png')).write_bytes(image.packed_file.data)
def fbx(file,anim):
 bpy.ops.export_scene.fbx(filepath=str(out/(file+'.fbx')),use_selection=True,object_types={'ARMATURE','MESH'} if not anim else {'ARMATURE'},add_leaf_bones=False,bake_anim=anim,bake_anim_use_nla_strips=False,bake_anim_use_all_actions=False,bake_anim_simplify_factor=0.,use_armature_deform_only=True,axis_forward='-Z',axis_up='Y',apply_unit_scale=True,apply_scale_options='FBX_SCALE_UNITS',path_mode='STRIP')
fbx('SK_SlowWalker',False)
bones=rig.data.bones
base={b.name:b.matrix_local.to_quaternion() for b in bones}
def rot(x=0,y=0,z=0):return Q((0,0,1),radians(z))@Q((0,1,0),radians(y))@Q((1,0,0),radians(x))
def ease(t):return t*t*(3-2*t)
def mix(a,b,w):return a+(b-a)*w
def aim(label,vec):
 return (bones[label].tail_local-bones[label].head_local).rotation_difference(V(vec))
def leg(side,hip,foot,lift,tip,toe):
 s=1 if side=='_l' else -1
 thigh,shin='thigh'+side,'calf'+side
 a,b=bones[thigh].length,bones[shin].length
 delta=foot-hip
 d=min(delta.length,a+b-.15)
 axis=delta.normalized()
 pole=V((s*.22,-1,.03))
 pole=(pole-axis*pole.dot(axis)).normalized()
 u=(a*a+d*d-b*b)/(2*d)
 knee=hip+axis*u+pole*sqrt(max(0,a*a-u*u))
 result[thigh]=aim(thigh,knee-hip)
 result[shin]=aim(shin,hip+axis*d-knee)
 result['foot'+side]=rot(tip,0,-s*10)
 result['ball'+side]=rot(tip+toe,0,-s*10)
def gait(k):
 # travel per cycle in cm, planted fraction, swing height
 distance,contact,height=[(17,.64,2.4),(96,.59,6.0),(144,.554,9.8)][k]
 for s,side in [(1,'_l'),(-1,'_r')]:
  p=(time+s*.25)%1
  if p<contact:
   y=distance*(p-contact/2)
   h=tip=0
  else:
   u=(p-contact)/(1-contact)
   y=distance*(contact/2+(1-contact)*u-ease(u))
   h=height*sin(pi*u)**2*(1.0+.15*s)
   tip=(3+5*k)*sin(2*pi*u)*sin(pi*u)
  hip=center+result['pelvis']@(bones['thigh'+side].head_local-bones['pelvis'].head_local)
  leg(side,hip,V((s*(17-2*k),y+3,8.3+h)),h,tip,-tip*.66)
def curve(t,rows):
 # Hermite interpolation, with a stop when a joint reverses direction.
 for i in range(len(rows)-1):
  a,b=rows[i:i+2]
  if t<=b[0]+1e-6:break
 h=b[0]-a[0]
 u=(t-a[0])/h
 def slope(i,k):
  if i==0 or i==len(rows)-1:return 0
  l,m,r=rows[i-1:i+2]
  a=(m[k]-l[k])/(m[0]-l[0]); b=(r[k]-m[k])/(r[0]-m[0])
  return 2*a*b/(a+b) if a*b>0 else 0
 return [mix(a[k],b[k],ease(u))+h*u*(1-u)*((1-u)*slope(i,k)-u*slope(i+1,k)) for k in range(1,len(a))]
# phase, hip Y/Z, trunk pitch, roll, twist, ankle reach, ankle pitch, arm reach, head lag
sit=[(0,23,15,-15,4,-8,48,-41,12,18),(.16,22,16,-20,7,-12,44,-34,6,23),(.37,17,19,2,11,-18,24,-13,36,10),(.53,4,30,16,9,-12,8,0,66,4),(.67,-6,47,21,4,6,3,0,60,7),(.79,-4,65,16,-7,10,3,0,39,6),(.94,3,89,-4,-4,3,3,0,12,-7),(1,3,88,-1,0,0,3,0,10,0)]
prone=[(0,20,16,-112,0,2,62,-77,14,-9),(.09,20,16,-111,2,4,62,-77,15,-6),(.16,21,17,-104,4,7,61,-70,22,10),(.23,22,16,-108,6,8,60,-62,23,19),(.35,24,16,-69,14,-12,55,-50,32,20),(.44,23,15,-15,4,-8,48,-41,12,18)]
prone.extend([(.44+.56*r[0],*r[1:]) for r in sit[1:]])
def pose(k):
 global center
 a=2*pi*time
 step=sin(a)
 sway=cos(a)
 strength=[.4,.8,1.1,0,0][k]
 if k<3:
  center=V((.5+(1.9+strength)*cos(a-.25),3+sin(2*a)*.65,[88,88,85][k]+[.7,1.6,2.5][k]*cos(2*a+.4)))
  pitch=[-1,-2,3][k]+strength*2.1*sin(2*a-.7)
  roll=-3*step-2*sin(a+.7)
  twist=(3+strength*5)*sway
  reach=[10,32,63][k]
  lag=3*cos(2*a-.8)+3*step
 else:
  y,z,pitch,roll,twist,reachfoot,tip,reach,lag=curve(time,prone if k==3 else sit)
  z+=1.6*min(1,max(0,-tip/32))+2.7*min(1,max(0,(-pitch-68)/34))
  center=V((roll*.64,y,z))
 result['root']=Q()
 result['pelvis']=rot(pitch*(.26+.65*min(1,max(0,(-pitch-20)/80))),roll*.42,-twist*.53)
 result['spine_01']=rot(pitch*(.57+.39*min(1,max(0,(-pitch-20)/80))),roll*.6,twist*.28)
 result['spine_02']=rot(pitch*(.84+.15*min(1,max(0,(-pitch-20)/80))),roll*.92,twist*.68)
 torso=result['spine_03']=rot(pitch,roll,twist)
 if k==3:lag-=24*max(0,1-time/.16)
 result['neck_01']=torso@rot(lag*.65,0,-twist*.65)
 result['head']=torso@rot(lag,3*sin(a-.34),-twist*.9+4*sin(a-.5))
 if k<3:gait(k)
 for s,side in [(1,'_l'),(-1,'_r')]:
  if k>=3:
   hip=center+result['pelvis']@(bones['thigh'+side].head_local-bones['pelvis'].head_local)
   y=reachfoot if reachfoot<=0 else -reachfoot
   y+=6*ease(min(1,max(0,(24-reachfoot)/21)))
   lift=max(0,-tip)*.018+2.23*sin(min(pi,-tip*pi/80))
   leg(side,hip,V((s*(17+min(8,abs(tip)*.2)),y+s*min(9,abs(tip)*.15),8.3+lift)),0,tip,0)
  result['clavicle'+side]=torso@rot(0,-s*reach*.064,s*max(0,reach-28)*-.13)
  f=reach+s*(strength*10*sin(a+.42)+5)+3*sin(2*a+.6)
  if k>=3:f+=s*roll*1.6-(32+6*s)*max(0,1-time/.28) if k==3 else s*roll*1.6
  flex=17+4*s+strength*6*sin(2*a+.55*s)
  if k==2:flex+=12*(1+sin(2*a+1.8*s))
  if k>=3:flex+=max(0,-pitch)*.01
  arm='upperarm'+side
  fore='lowerarm'+side
  hand='hand'+side
  spread=.24+.06*s+(.37*max(0,1-time/.32) if k==3 else 0)
  def direction(angle,wide):
   return (s*wide,-sin(radians(angle)),-cos(radians(angle)))
  result[arm]=torso@aim(arm,direction(f-12,spread))
  result[fore]=torso@aim(fore,direction(f-12+flex,-.055))
  result[hand]=torso@aim(hand,direction(f-25+flex+8*sin(a+.6*s),-.16))
  for finger in ('index','middle','ring','pinky','thumb'):
   curl=(5+9*(1+sin(2*a+s*1.8))) if k==2 else 4+2*step
   for j in [1,2,3]:
    result[finger+'_%02d'%j+side]=result[hand]@rot(-curl*j*.55,-s*curl*j*.34)
clips=[('Idle',126),('Roaming',72),('Chasing',48),('GettingUp',195),('GettingUpSit',123)]
rig.animation_data_create()
for k,(label,count) in enumerate(clips):
 act=bpy.data.actions.new(label)
 act.use_fake_user=True
 rig.animation_data.action=act
 scene.frame_start=1
 scene.frame_end=count+1
 previous={}
 for frame in range(count+1):
  time=frame/count
  result={}
  pose(k)
  for p in rig.pose.bones:
   b=p.name
   parent=result[p.parent.name] if p.parent else Q()
   q=base[b].inverted()@parent.inverted()@result[b]@base[b]
   if b in previous:q.make_compatible(previous[b])
   previous[b]=q
   p.rotation_mode='QUATERNION'
   p.rotation_quaternion=q
   p.keyframe_insert('rotation_quaternion',frame=frame+1,group=b)
   if b=='pelvis':
    p.location=base[b].inverted()@(center-bones[b].head_local)
    p.keyframe_insert('location',frame=frame+1,group=b)
 scene.frame_set(1)
 fbx('AS_'+label,True)
 print('BAKED',label,act.frame_range[:],flush=True)
rig.animation_data.action=bpy.data.actions['Roaming']
scene.frame_end=73
scene.frame_set(1)
for area in bpy.context.screen.areas:
 if area.type=='VIEW_3D':
  area.spaces.active.region_3d.view_distance=270
  area.spaces.active.region_3d.view_location=(0,0,85)
bpy.ops.wm.save_as_mainfile(filepath=str(out/'SlowWalker.blend'))

