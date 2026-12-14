"""Run in background Blender via turn.py. See README for usage."""
import json
from pathlib import Path
import sys

import bpy
from mathutils import Matrix, Vector
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from sculpt import sculpt, ramp
from palette import atlas

ROOT = HERE.parents[3]
OUT = ROOT/'assets/characters/body_wave2'
GATE = ROOT/'library/gated/characters/body_wave2'
for d in (OUT,GATE):
    d.mkdir(exist_ok=True, parents=True)


def select(obj):
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj


def move_rig(rig, src):
    select(rig)
    bpy.ops.object.mode_set(mode='EDIT')
    for name, delta in zip(src['bone_names'], src['heads']-src['heads_plain']):
        b = rig.data.edit_bones[str(name)]
        b.translate(Vector(delta))
    bpy.ops.object.mode_set(mode='OBJECT')


def bind(obj, rig, body, ids, positions):
    # Copy the MetaHuman body weights. Extend the border weights up the neck
    # with harmonic interpolation on the welded mesh, including both shoulders.
    n = len(ids)
    groups = {b.name:i for i,b in enumerate(rig.data.bones)}
    names = [v.name for v in body.vertex_groups]
    W = np.zeros((n,len(groups)),np.float32)
    for j,i in enumerate(ids):
        if i<32334:
            for w in body.data.vertices[int(i)].groups:
                if names[w.group] in groups:
                    W[j,groups[names[w.group]]] = w.weight
    head = rig.data.bones['head'].head_local.z
    neck = rig.data.bones['neck_01'].head_local.z
    t = ramp(neck-.012,head-.025,positions[:,2])
    W[ids>=32334,groups['head']] = t[ids>=32334]
    W[ids>=32334,groups['neck_01']] = 1-t[ids>=32334]
    edges = np.empty(len(obj.data.edges)*2,np.int32)
    obj.data.edges.foreach_get('vertices',edges)
    edges = edges.reshape(-1,2)
    edges = np.concatenate([edges,edges[:,::-1]])
    movable = (ids>=33040)&(ids<44565)&(positions[:,2]<head-.024)
    i,j = edges[movable[edges[:,0]]].T
    active = np.flatnonzero(W[np.unique(np.r_[i,j])].max(0)>0)
    sub = W[:,active].copy()
    degree = np.bincount(i,minlength=n).clip(1)[:,None]
    for _ in range(55):
        new = np.zeros_like(sub)
        np.add.at(new,i,sub[j])
        sub[movable] = new[movable]/degree[movable]
    W[:,active] = sub
    assert W.sum(1).min()>.8
    W[W<.001] = 0
    W /= W.sum(1)[:,None]
    for name,k in groups.items():
        rows = np.flatnonzero(W[:,k])
        if len(rows):
            vg = obj.vertex_groups.new(name=name)
            for row in rows:
                vg.add([int(row)],float(W[row,k]),'REPLACE')
    obj.parent = rig
    obj.modifiers.new('MetaHuman','ARMATURE').object = rig


def material(obj, im):
    m = bpy.data.materials.new('M_Wave2')
    m.use_nodes = True
    nodes,links = m.node_tree.nodes,m.node_tree.links
    bsdf = nodes.get('Principled BSDF')
    bsdf.inputs['Roughness'].default_value = .66
    bsdf.inputs['Specular IOR Level'].default_value = .31
    tex = nodes.new('ShaderNodeTexImage')
    tex.image = im
    tex.location = (-470,200)
    uv = nodes.new('ShaderNodeUVMap')
    uv.uv_map = 'Wave2'
    uv.location = (-700,200)
    links.new(uv.outputs[0],tex.inputs[0])
    links.new(tex.outputs[0],bsdf.inputs['Base Color'])
    obj.data.materials.append(m)


def build(tag):
    female = tag=='Female'
    zombie = tag=='Zombie'
    sex = 'F' if female else 'M'
    stem = ROOT/'models'/('dice/her' if female else 'dice_male/his')
    bpy.ops.wm.open_mainfile(filepath=str(stem)+'_rig.blend')
    bpy.context.preferences.filepaths.save_version = 0
    sc = bpy.context.scene
    rig = bpy.data.objects['root']
    rig.animation_data_clear()
    rig.data.pose_position = 'REST'
    for b in rig.pose.bones:
        b.matrix_basis = Matrix.Identity(4)
    body = next(o for o in sc.objects if o.type=='MESH')
    with bpy.data.libraries.load(str(stem)+'.blend') as (s,d):
        d.meshes = list(s.meshes)
    plain = max(d.meshes,key=lambda m:len(m.vertices))
    src = dict(np.load(ROOT/('assets/zombies/body/ZombieBody_'+sex+'.npz')))
    p = src['rest_plain'].astype(float)
    assert len(p)==len(plain.vertices) and len(body.data.vertices)==src['body_points']==32334
    assert max((v.co-Vector(p[v.index])).length for v in plain.vertices)<.00001
    if zombie:
        move_rig(rig,src)
    q = sculpt(tag,src)
    off = 0 if female else 4
    tri = np.empty(len(plain.loops),np.int32)
    plain.loops.foreach_get('vertex_index',tri)
    tri = tri.reshape(-1,3)
    uv = np.empty(len(plain.loops)*2,np.float32)
    plain.uv_layers.active.data.foreach_get('uv',uv)
    # Omit the transparent lash/occlusion cards. Keep the globes and mouth.
    base = tri.min(1)
    use = ((base<32334)|(base>=32460))&(base<49117-off)
    tri,uv = tri[use],uv.reshape(-1,3,2)[use]
    # Join the 93 neck pairs and coincident UV splits before smooth shading.
    from mathutils.kdtree import KDTree
    tree = KDTree(32334)
    for i,point in enumerate(p[:32334]):
        tree.insert(point,i)
    tree.balance()
    weld = p.copy()
    pairs = []
    for i in range(33040,44565-off):
        _,j,dist = tree.find(p[i])
        if dist<1e-6:
            weld[i] = p[j]
            pairs.append((i,j))
    # Coincident upper/lower teeth at rest must separate when the mouth opens.
    # Keep the lip/bag seam closed, split the dental arches only on the zombie.
    split = np.zeros(len(p),int)
    if zombie:
        split[44561:48341] = np.arange(44561,48341)
    _,ids,rev = np.unique(np.column_stack((np.round(weld*1e6).astype(int),split)),
                          axis=0,return_index=True,return_inverse=True)
    rev = rev.ravel()
    shared = np.intersect1d(rev[:32334],rev[33040:44565-off])
    print('NECK',len(shared),flush=True)
    assert len(pairs)==93 and all(rev[i]==rev[j] for i,j in pairs)
    vlist,indices = np.unique(rev[tri],return_inverse=True)
    indices = indices.reshape(-1,3)
    ids = ids[vlist]
    valid = (np.diff(np.sort(indices,axis=1),axis=1)>0).all(1)
    tri,uv,indices = tri[valid],uv[valid],indices[valid]
    jaw = np.zeros_like(q)
    if zombie:
        # Diffuse the sharp jaw cutoff only on the outer skin.
        jaw = src['jaw'].astype(float)
        lower = (src['jaw_weight']>.9)&(np.arange(len(p))>=44570)&(np.arange(len(p))<48341)
        jaw[lower,2] += .004
        jaw[lower,1] -= .003
        # The old mouth bag stretched across the teeth like a curtain.
        jaw[32460:33040,1] += .032
        # Male oral topology starts four vertices earlier in this export.
        jaw[44570:44574] = jaw[44574:44578]
        e = tri[(tri.min(1)>=33040)&(tri.max(1)<44561)]
        a,b = e.ravel(),np.roll(e,1,axis=1).ravel()
        a,b = np.r_[a,b],np.r_[b,a]
        degree = np.bincount(a,minlength=len(p))
        active = degree>0
        for _ in range(5):
            avg = np.zeros_like(q)
            np.add.at(avg,a,jaw[b])
            jaw[active] = .55*jaw[active]+.45*avg[active]/degree[active,None]
        q += jaw
    name = 'SKM_W2_'+tag
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(q[ids].tolist(),[],indices.tolist())
    mesh.update()
    mesh.shade_smooth()
    obj = bpy.data.objects.new(name,mesh)
    sc.collection.objects.link(obj)
    print('ATLAS',tag,flush=True)
    if not zombie:
        _,alternate = atlas(tag+"_Black",p,tri,uv,OUT,off)
        bpy.data.images.remove(alternate)
    coords,im = atlas(tag,p,tri,uv,OUT,off)
    for label, data in [('MetaHuman',uv),('Wave2',coords)]:
        mesh.uv_layers.new(name=label).data.foreach_set('uv',data.astype(np.float32).ravel())
    mesh.uv_layers.active_index = 1
    material(obj,im)
    bind(obj,rig,body,ids,q[ids])
    bpy.data.objects.remove(body,do_unlink=True)
    select(obj)
    obj.shape_key_add(name='Basis')
    delta = -jaw if zombie else p-q
    morph = 'CloseJaw' if zombie else 'OriginalBuild'
    key = obj.shape_key_add(name=morph,from_mix=False)
    key.data.foreach_set('co',(q+delta)[ids].astype(np.float32).ravel())
    key.value = 0
    rig.data.display_type = 'STICK'
    rig.hide_set(True)
    rig.data.pose_position = 'POSE'
    sc.unit_settings.system='METRIC'
    for area in bpy.context.screen.areas:
        if area.type=='VIEW_3D':
            view = area.spaces.active
            view.overlay.show_overlays = False
            view.shading.type = 'SOLID'
            view.shading.color_type = 'TEXTURE'
            view.region_3d.view_distance = 2.95
            view.region_3d.view_location = Vector((0,0,.9))
            view.region_3d.view_rotation = Vector((.27,1,-.05)).to_track_quat('-Z','Y')
    # The correspondence file indexes the *unwelded* Dice source as used by
    # outfit and scalp solvers. Set duplicate seam entries to the welded point.
    target = q[ids[np.searchsorted(vlist,rev[:32334])]]
    np.savez_compressed(OUT/(tag+'_fit.npz'),rest=p[:32334].astype('f'),target=target.astype('f'),
                        source_id=ids.astype('i'),bone_names=src['bone_names'],
                        bone_heads=src['heads' if zombie else 'heads_plain'])
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT/(tag+'.blend')),compress=True)
    print('BUILT',tag,len(mesh.vertices),len(mesh.polygons),flush=True)


if __name__=='__main__':
    for character in sys.argv[sys.argv.index('--')+1:]:
        build(character)

