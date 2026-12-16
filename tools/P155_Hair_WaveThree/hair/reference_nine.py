"""Blender -b -P tools/P155_Hair_WaveThree/hair/reference_nine.py [-- 1 2 ...]. Head-space guides in mm."""
from pathlib import Path
import sys
import shutil
from math import sin, cos, pi
import numpy as np
import bpy
import bmesh
sys.path.insert(0, str(Path(__file__).parent))
import build_hair as h

names = "spirals loose side_pony round_bob wolf straight short braids twin_tails".split()
out = h.ROOT/"assets/hair/reference/F"
views = h.GATED/"reference"
for folder in (out, views):
    folder.mkdir(parents=True, exist_ok=True)
# buzz_F lives canonically in assets/hair/sculpt/F (no duplicate FBX copy in reference/F).
import build_gallery
for az in (0,-35,145):
    src_png = h.GATED/"sculpt"/f"buzz_{az}.png"
    if src_png.is_file():
        shutil.copy2(src_png,views/f"buzz_{-40 if az==-35 else az}.png")
c = h.load_scene("F")
style = dict(h.STYLES["bob_sweep"],hairline={0:62,35:66,60:77,90:81,125:113,180:132},
             shell_thick=.005,color_root=(.071,.013,.023),color_tip=(.41,.068,.101))
mat = h.hair_material(style)
origin = c.c
c.c = h.Vector((0,-.014,c.z_top-.093))
cap = h.build_shell_grid(c,style,40,19)
for ring in cap["P"]:
    for point in ring:
        d = (h.Vector(point)-c.c).normalized()
        hit = c.head_bvh.ray_cast(c.c,d,1)[0]
        if hit is not None:
            point[:] = c.c+d*max((hit-c.c).length+.003,(h.Vector(point)-c.c).length)
c.c = origin
shell = dict(h.shell_mesh(c,style,cap),kind="shell")


def unit(v):
    return v/max(1e-9,np.linalg.norm(v))


def lock(path, width, depth, axis, group="fringe", rows=19, sway=.2, blunt=False, tube=False):
    # Transport the cross section along the guide so that curls do not flip at inflections.
    pts = np.array(path,float)/1000
    pts[:,2] = c.z_top-pts[:,2]
    mid = h.resample(h.catmull(pts),rows+1)
    if blunt and rows>3:
        mid[-2] = .88*mid[-1]+.12*mid[-2]
    tangents = np.gradient(mid,axis=0)
    spine = np.linalg.norm(np.diff(mid,axis=0),axis=1).sum()
    seed = len(parts)
    verts,faces,uv,u = [],[],[],[]
    sides = 8 if tube or depth>=4 else 5
    for i,(center,tangent) in enumerate(zip(mid,tangents)):
        t = i/rows
        tangent = unit(tangent)
        axis = unit(axis-np.dot(axis,tangent)*tangent)
        normal = np.cross(tangent,axis)
        taper = min(1, ((1-t)*(9 if blunt else 3.2))**.72)
        w = np.interp(t,np.linspace(0,1,len(width)),width)*taper*.001
        thick = w*depth if tube else min(w,depth*.001*taper)
        for j in range(sides if i<rows else 1):
            a = j*2*pi/sides
            verts.append(center+axis*w*cos(a)+normal*thick*sin(a))
            uv.append((.5+.125*(seed%4+.5+.5*cos(a)),t))
            u.append(t)
            if i<rows:
                b = i*sides+j
                d = i*sides+(j+1)%sides
                if i==rows-1:
                    faces.append((b,d,rows*sides))
                else:
                    faces.extend([(b,d,b+sides),(d,d+sides,b+sides)])
    faces.extend((0,j+1,j) for j in range(1,sides-1))
    pos,u = np.array(verts),np.array(u)
    fall = c.z_top-pos[:,2]
    step = np.select([fall<=c.cuts[k] for k in h.STEPS[1:]],range(1,5),4)
    rand = np.full_like(u,.14+.8*((seed*.618)%1))
    guide = dict(group=group,pts=mid,L=spine,sway=sway)
    parts.append(dict(kind="lock",lock=guide,pos=pos,tris=np.array(faces),uv0=np.array(uv),
                      uv1=np.column_stack(((step+.5)/5,rand)),U=np.clip((u-.32)/.68,0,1),
                      col=np.column_stack((u,np.clip(fall/c.H,0,1),np.ones_like(u),rand))))


def crown(k):
    # Common rounded dome. The final sections control the drop and turn under the jaw.
    for i,a in enumerate(np.linspace(.82,2*pi-.82,24)):
        x,y = sin(a),-cos(a)
        group = "back" if y>.57 else "side_l" if x>0 else "side_r"
        def section(r,z):
            return [r*x,-11+(r+12)*y,z]
        path = [[6*x,-19+20*y,-9],section(39,-3),section(69,14),section(89+1.2*sin(i*2.52),44),section(96+1.4*sin(i*2.52),79)]
        variation = 7*sin(i*4.8)
        w = [6,17,20+3*sin(i*4),18,13]
        if k in (2,6):
            length = (313 if k==2 else 380)+variation+26*y
            path += [section(99,131),section(104,205),section(96,263),section(108 if k==2 else 99,length)]
            if k==6 and abs(x)>.81:
                path[-3][1] -= 48
                path[-2][1] -= 93
                path[-1][1] -= 111
            if k==2 and abs(x)>.91:
                path[-3][1] -= 23
                path[-2][1] -= 53
                path[-1][1] -= 75
        elif k==4:
            path += [section(100,111),section(94,152),section(77,182),section(51,192+variation*.6)]
        elif k==5:
            path += [section(105,110),section(95,148),section(61,181+variation)]
        elif k==7:
            path += [section(96,98),section(85+variation,113+43*max(0,y)+variation)]
        elif k==8:
            path += [section(102,134),section(97,171),[np.sign(x)*80,-44+53*y,209]]
        else:
            path += [section(87,111),section(71,132+18*y),section(45,134+19*y+variation*.4)]
            w = [5,17,20,21,20]
        # Sweep around the dome and turn the nape under the gathered styles.
        drift = 9*sin(3*a)+4*cos(5*a)
        for index,p in enumerate(path):
            u = index/(len(path)-1)
            offset = drift*sin(pi*u)+6*sin(2*pi*u+2*a)*u
            if k in (1,3,9):
                offset += 24*x*u*u*max(0,y)
                if y<-.25 and u>.58:
                    p[0] = np.sign(x)*max(abs(p[0]),64-24*max(0,u-.86))
                    p[1] = max(p[1],-57+55*(u-.58))
            p[0] += offset*y
            p[1] -= offset*x
        lock(path,w,5.5+1.5*sin(i*4),[-y,x,0],group,sway=.57 if k in (2,4,5,6,8) else .09,blunt=k in (1,3,4,6,9))


def bangs(k):
    for s in (-1,1):
        group = "side_l" if s>0 else "side_r"
        def mirror(points):
            return [(s*x,y,z) for x,y,z in points]
        for j in range(4):
            v = j/3
            end = 86+18*v+5*sin(5*v+s)
            path = [[7,-38,-6],[14+25*v,-77+27*v,-1],[25+40*v,-109+42*v,22],
                    [43+41*v,-116+54*v,58],[76+23*v,-101+51*v,end]]
            if k==6:
                x = 10+19*v*3
                path = [[4,-36,-6],[x*.58,-78+24*v*v,-1],[x*.91,-110+32*v*v,28],
                        [x,-119+31*v*v,68],[x,-116+28*v*v,94+4*v]]
            elif k in (5,7,8):
                path[-1] = [74+36*v,-92+43*v,87+11*v]
            elif k==9 and s<0:
                path[-2] = [60+24*v,-102+42*v,55]
                path[-1] = [81+14*v,-82+44*v,101]
            if k==1:
                path.append([107+10*v,-64+29*v,89+5*v])
            lock(mirror(path),[6,16,18,16,9],5,[1,0,0],blunt=k==6)
            if j==0 and k!=6:
                detail = np.array(path,float)
                detail[:,1] -= 5
                detail[-1] += [-9,-6,9]
                lock(mirror(detail),[1,3,4,2],2,[1,0,0],rows=14)
        if k!=7:
            for j in range(3):
                end = {2:252,4:184,5:154,6:146,8:165,9:194}.get(k,192)
                path = [[43,-51,5],[70,-69,36],[85+j*4,-64+j*12,91],
                        [79+j*6,-78+j*12,127],[55+j*8,-80+j*10,end+6*j]]
                if k in (5,8):
                    path[-2] = [83+j*4,-78+j*6,109+j*8]
                    path[-1] = [48+j*7,-104+j*6,end-14+j*14]
                if k==6:
                    path[1] = [62,-83,37]
                    path[2] = [70+j*5,-90+j*3,82]
                    path[-2] = [70+j*4,-99+j*3,114]
                    path[-1] = [48+j*6,-104+j*4,145+j*3]
                if k==2:
                    path[-1] = [95+j*9,-97+j*14,end+16*j]
                lock(mirror(path),[6,14,17,12,7],5,[.54,s*.84,0],group,sway=.4)
        if k==5:
            for j in range(3):
                lock(mirror([[62,22,25],[88,38,71],[85,47,123],
                             [65,48,175],[75-j*12,32+j*14,190-j*4]]),
                     [5,15,18,13,6],5,[0,1,0],group)
        if k in (5,7):
            for j in range(2):
                lock(mirror([[30,-42,-4],[59,-63,17],[81,-62,48+j*20],
                             [99,-59,70+j*23],[111-j*4,-53,65+j*25]]),
                     [3,12,14,7,2],4,[.3,s*.9,0],group)
    if k!=6:
        for j in range(2 if k!=9 else 1):
            x = (j-.5)*13 if k!=9 else -10
            tip = {2:19,4:17,8:-20,9:13}.get(k,-16)
            lock([[x*.3,-41,-8],[x,-85,1],[x,-120,24 if k==8 else 32],[x+6,-124,47 if k==8 else 68],
                  [x*.48+tip,-119, (73 if k==8 else 106)-j*12]],
                 [6,15,16 if k!=9 else 8,12,5],4,[1,0,0])
        sign = 1 if k in (4,5,7) else -1
        lock([[0,-14,-6],[5*sign,-15,-21],[19*sign,-20,-31],[39*sign,-27,-30]],
             [3,5,4,2],2,[1,0,0],rows=10)

def accessories(k):
    for s in (-1,1):
        group = "side_l" if s>0 else "side_r"
        def bundle(path,width,rows=26,ratio=.86):
            lock([(x*s,y,z) for x,y,z in path],width,ratio,[1,0,0],group,rows,.85,tube=True)
        if k==1:
            bundle([(67,4,65),(109,6,62),(128,5,92),(123,5,144),(112,4,193)],
                   [18,34,29,19,5])
            path = []
            for t in np.linspace(0,1,70):
                a = pi+7*pi*t
                r = 32*(1-t)+4
                path.append((119-10*t+r*cos(a),6+r*sin(a),53+155*t))
            bundle(path,[12,22,18,13,8,4],65,.94)
        if k==3 and s==-1:
            for j in range(7):
                a = j*2*pi/7
                x,y = 17*cos(a),17*sin(a)
                bundle([(0,47,17),(38+x*.55,79+y,5),(90+x,61+y,35),(111+x,36+y,92),
                        (116+x,16+y,152),(107+x,-22+y,220),(115+x*.55,-64+y,253),
                        (94+x*.5,-99+y,284),(105+x*.4,-118+y,317+8*cos(a))],
                       [9,13,16,15,11,7])
        if k==8:
            for j in range(3):
                path = []
                for t in np.linspace(0,1,56):
                    a = 2*pi*j/3+5*pi*t
                    x = 86-27*t+(17-11*t)*sin(a)
                    path.append((x,-47-108*sin(t*pi*.5)+9*sin(2*a),182+138*t))
                bundle(path,[15,14,12,9,7],45)
            bundle([(62,-152,300),(59,-155,312),(57,-156,319)],[9,14,12],10)
            bundle([(64,-149,285),(59,-156,316),(48,-156,343),(34,-150,349)],[7,15,12,5])
        if k==9:
            for j in range(6):
                a = j*pi/3
                x,y = 17*cos(a),18*sin(a)
                bundle([(58,11,27),(87+x*.55,16+y*.6,10),(111+x,21+y,43),
                        (124+x,19+y,119),(131+x,-30+y,197),(137+x,-118+y,287),
                        (124+x,-159+y,378+13*sin(a))],[10,14,17,18,14,9],30)


def build(k):
    global parts
    parts = [shell]
    crown(k)
    bangs(k)
    accessories(k)
    bones = h.chain_bones(c,[p["lock"] for p in parts[1:]])
    base,_ = h.make_object(c,style,parts,names[k-1],bones,mat)
    obs = []
    for lod,budget in enumerate([15000,*h.LOD_TARGETS[1:]]):
        ob = base.copy()
        ob.data = base.data.copy()
        bpy.context.scene.collection.objects.link(ob)
        bpy.context.view_layer.objects.active = ob
        mod = ob.modifiers.new("reduce","DECIMATE")
        mod.ratio = min(1,(budget-2)/len(ob.data.polygons))
        mod.use_collapse_triangulate = True
        bpy.ops.object.modifier_apply(modifier=mod.name)
        ob.hide_render = lod!=0
        obs.append(ob)
    bpy.data.objects.remove(base,do_unlink=True)
    return obs,bones


ids = list(map(int,sys.argv[sys.argv.index("--")+1:])) if "--" in sys.argv else range(1,10)
models = {k:build(k) for k in ids}
mesh = bmesh.new()
mesh.from_mesh(c.face.data)
bmesh.ops.delete(mesh,geom=[f for f in mesh.faces if f.material_index and
                 all(.06<c.z_top-v.co.z<.14 and v.co.y<-.07 for v in f.verts)],context="FACES")
mesh.to_mesh(c.face.data)
mesh.free()
cam = h.setup_preview(c,next(iter(models.values()))[0][0],(400,460))
sc = bpy.context.scene
sc.render.engine="CYCLES"
sc.cycles.samples=3
sc.cycles.use_denoising=True
for k,(obs,bones) in models.items():
    for group,_ in models.values():
        group[0].hide_render = group is not obs
    for az in [0,-40,145]:
        long = k in (2,3,6,8,9)
        h.aim(cam,c,az,dist=1.74 if k in (6,9) else 1.58 if long else 1.55 if k==1 else 1.23,dz=-.052 if long else .017)
        h.render(views/f"{k}_{az}.png")
for k,(obs,bones) in models.items():
    h.export_fbx(c,h.make_armature(c,bones),obs,out,names[k-1]+"_F")
if (views / 'before').is_dir():
    build_gallery.build(views)
else:
    shutil.copy2(Path(__file__).with_name('hair_gallery.html'),views/'index.html')
