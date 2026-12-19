"""Landmarks in original sculpt space. Distance seeds followed by surface diffusion."""
import numpy as np,json
from pathlib import Path
from scipy.sparse import coo_matrix,diags
tmp=Path(__file__).resolve().parents[3]/'work/w4test'
bones={}
def add(name,parent,h,t):
 bones[name]=(parent,h,t)
add('root',None,[0,0,-615],[0,0,-485])
add('pelvis','root',[14,107,225],[13,110,361])
add('spine_01','pelvis',[13,110,361],[11,87,500])
add('spine_02','spine_01',[11,87,500],[9,32,660])
add('spine_03','spine_02',[9,32,660],[2,-59,827])
add('neck_01','spine_03',[2,-59,827],[-7,-213,953])
add('head','neck_01',[-7,-213,953],[-15,-310,1088])
for s in (-1,1):
 right=s<0
 suffix='_r' if right else '_l'
 def chain(parent,labels,pts):
  for name,h,t in zip(labels.split(),pts,pts[1:]):
   add(name+suffix,parent,h,t)
   parent=name+suffix
 chain('spine_03','clavicle upperarm lowerarm hand',
  [(-20,-49,802),(-184,-21,801),(-287,27,593),(-348,-188,457),(-324,-309,393)] if right else
  [(29,-40,804),(205,-13,810),(321,208,662),(384,307,412),(396,342,288)])
 chain('pelvis','thigh calf foot ball',
  [(-92,94,238),(-243,-115,-143),(-266,-33,-532),(-300,-151,-576),(-322,-228,-579)] if right else
  [(125,94,238),(268,-43,-143),(300,137,-532),(347,23,-576),(379,-50,-579)])
 paths=[
 [(-296,-251,435),(-249,-266,420),(-220,-288,393),(-197,-310,370)],
 [(-295,-333,408),(-291,-390,385),(-278,-415,353),(-266,-441,332)],
 [(-324,-322,400),(-319,-365,353),(-299,-393,312),(-280,-418,277)],
 [(-343,-305,391),(-334,-330,339),(-321,-335,301),(-306,-339,254)],
 [(-362,-284,380),(-354,-299,336),(-345,-297,301),(-321,-279,250)]
 ] if right else [
 [(362,284,361),(342,269,315),(333,280,267),(320,282,235)],
 [(409,300,291),(419,317,225),(419,327,181),(402,350,124)],
 [(419,349,285),(420,366,217),(410,384,176),(393,401,142)],
 [(403,383,285),(397,397,230),(374,416,204),(355,430,180)],
 [(380,392,289),(368,419,253),(348,426,227),(318,435,211)]]
 for finger,pts in zip(('thumb','index','middle','ring','pinky'),paths):
  chain('hand'+suffix,' '.join(finger+'_%02d'%i for i in [1,2,3]),pts)
(tmp/'bones.json').write_text(json.dumps(bones))
for name in ['Play','Near']:
 data=np.load(tmp/(name+'Joined.npz'))
 v=data['v']*1000-[0,0,615]
 x,y,z=v.T
 d=np.full((len(v),len(bones)),1e5)
 for k,(label,(_,h,t)) in enumerate(bones.items()):
  if k==0:continue
  vec=np.subtract(t,h)
  f=np.clip(((v-h)@vec)/(vec@vec),.10,.89)
  dist=np.linalg.norm(v-h-f[:,None]*vec,axis=1)
  if label.startswith(('thumb','index','middle','ring','pinky')):
   # Prefer the belly of the phalanx where two fingers touch.
   dist+=np.linalg.norm(v-(np.array(h)+.5*vec),axis=1)*.33
   if label=='pinky_02_l': dist-=5
  d[:,k]=dist
 def idx(label):return list(bones).index(label)
 # Keep the open mandible rigid to the skull. Avoid leaking into nearby torso.
 d[((y<-223)&(z>775))|((y<-165)&(z>969)),idx('head')]=0
 d[((y<-223)&(z>775))|((y<-165)&(z>969)),idx('neck_01')]=250
 for s in [-1,1]:
  side='_r' if s<0 else '_l'
  mask=(s*x>240)&(s*y>172)&(z<490)
  d[mask,:7]=500
  # Keep the rib cage on the spine beneath the deltoid.
  outside=s*x
  border=np.interp(z,[500,590,675,740,805],[201,198,168,150,147])
  inhibit=np.clip(border-outside,0,100)*2.9
  d[:,idx('upperarm'+side)]+=inhibit
  d[:,idx('lowerarm'+side)]+=inhibit
  d[:,idx('clavicle'+side)]+=np.maximum(745-z,0)*.75
  d[(z<692)&(z>500)&(outside>border+15),idx('upperarm'+side)]*=.58
  d[(s*x<190)&(z<518),idx('upperarm'+side):idx('hand'+side)+1]=500
  d[(z<-60)&(s*x>0),idx('thigh'+side)]=np.where(z[(z<-60)&(s*x>0)]>-143,1,350)
  d[(z<-143)&(z>-514)&(s*x>0),idx('calf'+side)]=1
  d[(z<-514)&(s*x>0),idx('calf'+side)]=500
  d[(z<-421)&(s*x>0),idx('foot'+side)]=np.where(z[(z<-421)&(s*x>0)]<-514,1,500)
  along=(s*x-(266 if s<0 else 300))*np.sin(.28 if s<0 else .39)-(y-(-33 if s<0 else 137))*np.cos(.28 if s<0 else .39)
  d[(z<-514)&(along>123)&(s*x>0),idx('foot'+side)]=500
  d[(z<-514)&(along>123)&(s*x>0),idx('ball'+side)]=1
  d[(z<-514)&(along<=123)&(s*x>0),idx('ball'+side)]=500
  # Shared analytic transitions keep detached laces attached through ankle and toe flexion.
 loops,ends=data['loops'],data['ends']
 nxt=np.roll(loops,-1)
 nxt[ends-1]=loops[np.r_[0,ends[:-1]]]
 a=coo_matrix((np.ones(len(loops)),(loops,nxt)),shape=(len(v),)*2).tocsr()
 a=diags(1/np.maximum(a.sum(axis=1).A1,1))@a
 w=np.eye(len(bones))[d.argmin(1)]
 for i in range(23 if name=='Near' else 10):
  nxtw=.25*w+.75*(a@w)
  if i>3:nxtw[((abs(x)>210)&(z<414))|((y<-220)&(z>800))]=w[((abs(x)>210)&(z<414))|((y<-220)&(z>800))]
  w=nxtw
 def smooth(t):
  t=t.clip(0,1)
  return t*t*(3-2*t)
 for s in [-1,1]:
  side='_r' if s<0 else '_l'
  along=(s*x-(266 if s<0 else 300))*np.sin(.28 if s<0 else .39)-(y-(-33 if s<0 else 137))*np.cos(.28 if s<0 else .39)
  mask=(s*x>0)&(z<-36)
  calf=smooth((-z-47)/188)
  foot=smooth((-z-449)/114+along*.002)
  ball=smooth((along-87)/79)
  w[mask]=0
  for bone,amount in zip(['thigh','calf','foot','ball'],[1-calf,calf*(1-foot),calf*foot*(1-ball),calf*foot*ball]):
   w[mask,idx(bone+side)]=amount[mask]
 ids=np.argsort(-w,axis=1)[:,:4]
 weights=np.take_along_axis(w,ids,1)
 weights[weights<.008]=0
 weights/=weights.sum(1,keepdims=True)
 np.savez(tmp/(name+'Skin.npz'),ids=ids,weights=weights)
 print(name,'unweighted bones',[label for i,label in enumerate(bones) if weights[ids==i].sum()==0])

