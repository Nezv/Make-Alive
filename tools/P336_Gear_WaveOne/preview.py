"""Background Blender: previews of the built wave5 gear on the survivor body (P336, Wave One).

  blender -b --factory-startup --python-exit-code 1 --python tools/P336_Gear_WaveOne/preview.py -- <out_dir> [<item> ...]

For every built item (fit json in work/gated/P336/fit/<item>_<S>.json) and both sexes, opens the survivor rig
(models/dice/her_rig.blend or models/dice_male/his_rig.blend), imports the item's LOD0 GLB on top of the body skin,
and renders Workbench textured pictures into <out_dir>/:  <item>_<S>_{front,side,back,quarter}.png (640x800).
The body stays in its rest pose. Only a look at the gear in Blender; the game check is Unreal's (verify.py / live.py).
"""
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix, Vector

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import gear  # noqa: E402

argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
out_dir = Path(argv[0])
if not out_dir.is_absolute():
    out_dir = (gear.ROOT / out_dir).resolve()
items = argv[1:] or list(gear.ITEMS)
out_dir.mkdir(parents=True, exist_ok=True)
FIT = gear.WORK / 'fit'
VIEWS = (('front', (0, -1, 0)), ('side', (1, 0, 0)), ('back', (0, 1, 0)), ('quarter', (0.72, -1, 0.12)))
W, H = 640, 800


def render_item(item, sex):
    it = gear.ITEMS[item]
    cap = it['cap']
    glb = gear.OUT / item / f'SKM_{cap}_{sex}_LOD0.glb'
    if not glb.exists():
        print('PREVIEW skip', item, sex, 'missing', glb.name, flush=True)
        return False
    bpy.ops.wm.open_mainfile(filepath=str(gear.RIG[sex]))
    rig = bpy.data.objects['root']
    for pb in rig.pose.bones:
        pb.rotation_mode = 'QUATERNION'
        pb.matrix_basis = Matrix.Identity(4)
    skin = next(o for o in bpy.data.objects if o.type == 'MESH' and o.name.endswith('_skin'))
    for m in skin.data.materials:  # lighten the plain body material so the dark gear stands out
        if m is not None:
            m.diffuse_color = (0.55, 0.57, 0.60, 1.0)
    bpy.context.view_layer.update()
    # import the garment GLB, keep only its mesh in the survivor's rest pose
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(glb))
    new = [o for o in bpy.data.objects if o not in before]
    # the glTF importer adds a hidden Icosphere bone-display shape; the garment mesh is the biggest new mesh
    meshes = [o for o in new if o.type == 'MESH']
    gmesh = max(meshes, key=lambda o: len(o.data.polygons), default=None)
    if gmesh is None:
        print('PREVIEW skip', item, sex, 'no mesh in GLB', flush=True)
        return False
    for m in list(gmesh.modifiers):
        if m.type == 'ARMATURE':
            gmesh.modifiers.remove(m)
    mw = gmesh.matrix_world.copy()
    gmesh.parent = None
    gmesh.matrix_world = mw
    for o in new:
        if o is not gmesh and o.name in bpy.data.objects:
            bpy.data.objects.remove(o, do_unlink=True)
    # scene / camera
    scene = bpy.context.scene
    scene.render.engine = 'BLENDER_WORKBENCH'
    sh = scene.display.shading
    sh.light = 'STUDIO'
    sh.color_type = 'TEXTURE'
    sh.show_cavity = True
    sh.show_shadows = False
    scene.render.resolution_x = W
    scene.render.resolution_y = H
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = 'PNG'
    scene.render.film_transparent = False
    scene.view_settings.view_transform = 'Standard'
    scene.view_settings.exposure = 0.8
    scene.world = scene.world or bpy.data.worlds.new('w')
    scene.world.color = (0.17, 0.17, 0.19)
    # frame the torso and hips (jacket sleeves included): skin in the band plus the garment
    B = np.array([skin.matrix_world @ v.co for v in skin.data.vertices], float)
    band = (B[:, 2] > 0.55) & (B[:, 2] < 1.62)
    G = np.array([gmesh.matrix_world @ v.co for v in gmesh.data.vertices], float)
    pts = np.concatenate([B[band], G]) if len(G) else B[band]
    lo, hi = pts.min(0), pts.max(0)
    c = Vector((float((lo[0] + hi[0]) / 2), float((lo[1] + hi[1]) / 2), float((lo[2] + hi[2]) / 2)))
    extent = hi - lo
    aspect = W / H
    size = max(float(extent[2]) * 1.06, float(extent[0]) * 1.06 / aspect, 0.6)
    cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam'))
    scene.collection.objects.link(cam)
    scene.camera = cam
    cam.data.type = 'ORTHO'
    cam.data.ortho_scale = size
    cam.data.clip_start = 0.01
    cam.data.clip_end = 100
    for name, eye in VIEWS:
        d = Vector(eye).normalized()
        cam.location = c + d * 6.0
        cam.rotation_euler = (-d).to_track_quat('-Z', 'Y').to_euler()
        scene.render.filepath = str(out_dir / f'{item}_{sex}_{name}.png')
        bpy.ops.render.render(write_still=True)
    print('PREVIEW', item, sex, 'centre', tuple(round(float(x), 3) for x in c), 'size', round(size, 3),
          'tris', sum(len(p.vertices) - 2 for p in gmesh.data.polygons), flush=True)
    return True


done = 0
for item in items:
    if item not in gear.ITEMS:
        print('PREVIEW skip unknown item', item, flush=True)
        continue
    for sex in ('F', 'M'):
        if not (FIT / f'{item}_{sex}.json').exists():
            print('PREVIEW skip', item, sex, '(no fit json)', flush=True)
            continue
        if render_item(item, sex):
            done += 1
print('PREVIEW done', done, 'item-sex', flush=True)
