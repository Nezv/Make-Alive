"""Render the exported skin through a small CPU rasterizer for a motion contact check."""
import numpy as np
from PIL import Image,ImageDraw,ImageFont,ImageFilter
from verify import check,out
from project import raster,tangent,unit,dot
from scipy.spatial.transform import Rotation
j,get,data,times,pose=check('Play',True)
tmp=out.parent
W,H=480,640
rot=Rotation.from_euler('yx',[-32,6],degrees=True).as_matrix()
light=unit(np.array([-.44,.72,.59]))
fill=unit(np.array([.71,.35,.47]))
rim=unit(np.array([.75,.48,-.54]))
views=[]
for p,(_,w,ids,t) in zip(j['meshes'][0]['primitives'],data):
 first='normalTexture' in j['materials'][p['material']]
 maps=[np.asarray(Image.open(tmp/('Play'+label+'.png')).convert('RGB')) for label in (['Color','Normal'] if first else ['Lower'])]
 tex=get(p['attributes']['TEXCOORD_0'])[t].astype('f')
 tex[:,:,1]=1-tex[:,:,1]
 views.append((maps,tex))
base=Image.new('RGB',(W,H),(26,31,35))
mask=Image.new('L',base.size)
ImageDraw.Draw(mask).ellipse((86,565,419,608),fill=200)
base.paste((8,10,12),(0,0,W,H),mask.filter(ImageFilter.GaussianBlur(16)))
draw=ImageDraw.Draw(base)
font=ImageFont.truetype('C:/Windows/Fonts/consolab.ttf',15)
draw.text((19,16),'P035  /  PLAY',fill=(200,207,174),font=font)
draw.text((19,H-32),'STAGGER     24 FPS     29,590 TRIS',fill=(200,207,174),font=font)
def draw_frame(time):
 im=np.array(base)
 depth=np.full((H,W),-999.)
 for v,(_,_,_,t),(maps,tex) in zip(pose(time),data,views):
  p=((v-[0,.88,0])@rot.T).astype('f')
  tri=p[t]
  normal=np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0])
  weighted=np.zeros_like(p)
  for ii in t.T:np.add.at(weighted,ii,normal)
  n=unit(weighted)
  visible=normal[:,2]>0
  tri,t,tex=tri[visible],t[visible],tex[visible]
  screen=tri[:,:,:2]*[313,-313]+[W*.5,H*.5]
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
   u,v=tangent(tri[ids],tex[ids],nor)
   nor=unit(nor+u*ref[:,:1]*.72+v*ref[:,1:2]*.72)
  def lambert(l):return np.maximum(dot(nor,l),0)
  shade=.31+1.25*lambert(light)*[1.08,1,.93]+.42*lambert(fill)*[.7,.8,1]
  color=c*shade**.55+lambert(rim)**1.5*[66,78,86]+lambert(light)**18*14
  im[y,x]=color.clip(0,255).astype('B')
 return Image.fromarray(im)
frames=[draw_frame(t) for t in times[:-1:2]]
frames[12].save(tmp/'apex.png')
frames[0].save(out/'Stagger.gif',save_all=True,append_images=frames[1:],duration=[80,80,90]*8,loop=0,disposal=2)

