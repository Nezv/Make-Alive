"""Hero zombie. Sculpt in mm on the Wave 2 master and retain the neutral rig."""
from pathlib import Path
import sys

import bpy
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from sculpt import g, ramp

OUT = HERE.parents[3]/'assets/characters/body_wave2'
bpy.ops.wm.open_mainfile(filepath=str(OUT/'Zombie.blend'))
bpy.context.preferences.filepaths.save_version = 0
obj = bpy.data.objects['SKM_W2_Zombie']
obj.name = obj.data.name = 'SKM_W2_ZombieGrey'
fit = dict(np.load(OUT/'Zombie_fit.npz'))
ids = fit['source_id']
keys = obj.data.shape_keys.key_blocks
basis,closed = [np.array([v.co[:] for v in k.data])*1000 for k in keys]
x,y,z = basis.T
a,s = abs(x),np.sign(x)
skin = (ids>=33040)&(ids<44561)
front = ramp(-32,-93,y)
head = front*skin
d = np.zeros_like(basis)
dx,dy,dz = d.T

# Recover the unsculpted male landmarks before building the expression.
# Use the elongated bind skeleton, without the earlier gaunt and frown fields.
male = np.load(OUT.parents[1]/'zombies/body/ZombieBody_M.npz')['rest'][ids]*1000
cx,cy,cz = closed.T
neutral = skin*ramp(1445,1515,cz)
d[:] = (male-closed)*neutral[:,None]
# Keep the original eye fit including both lids.
eye = g(a-32,20)*g(cz-1719,11)*front
d *= (1-eye[:,None])
mx,my,mz = male.T
ma = abs(mx)
mask = skin*ramp(-45,-105,my)
# Vault and temporal plane.
dz -= 18*ramp(1742,1860,mz)*skin
dy += 10*ramp(1732,1810,mz)*front*skin
dx -= .054*mx*ramp(1730,1790,mz)*skin
dx -= s*5*g(mz-1737,25)*g(my+59,36)*ramp(47,69,ma)*skin
rim_mask = ramp(69,86,ma)*g(my,40)*g(mz-1704,52)*skin
dx -= s*6*rim_mask
dz -= .16*(mz-1707)*rim_mask
# Restrict the eyebrow shelf to the superior orbital margin.
brow = g(mz-1731-.21*(ma-21),10)*g(ma-27,24)*mask
dy -= 9*brow
dz -= 4*brow*g(ma-14,18)
dy += 4*g(mx,11)*g(mz-1713,12)*mask
dy += 3*eye
# Zygoma leads into a concave cheek, supported by the jaw angle.
malar = g(mz-1686-.35*(ma-36),15)*g(ma-47,20)*mask
dy -= 7*malar
dx += s*3*malar
buccal = g(mz-1648,25)*g(ma-53,16)*ramp(-19,-76,my)*skin
dx -= s*6*buccal
dy += 5*buccal
dx += s*1*g(mz-1615,24)*g(ma-50,16)*g(my+58,33)*skin
# Dorsum, alar base and tip are a unit. Avoid shearing nostril rims.
dy += 3*g(mx,13)*g(mz-1676,17)*mask
dz -= 1*g(mx,11)*g(mz-1668,14)*mask
dx += .125*mx*g(ma-15,10)*g(mz-1668,10)*mask
dy -= 5*g(ma-16,8)*g(mz-1667,11)*mask
# Resting lips and chin, independent of the open morph.
dy += 2*g(mx,30)*g(mz-1636,20)*mask
dx -= .078*mx*g(mz-1616,54)*ramp(14,-55,my)*skin
dy -= 3*g(mx,24)*g(mz-1592,14)*mask
dz -= 1.1*g(mz-1636,7)*mask*ramp(9,0,cz-z)
# Form the snarl in rest coordinates so the brow, vault, ear and neck
# cannot be dragged by the lower lip during the jaw sweep.
snarl = np.zeros_like(d)
lower = ramp(6,35,cz-z)*skin
# Limit opening to the mandible, keeping the larynx out of the jaw sweep.
jaw = ramp(4,25,cz-z)*ramp(-38,-91,cy)
snarl -= (basis-closed)*(skin*(1-jaw)*ramp(1605,1555,cz))[:,None]
snarl[:,1] -= lower*(4+10*g(mz-1591,20))*ramp(-68,-112,cy)
snarl[:,0] -= .13*x*lower*g(mz-1616,26)*g(x,51)
snarl[:,2] -= 5*lower*g(mx,28)*jaw
upper = g(z-1638,16)*head*(1-lower)
snarl[:,2] += (7+8*g(a-21,11))*upper
corner = g(a-34,12)*g(z-1619,22)*head
snarl[:,0] += s*7*corner
snarl[:,1] += 16*corner
snarl[:,2] += 4*corner
snarl[:,2] += 3*g(ma-17,13)*g(mz-1664,16)*mask
snarl[:,1] -= 4*g(ma-28,13)*g(mz-1671,18)*mask
dx -= s*5*g(z-1110,81)*ramp(60,120,a)*ramp(210,158,a)

# Smooth displacements on the welded skin only. Do not average across teeth.
edges = np.array([e.vertices[:] for e in obj.data.edges])
i,j = edges.T
i,j = np.r_[i,j],np.r_[j,i]
degree = np.bincount(i,minlength=len(d)).clip(1)[:,None]
for field in (d,snarl):
    for _ in range(2):
        avg = np.zeros_like(field)
        np.add.at(avg,i,field[j])
        field[skin] = (.65*field+.35*avg/degree)[skin]
# Relax inherited bumps at the occiput without softening the jaw.
back = (ramp(20,50,y)*ramp(1620,1700,z))[:,None]
for _ in range(4):
    avg = np.zeros_like(d)
    np.add.at(avg,i,(basis+d)[j])
    d += .45*back*(avg/degree-basis-d)
bite = closed+d
# Closed commissures are lower and wider, preserving central lip contact.
mouth = mask*g(mz-1632,15)
bite[:,0] += .12*mx*mouth
bite[:,2] -= 3*g(ma-26,10)*mouth
bite[:,1] -= (2*g(mz-1626,5)+1.8*g(mz-1640,5))*g(mx,22)*mouth
# Relax the outer helix in both expressions, preserving the concha.
rim = (ramp(76,91,a)*g(y,36)*g(z-1728,26))[:,None]
q = basis+d+snarl
# The rear of the open mandible compresses into the suprahyoid region.
# Relax that transition only, leaving the vermilion and closed key alone.
under = (skin*ramp(1510,1540,z)*ramp(1600,1560,z)*
         ramp(-8,-42,y)*ramp(-95,-70,y))[:,None]
for _ in range(14):
    avg = np.zeros_like(q)
    np.add.at(avg,i,q[j])
    q += .48*under*(avg/degree-q)
for pts in (q,bite):
    for _ in range(8):
        avg = np.zeros_like(pts)
        np.add.at(avg,i,pts[j])
        pts += .48*rim*(avg/degree-pts)
q /= 1000
for block,pts in [(keys[0],q),(keys[1],bite/1000),(obj.data,q)]:
    (block.vertices if block==obj.data else block.data).foreach_set('co',pts.astype('f').ravel())
obj.data.update()
# Subdivide long facial and upper torso edges only, carrying the second jaw position through
# the operation as a vector attribute. The body correspondence stays intact.
import bmesh
mesh = obj.data
# Bind by the closed jaw contour. Open-mouth height alone assigns the
# chin to the neck, stretching it when the head counter-rotates.
skull = obj.vertex_groups['head']
# Separate mobile submental tissue from rigid mandibular skin. Use
# the bite displacement to distinguish vertices at the same height.
influence = ramp(7,24,cz-z)*ramp(1520,1575,cz)*skin
neck_zone = ramp(1435,1500,cz)*ramp(1640,1585,cz)*ramp(157,68,a)*(1-influence)
for name in ('spine_05','neck_01','neck_02'):
    if name not in obj.vertex_groups: obj.vertex_groups.new(name=name)
for k in np.flatnonzero(neck_zone>.001):
    idx = int(k)
    w = float(neck_zone[k])
    t = float(np.clip((cz[k]-1465)/164,0,1))
    for group, weight in [(v.group,v.weight) for v in mesh.vertices[idx].groups]:
        obj.vertex_groups[group].add([idx],weight*(1-w),'REPLACE')
    for name,weight in [('spine_05',(1-t)**2),('neck_01',1.5*t*(1-t)),
                        ('neck_02',.5*t*(1-t)),('head',t*t)]:
        obj.vertex_groups[name].add([idx],w*weight,'ADD')
influence[(ids>=44570)&(ids<48341)] = 1
for k in np.flatnonzero(influence>.0001):
    idx = int(k)
    blend = float(influence[k])
    for group, weight in [(w.group,w.weight) for w in mesh.vertices[idx].groups]:
        obj.vertex_groups[group].add([idx],weight*(1-blend),'REPLACE')
    skull.add([idx],blend,'ADD')
obj.shape_key_clear()
diff = mesh.attributes.new('Bite','FLOAT_VECTOR','POINT')
diff.data.foreach_set('vector',(bite/1000-q).astype('f').ravel())
mask = mesh.attributes.new('Face','FLOAT','POINT')
mask.data.foreach_set('value',skin.astype('f'))
bm = bmesh.new()
bm.from_mesh(mesh)
zone = skin & (z>1612)&(z<1750)&(y<-46)&(a<73)
bust = ((z>1230)&(z<1590)&(a<186)&(y<12)) | ((a>138)&(a<383)&(z>1110)&(z<1510))
bust &= ~((z>1520)&(y<-32))
bust &= ~((ids>=44561)&(ids<48341))
selected = [e for e in bm.edges if all(zone[v.index] for v in e.verts) and e.calc_length()>.0032]
selected.extend(e for e in bm.edges if all(bust[v.index] for v in e.verts) and e.calc_length()>.009)
bmesh.ops.subdivide_edges(bm,edges=selected,cuts=1,use_grid_fill=True)
bmesh.ops.triangulate(bm,faces=[f for f in bm.faces if len(f.verts)>3])
bm.to_mesh(mesh)
bm.free()
mesh.update()
mesh.shade_smooth()
points = np.array([v.co[:] for v in mesh.vertices])
assert np.max(abs(points[:len(q)]-q))<1e-5
delta = np.array([v.vector[:] for v in mesh.attributes['Bite'].data])
surface = np.array([v.value for v in mesh.attributes['Face'].data])
for label in ('Face',):
    mesh.attributes.remove(mesh.attributes[label])
X,Y,Z = points.T*1000
A = abs(X)
def groove(t,w):
    return g(t,w)-.52*g(t-2.1*w,w)
furrow = np.zeros_like(X)
for h in (1744,1755,1765):
    furrow += 1.7*groove(Z-h-.08*A+1.1*np.sin(X*.29),1.7)*g(X,29)
# Transfer the estimated shading relief only onto skin, excluding lips,
# sockets and nostrils. Keep both jaw endpoints on the same surface.
ref = np.load(HERE.parents[3]/'library/gated/characters/body_wave2/grey/reference.npz')
relief = ref['relief']
u,v = A.clip(0,75.99),(Z-1595).clip(0,174.99)
ix,iz = u.astype(int),v.astype(int)
fu,fv = u-ix,v-iz
height = sum(relief[iz+j,ix+i]*wx*wz for i,wx in enumerate((1-fu,fu))
             for j,wz in enumerate((1-fv,fv)))
cheek = ramp(17,32,A)*ramp(72,58,A)*ramp(1615,1648,Z)*ramp(1714,1695,Z)
bridge = g(X,11)*g(Z-1696,12)
furrow -= 2.9*np.tanh(height)*(cheek+.55*bridge)
furrow += 1.5*groove(A-18-.43*(1663-Z)+.0016*(1663-Z)**2,2.6)*g(Z-1643,21)
# Nasolabial compression, radial cheek tension and corrugator folds.
for offset,amp in ((0,4.5),(8,2.8),(17,1.8)):
    furrow += amp*groove(Z-1668+.94*(A-19)+offset,3.1)*g(A-37,19)
furrow += 5*groove(A-21-.49*(1667-Z),3.6)*g(Z-1640,26)
furrow += 4*groove(Z-1683-.34*(A-40),3.1)*g(A-53,18)
furrow += 3*groove(A-7-.21*(Z-1730),2.6)*g(Z-1738,14)
furrow += 2*groove(Z-1698-.36*(A-39),2.6)*g(A-49,14)
points[:,1] += .00039*surface*ramp(-34,-85,Y)*furrow
# Evaluate anatomy on the new samples instead of interpolating coarse ridges.
x,y,z = points.T*1000
a,s = abs(x),np.sign(x)
dx,dy = np.zeros_like(x),np.zeros_like(x)
# Continuous trapezius ramp. Keep the jaw underside and shoulder cap clear.
# Raise the insertion, taper down to the acromion. A centred bulge
# over C7 reverses this slope when the spine bends forward.
nape = ramp(-12,40,y)*g(z-1576,52)*ramp(12,42,a)*ramp(101,54,a)
points[:,2] += .023*nape
dx += s*12*nape
dy += 8*nape
trap = ramp(0,52,y)*g(z-1515,66)*g(a-101,48)
points[:,2] -= .002*trap
# Follow the anterolateral neck surface from sternum to mastoid.
neck = ramp(1445,1495,z)*ramp(1610,1550,z)*ramp(84,55,a)*ramp(32,-18,y)
track = a-18-.27*(z-1460)
cord = 8*g(track,9)-3*g(track-13,7)+4*g(track-24,9)
dy -= neck*(cord+4*g(x,11))
dx += neck*s*cord*.55
lateral = ramp(1440,1490,z)*ramp(1630,1580,z)*ramp(28,52,a)*ramp(94,66,a)
t = y+34-.35*(z-1490)
dx += s*lateral*(10*g(t,11)-5*g(t-15,9)+6*g(t-28,11))
chest = ramp(196,139,a)*ramp(-18,-70,y)
clav = z-1416-.29*a+5*np.sin(a/24)
dy -= (14*g(clav,11)-8*g(clav-17,13))*chest*ramp(3,32,a)
# Fan the upper pec into the armpit. Fade the ribs into the sternum.
rib = z-.42*a+7*np.sin(a/37)
for h in (1174,1208,1242,1276):
    dy -= (9*g(rib-h,11)-4*g(rib-h+15,9))*chest*ramp(6,47,a)*ramp(1175,1250,z)*ramp(1440,1395,z)
# Pectoral fan converges on the humerus. Leave a shallow deltopectoral groove.
fan = ramp(7,40,a)*ramp(200,148,a)*ramp(-22,-69,y)
pec = z-1346-.33*a
dy -= fan*(10*g(pec,44)+8*g(pec-20,10)-7*g(pec+46,10)+6*g(pec+16,10))
dy += 12*g(a-151-.39*(z-1420),12)*g(z-1421,53)*ramp(0,-44,y)
# Local longitudinal and radial coordinates for the upper arm in bind pose.
u = .60*(a-191)-.80*(z-1410)
v = .80*(a-191)+.60*(z-1410)
w = y-19
arm = ramp(105,168,a)*ramp(102,63,abs(v))*ramp(115,75,abs(w))
cap = 11*g(u-18,65)*g(v-33,49)
# Anterior deltoid fibres narrow toward the tuberosity.
cap += 7*g(v-12-.24*u,14)*g(u-33,56)*ramp(7,-24,w)
belly = 17*g(u-148,59)*g(v+17,23)*ramp(4,-29,w)
triceps = 8*g(u-136,65)*g(v-12,39)*ramp(10,52,w)
seam = 8*g(u-87-.48*v,12)*g(v-3,49)+7*g(v-11,9)*g(u-147,57)*ramp(8,-24,w)
radial = arm*(cap+belly+triceps-seam)/np.sqrt(v*v+w*w+100)
dx += s*.80*v*radial
dy += w*radial
points[:,2] += .001*.60*v*radial
dy += 8*g(x,13)*g(z-1371,62)*chest
points[:,0] += dx*.001
points[:,1] += dy*.001
# Relax thin triangles left by selective subdivision, with the same
# weights on both endpoints. Exclude eyelids, lips and nostril rims.
edge = np.array([e.vertices[:] for e in mesh.edges])
l,r = edge.T
l,r = np.r_[l,r],np.r_[r,l]
count = np.bincount(l,minlength=len(points)).clip(1)[:,None]
fade = ramp(18,35,a)*ramp(76,60,a)*ramp(1740,1700,z)*ramp(1550,1600,z)
smooth = .46*np.maximum(fade*surface,ramp(1430,1490,z)*ramp(1595,1530,z)*ramp(175,95,a))
for _ in range(4):
    avg = np.zeros_like(points)
    np.add.at(avg,l,points[r])
    points += smooth[:,None]*(avg/count-points)
mesh.vertices.foreach_set('co',points.astype('f').ravel())
from oral import rebuild
master_ids = rebuild(obj,ids,np.pad(ids,(0,len(points)-len(ids)),constant_values=-1))
points = np.array([v.co[:] for v in mesh.vertices])
delta = np.array([v.vector[:] for v in mesh.attributes['Bite'].data])
mesh.attributes.remove(mesh.attributes['Bite'])
obj.shape_key_add(name='Basis')
obj.shape_key_add(name='CloseJaw',from_mix=False).data.foreach_set('co',(points+delta).astype('f').ravel())
fit['source_id'] = master_ids
print('Refined face',len(selected),len(mesh.polygons),flush=True)
# Derive the matching fit surface in Dice order, including UV splits.
_,ix,rev = np.unique(np.round(fit['rest'].astype(float)*1e6),axis=0,return_index=True,return_inverse=True)
lookup = np.full(32334,-1,int)
body_ids = (master_ids>=0)&(master_ids<32334)
lookup[master_ids[body_ids]] = np.flatnonzero(body_ids)
assert (lookup[ix]>=0).all()
fit['target'] = points[lookup[ix[rev.ravel()]]].astype('f')
np.savez_compressed(OUT/'ZombieGrey_fit.npz',**fit)
obj.data.materials.clear()
clay = bpy.data.materials.new('GreyClay')
clay.diffuse_color = (.32,.32,.32,1)
clay.roughness = .65
clay.use_nodes = True
bs = clay.node_tree.nodes['Principled BSDF']
bs.inputs['Base Color'].default_value = (.32,.32,.32,1)
bs.inputs['Roughness'].default_value = .65
obj.data.materials.append(clay)
bpy.data.orphans_purge(do_recursive=True)
for area in bpy.context.screen.areas:
    if area.type=='VIEW_3D':
        area.spaces.active.shading.color_type='MATERIAL'
        area.spaces.active.shading.show_cavity=True
bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'ZombieGrey.blend'),compress=True)



