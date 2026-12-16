from PIL import Image, ImageDraw
import numpy as np
from scipy import ndimage
im = Image.open(r"../../library/references/ref_body_female_proportions_2.png").convert("RGB")
print(im.size)
a = np.array(im).astype(float)
g = a.mean(2)
m = (g > 85) | ((a[:,:,0]-a[:,:,1] > 40))
m = ndimage.binary_closing(m, iterations=2)
m = ndimage.binary_fill_holes(m)
m = ndimage.binary_opening(m, iterations=1)
lab,n = ndimage.label(m); s = ndimage.sum(m,lab,range(1,n+1)); big = np.argsort(s)[::-1][:2]+1
f = min(big, key=lambda k: np.where(lab==k)[1].mean())
M = lab==f
Image.fromarray((M*255).astype(np.uint8)).save("ref_mask.png")
ys,xs = np.where(M); print("bbox", xs.min(), xs.max(), ys.min(), ys.max())
for y in range(ys.min()+2, ys.max(), 9):
    r = np.where(M[y])[0]; runs=[]; 
    if len(r):
        st=r[0]
        for i in range(1,len(r)+1):
            if i==len(r) or r[i]!=r[i-1]+1:
                runs.append((int(st),int(r[i-1])));
                if i<len(r): st=r[i]
    print(y, runs)
