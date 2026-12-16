from PIL import Image, ImageDraw
import numpy as np
r=Image.open("r_front.png").convert("RGB")
d=np.load("body0.npz",allow_pickle=True); zc=d["V"][:,2].max()/2
s=1000/1.75; k=s/(614/1.46)
ref=Image.open("../../library/references/ref_body_female_proportions_2.png").convert("RGB")
ref=ref.resize((round(ref.width*k),round(ref.height*k)))
floor=500+zc*s
c=Image.new("RGB",r.size,(60,60,60)); c.paste(ref,(round(300-197*k),round(floor-644*k)))
# keep only the front figure
c.crop((0,0,600,1000))
Image.blend(r,c,.5).save("ov.png")
a=Image.new("RGB",(1200,1000)); a.paste(c,(0,0)); a.paste(r,(600,0)); a.save("ab.png")
