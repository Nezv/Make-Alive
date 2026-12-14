from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).parent))
import build_hair as h
import numpy as np
import bpy, bmesh
from math import sin, cos, pi
c=h.load_scene("M")
names = "quiff ember side_sweep curtains razor_shag mullet topknot half_tail tide locs".split()
out=h.ROOT/"assets/hair/reference/M"
views=h.GATED/"reference"
out.mkdir(parents=True,exist_ok=True)
views.mkdir(parents=True,exist_ok=True)
style=dict(h.STYLES["bob_sweep"],hairline={0:68,32:62,43:75,60:86,79:79,96:82,120:117,150:132,180:135},
           shell_thick=.004,color_root=(.018,.012,.026),color_tip=(.155,.081,.057))
mat=h.hair_material(style)
origin=c.c
c.c=h.Vector((0,-.018,c.z_top-.105))
cap=h.build_shell_grid(c,style,56,24)
for ring in cap["P"]:
    for point in ring:
        d=(h.Vector(point)-c.c).normalized()
        hit=c.head_bvh.ray_cast(c.c,d,1)[0]
        if hit is not None:
            point[:]=c.c+d*max((hit-c.c).length+.0025,(h.Vector(point)-c.c).length)
c.c=origin
shell=dict(h.shell_mesh(c,style,cap),kind="shell")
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


def silhouette(k):
    # Radial sections start just below the crown and split above the ears.
    for i,a in enumerate(np.linspace(.84,2*pi-.84,23)):
        x,y=sin(a),-cos(a)
        side=1 if x>0 else -1
        group="back" if y>.58 else "side_l" if x>0 else "side_r"
        def p(r,z,shift=0):
            return [x*r+y*shift,-22+y*(r+17)-x*shift,z]
        v=sin(i*4.6)
        path=[p(12,-6),p(43,-3),p(74,14,4*v),p(92,41)]
        width=[4,17,21,17,11]
        if k in (1,2,3,7):
            if k in (1,2,7) and y<-.4:
                continue
            path += [p(92,67),p(90,88+38*y+v*4),p(80,102+46*y,5*v)]
            if y>.18:
                path.insert(-1,p(91,96+40*y,3*v))
                path[-1]=p(73,108+45*y,6*v)
            if k==2 and y>.45:
                path[-1]=p(99+5*v,115+24*y,10*v)
        elif k in (4,5,6):
            end=112+max(0,y)*(58 if k==4 else 100 if k==5 else 164)
            path += [p(102,81,7*v),p(99,100+(end-110)*.48,11*v),p(87,end+13*v,14*v)]
            if k==5:
                path[-1]=p(109+v*9,end+19+13*v,-15)
            if k==6 and y<.2:
                path[-1]=p(88,97+v*9,12)
            if k==4 and y>0:
                path[-1:]=[p(90,end-18,7*v),p(66,end+5*v,9*v)]
            if k==6 and y>.3:
                path[-1:]=[p(98,end-52,16*v),p(80,end+14*v,22*v)]
        elif k in (8,9):
            path += [p(103,87),p(110,141+12*v,12*v),p(104,191+18*v,11*v)]
            end=(285 if k==8 else 341)+v*18
            path += [p(115,239,-9*v),p(104,end,18*v)]
            if abs(x)>.86 and y<.24:
                path[-3][1]-=34
                path[-2][1]-=75
                path[-1][1]-=97 if k==8 else 126
            elif k==9:
                path[-2][1]+=18
                path[-1][1]+=50
            width=[5,22,24,22,18]
        else:
            if y<.02: continue
            path += [p(90,73),p(82,112),p(64,141)]
        lock(path,width,5.8+v,[-y,x,0],group,rows=18,sway=.58 if k in (5,6,8,9) else .12)
    for s in (-1,1):
        group="side_l" if s>0 else "side_r"
        def curl(path,w,depth=5,axis=(1,0,0),**kw):
            lock([(s*x,y,z) for x,y,z in path],w,depth,axis,group,**kw)
        if k in (4,5,8,9):
            for j in range(3):
                end={4:143,5:178,8:226,9:310}[k]+10*j
                path=[[36,-61,3],[68,-91,33],[85+6*j,-89+14*j,92],
                      [80+8*j,-91+11*j,119],[71+11*j,-99+13*j,end]]
                if k in (8,9):
                    path[-1:]=[[94+j*5,-94+j*8,164],[82+j*7,-113+j*10,206],
                               [105+j*7,-142+j*12,end]]
                curl(path,[6,16,14,11,6],axis=(.62,.79*s,0),sway=.52)
        if k in (2,5,6):
            for j in range(3):
                curl([[16,-37,-5],[60,-56,3],[85,-57,31+j*10],
                      [96,-51,49+j*18],[109-j*4,-33,43+j*23]],
                     [6,16,15,11,3],axis=(.4,.9*s,0))
        if k in (4,5,8,9):
            for j in range(5):
                t=j/4
                path=[[s*3,-48,-6],[4+35*t,-96+19*t,-7+9*t],
                      [16+47*t,-130+44*t,19+13*t],[48+40*t,-130+57*t,62+12*t],
                      [88+13*t,-88+42*t,90+11*t]]
                if k==5:
                    path[-2:]=[[38+45*t,-142+56*t,65],[12+82*t,-139+70*t,107-24*t]]
                if k==9:
                    path[-1:]=[[80+17*t,-101+47*t,113],[98+7*t,-102+46*t,171],[85+15*t,-127+51*t,213]]
                if k==8:
                    path[0][0]=s*24
                    path[1][0]+=s*24
                    path[2][0]+=s*20
                    path[3][0]+=s*12
                    if s<0:
                        path[3][1]-=10
                        path[-1]=[65+25*t,-117+45*t,122-24*t]
                curl(path,[5,15,17,15,7],5+j*.45)
        if k in (7,10):
            for j in range(4):
                curl([[12+10*j,-114+5*j,53],[18+13*j,-124+10*j,27],
                      [26+13*j,-81+10*j,-3+6*j],[23+13*j,-12,-12+6*j],
                      [19+8*j,48,5+8*j]],[2,12,16,13,5],5)
            for j in range(8):
                t=j/7
                curl([[3+65*t,-111+52*t,54+24*t],[5+69*t,-117+59*t,29+15*t],
                      [6+80*t,-61+42*t,-8+59*t],[15+61*t,18+32*t,-13+72*t],
                      [9+26*t,65+12*t,17+31*t]], [2,12,15,14,6],5,axis=(1,0,.3*s))
        if k in (1,2,7,10):
            for j in range(5):
                curl([[38,-75,20],[65,-86,28+7*j],[83,-51,38+10*j],[88,1,49+10*j],[74,43,69+12*j]],[4,12,14,13,5],5,axis=(.4,0,1))
        if k==7:
            curl([[51,-81,26],[67,-104,48],[81,-96,99],[74,-111,167]],[3,7,5,3],3)
        if k==10:
            for j in range(6):
                a=j*pi/5
                curl([[48,12,13],[74+21*cos(a),38+20*sin(a),31],
                      [99+19*cos(a),24+36*sin(a),107],[102+21*cos(a),-9+53*sin(a),198],
                      [111+18*cos(a),-77+106*sin(a),267+29*cos(3*a)]],
                     [6,10,10,9,9],.93,rows=22,tube=True,blunt=True,sway=.65)
    if k in (1,2,3,6):
        for i in range(15):
            t=i/14
            x=(2*t-1)*67
            u=abs(x)/67
            v=sin(i*4)
            path=[[x,-114+51*u*u,54+11*u],[x-4,-129+56*u*u,24+9*v],
                  [x+11,-92+21*u,-17+38*u*u+8*v],[x+24,-29,-28+39*u*u],[x+16,39,3+39*u*u]]
            if k==2:
                path=[[x,-111+49*u*u,55],[x,-123+54*u*u,29+8*v],[x+8,-90,-13+27*u],
                      [x+19*v,-52+27*v,-49+39*u+11*v]]
            if k==3:
                t=i/11
                path=[[33,-42+44*t,-4],[21-58*t,-94+67*t,-7+10*t],
                      [17-90*t,-132+66*t,22],[5-99*t,-142+75*t,54],
                      [-27-74*t,-137+86*t,107-26*t+13*v]]
                if i>10:
                    path=[[35,-42,-4],[62,-78,18],[86,-72+7*(i-11),49],[93,-54+10*(i-11),97]]
            if k==6:
                path=[[x*.55,-39,-5],[x*.78,-93,-12+24*u],[x,-131+52*u*u,24],
                      [x+12,-146+65*u*u,64+9*v],[x+17,-132+68*u*u,80+16*v]]
            lock(path,[2,12,16,13,4],5+v,[1,0,0])
    if k==2:
        for i in range(12):
            a=i*2.4
            x=56*cos(a)
            lock([[x*.5,-49,3],[x,-25,-12],[x*1.35,20,-24+11*sin(a)],
                  [x*1.32,43+22*sin(a),-17+21*cos(a)]],[6,18,15,4],7,[1,0,0],"back")
    if k in (7,8,10):
        for j in range(9):
            a=j*2*pi/9
            x,y=22*cos(a),21*sin(a)
            path=[[0,16,6],[x,53+y,-17],[x*1.3,95+y,16],[x,113+y,93],
                  [x*1.3,123+y,188],[x,107+y,249+21*cos(a)]]
            if k==8:
                path[1][2]=-43
                path[2][2]=-14
            if k==7:
                path=[[0,34,5],[x,48+y,-29],[x*1.6,73+y,-55],
                      [x*1.35,94+y,-30],[x*.57,79+y,5]]
            if k==10:
                path=[[0,18,6],[x,43+y,-28],[2*x,85+y,-21],[2.8*x,108+y,53],[3*x,122+y,172+32*sin(a)]]
            lock(path,[8,14,16,14,8],.86,[1,0,0],"back",rows=22,tube=True,sway=.12 if k==7 else .78)
    if k in (1,3,4,5,7,8,9,10):
        for j in range(2):
            lock([[-10,-68,-3],[-16,-125,19],[-15+j*9,-141,63],
                  [-20+j*15,-138,101-14*j]],[4,8,6,2],3,[1,0,0])
def build(k):
    global parts
    parts = [shell]
    silhouette(k)
    bones = h.chain_bones(c,[p["lock"] for p in parts[1:]])
    base,_ = h.make_object(c,style,parts,names[k-1],bones,mat)
    obs = []
    for lod,budget in enumerate([12000,*h.LOD_TARGETS[1:]]):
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


ids = list(map(int,sys.argv[sys.argv.index("--")+1:])) if "--" in sys.argv else range(1,11)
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
        long = k in (6,8,9,10)
        h.aim(cam,c,az,dist=1.78 if long else 1.53,dz=-.026 if long else .017)
        h.render(views/f"m{k}_{az}.png")
for k,(obs,bones) in models.items():
    h.export_fbx(c,h.make_armature(c,bones),obs,out,names[k-1]+"_M")

import build_gallery
build_gallery.build(views)
