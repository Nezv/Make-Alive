"""Review the baked Blender deformations with their UV maps, in real time."""
from pathlib import Path
import sys
import numpy as np
from PIL import Image,ImageDraw,ImageFont,ImageFilter
from scipy.spatial.transform import Rotation
root=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(root/'tools/P035_ZombieLook_WaveFour/boots'))
from project import raster,tangent,unit,dot
tmp=root/'work/slowtest'
out=root/'work/gated/slow_walkers'
geo=np.load(tmp/'geo.npz')
maps0,maps1=[np.asarray(Image.open(out/('T_Walker'+m+'.png')).convert('RGB')) for m in ['Color','Normal']], [np.asarray(Image.open(out/'T_WalkerLower.png').convert('RGB'))]
views=[(geo['f'][geo['mat']==i],maps,geo['uv'][geo['mat']==i]) for i,maps in enumerate([maps0,maps1])]
light=unit(np.array([-.44,.72,.59]))
fill=unit(np.array([.71,.35,.47]))
rim=unit(np.array([.75,.48,-.54]))

def draw_frame(v):
 im=np.array(base)
 depth=np.full((H,W),-999.)
 for t,maps,tex in views:
  p=((v[:,[0,2,1]]*[1,1,-1]-[0,90,0])@rot.T).astype('f')
  tri=p[t]
  normal=np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0])
  weighted=np.zeros_like(p)
  for ii in t.T:np.add.at(weighted,ii,normal)
  n=unit(weighted)
  visible=normal[:,2]>0
  tri,t,tex=tri[visible],t[visible],tex[visible]
  screen=tri[:,:,:2]*[1.6,-1.6]+[W*.5,H*.5]
  ids,x,y,w=[np.concatenate(chunks) for chunks in zip(*raster(screen))]
  z=(tri[ids,:,2]*w[:,:,0]).sum(1)
  sel=(x>=0)&(x<W)&(y>=0)&(y<H)
  x,y,z,w,ids=x[sel],y[sel],z[sel],w[sel],ids[sel]
  np.maximum.at(depth,(y,x),z)
  sel=depth[y,x]==z
  x,y,w,ids=x[sel],y[sel],w[sel],ids[sel]
  uv=(tex[ids]*w).sum(1)
  a,b=maps[0].shape[:2]
  ij=tuple(((uv[:,::-1]*[-a,b])%[a,b]).astype(int).T)
  c=maps[0][ij].astype('f')
  nor=unit((n[t[ids]]*w).sum(1))
  if len(maps)>1:
   ref=maps[1][ij]/127.5-1
   u,bitangent=tangent(tri[ids],tex[ids],nor)
   nor=unit(nor+u*ref[:,:1]*.72+bitangent*ref[:,1:2]*.72)
  def lambert(l):return np.maximum(dot(nor,l),0)
  shade=.31+1.25*lambert(light)*[1.08,1,.93]+.42*lambert(fill)*[.7,.8,1]
  color=c*shade**.55+lambert(rim)**1.5*[66,78,86]+lambert(light)**18*14
  im[y,x]=color.clip(0,255).astype('B')
 return Image.fromarray(im)

for j,(clip,duration) in enumerate([('Idle',4.2),('Roaming',2.4),('Chasing',1.6),('GettingUp',6.5),('GettingUpSit',4.1)]):
 samples=np.load(tmp/(clip+'.npy'))
 W,H=(295,400) if j<3 else (435,400)
 rot=Rotation.from_euler('yx',[-42 if j<3 else -65,6],degrees=True).as_matrix()
 base=Image.new('RGB',(W,H),(26,31,35))
 mask=Image.new('L',base.size)
 ImageDraw.Draw(mask).ellipse((W*.12,327,W*.88,363),fill=206)
 base.paste((8,10,12),(0,0,W,H),mask.filter(ImageFilter.GaussianBlur(11)))
 draw=ImageDraw.Draw(base)
 draw.text((16,12),clip,font=ImageFont.truetype('C:/Windows/Fonts/segoeuib.ttf',18),fill='#e9ede2')
 draw.text((16,369),f'0{j+1}     /     {duration:.1f} s',font=ImageFont.truetype('C:/Windows/Fonts/consolab.ttf',15),fill='#bfc698')
 frames=[draw_frame(v) for v in samples[:32 if j<3 else 33]]
 delay=[10*(round(100*duration*(i+1)/32)-round(100*duration*i/32)) for i in range(32)]
 if j>=3:delay[0]+=400;delay.append(650)
 frames[0].save(out/(clip+'.gif'),save_all=True,append_images=frames[1:],duration=delay,loop=0,disposal=2)
 print(clip,flush=True)

