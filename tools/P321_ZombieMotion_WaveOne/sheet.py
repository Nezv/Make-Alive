from PIL import Image,ImageDraw
import numpy as np
from pathlib import Path
d=Path('work/slowtest')
pic=Image.new('RGB',(1320,1000),'#16202b')
draw=ImageDraw.Draw(pic)
for j,clip in enumerate(('GettingUp','GettingUpSit','Idle','Roaming','Chasing')):
 for i,p in enumerate(np.load(d/(clip+'.npy'))[[0,7,14,21,27,32]]):
  x,y,z=p.T
  angle=.2 if i<5 else 1.45
  a=y*np.cos(angle)+x*np.sin(angle)
  b=y*np.sin(angle)-x*np.cos(angle)
  draw.line((i*220,195+j*200,i*220+220,195+j*200),'gray')
  for k in np.argsort(b)[::2]:
   c=int(np.clip(157+b[k]*1.5,45,255))
   draw.point((i*220+110+a[k],195+j*200-z[k]),(c,c,c))
pic.save(d/'contact.jpg',quality=95)

