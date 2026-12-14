"""Reduce the welded meshes, carry morph deltas through collapse, export in cm."""
import json
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix

ROOT = Path(__file__).resolve().parents[4]
OUT = ROOT/'assets/characters/body_wave2'
GATE = ROOT/'library/gated/characters/body_wave2'


def export(tag):
    bpy.ops.wm.open_mainfile(filepath=str(OUT/(tag+'.blend')))
    rig = bpy.data.objects['root']
    rig.hide_set(False)
    rig.data.pose_position = 'REST'
    obj = bpy.data.objects['SKM_W2_'+tag]
    obj.hide_set(False)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    mesh = obj.data
    key = mesh.shape_keys.key_blocks[1]
    name = key.name
    high = len(mesh.polygons)
    p = np.array([v.co[:] for v in mesh.vertices])
    delta = np.array([v.co[:] for v in key.data])-p
    obj.shape_key_clear()
    # Save the deltas as a point attribute so Blender interpolates them as
    # vertices merge. A nearest-vertex copy would tear the jaw on closure.
    attr = mesh.attributes.new('MorphDelta','FLOAT_VECTOR','POINT')
    attr.data.foreach_set('vector',delta.astype('f').ravel())
    zombie = tag=='Zombie'
    grey = tag=='ZombieGrey'
    budget = 89980 if grey else 20500 if zombie else 71000
    protect = obj.vertex_groups.new(name='Protect')
    # A strong continuous weight over the entire face consumes most of the
    # zombie budget on oral geometry. Reserve vertices at the belt and ears.
    x,y,z = p.T
    head = z>(1.465 if tag=='Female' else 1.535)
    face = head & (y<-.046)
    belt = (abs(z-1.005-.14*abs(x))<.053)&(abs(x)<.21)
    ears = head & (abs(x)>.066)&(abs(z-(1.58 if tag=='Female' else 1.71 if zombie else 1.68))<.039)
    protect.add(np.flatnonzero(face).tolist(),.55 if zombie else 1.,'REPLACE')
    protect.add(np.flatnonzero(belt|ears).tolist(),1.,'REPLACE')
    mod = obj.modifiers.new('LOD0','DECIMATE')
    bpy.ops.object.modifier_move_to_index(modifier=mod.name,index=0)
    if grey:
        features = head & (z<1.751) & (y<-.06)
        protect.add(np.flatnonzero(features).tolist(),1.,'REPLACE')
    mod.ratio = budget/high
    mod.vertex_group = protect.name
    mod.invert_vertex_group = True
    mod.vertex_group_factor = .00002
    mod.use_collapse_triangulate = True
    bpy.ops.object.modifier_apply(modifier=mod.name)
    obj.vertex_groups.remove(obj.vertex_groups['Protect'])
    mesh = obj.data
    assert abs(len(mesh.polygons)-budget)<=4
    if grey:
        mesh.validate(verbose=True,clean_customdata=False)
        mesh.update()
    d = np.empty(len(mesh.vertices)*3,np.float32)
    mesh.attributes['MorphDelta'].data.foreach_get('vector',d)
    mesh.attributes.remove(mesh.attributes['MorphDelta'])
    assert np.isfinite(d).all() and abs(d).max()>.005
    assert len(mesh.uv_layers)==2
    mesh.uv_layers.active_index = 0
    # Cap the weight count for the game mesh. Source masters stay editable.
    bpy.ops.object.vertex_group_limit_total(group_select_mode='ALL',limit=8)
    bpy.ops.object.vertex_group_normalize_all(lock_active=False)
    counts = [len(v.groups) for v in mesh.vertices]
    assert min(counts)>0 and max(counts)<=8
    error = max(abs(sum(g.weight for g in v.groups)-1) for v in mesh.vertices)
    assert error<1e-4
    mesh.shade_smooth()
    if grey:
        bpy.context.preferences.filepaths.save_version = 0
        obj.shape_key_add(name='Basis')
        bite = obj.shape_key_add(name=name,from_mix=False)
        xyz = np.array([v.co[:] for v in mesh.vertices],np.float32)
        bite.data.foreach_set('co',xyz.ravel()+d)
        rig.data.pose_position='POSE'
        rig.hide_set(True)
        for area in bpy.context.screen.areas:
            if area.type=='VIEW_3D':
                view = area.spaces.active
                view.region_3d.view_distance = .61
                view.region_3d.view_location = (0,-.035,1.66)
        bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'ZombieGrey_LOD0.blend'),copy=True,compress=True)
        rig.hide_set(False)
        rig.data.pose_position='REST'
        obj.shape_key_clear()
    grow = Matrix.Scale(100,4)
    bpy.context.scene.unit_settings.scale_length = .01
    rig.data.transform(grow)
    mesh.transform(grow)
    obj.matrix_parent_inverse = Matrix.Identity(4)
    # Refresh the pose channels after the metre -> cm conversion. Otherwise
    # FBX's time-zero transforms can still contain metre-scale translations.
    bpy.context.view_layer.objects.active = rig
    rig.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.object.mode_set(mode='OBJECT')
    rig.data.pose_position = 'POSE'
    for b in rig.pose.bones:
        b.matrix_basis = Matrix.Identity(4)
    bpy.context.view_layer.update()
    assert rig.pose.bones['head'].head.z>150
    bpy.context.view_layer.objects.active = obj
    obj.shape_key_add(name='Basis')
    k = obj.shape_key_add(name=name,from_mix=False)
    co = np.array([v.co[:] for v in mesh.vertices],np.float32)
    k.data.foreach_set('co',co.ravel()+100*d)
    k.value = 0
    rig.select_set(True)
    path = OUT/(obj.name+'.fbx')
    bpy.ops.export_scene.fbx(filepath=str(path),use_selection=True,object_types={'ARMATURE','MESH'},
            add_leaf_bones=False,use_mesh_modifiers=False,mesh_smooth_type='FACE',bake_anim=False,
            apply_scale_options='FBX_SCALE_NONE',path_mode='STRIP')
    info = dict(master_triangles=high,triangles=len(mesh.polygons),vertices=len(mesh.vertices),
                height_cm=float(np.ptp(co[:,2])),max_influences=max(counts),weight_error=error,
                bones=len(rig.data.bones),uvs=[u.name for u in mesh.uv_layers],morph=name)
    print('FBX',tag,info,flush=True)
    # Round-trip the deliverable, not just Blender's in-memory object.
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(path),use_anim=False)
    obj = next(o for o in bpy.context.scene.objects if o.type=='MESH')
    mesh = obj.data
    assert len(mesh.polygons)==info['triangles'], (len(mesh.polygons),info['triangles'])
    assert len(mesh.uv_layers)==2
    assert name in mesh.shape_keys.key_blocks
    sk = next(o for o in bpy.context.scene.objects if o.type=='ARMATURE')
    assert all(n in sk.data.bones for n in ('pelvis','head','hand_r','middle_03_l','foot_l'))
    bpy.context.view_layer.update()
    assert abs(obj.dimensions.z*100-info['height_cm'])<.05, obj.dimensions[:]
    fit = np.load(OUT/(tag+'_fit.npz'))
    actual = np.array([(sk.matrix_world @ sk.pose.bones[str(b)].head)[:] for b in fit['bone_names']])
    info['max_bone_error_mm'] = float(1000*np.linalg.norm(actual-fit['bone_heads'],axis=1).max())
    print('JOINTS',info['max_bone_error_mm'],flush=True)
    assert info['max_bone_error_mm']<.1
    info['round_trip'] = True
    (GATE/(tag+'_export.json')).write_text(json.dumps(info,indent=2))


for tag in sys.argv[sys.argv.index('--')+1:]:
    export(tag)

