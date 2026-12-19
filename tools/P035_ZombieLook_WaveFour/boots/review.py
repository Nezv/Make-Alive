from PIL import Image,ImageFont,ImageDraw,ImageFilter
from pathlib import Path
tmp=Path(__file__).resolve().parents[3]/'work/w4test'
out=tmp/'final'
def sheet(file,head,labels):
 w,h=(740,700) if head else (620,1050)
 width=w*len(labels)+80
 im=Image.new('RGB',(width,h+235),'#181d21')
 draw=ImageDraw.Draw(im)
 def label(x,y,t,sz,color='#e3e3de',font='segoeuib'):
  draw.text((x,y),t,font=ImageFont.truetype('C:/Windows/Fonts/'+font+'.ttf',sz),fill=color)
 label(52,27,'MAKE ALIVE     /     P035      +      WAVE 04',20,'#bfc698','consolab')
 label(50,58,'Sculpt detail' if head else 'Walker   /   Rig study',43)
 draw.line((52,132,width-52,132),'#535c5e',2)
 for i,(name,title,detail) in enumerate(labels):
  art=Image.open(tmp/('Final'+name+'.png')).convert('RGBA')
  art.thumbnail((w,h),Image.Resampling.LANCZOS)
  x=40+i*w
  if not head:
   mask=Image.new('L',im.size)
   ImageDraw.Draw(mask).ellipse((x+85,h+48,x+w-86,h+133),fill=190)
   im.paste((5,8,10),(0,0,*im.size),mask.filter(ImageFilter.GaussianBlur(22)))
  im.paste(art,(x+(w-art.width)//2,135),art)
  label(x+12,h+138,title,28)
  label(x+12,h+181,detail,21,'#bfc698','consola')
 im.save(out/(file+'.jpg'),quality=94,subsampling=0)
sheet('Study',False,[('PlayFront','Play   /   Rest','29,590 triangles'),('PlayBend','Play   /   Stagger','Frame 25   /   24 fps'),('PlayBack','Play   /   Back','53 bones   /   4 weights max')])
sheet('Compare',True,[('PlayFace','Play','29,590 triangles   /   Full body'),('NearFace','Near','77,146 triangles   /   Full body')])

