"""Render the actual built meshes in Blender. Pose changes live only in memory."""
import math
import sys
from pathlib import Path
import bpy
from mathutils import Vector, Matrix

ROOT = Path(__file__).resolve().parents[4]
OUT = ROOT/'assets/characters/body_wave2'
GATE = ROOT/'library/gated/characters/body_wave2'


def pose(rig,zombie,grey=False):
    rig.hide_set(False)
    rig.data.pose_position = 'POSE'
    bones = rig.pose.bones
    def turn(name,angle,axis=(1,0,0)):
        bpy.context.view_layer.update()
        bone = bones[name]
        origin = Matrix.Translation(bone.head)
        bone.matrix = origin @ Matrix.Rotation(math.radians(angle),4,axis) @ origin.inverted() @ bone.matrix
    if zombie:
        for j,angle in enumerate([4,6,7,6,5] if grey else [6,9,9,7,5]):
            turn('spine_0'+str(j+1),angle)
        turn('neck_01',16 if grey else -9)
        turn('neck_02',-8 if grey else -9)
        turn('head',-34 if grey else -14)
        turn('head',-6 if grey else -9,(0,0,1))
    for s,sign in [('l',1),('r',-1)]:
        if zombie:
            if grey:
                turn('clavicle_'+s,sign*5,(0,1,0))
                turn('clavicle_'+s,sign*4,(0,0,1))
            turn('upperarm_'+s, -4 if sign==1 else -26)
            turn('upperarm_'+s,sign*9,(0,1,0))
            turn('lowerarm_'+s,-32 if sign==1 else -55)
            turn('hand_'+s,22)
            turn('thigh_'+s,-33 if sign==1 else -14)
            turn('calf_'+s,50 if sign==1 else 28)
            turn('foot_'+s,-17 if sign==1 else -14)
            for f in ('index','middle','ring','pinky'):
                for i,angle in enumerate([14,29,18]):
                    turn(f+'_0'+str(i+1)+'_'+s,sign*angle,(0,1,0))
        else:
            turn('upperarm_'+s,sign*23,(0,1,0))
            turn('lowerarm_'+s,21)
            turn('hand_'+s,-6)
    bpy.context.view_layer.update()


def render(tag, shots, scale):
    deceased = tag.endswith("_Deceased")
    variant = tag
    tag = tag.removesuffix("_Deceased")
    tag = tag.removesuffix("_Black")
    bpy.ops.wm.open_mainfile(filepath=str(OUT/(tag+'.blend')))
    if deceased:
        mat = bpy.data.objects['SKM_W2_ZombieGrey'].active_material
        nodes = mat.node_tree.nodes
        tex = nodes.new('ShaderNodeTexImage')
        tex.image = bpy.data.images.load(str(OUT/'T_W2_Zombie.png'))
        uv = nodes.new('ShaderNodeUVMap')
        uv.uv_map = 'Wave2'
        mat.node_tree.links.new(uv.outputs[0],tex.inputs[0])
        # Tissue swatches are encoded inside the oral UV tile. Keep the
        # original skin map untouched and shade only those islands.
        import numpy as np
        mesh = bpy.data.objects['SKM_W2_ZombieGrey'].data
        layer = mesh.color_attributes.new(name='OralTint',type='FLOAT_COLOR',domain='CORNER')
        coords = np.empty(len(mesh.loops)*2,dtype='f')
        mesh.uv_layers['Wave2'].data.foreach_get('uv',coords)
        u,v = coords.reshape(-1,2).T*2048
        rgba = np.zeros((len(u),4),dtype='f')
        for code,rgb in [(715,(.105,.047,.035)),(795,(.19,.066,.052)),(845,(.18,.066,.059)),
                         (900,(.018,.006,.005)),(1100,(.28,.21,.15))]:
            mask = (abs(u-code)<15)&(v<250)
            rgba[mask,:3] = np.array(rgb)*np.clip(.9+.004*(v[mask]-125),.56,1.2)[:,None]
            rgba[mask,3] = 1
        layer.data.foreach_set('color',rgba.ravel())
        attr = nodes.new('ShaderNodeVertexColor')
        attr.layer_name = layer.name
        mix = nodes.new('ShaderNodeMixRGB')
        link = mat.node_tree.links.new
        link(attr.outputs['Alpha'],mix.inputs[0])
        link(tex.outputs[0],mix.inputs[1])
        link(attr.outputs[0],mix.inputs[2])
        link(mix.outputs[0],nodes.get('Principled BSDF').inputs['Base Color'])
    elif variant != tag:
        mat = bpy.data.objects['SKM_W2_'+tag].active_material
        tex = next(n for n in mat.node_tree.nodes if n.type=='TEX_IMAGE')
        tex.image = bpy.data.images.load(str(OUT/('T_W2_'+variant+'.png')))
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'
    sc.cycles.samples = 5 if scale<1 else 12
    sc.cycles.max_bounces = 3
    sc.cycles.use_denoising = True
    sc.render.resolution_percentage = int(scale*100)
    sc.render.image_settings.file_format = 'PNG'
    sc.view_settings.view_transform='AgX'
    sc.view_settings.look='AgX - Medium High Contrast'
    sc.world = bpy.data.worlds.new('Ink')
    sc.world.color=(.088,.105,.134)
    rig = bpy.data.objects['root']
    def light(name, loc, energy, size, tint):
        ld = bpy.data.lights.new(name,'AREA')
        ld.energy,ld.size,ld.color = energy,size,tint
        ob = bpy.data.objects.new(name,ld)
        sc.collection.objects.link(ob)
        ob.location = loc
        ob.rotation_euler = (Vector((0,0,1.23))-ob.location).to_track_quat('-Z','Y').to_euler()
    light('Softbox',(-1.7,-2.45,3.15),235,2.05,(1,.88,.78))
    light('Fill',(1.9,-1.35,1.7),105,2.6,(.73,.83,1))
    light('Edge',(1.3,1.5,2.5),310,1.2,(1,.88,.75))
    light('Rim',(-1.6,1,1.1),155,1.15,(.55,.77,1))
    cam = bpy.data.objects.new('Portrait',bpy.data.cameras.new('Portrait'))
    sc.collection.objects.link(cam)
    sc.camera = cam
    cam.data.type = 'ORTHO'
    zombie = tag.startswith('Zombie')
    grey = tag.startswith('ZombieGrey')
    folder = GATE/'grey' if grey else GATE
    folder.mkdir(exist_ok=True)
    if grey:
        sc.view_settings.exposure=.08 if deceased else -1.05
        sc.cycles.max_bounces=2
        for ob in sc.objects:
            if ob.type=='LIGHT':
                ob.data.color=(1,1,1)
                ob.data.size*=.42
                if ob.name=='Fill':
                    ob.data.energy=210 if deceased else 100
                if ob.name=='Softbox':
                    ob.location=(-1.45,-1.45,4.25)
                    ob.rotation_euler=(Vector((0,0,1.45))-ob.location).to_track_quat('-Z','Y').to_euler()
        sc.world.color=(.06,.06,.06)
    cz = 1.695 if zombie else (1.584 if tag=='Female' else 1.675)
    posed = False
    if shots[0]=='validate':
        shots = [angle+'_'+state for state in ('closed','scream')
                 for angle in ('front','side','iso','quarter','posed','lateral')]+shots[1:]
    for shot in shots:
        if '_' in shot:
            angle,state = shot.split('_')
            action = angle in ('posed','lateral')
            if action and not posed:
                pose(rig,zombie,grey)
                posed = True
            rig.data.pose_position = 'POSE' if action else 'REST'
            mesh = bpy.data.objects['SKM_W2_ZombieGrey']
            mesh.data.shape_keys.key_blocks['CloseJaw'].value = float(state=='closed')
            bpy.context.view_layer.update()
            yaw = math.radians(dict(front=0,side=90,iso=45,quarter=32,posed=32,lateral=90)[angle])
            elevation = math.atan(1/math.sqrt(2)) if angle=='iso' else 0
            vec = Vector((math.sin(yaw)*math.cos(elevation),-math.cos(yaw)*math.cos(elevation),math.sin(elevation)))
            target = Vector((0,-.024,1.64))
            if action:
                bone = rig.pose.bones['head']
                target = bone.matrix @ bone.bone.matrix_local.inverted() @ Vector((.025,.023,1.625))
            cam.data.ortho_scale=.49 if action else .445
            cam.location=target+vec*4
            cam.rotation_euler=(-vec).to_track_quat('-Z','Y').to_euler()
            sc.render.resolution_x,sc.render.resolution_y=800,880
            sc.render.filepath=str(folder/(variant+'_'+shot+'.png'))
            bpy.ops.render.render(write_still=True)
            continue
        if zombie:
            bpy.data.objects['SKM_W2_'+tag.removesuffix('_LOD0')].data.shape_keys.key_blocks['CloseJaw'].value = float(shot in ('closed','rest','bite'))
        if posed and shot not in ('rest','roar','pose','study','bite'):
            rig.data.pose_position = 'REST'
        elif posed:
            rig.data.pose_position = 'POSE'
        if shot in ('rest','roar','pose','study','bite') and not posed:
            pose(rig,zombie,grey)
            posed = True
        close = shot in ('face','closed','profile')
        yaw = {'study':0,'bite':0,'rest':0,'roar':0,'face':25 if grey else 15,'closed':25,'profile':78,'front':0,'back':155,'pose':-31 if zombie else 22}[shot]
        target = Vector((0,-.025,cz) if close else (0,-.115,.80) if shot in ('rest','roar','pose','study','bite') and zombie else (0,0,.89))
        cam.data.ortho_scale = (.33 if zombie else .298) if close else 2.06
        sc.render.resolution_x,sc.render.resolution_y = (820,820) if close else (860,1100)
        vec = Vector((math.sin(math.radians(yaw)),-math.cos(math.radians(yaw)),.04 if shot!='pose' else .115))
        cam.location = target + vec*4
        cam.rotation_euler = (-vec).to_track_quat('-Z','Y').to_euler()
        if grey and posed and shot in ('rest','roar','pose','study','bite'):
            target = Vector((0,-.21,1.435))
            cam.data.ortho_scale=.84
            vec=Vector((.58,-1,.015))
            cam.location=target+vec*4
            cam.rotation_euler=(-vec).to_track_quat('-Z','Y').to_euler()
            sc.render.resolution_x,sc.render.resolution_y=1050,1000
        if shot in ('rest','roar'):
            cam.data.ortho_scale=.94
            sc.render.resolution_x,sc.render.resolution_y=1210,1120
        if shot in ('study','bite'):
            bpy.context.view_layer.update()
            bone = rig.pose.bones['head']
            skull = bone.matrix @ bone.bone.matrix_local.inverted()
            target = skull @ Vector((.024,-.016,1.654))
            vec = Vector((.52,-1,.018))
            cam.location = target + 4*vec
            cam.rotation_euler = (-vec).to_track_quat('-Z','Y').to_euler()
            cam.data.ortho_scale=.405
            sc.render.resolution_x,sc.render.resolution_y=960,960
        sc.render.filepath = str(folder/(variant+'_'+shot+'.png'))
        if shot=='study' and deceased:
            tex.image.pack()
            bpy.context.preferences.filepaths.save_version = 0
            bpy.ops.wm.save_as_mainfile(filepath=str(OUT/(variant+'.blend')),copy=True,compress=True)
        bpy.ops.render.render(write_still=True)


chars,shots,scale = sys.argv[sys.argv.index('--')+1:]
for tag in chars.split(','):
    render(tag,shots.split(','),float(scale))




