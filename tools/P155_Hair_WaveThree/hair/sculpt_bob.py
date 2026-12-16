"""Blender -b -P tools/P155_Hair_WaveThree/hair/sculpt_bob.py from repo root."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import build_hair as h
import bpy
import numpy as np
from math import sin, cos, pi

c = h.load_scene("F")
style = dict(h.STYLES["bob_sweep"],hairline={0:68,35:72,65:79,90:84,120:110,150:132,180:136},shell_thick=.003)
top = c.z_top
out = h.ROOT / "assets/hair/sculpt/F"
views = h.GATED / "sculpt"
for folder in (out, views):
    folder.mkdir(parents=True, exist_ok=True)


def profile(a, fringe, length, cut):
    """Sections in mm. The two fringe fans meet above the right brow."""
    if fringe:
        s = 1 if a > 0 else -1
        v = abs(a)
        if cut in ("blunt","wave"):
            if cut == "blunt":
                return [[2*s,-32,-9],[s*48*v,-78+24*v*v,-5+9*v],
                        [s*74*v,-110+39*v*v,21],[s*84*v,-121+51*v*v,53],
                        [s*82*v+6,-119+46*v*v,76+6*v],
                        [s*81*v+8,-113+41*v*v,89+20*v**5+3*sin(14*a)]]
            return [[s*.5,-35,-4],[s*(-2+49*v),-81+16*v,-8],
                    [s*(8+65*v),-115+46*v,26],[s*(39+52*v),-111+59*v,69],
                    [s*(77+25*v),-74+44*v,115],[s*(83+18*v),-83+45*v,167],
                    [s*(94+13*v),-73+41*v,204],[s*(83+14*v),-84+37*v,249-40*v]]
        if cut == "pixie":
            return [[26,-36,-6],[24+s*49*v,-70+20*v,-7+6*v],
                    [15+s*74*v,-113+52*v*v,21+12*v],
                    [4+s*84*v,-120+57*v*v,49+21*v],
                    [-14+s*76*v,-112+53*v*v,68+29*v+7*sin(11*a)]]
        x = 27 + s*43*v
        if s < 0:
            return [[26,-40,0],[25-52*v,-79+18*v,-6+6*v],
                    [22-86*v,-108+32*v*v,15+17*v],
                    [18-95*v,-122+53*v*v,43+21*v],
                    [4-91*v,-123+64*v*v,63+21*v],
                    [-22-67*v,-119+58*v*v,86+32*v**3]]
        return [[26,-36,0], [x,-73+15*v,-1+7*v],
                [22+s*54*v,-108+25*v*v,24+8*v],
                [20+s*60*v,-119+33*v*v,51+13*v],
                [20+s*64*v,-115+43*v*v,65+31*v],
                [20+s*65*v,-110+53*v*v,72+47*v]]
    x, y = sin(a), -cos(a)
    sweep = 13*sin(a*2+.4)
    bend = 7*sin(3*a)
    if cut == "pixie":
        end = 112+52*max(y,0)+8*sin(a*11)
        return [[20+9*x,-26+36*y,-9],[8+52*x,-14+69*y,-7+10*y*y],
                [85*x,-12+101*y,23],[91*x,-12+106*y,57],
                [87*x,-13+98*y,end*.75],[78*x,-12+83*y,end]]
    if cut in ("wave","blunt"):
        crown = [[8*x,-18+28*y,-7],[59*x,-14+71*y,-6+9*y*y],
                 [90*x,-12+104*y,24],[101*x,-9+111*y,76]]
        if cut == "blunt":
            return crown+[[101*x,-12+106*y,136],[98*x,-15+101*y,197],
                          [94*x,-17+95*y,211+4*sin(a*7)+.25*(length-50)]]
        return crown+[[106*x,-6+110*y,111+9*sin(3*a)],[95*x,-2+98*y,165+16*sin(3*a)],
                      [111*x+bend,-8+112*y,220+14*sin(3*a)],[108*x,-11+110*y,253],
                      [88*x+bend,-11+91*y,165+length+15*sin(5*a)]]
    return [[20+9*x,-26+36*y,-11], [13+56*x+sweep*.45,-15+72*y,-8+13*y*y],
            [4+86*x+sweep*.65,-12+105*y,23], [98*x+sweep*.44,-10+112*y,72],
            [99*x,-8+106*y,120], [102*x+bend,-6+99*y,151+length*0.42],
            [97*x+bend,-12+90*y,166+length*.85],
            [84*x+bend,-18+82*y,171+length+6*sin(4*a)]]


def sculpt(cut, a, width, fringe, length, rows, sides, seed, fine=False):
    # Flattened elliptical sections with closed tips and a shared longitudinal seam.
    def curve(angle):
        if fringe and cut in ("pixie","wave","blunt") and angle*a <= 0:
            angle = np.copysign(.0001,a)
        p = np.array(profile(angle, fringe, length, cut), dtype=float)
        p[:,2] = top*1000-p[:,2]
        path = h.resample(h.catmull(p/1000), rows+1)
        if cut == "wave":
            path[1:-1] = .25*path[:-2]+.5*path[1:-1]+.25*path[2:]
        if cut == "blunt" and not fine:
            path[-2] = .90*path[-1]+.10*path[-2]
        return path
    mid = curve(a)
    lateral = (curve(a+width/2)-curve(a-width/2))/2
    normal = np.cross(np.gradient(mid,axis=0), lateral)
    normal /= np.maximum(np.linalg.norm(normal,axis=1,keepdims=True),1e-9)
    radial = mid[len(mid)//2]-[0,-.01,top-.1]
    if normal[len(mid)//2] @ radial < 0:
        lateral *= -1
        normal *= -1
    group = "fringe" if fringe else "back" if a>2.27 and a<4 else "side_l" if a<pi else "side_r"
    if fine:
        t = np.linspace(0,1,rows+1)[:,None]
        mid += normal*(.009*np.sin(t*pi*.85)) + lateral*np.sin(t*6+seed)
    pts, uv, faces, us = [], [], [], []
    for i,t in enumerate(np.linspace(0,1,rows+1)):
        fade = min(1, ((1-t)*3)**.82)
        if cut == "blunt":
            fade = min(1, ((1-t)*10)**.45)
        for j in range(sides if i<rows else 1):
            theta = 2*pi*j/sides
            depth = (.0013 if fine else .004 if fringe else .0065)*sin(theta)
            pos = mid[i]+fade*(lateral[i]*cos(theta)+normal[i]*(depth+.0016*sin(seed*17+t*7)))
            pts.append(pos)
            uv.append((.5+.125*(seed%4+.5+.5*cos(theta)), t))
            us.append(t)
            if i:
                b = (i-1)*sides+j
                d = (i-1)*sides+(j+1)%sides
                k = i*sides+j
                if i==rows:
                    faces.append((b,i*sides,d))
                else:
                    faces.extend([(b,k,d),(d,k,d+sides)])
    faces.extend((0,j,j+1) for j in range(1,sides-1))
    pts, u = np.array(pts), np.array(us)
    fall = top-pts[:,2]
    step = np.where(fall<=c.cuts["Short"],1, np.where(fall<=c.cuts["Chin"],2,3))
    rand = np.full_like(u,.15+.8*((seed*.618)%1))
    lock = dict(group=group,pts=mid,L=np.linalg.norm(np.diff(mid,axis=0),axis=1).sum(),sway=.18 if fringe else .65)
    return dict(kind="lock",lock=lock,pos=pts,tris=np.array(faces)[:,::-1],uv0=np.array(uv),
                uv1=np.column_stack(((step+.5)/5,rand)),U=np.clip((u-.36)/.64,0,1),
                col=np.column_stack((u,np.clip(fall/c.H,0,1),np.ones_like(u),rand)))


def build(name, length):
    obs = []
    for lod,(n,m,r,s,A,R) in enumerate([(26,10,15,7,40,18),(20,8,12,5,32,14),
                                       (14,5,8,4,24,9),(7,3,4,3,12,5)]):
        origin = c.c
        c.c = h.Vector((0,-.014,top-.093))
        shell = h.build_shell_grid(c,style,A,R)
        # Recover radius lost to grid smoothing and allow for chord error.
        for ring in shell["P"]:
            for point in ring:
                direction = (h.Vector(point)-c.c).normalized()
                hit = c.head_bvh.ray_cast(c.c,direction,1)[0]
                if hit is not None:
                    radius = max((hit-c.c).length+.0017+.11/A**2*5,(h.Vector(point)-c.c).length)
                    point[:] = c.c+direction*radius
        c.c = origin
        parts = [dict(h.shell_mesh(c,style,shell),kind="shell")]
        if length:
            delta = (2*pi-1.63)/n
            for i in range(n):
                a = .86+(i+.5)*delta
                parts.append(sculpt(name,a,delta*(1.8+.35*sin(i*4)),False,length+7*sin(i*7.7),r,s,i))
            if lod == 0:
                for i,a in enumerate([.845,1.07,1.52,2.12,2.67,3.4,3.93,4.85,5.26,5.51]):
                    parts.append(sculpt(name,a,.044,False,length+10*sin(i*5),12,3,40+i,True))
            for i in range(m):
                split = round(m*(.5 if name in ("wave","blunt") else .7))
                sign,count,j = (-1,split,i) if i<split else (1,m-split,i-split)
                parts.append(sculpt(name,sign*(j+.5)/count,1.48/count,True,length,r,s,n+i))
        if lod==0:
            bones = h.chain_bones(c,[p["lock"] for p in parts[1:]]) if length else {}
        ob,_ = h.make_object(c,style,parts,name+str(lod),bones,mat)
        ob.hide_render = lod!=0
        obs.append(ob)
    return obs,bones


mat = h.hair_material(style)
cuts = dict(crop=12,bob=65,pixie=1,blunt=50,wave=121)
requested = sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else []
models = {name:build(name,cuts[name]) for name in requested or cuts}
# Remove alpha-only eyebrow and lash cards from the clay preview.
import bmesh
mesh = bmesh.new()
mesh.from_mesh(c.face.data)
bmesh.ops.delete(mesh, geom=[f for f in mesh.faces if f.material_index and len(f.verts) and
                            max(v.co.y for v in f.verts)<-.099 and
                            all(.065<top-v.co.z<.105 for v in f.verts)], context="FACES")
mesh.to_mesh(c.face.data)
mesh.free()
cam = h.setup_preview(c,next(iter(models.values()))[0][0],(400,440))
sc = bpy.context.scene
sc.render.engine="CYCLES"
sc.cycles.samples=5
sc.cycles.use_denoising=True
for name,(obs,bones) in models.items():
    for group,_ in models.values():
        group[0].hide_render = group is not obs
    for az in [0,-35,45,145]:
        h.aim(cam,c,az,dist=1.35 if name=="wave" else 1.19,dz=-.016 if name=="wave" else .015)
        h.render(views/f"{name}_{az}.png")
for name,(obs,bones) in models.items():
    rig=h.make_armature(c,bones)
    h.export_fbx(c,rig,obs,out,name+"_F")






