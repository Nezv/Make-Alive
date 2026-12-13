import sys
from PIL import Image
W="C:/Users/Nez/Desktop/GitHub/Make Alive/library/gated/S127/M2_work/"
out=sys.argv[1]; names=sys.argv[2:]
ims=[Image.open(W+n) for n in names]
w,h=ims[0].size; s=0.5
s_=Image.new("RGB",(int(w*s)*len(ims),int(h*s)))
for i,im in enumerate(ims): s_.paste(im.resize((int(w*s),int(h*s))),(i*int(w*s),0))
s_.save(W+out)
