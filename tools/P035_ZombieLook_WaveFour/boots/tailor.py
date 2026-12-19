"""Bridge irregular cut boundaries into tailored rings. Coordinates in millimetres."""
import numpy as np
from scipy.spatial import cKDTree
from scipy.ndimage import gaussian_filter1d
from PIL import Image
from pathlib import Path
from math import pi
tmp=Path(__file__).resolve().parents[3]/'work/w4test'
edge=np.load(tmp/'edge.npz')
tree=cKDTree(edge['p']*1000)
colors=edge['c']
def grain(n,seed):
 rng=np.random.default_rng(seed)
 return sum(np.array(Image.fromarray(rng.standard_normal((k,k)).astype('f')).resize((n,n),Image.Resampling.BICUBIC))*a for k,a in [(9,.07),(32,.054),(97,.055),(256,.04),(n,.05)])
def add(p):
 i=len(verts)
 verts.extend(p)
 return list(range(i,i+len(p)))
def wrap(r):
 return [*r,r[0]]
def strip(r,a,h,b,uv1,uv2):
 # Two monotonically increasing angle arrays, including a duplicated seam.
 i=j=0
 rr=wrap(r)
 hh=wrap(h)
 while i<len(r) or j<len(h):
  face=[rr[i],hh[j]]
  tex=[uv1[i],uv2[j]]
  if i<len(r) and j<len(h) and abs(a[i+1]-b[j+1])<1e-7:
   j+=1
   face.append(hh[j])
   tex.append(uv2[j])
   i+=1
   face.append(rr[i])
   tex.append(uv1[i])
  elif i==len(r) or (j<len(h) and b[j+1]<a[i+1]):
   j+=1
   face.append(hh[j])
   tex.append(uv2[j])
  else:
   i+=1
   face.append(rr[i])
   tex.append(uv1[i])
  faces.append(face)
  texcoords.extend(tex)
def cap(r,top,u,v):
 # Shallow fan at the tucked cuff and boot ends.
 pos=np.array(verts)[r]
 center=add([pos.mean(0)])[0]
 for a,b in zip(r,wrap(r)[1:]):
  faces.append([center,a,b] if top else [center,b,a])
  texcoords.extend([(u,v),(u+.003,v),(u,v+.003)])
def leg(s,r,detail):
 m=40 if detail else 24
 x0,y0=((-190,-20) if s<0 else (220,23))
 knee=np.array([-243,-115] if s<0 else [268,-43])
 ankle=np.array([-266,-33] if s<0 else [300,137])
 initial=np.array([x0,y0])
 org=np.array(verts)[r]
 a=np.unwrap(np.arctan2(org[:,0]-x0,y0-org[:,1]))
 if a[-1]<a[0]:
  r=r[::-1]
  a=a[::-1]
 st=np.argmin(abs((a%(2*pi))-pi))
 r=r[st:]+r[:st]
 org=np.array(verts)[r]
 a=np.unwrap(np.roll(a,-st))
 a=(a-a[0])/(2*pi)
 a=np.append(a,1.)
 a=np.maximum.accumulate(a*.96+np.linspace(0,.04,len(a)))
 b=np.linspace(0,1,m+1)
 t=(b[:-1]-.5)*2*pi
 u=np.sin(t)
 v=-np.cos(t)
 source=np.column_stack([np.interp(b[:-1],a,wrap(list(org[:,i]))) for i in range(2)])
 rad=np.column_stack([u,v])
 # Ratios and diagonal folds change quickly around patella and bunched hem.
 rows=[(10,88,111),(29,88,107),(55,85,104),(71,87,102),(79,81,99),(86,84,96),(110,78,91),(125,76,85),(134,79,84),(142,73,78),(153,74,78),(175,73,79),(190,74,81),(201,70,77),(208,75,79),(224,72,79),(252,72,80),(278,70,79),(307,66,76),(345,62,70),(366,61,66),(390,63,65),(399,57,60),(407,61,65),(422,61,65),(440,63,64),(452,67,68),(460,62,64),(465,65,68),(478,64,64),(484,58,60),(490,47,48),(501,44,45)]
 def trouserUV(a,d):return np.column_stack([.01+.48*a+(.5 if s>0 else 0),np.full(len(a),.99-.60*d/501)])
 a0=a.copy()
 prev=trouserUV(a,0)
 for d,rx,ry in rows:
  mid=initial+(knee-initial)*min(1,d/177)+(ankle-knee)*max(0,(d-177)/389)
  mid=mid+(ankle-mid)*np.clip((d-365)/170,0,.88)
  mid[1]+=12*np.exp(-((d-291)/47)**2)
  amp=min(1,d/45)
  push=amp*(2.6*np.sin(5*t+s+d/51)+1.5*np.sin(9*t+d/39)+3*np.sin(3*t+d/34+s))
  push+=amp*np.maximum(0,(-v))**3*6*np.exp(-((d-175)/34)**2)
  push+=amp*3*np.exp(-(v/.12)**2)
  push+=amp*(np.sin(d*.084+np.sin(t*2+s)*2.1+t*2)*3.6+2*np.sin(d*.102+np.sin(t*3)*1.3-t*2))
  push+=amp*np.exp(-((d-153)/61)**2)*np.sin(4*t+d*.094)*3.0
  z=649-d+amp*(15*np.sin(t*2+s*1.5+d/60)+6*np.sin(t+d/75)+3*np.sin(4*t+d/57))
  xy=mid+rad*(np.array([rx,ry])+push[:,None])+(source-initial-rad*[88,110])*np.exp(-d/24)
  h=add(np.column_stack([xy,z]))
  tex=trouserUV(b,d)
  strip(r,a,h,b,prev,tex)
  prev,r,a=tex,h,b
 cap(r,False,.83,.31)
 # Sample the actual cut for a continuous transition into faded cotton.
 res=1024
 Y,X=np.mgrid[0:res,0:res]
 A=(X/res-.02)/.96
 D=1-(Y/res-.04)/.60
 sample=np.column_stack([np.interp(A[0]%1,a0,wrap(list(org[:,i]))) for i in range(3)])
 sample[:,2]=36
 c=colors[tree.query(sample,k=18)[1]].mean(1)
 c=gaussian_filter1d(c,3,axis=0,mode='wrap')
 seam=np.minimum(abs(A-.25),abs(A-.75))
 dirt=grain(res,23+s)
 stain=np.clip((D-.42)*1.7+dirt*1.5,0,1)
 shade=1+dirt*(.3+.72*np.clip(D*7,0,1))-.24*stain-.24*np.exp(-(seam/.006)**2)+.14*np.exp(-((seam-.009)/.003)**2)
 # Distressed reinforced seams and soil at the knees.
 wear=np.exp(-((D-.35)/.138)**2-((A-.5)/.125)**2)
 shade+=wear*(.16+dirt*.85)-np.clip(dirt-.095,0,.26)*stain*2.5
 shade-=.15*np.exp(-((D-.925)/.008)**2)
 shade+=.11*(np.cos(Y*.33)>0)*np.exp(-((seam-.015)/.0014)**2)+.035*np.sin((X+Y)*2.4)
 fade=np.exp(-np.maximum(D,0)*19)[:,:,None]
 cloth=(c[None,:,:]*fade+(c.mean(0)*.93+np.roll(c,90,axis=0)[None,:,:]*.07)*(1-fade))*shade[:,:,None]
 atlas[:,0 if s<0 else res:res if s<0 else 2*res]=cloth.clip(0,255)
 boot(ankle,s,detail)
def boot(ankle,s,detail):
 m=36 if detail else 20
 rot=s*(.28 if s<0 else .39)
 mat=np.array([[np.cos(rot),np.sin(rot),0],[-np.sin(rot),np.cos(rot),0],[0,0,1]])
 def place(p):return np.array(p)@mat+[*ankle,0]
 def signed(t,e):return np.sign(t)*abs(t)**e
 a=np.linspace(0,1,m+1)
 t=(a[:-1]-.5)*2*pi
 # z, half-width, toe, heel, roundness. Raised welt and bevelled sole.
 rows=[(189,53,52,75,.94),(186,56,55,78,.94),(173,57,56,78,.94),(166,53,54,76,.94),(142,52,59,70,.94),(129,55,65,71,.92),(122,51,66,69,.92),(113,52,77,70,.92),(101,54,96,71,.91),(90,56,121,72,.86),(81,57,166,72,.77),(76,58,189,73,.74),(66,60,205,74,.68),(53,62,211,75,.65),(38,63,214,76,.64),(35,66,217,78,.64),(31,66,217,78,.64),(29,64,216,77,.64),(26,66,217,78,.64),(7,65,215,77,.64),(0,62,213,75,.64)]
 for i,(z,w,front,back,e) in enumerate(rows):
  y=(back-front)*.5-(front+back)*.5*signed(np.cos(t),e)
  x=w*signed(np.sin(t),e)*(.84+.18*np.exp(-((y+128)/72)**2)-.064*np.exp(-((y+24)/40)**2))
  x-=s*np.clip((-y-145)*.09,0,6)
  if 3<i<14:x+=np.sin(6*t+z/15)*1.2
  y-=max(0,z-91)*(.15 if s<0 else .23)
  zz=z+np.clip(((-y-152)/65),0,1)**2*9
  if z<29:zz+=np.clip((z-29)/-20,0,1)*np.clip(1-abs(y+25)/45,0,1)*14
  h=add(place(np.column_stack([x,y,zz])))
  tex=np.column_stack([.016+.44*a,np.full(len(a),.359-.015*i)])
  if i==0:cap(h,True,.53,.27)
  else:strip(r,a,h,a,prev,tex)
  prev,r=tex,h
 cap(r,False,.53,.05)
 # Six pairs of leather cord passes over the instep.
 def cord(points,thick,shade):
  t=np.linspace(0,2*pi,7 if detail else 5)
  b=t/(2*pi)
  for i,(p,d) in enumerate(zip(points,np.gradient(points,axis=0))):
   d=d/np.linalg.norm(d)
   n=np.cross(d,[0.,0.,1.])
   n/=np.linalg.norm(n)
   cross=np.cross(n,d)
   ring=p+thick*(np.cos(t[:-1,None])*n+np.sin(t[:-1,None])*cross)
   h=add(place(ring))
   tex=np.column_stack([.58+.15*b,np.full(len(b),shade-i*.004)])
   if i==0:cap(h,True,.71,shade)
   else:strip(r,b,h,b,prev,tex)
   r,prev=h,tex
  cap(r,False,.71,shade)
 for side in (-1,1):
  for j in range(5):
   z=164-14*j
   f=lambda z:np.interp(z,[90,101,113,122,129,142,166],[121,96,77,66,65,59,54])
   pts=[[side*xx,-f(z-dz)+dy-max(0,z-dz-91)*(.15 if s<0 else .23),z-dz] for xx,dy,dz in [(-24,13,0),(-19,1,1),(0,-5+(side*2),6),(19,1,11),(24,13,12)]]
   cord(pts,2.5,.309)
  cord([[side*24,-f(z)+6-max(0,z-91)*(.15 if s<0 else .23),z] for z in [168,149,130,122,113,103,92]],3.6,.228)
def make(name):
 global verts,faces,texcoords,atlas
 data=np.load(tmp/(name+'.npz'))
 v,f=data['v'],data['f']
 used,f=np.unique(f.ravel(),return_inverse=True)
 verts=(v[used]*1000+[0,0,615]).tolist()
 faces=f.reshape(-1,3).tolist()
 upper=len(faces)
 texcoords=data['uv'].tolist()
 atlas=np.zeros((1024,2048,3),np.uint8)
 edges=set()
 for tri in faces:
  for a,b in zip(tri,tri[1:]+tri[:1]):
   if (b,a) in edges:edges.remove((b,a))
   else:edges.add((a,b))
 after=dict(edges)
 for s in [-1,1]:
  i=next(a for a in after if verts[a][0]*s>0)
  r=[]
  while i in after:
   r.append(i)
   i=after.pop(i)
  assert i==r[0]
  leg(s,r,name=='Near')
 assert not after
 y,x=np.mgrid[:1024,:2048]
 row=(.359-y/1024)/.015
 shade=grain(2048,19)[:1024]
 leather=(np.array([66,51,40])*(1.05+shade[:,:,None]*1.45))
 leather*=np.where((row<2)|(row>17),.53,np.where((row>14)&(row<16),1.28,1))[:,:,None]
 leather[(x>1100)&(row<6)]*=1.48
 leather*=1+.4*np.exp(-((row-15.5)/.08)**2)[:,:,None]*(np.sin(x*.53)>0)[:,:,None]
 atlas[:382]=leather[:382].clip(5,210)
 Image.fromarray(atlas[::-1]).save(tmp/(name+'Lower.png'))
 ends=np.cumsum([len(f) for f in faces])
 np.savez(tmp/(name+'Joined.npz'),v=np.array(verts)/1000,loops=np.concatenate(faces),ends=ends,upper=upper,uv=texcoords)
 print(name,len(verts),len(faces),ends[-1]-2*len(faces))
for name in ('Play','Near'):make(name)

