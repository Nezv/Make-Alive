"""Independent check of skinned GLB geometry, bind pose and sampled animation."""
import json,struct
import numpy as np
from scipy.spatial.transform import Rotation
from pathlib import Path
root=Path(__file__).resolve().parents[3]
out=root/'work/w4test/final'
def read(path):
 f=path.open('rb')
 f.seek(12)
 j=json.loads(f.read(struct.unpack('<I',f.read(8)[:4])[0]))
 f.read(8)
 b=f.read()
 def accessor(i):
  a=j['accessors'][i]
  view=j['bufferViews'][a['bufferView']]
  start=view.get('byteOffset',0)+a.get('byteOffset',0)
  n={'SCALAR':1,'VEC2':2,'VEC3':3,'VEC4':4,'MAT4':16}[a['type']]
  return np.frombuffer(b,dtype={5121:'B',5123:'H',5125:'I',5126:'f'}[a['componentType']],count=a['count']*n,offset=start).reshape(-1,n)
 return j,accessor
def check(name,preview=False):
 j,get=read(out/(name+'.glb'))
 sk=j['skins'][0]
 nodes=j['nodes']
 joints=sk['joints']
 inv=get(sk['inverseBindMatrices']).reshape(-1,4,4).transpose(0,2,1)
 bones=[nodes[i]['name'] for i in joints]
 assert len(set(bones))==len(joints)
 assert len(j['images'])>=3
 assert all('bufferView' in i for i in j['images'])
 data=[]
 tri=0
 for prim in j['meshes'][0]['primitives']:
  attrs=prim['attributes']
  assert 'WEIGHTS_1' not in attrs
  v,w,ids=[get(attrs[k]) for k in ('POSITION','WEIGHTS_0','JOINTS_0')]
  assert np.isfinite(v).all() and np.isfinite(w).all()
  assert np.max(abs(w.sum(1)-1))<1e-5 and w.min()>=0 and ids.max()<len(joints)
  t=get(prim['indices']).reshape(-1,3)
  tri+=len(t)
  data.append((v,w,ids,t))
 clip=j['animations'][0]
 sam=clip['samplers']
 times=max((get(s['input']).ravel() for s in sam),key=len)
 print(name,tri,'triangles',len(joints),'joints',len(times),'samples',times[-1],'seconds')
 parents={c:n for n,o in enumerate(nodes) for c in o.get('children',[])}
 def pose(time):
  poses=[o.copy() for o in nodes]
  for c in clip['channels']:
   s=sam[c['sampler']]
   a=get(s['input']).ravel()
   track=get(s['output'])
   target=c['target']
   poses[target['node']][target['path']]=[np.interp(time,a,x) for x in track.T]
  world={}
  def mat(i):
   if i in world:return world[i]
   o=poses[i]
   m=np.eye(4)
   m[:3,:3]=Rotation.from_quat(o.get('rotation',[0,0,0,1])).as_matrix()*o.get('scale',[1,1,1])
   m[:3,3]=o.get('translation',[0,0,0])
   if i in parents:m=mat(parents[i])@m
   world[i]=m
   return m
  skin=np.stack([mat(i) for i in joints])@inv
  return [np.einsum('nij,nj->ni',(skin[ids,:,:]*w[:,:,None,None]).sum(1)[:,:3],np.c_[v,np.ones(len(v))]) for v,w,ids,t in data]
 if preview:return j,get,data,times,pose
 start=np.concatenate(pose(0))
 print('bind error',abs(start-np.concatenate([a[0] for a in data])).max())
 lo=[]
 for t in times:
  p=np.concatenate(pose(t))
  assert np.isfinite(p).all()
  lo.append(p[:,1].min())
 err=np.abs(p-start).max()
 print('floor range',min(lo),max(lo),'loop error',err)
 assert err<.0001 and min(lo)>-.003
 return bones
if __name__=='__main__':assert check('Play')==check('Near')

