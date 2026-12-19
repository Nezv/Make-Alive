"""Density review of the actual triangulated exports in bind pose."""
from PIL import Image,ImageDraw,ImageFont
from verify import read,out
from scipy.spatial.transform import Rotation
import numpy as np
pic=Image.new('RGB',(2480,2360),'#171c20')
draw=ImageDraw.Draw(pic)
for name,x in [('Play',620),('Near',1860)]:
 j,get=read(out/(name+'.glb'))
 tris=[]
 for part in j['meshes'][0]['primitives']:
  p=get(part['attributes']['POSITION'])
  t=get(part['indices']).reshape(-1,3)
  tris.append(p[t])
 count=[len(t) for t in tris]
 p=np.vstack(tris)
 p=((p-[.02,.87,0])@Rotation.from_euler('yx',[7,4],degrees=True).as_matrix().T)
 n=np.cross(p[:,1]-p[:,0],p[:,2]-p[:,0])
 n/=np.maximum(np.linalg.norm(n,axis=1,keepdims=True),1e-10)
 c=(np.maximum(n@[-.5,.7,.5],0)*88+30).astype(int)
 order=p[:,:,2].mean(1).argsort()
 pts=(p[:,:,:2]*[1170,-1170]+[x,1170]).reshape(-1,6).tolist()
 for k in order:
  if n[k,2]<=0:continue
  shade=int(c[k])
  line=(166,184,183) if k<count[0] else (205,177,120)
  draw.polygon(pts[k],fill=(shade,shade+5,shade+9),outline=line)
 draw.text((x-530,36),name+'    /    '+format(sum(count),',')+' tris',font=ImageFont.truetype('C:/Windows/Fonts/segoeuib.ttf',54),fill='#e3e3de')
 draw.text((x-530,2250),f'Sculpt   {count[0]:,}      Legs and boots   {count[1]:,}',font=ImageFont.truetype('C:/Windows/Fonts/consola.ttf',38),fill='#cdb178')
pic.save(out/'Wire.png')

