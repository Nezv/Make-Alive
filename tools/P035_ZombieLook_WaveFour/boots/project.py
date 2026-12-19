"""Rasterize the new UVs and transfer colour and high-resolution surface normals."""
import numpy as np,struct,json,io
from PIL import Image
from pathlib import Path
from scipy.spatial import cKDTree
from scipy.ndimage import distance_transform_edt
root=Path(__file__).resolve().parents[3]
tmp=root/'work/w4test'
f=open(root/'library/references/zombie.glb','rb')
f.seek(12)
j=json.loads(f.read(struct.unpack('<I',f.read(8)[:4])[0]))
f.read(8)
b=f.read()
def view(i):
 v=j['bufferViews'][i]
 return memoryview(b)[v.get('byteOffset',0):][:v['byteLength']]
def dot(a,b):return (a*b).sum(-1,keepdims=True)
def unit(a):return a/np.maximum(1.e-10,np.linalg.norm(a,axis=-1,keepdims=True))
def sample(i,uv):
 a=np.asarray(Image.open(io.BytesIO(view(i))))
 xy=uv*np.array(a.shape[1::-1])-.5
 x,y=np.floor(xy).astype(int).T
 dx,dy=(xy%1).T[:,:,None]
 def at(u,v):return a[(y+v)%a.shape[0],(x+u)%a.shape[1]]
 return ((at(0,0)*(1-dx)+at(1,0)*dx)*(1-dy)+(at(0,1)*(1-dx)+at(1,1)*dx)*dy).astype('f')
def tangent(p,t,n):
 a,b=p[:,1]-p[:,0],p[:,2]-p[:,0]
 (u,v),(r,s)=(t[:,1]-t[:,0]).T,(t[:,2]-t[:,0]).T
 sign=np.sign(u*s-r*v)[:,None]
 x=(a*s[:,None]-b*v[:,None])*sign
 x=unit(x-n*dot(n,x))
 return x,np.cross(n,x)*sign
def source():
 p,n,uv=[np.frombuffer(view(i),'f').reshape(-1,3 if i<2 else 2) for i in range(3)]
 t=np.frombuffer(view(3),'I').reshape(-1,3)
 def axis(a):return a[:,[0,2,1]]*np.array([1,-1,1],'f')
 p=axis(p)*7.5
 n=axis(n)
 sel=np.flatnonzero(p[:,2]>.029)
 p0=p[sel]
 k=cKDTree(p0)
 c=sample(5,uv[sel])
 print('trousers',np.median(c[p0[:,2]<.07],0),flush=True)
 np.savez(tmp/'edge.npz',p=p0[p0[:,2]<.09],c=c[p0[:,2]<.09])
 nm=sample(4,uv[sel])/127.5-1
 print('normal',nm.mean(0),flush=True)
 idx=np.zeros(len(p),np.int32)
 idx[t.ravel()]=np.arange(t.size)//3
 hi=n[sel].copy()
 for a in range(0,len(sel),200000):
  z=slice(a,a+200000)
  tri=t[idx[sel[z]]]
  u=uv[tri].copy()
  u[:,:,1]*=-1
  x,y=tangent(p[tri],u,hi[z])
  hi[z]=unit(hi[z]*np.maximum(nm[z,2:],.55)+.78*(x*nm[z,0:1]+y*nm[z,1:2]))
 return k,c,hi
def raster(uv):
 # One bounding box per triangle, in batches of similar size.
 lo=np.ceil(uv.min(1)).astype(int)
 wh=np.maximum(np.floor(uv.max(1)).astype(int)-lo+1,0)
 for i in range(0,len(uv),220):
  ids=np.arange(i,min(i+220,len(uv)))
  w,h=wh[ids].T
  count=w*h
  t=np.repeat(ids,count)
  j=np.arange(len(t))-np.repeat(count.cumsum()-count,count)
  x,y=lo[t].T
  x+=j%wh[t,0]
  y+=j//wh[t,0]
  p,q,r=uv[t].transpose(1,2,0)
  a,b=q-p
  c,d=r-p
  e,g=np.array([x,y])-p
  det=a*d-b*c
  l=(d*e-c*g)/np.where(det!=0,det,1)
  m=(a*g-b*e)/np.where(det!=0,det,1)
  mask=(l>=0)&(m>=0)&(l+m<=1)&(det!=0)
  yield t[mask],x[mask],y[mask],np.stack([1-l-m,l,m],1)[mask,:,None]
def bake(name,k,c,hi):
 data=np.load(tmp/(name+'.npz'))
 v,f,n=data['v'],data['f'],data['n']
 uv=data['uv'].reshape(-1,3,2)
 res=2048
 atlas=np.zeros((res,res,6),np.uint8)
 for ids,x,y,w in raster(uv*res-.5):
  if not len(x):continue
  ix=f[ids]
  p=(v[ix]*w).sum(1)
  normal=unit((n[ix]*w).sum(1))
  d,i=k.query(p,k=4,workers=4)
  weight=1/(d**2+0.00000014)
  weight=(weight/weight.sum(1,keepdims=True))[:,:,None]
  ref=unit((hi[i]*weight).sum(1))
  u,b=tangent(v[ix],uv[ids],normal)
  ts=unit(np.hstack([dot(u,ref),dot(b,ref),np.maximum(dot(normal,ref),.38)]))
  atlas[y,x,:3]=(c[i]*weight).sum(1).clip(1,255)
  atlas[y,x,3:]=((ts+1)*127.5+.5).clip(0,255)
 mask=atlas[:,:,0]==0
 print(name,'coverage',1-mask.mean(),flush=True)
 ids=distance_transform_edt(mask,return_distances=False,return_indices=True)
 atlas=atlas[tuple(ids)][::-1]
 for s,a in zip(('Color','Normal'),np.split(atlas,2,axis=2)):
  Image.fromarray(a).save(tmp/(name+s+'.png'))
if __name__=='__main__':
 src=source()
 for name in ('Play','Near'):bake(name,*src)
