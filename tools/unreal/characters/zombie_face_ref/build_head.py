"""Zombie face ref sculpt: Wave-1 head+bust, scream basis + CloseJaw, hero budget.

Reads assets/characters/body_wave2/ZombieGrey.blend READ-ONLY as a template,
applies stronger localized feature fields + new feature geometry (pointed ears,
fangs, recessed eyes), crops a head+bust, and writes ONLY into the
zombie_face_ref folders. Run:
  blender -b --factory-startup --python-exit-code 1 --python this.py
"""
from pathlib import Path
import math
import bmesh
import bpy
import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
OUT = ROOT / 'assets/characters/zombie_face_ref'
OUT.mkdir(parents=True, exist_ok=True)

def g(t, r):
    return np.exp(-.5 * (t / r) ** 2)

def ramp(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)

def seg_dist(px, pz, ax_, az_, bx_, bz_):
    vx, vz = bx_ - ax_, bz_ - az_
    wx, wz = px - ax_, pz - az_
    t = np.clip((wx * vx + wz * vz) / (vx * vx + vz * vz), 0, 1)
    dx, dz = wx - t * vx, wz - t * vz
    return np.hypot(dx, dz), t

# ---------------------------------------------------------------- template
bpy.ops.wm.open_mainfile(filepath=str(ROOT / 'assets/characters/body_wave2/ZombieGrey.blend'))
obj = bpy.data.objects['SKM_W2_ZombieGrey']
obj.name = obj.data.name = 'SKM_ZombieFaceRef'
me = obj.data
rng = np.random.default_rng(7)

keys = me.shape_keys.key_blocks
basis = np.array([v.co[:] for v in keys[0].data], dtype=np.float64) * 1000.0
closed = np.array([v.co[:] for v in keys[1].data], dtype=np.float64) * 1000.0
x, y, z = basis.T
a, s = np.abs(x), np.sign(x)
front = ramp(-25, -80, y)
headmask = ramp(1500, 1560, z) * front

# ---------------------------------------------------------------- field pieces (mm)
static = np.zeros_like(basis)   # applies in both jaw states
jawdep = np.zeros_like(basis)   # scaled down when jaw closes
dx, dy, dz = static.T
jx, jy, jz = jawdep.T

# Brow ridge: forward + down, slanted roof over the orbits
brow_z = 1738 + .10 * (a - 22) - .010 * np.maximum(0, a - 40) ** 2
brow = g(z - brow_z, 10) * g(a - 28, 26) * headmask
dy -= 8.0 * brow
dz -= 2.5 * brow
dy += 4.5 * g(z - (brow_z - 14), 7) * g(a - 28, 24) * headmask  # under-brow shadow groove

# Deepen orbits (recessed eyeballs), keep lid travel
socket = g(a - 32, 19) * g(z - 1719, 13) * front
dy += 9.0 * socket
dz += .08 * (a - 32) * socket

# Glabella notch between brows
dy += 5.0 * g(x, 15) * g(z - 1732, 14) * headmask

# Temple hollowing: sides pulled in above the cheek arch
temple = ramp(52, 72, a) * g(z - 1755, 34) * ramp(30, -40, y)
dx -= s * 5.0 * temple

# Forehead: slight flatten + horizontal furrows (carved grooves, no smoothing)
dy += 2.0 * g(z - 1795, 45) * g(x, 40) * front
furrow = np.zeros_like(x)
for h in (1763, 1777, 1791, 1805):
    furrow += g(z - h - .06 * a + 1.0 * np.sin(x / 9), 2.4)
furrow *= g(x, 36) * ramp(1750, 1762, z) * ramp(1820, 1808, z) * front
dy += 2.2 * furrow
# Glabellar verticals
for xv in (-8.0, 8.0):
    dy += 2.4 * g(x - xv, 2.2) * g(z - 1746, 15) * front

# Cheekbone shelf forward, mid-cheek hollow behind/below it
shelf = g(z - 1692 - .29 * (a - 32), 13) * g(a - 46, 24) * front
dy -= 4.5 * shelf
hollow = g(a - 52, 18) * g(z - 1652 - .20 * (a - 49), 26) * ramp(-10, -70, y)
dy += 6.5 * hollow
dx -= s * 2.0 * hollow

# Nose: bridge and dorsum forward, tip forward+down, alar flare, wing groove
dy -= 2.5 * g(x, 10) * g(z - 1698, 26) * headmask
dy -= 4.0 * g(x, 12) * g(z - 1675, 12) * front
dz -= 3.0 * g(x, 15) * g(z - 1670, 13) * front
dx += s * 5.0 * g(a - 17, 7) * g(z - 1667, 9) * front
dy += 3.0 * g(a - 18 - .43 * (1663 - z), 4.0) * g(z - 1644, 22) * headmask  # nasolabial start
dx += .10 * x * g(a - 16, 7) * g(z - 1666, 10) * headmask

# Nasolabial fold: groove from wing to mouth corner
d_nl, t_nl = seg_dist(a, z, 17, 1660, 47, 1626)
nl = g(d_nl, 3.6) * ramp(1618, 1632, z) * ramp(1670, 1652, z) * front
dy += 4.2 * nl
# Marionette crease below the corner
d_ma, t_ma = seg_dist(a, z, 38, 1608, 48, 1622)
ma = g(d_ma, 3.2) * ramp(1595, 1608, z) * ramp(1632, 1620, z) * front
dy += 2.2 * ma

# Under-eye trough
dy += 3.0 * g(a - 30, 16) * g(z - 1702, 7) * front

# Centre brow / glabella mass so the overhang reads in profile too
dy -= 4.0 * g(x, 18) * g(z - 1745, 10) * front
# Flatten the original human pinna so the new pointed ear replaces it
earflat = ramp(68, 84, a) * g(y - 12, 30) * g(z - 1715, 42)
dx -= s * earflat * np.maximum(0, a - 82) * .85
# Sternocleidomastoid cords + throat hollow
dscm, _t = seg_dist(a, z, 52, 1630, 24, 1440)
dy += 3.2 * g(dscm, 7) * ramp(1425, 1460, z) * ramp(1645, 1600, z) * ramp(35, -25, y)
dy += 2.5 * g(x, 16) * g(z - 1510, 30) * ramp(-15, -55, y)

# Narrower, more angular lower face; flattened cheek planes
taper_lf = ramp(1730, 1690, z) * ramp(1560, 1610, z) * front
dx -= x * .05 * taper_lf
dx -= s * 4.0 * ramp(48, 66, a) * ramp(78, 64, a) * g(z - 1680, 55) * ramp(20, -60, y)

# Anatomy pass: skull/cheek sides in ~2.5mm (stacks with taper/cheek planes above)
dx -= s * 2.5 * ramp(45, 80, a) * ramp(1590, 1660, z)

# Jaw taper: mandibular angles in, chin slightly forward (static part)
jawtaper = ramp(30, 58, a) * g(z - 1595, 42) * ramp(-10, -70, y)
dx -= s * 4.0 * jawtaper

# --- jaw-dependent pieces (scream only) ---
# Mouth corners dragged wide + up (the rictus)
corner = g(a - 47, 13) * g(z - 1627, 11) * front
jx += s * 13.0 * corner
jz += 5.0 * corner
jy += 2.0 * corner
# Upper lip raised in a snarl (exposes upper teeth/gum)
uplip = g(z - 1647, 9) * g(x, 34) * front
jz += 4.5 * uplip
jy -= 2.0 * uplip
# Lower lip dropped, chin dropped + forward
lolip = g(z - 1583, 10) * g(x, 28) * front
jz -= 7.0 * lolip
jx += .06 * x * g(z - 1578, 25) * ramp(-30, -75, y)
chin = g(x, 22) * g(z - 1556, 16) * front
jz -= 5.0 * chin
jy -= 3.0 * chin

# ---------------------------------------------------------------- compose both states
jawmove = np.linalg.norm(closed - basis, axis=1)
close_factor = np.clip(1.0 - jawmove / 45.0, 0, 1)
basis_new = basis + static + jawdep
closed_new = closed + static + jawdep * close_factor[:, None] * .12

keys[0].data.foreach_set('co', (basis_new / 1000).astype('f').ravel())
keys[1].data.foreach_set('co', (closed_new / 1000).astype('f').ravel())
me.vertices.foreach_set('co', (basis_new / 1000).astype('f').ravel())  # mesh verts are a separate store!
me.update()

# Preserve the closed-jaw delta through the bust crop (grey.py pattern)
attr = me.attributes.new('CloseDelta', 'FLOAT_VECTOR', 'POINT')
attr.data.foreach_set('vector', ((closed_new - basis_new) / 1000).astype('f').ravel())
obj.shape_key_clear()
me.update()

# ---------------------------------------------------------------- bust crop + cap
bm = bmesh.new()
bm.from_mesh(me)
# Head+bust: keep torso/head/shoulders; cut below mid-chest and at the shoulders
drop = [v for v in bm.verts if v.co.z < 1.18]
bmesh.ops.delete(bm, geom=drop, context='VERTS')
# Cap each boundary loop separately (torso bottom + two arm stubs)
boundary = [e for e in bm.edges if len(e.link_faces) == 1]
parent = list(range(len(boundary)))
def find(i):
    while parent[i] != i:
        parent[i] = parent[parent[i]]
        i = parent[i]
    return i
vert_owner = {}
for i, e in enumerate(boundary):
    for v in e.verts:
        if v.index in vert_owner:
            ra, rb = find(i), find(vert_owner[v.index])
            if ra != rb: parent[ra] = rb
        else:
            vert_owner[v.index] = i
loops = {}
for i, e in enumerate(boundary):
    loops.setdefault(find(i), []).append(e)
for edges in loops.values():
    pts = []
    seen = set()
    for e in edges:
        for v in e.verts:
            if v.index not in seen:
                seen.add(v.index)
                pts.append(v.co.copy())
    cen = pts[0].copy()
    for p in pts[1:]:
        cen += p
    cen /= len(pts)
    cv = bm.verts.new(cen)
    if abs(cen.x) < .12 and cen.z < 1.25:
        desired = type(cen)((0, 0, -1))
    else:
        desired = type(cen)((1 if cen.x > 0 else -1, -.2, -.3)).normalized()
    for e in edges:
        try:
            f = bm.faces.new((cv, e.verts[0], e.verts[1]))
            f.smooth = False
            bm.normal_update()
            if f.normal.dot(desired) < 0:
                bmesh.ops.reverse_faces(bm, faces=[f])
        except ValueError:
            pass
bm.to_mesh(me)
bm.free()
me.update()
print('BUST verts', len(me.vertices), 'tris', 2 * len(me.polygons), flush=True)

delta = np.array([v.vector[:] for v in me.attributes['CloseDelta'].data], dtype=np.float64)
me.attributes.remove(me.attributes['CloseDelta'])
pts = np.array([v.co[:] for v in me.vertices], dtype=np.float64)
obj.shape_key_add(name='Basis')
obj.shape_key_add(name='CloseJaw', from_mix=False).data.foreach_set(
    'co', (pts + delta).astype('f').ravel())
obj.data.shape_keys.key_blocks['CloseJaw'].value = 0.0
me.update()

# ---------------------------------------------------------------- vertex colour (darkening)
mm2 = pts * 1000.0
x2, y2, z2 = mm2.T
a2 = np.abs(x2)
front2 = ramp(-25, -80, y2)
dark = np.ones(len(pts), dtype=np.float64)
dark -= .55 * g(a2 - 32, 20) * g(z2 - 1719, 13) * front2          # sockets
dark -= .35 * g(x2, 8) * g(z2 - 1662, 7) * front2                 # nostrils
dark -= .65 * g(x2, 42) * g(z2 - 1608, 38) * ramp(-50, -100, y2)  # mouth interior/corners
frow = np.zeros(len(pts))
for h in (1763, 1777, 1791, 1805):
    frow += g(z2 - h - .06 * a2 + 1.0 * np.sin(x2 / 9), 3.0)
dark -= .18 * frow * g(x2, 36) * ramp(1750, 1762, z2) * ramp(1820, 1808, z2) * front2
d_nl2, _ = seg_dist(a2, z2, 17, 1660, 47, 1626)
dark -= .25 * g(d_nl2, 5.0) * front2
col = me.color_attributes.new(name='Col', type='FLOAT_COLOR', domain='POINT')
col.data.foreach_set('color', np.column_stack([dark, dark, dark, np.ones_like(dark)]).astype('f').ravel())

# ---------------------------------------------------------------- materials
def principled(mat):
    mat.use_nodes = True
    return mat.node_tree.nodes['Principled BSDF']

skin = bpy.data.materials.new('FaceRefSkin')
bs = principled(skin)
bs.inputs['Base Color'].default_value = (.115, .072, .055, 1)
bs.inputs['Roughness'].default_value = .62
if 'Subsurface Weight' in bs.inputs:
    bs.inputs['Subsurface Weight'].default_value = .04
nt = skin.node_tree
vc = nt.nodes.new('ShaderNodeVertexColor'); vc.layer_name = 'Col'; vc.location = (-600, 0)
mix = nt.nodes.new('ShaderNodeMixRGB'); mix.blend_type = 'MULTIPLY'; mix.inputs[0].default_value = 1.0
mix.inputs[1].default_value = (.115, .072, .055, 1)
nt.links.new(vc.outputs['Color'], mix.inputs[2])
nt.links.new(mix.outputs['Color'], bs.inputs['Base Color'])
noise = nt.nodes.new('ShaderNodeTexNoise'); noise.location = (-600, -300)
noise.inputs['Scale'].default_value = 30.0
noise.inputs['Detail'].default_value = 7.0
bump = nt.nodes.new('ShaderNodeBump'); bump.location = (-250, -300)
bump.inputs['Strength'].default_value = .8
bump.inputs['Distance'].default_value = .003
nt.links.new(noise.outputs['Fac'], bump.inputs['Height'])
nt.links.new(bump.outputs['Normal'], bs.inputs['Normal'])
# Mottled albedo: break the plastic flatness with low-frequency patches
rampn = nt.nodes.new('ShaderNodeValToRGB'); rampn.location = (-600, -520)
rampn.color_ramp.elements[0].color = (.55, .52, .50, 1)
rampn.color_ramp.elements[1].color = (1.05, 1.02, .98, 1)
nt.links.new(noise.outputs['Fac'], rampn.inputs['Fac'])
mix2 = nt.nodes.new('ShaderNodeMixRGB'); mix2.blend_type = 'MULTIPLY'; mix2.inputs[0].default_value = 1.0
mix2.location = (-250, 0)
nt.links.new(mix.outputs['Color'], mix2.inputs[1])
nt.links.new(rampn.outputs['Color'], mix2.inputs[2])
nt.links.new(mix2.outputs['Color'], bs.inputs['Base Color'])

teeth_mat = bpy.data.materials.new('FangBone')
tb = principled(teeth_mat); tb.inputs['Base Color'].default_value = (.42, .37, .29, 1); tb.inputs['Roughness'].default_value = .35
eye_mat = bpy.data.materials.new('EyeDark')
eb = principled(eye_mat); eb.inputs['Base Color'].default_value = (.02, .015, .012, 1); eb.inputs['Roughness'].default_value = .4
mouth_mat = bpy.data.materials.new('MouthDark')
mb = principled(mouth_mat); mb.inputs['Base Color'].default_value = (.015, .006, .006, 1); mb.inputs['Roughness'].default_value = .9
ear_mat = bpy.data.materials.new('FaceRefEarSkin')  # plain skin: no vertex-colour layer on cones
eb2 = principled(ear_mat); eb2.inputs['Base Color'].default_value = (.115, .072, .055, 1); eb2.inputs['Roughness'].default_value = .62

me.materials.clear(); me.materials.append(skin)
me.shade_smooth()

# ---------------------------------------------------------------- feature geometry
def cone(name, loc, radius1, radius2, depth, rot_deg, mat, verts_n=20):
    bpy.ops.mesh.primitive_cone_add(vertices=verts_n, radius1=radius1, radius2=radius2,
                                    depth=depth, location=loc)
    o = bpy.context.object; o.name = name
    o.data.name = name + 'Mesh'
    o.rotation_euler = tuple(math.radians(v) for v in rot_deg)
    o.data.materials.append(mat)
    for p in o.data.polygons: p.use_smooth = True
    return o

# Human pinnae (anatomy pass): ellipsoid ear, top at brow line, lobe at nose-base
# level, canal centred; upper helix tapered to a soft zombie point, top tilted out.
for side, sname in ((1, 'R'), (-1, 'L')):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=28, ring_count=20, radius=.04,
                                         location=(side * .082, -.002, 1.694))
    ear = bpy.context.object; ear.name = f'Ear_{sname}'; ear.data.name = f'Ear_{sname}Mesh'
    ear.scale = (.22, .30, .98)  # ~18mm thick, 24mm front-back, 78mm tall
    ear.rotation_euler = (math.radians(6), -side * math.radians(7), 0)
    ear.data.materials.append(ear_mat)
    ear.data.shade_smooth()
    for v in ear.data.vertices:  # local coords on r=.04 sphere, z_norm in -1..1
        t = v.co.z / .04
        wf = 1.0 - .50 * max(0.0, t - .25) - .30 * max(0.0, -t - .45)
        v.co.y *= wf
        if t > .55:  # helix tip: lean out + narrow
            v.co.x += side * (t - .55) * .016
            v.co.y *= .82
        if side * v.co.x > .012:  # concha hollow on the outer face
            dent = math.exp(-((v.co.y / .014) ** 2 + ((v.co.z - .002) / .018) ** 2))
            v.co.x -= side * .0045 * dent
    ear.data.update()

# Upper canines (long, tip down) + lower canines (short, tip up)
for side in (1, -1):
    cone(f'FangU_{side}', (side * .018, -.112, 1.624), .0042, .0006, .015, (174, 0, -side * 4), teeth_mat, 12)
    cone(f'FangL_{side}', (side * .016, -.098, 1.584), .0032, .0005, .011, (8, 0, -side * 5), teeth_mat, 12)

# Recessed dark eyeballs
for side in (1, -1):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=16, radius=.0115,
                                         location=(side * .031, -.120, 1.720))
    eye = bpy.context.object; eye.name = f'Eye_{side}'
    eye.scale = (1.0, .72, .92)
    eye.data.materials.append(eye_mat)
    eye.data.shade_smooth()

# Dark oral cavity: small, set well back behind the teeth (v1 bulged out)
bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=16, radius=.022,
                                     location=(0, -.045, 1.598))
cav = bpy.context.object; cav.name = 'MouthCavity'
cav.scale = (1.3, .5, .85)
cav.data.materials.append(mouth_mat)
cav.data.shade_smooth()

# Bust: drop the armature for the proof asset (groups are kept on the mesh)
arm = bpy.data.objects.get('root')
if arm: bpy.data.objects.remove(arm, do_unlink=True)
for o in bpy.data.objects:
    o.select_set(False)

bpy.ops.wm.save_as_mainfile(filepath=str(OUT / 'ZombieFaceRef.blend'), compress=True)
tris = sum(len(p.vertices) - 2 for p in me.polygons)
print('SAVED', OUT / 'ZombieFaceRef.blend', 'main tris', tris, 'objects', [o.name for o in bpy.data.objects], flush=True)
