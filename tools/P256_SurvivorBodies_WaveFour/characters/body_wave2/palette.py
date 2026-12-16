"""Paint the Wave 2 fit suit and face in rest space. UV0 remains free for the original materials."""
import bpy
import numpy as np
from sculpt import ramp, g


def paint(tag, pts, head):
    x,y,z = pts.T*1000
    a = abs(x)
    dark = tag.endswith('_Black')
    tag = tag.removesuffix('_Black')
    f, dead = tag == 'Female', tag == 'Zombie'
    tint = [159,137,119] if dead else [106,75,63] if dark else [232,196,189]
    c = np.full(pts.shape, tint, dtype=np.float32)
    def mix(rgb,w):
        c[:] += (rgb-c)*np.clip(w,0,1)[:,None]
    # Rest-space fields span UV islands and preserve asymmetry.
    def field(size):
        i,j,k = x/size,y/size,z/size
        return (np.sin(i+.73*j+np.cos(k)) * np.cos(k-.51*j)
                + .6*np.sin(.83*k+j-.63*i) + .42*np.cos(1.7*j+i+.8*k))
    patch = field(24)+.55*field(9)
    grain = field(3)+.65*field(1.2)+.42*field(.53)
    c += ((patch*5+grain*3) if dead else (patch*2.4+grain*1.45))[:,None]
    knee = z-(479 if f else 495)
    elbow = g(a-(317 if f else 353),48)*g(z-(1135 if f else 1198),49)
    hands = ramp(428 if f else 473,481 if f else 534,a)
    joints = (g(knee,42)*ramp(10,-59,y)+elbow*ramp(-42,30,y)
              + .52*g(z-81,24)+.6*hands+.5*g(z-28,24))
    warm = [126,71,55] if dead else [146,65,51] if dark else [202,100,95]
    shade = [42,43,45] if dead else [44,28,29] if dark else [128,84,91]
    mix(warm,joints*(.32+.045*patch))
    mix(shade,.27*(elbow+g(knee+5,23)*ramp(5,42,y)+hands*.55))
    neck = z-(1440 if f else 1520)
    folds = g(neck,65)*g(a-35+.24*neck,14)+g(neck+114-.27*a,13)*g(a-81,66)*ramp(0,-65,y)
    mix(shade,folds*(.54 if dead else .115))
    if dead:
        mix([73,76,73],.29*ramp(-.4,1.85,patch+.33*grain))
        mix([89,47,43],.23*ramp(-.25,-1.9,patch+.36*grain))
        mix(shade,.62*hands+.32*g(z-44,55))
        ribs = np.cos((neck+2.2*field(14)-.48*a+.0015*a*a)/5.6)
        mix(shade,.19*g(neck+274,87)*g(a-99,52)*ramp(-25,-83,y)*ramp(0,1,ribs))
    if head:
        h = z-(1593 if f else 1686)
        front = ramp(-35,-78,y)
        u = a-(30 if f else 32.3)
        mix([138,52,50] if not dead else [71,46,50],.33*ramp(61,79,a)*g(h+19,30))
        mix(warm if not dead else [68,58,58], (.34 if f else .22)*front*(g(u-11,16)*g(h+24,10)+g(x,11)*g(h+41,7)))
        mix(shade if not dead else [28,25,24],front*g(u,16)*g(h,10)*(.61 if not dead else .94))
        mix([52,23,23],front*g(a-8,4)*g(h+(48 if f else 53),1.8)*.75)
        if dead:
            mix([55,48,51],front*g(u-8,13)*g(h+44,16)*.7)
            mix([71,24,26],front*g(a-19,15)*g(h+76,18)*.96)
            mix([60,26,28],front*g(a-16-2*np.sin(h/8),2.5)*g(h+94,14)*.81)
        else:
            # Brows, lid margin, lips and beard shadow.
            t = (a-11)/43
            arch = (16 if f else 12) + (4.5 if f else 4)*np.sin(t*2.95) - 4*ramp(.65,1,t)
            width = (2.35 if f else 3.7)*(1-.86*ramp(.4,1.05,t))
            brow = ramp(-.045,.09,t)*ramp(1.05,.86,t)*ramp(width+.75,width-.55,abs(h-arch))
            mix([28,18,17] if dark else [74,44,39] if f else [39,24,23],front*brow*.94)
            lid = (4.2 if f else 3.7) - .021*(u-1)**2 + .06*u
            mix([50,21,25],front*g(h-lid,1.15)*ramp(16,10,abs(u))*.88)
            if not f:
                mix([44,40,42],ramp(-53,-86,h)*ramp(12,-60,y)*ramp(-151,-109,h)*.29)
            v = h+(70 if f else 73) + 1.2*g(x,5) - .7*g(a-7,4)
            edge = np.maximum(0,1-(a/(22 if f else 24))**2)
            lip = ramp(1.5,-1.5,abs(v)-(np.where(v>0,6.7,8.2)*edge))
            mix([110,55,54] if dark else [184,87,85] if f else [136,62,53],front*lip*ramp(25,19,a))
            mix([85,28,34],front*g(v,1.1)*ramp(24,16,a)*.51)
    if not head or f:
        # Painted coverage is separate from garment geometry and from skin UV0.
        leg = ramp(258,203,a)
        band = z-(1004 if f else 1010)-.14*a
        bottom = leg*ramp(2,-2,band)*ramp(-3,3,z-757-.58*a)
        mix([32,43,55] if not dead else [53,55,51],bottom)
        mix([17,25,36],bottom*ramp(-59,-51,band))
        mix([68,83,95],bottom*ramp(42,68,a-abs(z-550)*.02)*ramp(27,49,y)*.48)
        trim = [61,198,187] if f else [239,118,58]
        if not dead:
            mix(trim,bottom*ramp(6,2,abs(band+42)))

            if f:
                neckline = 1260 + .011*a*a
                strap = ramp(4,-4,abs(a-89)-22)
                top = ramp(3,-3,z-np.where(y<0,neckline,1324)+0)
                top = np.maximum(top,strap*ramp(1230,1300,z))
                top *= ramp(1113,1117,z)*ramp(1427,1402,z)*ramp(147,139,a)
                cut = ramp(3,-3, a-(130-.0018*(z-1177)**2))
                top *= np.maximum(cut,strap)
                mix([40,61,78],top)
                mix([26,36,52],top*ramp(1164,1158,z))
                mix(trim,top*np.maximum(ramp(6,2,abs(z-1133)),ramp(6,2,abs(z-neckline+9))*ramp(82,69,a)*ramp(0,-30,y)))
        else:
            mix([82,58,48],bottom*ramp(8,3,abs(band+39)))
            mix([62,48,53],ramp(431,555,a)*ramp(1010,880,z))
    return c/255


def raster(canvas, pixels, pos, tag, head):
    # Bin by triangle extent, then compute barycentric coordinates in batches.
    lo = np.floor(pixels.min(axis=1)).astype(int)
    size = np.ceil(pixels.max(axis=1)).astype(int)-lo+1
    bins = np.ceil(np.log2(size)).astype(int)
    keys = bins[:,0]*32+bins[:,1]
    for key in np.unique(keys):
        w,h = 2**(key//32),2**(key%32)
        row,col = np.indices((h,w)).reshape(2,-1)
        ids = np.flatnonzero(keys==key)
        step = max(1,150000//(w*h))
        for first in range(0,len(ids),step):
            sel = ids[first:first+step]
            x = col+lo[sel,0,None]
            y = row+lo[sel,1,None]
            a,b,c = pixels[sel].transpose(1,2,0)[:,:,:,None]
            X,Y = x-a[0],y-a[1]
            b,c = b-a,c-a
            det = b[0]*c[1]-b[1]*c[0]
            det = np.where(abs(det)<1e-9,np.nan,det)
            v = (X*c[1]-Y*c[0])/det
            u = (Y*b[0]-X*b[1])/det
            i,j = np.where((u>=0)&(v>=0)&(u+v<=1))
            if len(i):
                p,q,r = pos[sel[i]].transpose(1,0,2)
                xyz = p+v[i,j,None]*(q-p)+u[i,j,None]*(r-p)
                canvas[y[i,j],x[i,j],:3] = paint(tag,xyz,head)
                canvas[y[i,j],x[i,j],3] = 1


def atlas(tag, p, tri, uv, out, offset):
    # Body and head each have their own tile. Eyes use planar corneal UVs.
    name = tag
    s = 2048
    canvas = np.zeros((s,s,4),np.float32)
    base = tri.min(1)
    mapped = uv.copy()
    for head,mask in [(False,base<32334),(True,(base>=33040)&(base<44565-offset))]:
        coords = uv[mask].copy()
        coords[:,:,0] = (coords[:,:,0]-int(not head))*.494+.003+.5*int(head)
        coords[:,:,1] = coords[:,:,1]*.849+.146
        mapped[mask] = coords
        raster(canvas,coords*s-.5,p[tri[mask]],tag,head)
    tag = tag.removesuffix("_Black")
    # Bleed into gutters for mip sampling.
    for _ in range(6):
        for axis,shift in [(0,1),(1,1),(0,-1),(1,-1)]:
            nb = np.roll(canvas,shift,axis=axis)
            use = (canvas[:,:,3]==0)&(nb[:,:,3]>0)
            canvas[use] = nb[use]
    mouth = ((base>=32460)&(base<33040)) | ((base>=44565-offset)&(base<48345-offset))
    # The tongue and the two dental arches are interleaved in the FBX.
    # Use connectivity rather than an index range to distinguish ivory.
    inner = tri[(base>=44574-offset)&(base<48345-offset)]
    parent = {int(i):int(i) for i in np.unique(inner)}
    def find(i):
        while parent[i]!=i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    for i,j,k in inner.tolist():
        parent[find(i)] = parent[find(j)] = find(k)
    from collections import Counter
    counts = Counter(find(i) for i in parent)
    arches = [i for i in parent if counts[find(i)]>1000]
    assert len(arches)==2342
    teeth = np.isin(base,arches)
    canvas[:256,640:960,:3] = [.18,.04,.053]
    canvas[:256,960:1280,:3] = [.87,.80,.65] if tag=='Zombie' else [.95,.89,.82]
    for m,t in [(mouth&~teeth,800),(teeth,1120)]:
        mapped[m] = (uv[m]*165+[t-82,40])/s
    # Painted iris, limbal ring, radial fibres and two small studio catchlights.
    v,u = (np.indices((256,256))+.5-128)/6.4
    r = np.hypot(u,v)
    angle = np.arctan2(v,u)
    col = np.full((256,256,3),[.92,.875,.83])
    def blend(rgb,w):
        col[:] += (rgb-col)*np.clip(w,0,1)[:,:,None]
    if tag=='Zombie':
        blend([.37,.36,.32],np.ones_like(r))
        blend([.91,.81,.51],ramp(6,3,r))
        blend([.38,.25,.15],ramp(1.7,1.1,r))
    else:
        rad = 6.55 if tag=='Female' else 6.35
        blend([.10,.068,.07],ramp(rad+.55,rad,r))
        fibre = .75+.11*np.sin(53*angle+r)+.06*np.sin(93*angle)+.17*np.cos(r*3)
        rgb = [.34,.55,.51] if tag=='Female' else [.65,.40,.19]
        blend(fibre[:,:,None]*rgb,ramp(rad-.15,rad-1.4,r))
        blend([.055,.04,.06],ramp(3.55,3.05,r))
    col *= (.98-.42*ramp(0,6,v))[:,:,None]
    blend([1,1,.97],ramp(1.27,.67,np.hypot(u+2.35,v-2.15)))
    blend([.95,1,1],ramp(.7,.18,np.hypot(u-2.1,v+2.9)))
    canvas[:256,:256,:3] = col
    for i in range(2):
        start = 48345-offset+386*i
        m = (base>=start)&(base<start+386)
        center = [30.1,1593.1] if tag=='Female' else [32.1,1685.8]
        if i: center[0] = -center[0]
        mapped[m] = ((p[tri[m]][:,:,[0,2]]*1000-center)*6.4+128)/s
    canvas[:,:,3] = 1
    canvas[:,:,:3] = ((canvas[:,:,:3].clip(0,1)+.055)/1.055)**2.4
    im = bpy.data.images.new('T_W2_'+name, width=s,height=s,alpha=False)
    im.pixels.foreach_set(canvas.ravel())
    im.filepath_raw = str(out/('T_W2_'+name+'.png'))
    im.file_format = 'PNG'
    im.save()
    im.pack()
    return mapped,im


