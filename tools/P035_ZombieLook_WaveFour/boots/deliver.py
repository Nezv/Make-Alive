"""Publish just this pass to the existing WaveFour mapping, leaving other work in progress alone."""
from pathlib import Path
from shutil import copyfile
import os
from PIL import Image
root=Path(__file__).resolve().parents[3]
temp=root/'work/w4test/final'
stage=root/'work/gated/zombie_w4/Boots'
wave=root/'library/outputs/P035_ZombieLook/WaveFour'
stage.mkdir(parents=True,exist_ok=True)
wave.mkdir(parents=True,exist_ok=True)
(temp/'Readme.txt').write_text("""MAKE ALIVE   /   P035    WAVE FOUR     Boots

Start with Study.jpg, then compare the heads in Compare.jpg. Wire.png shows the actual triangulated exports. Stagger.gif previews Play at half the animation sample rate.

Play     29,590 triangles     23,499 sculpt + 6,091 lower body
Near     77,146 triangles     67,000 sculpt + 10,146 lower body

The original Tripo mesh had 4,999,670 triangles, including the display disc. Both versions use a weighted triangle reduction of the sculpt with extra density in the head and hands. The disc was removed. New quad rings and transition triangles join the trousers to the thigh openings. Boots and laces are separate shells of the skinned mesh. The trouser join can still be seen in some lighting.

File guide
GLB     Textured and skinned with the stagger test. Both meshes have the same joint hierarchy.
BLEND   Editable mesh and armature with packed maps. Enable viewport overlays to see bones, then select Armature and enter Pose Mode. Frame 1 is the bind pose. Frame 25 shows the raised foot. The action loops at 49. Make a new action for production animation.
FBX     Mesh and skeleton in bind pose with embedded textures. No animation tracks. Use Play to establish a new skeleton, then test Near against the same skeleton. Check material hookups in your importer.

1.74 m tall in the hunched stance. Root at ground level. 53 bones including the root, spine, neck, head, fingers, feet and toes. Four influences maximum per vertex. Two materials. OpenGL tangent normals. Roughness is set per material. For Unreal check the green channel convention on imported normal maps.

The custom skeleton uses the sculpt's asymmetric pose. Set a retarget pose for your animation source before reusing mannequin motion. This is an FK deformation rig. The jaw and expression are fixed. The stagger is an in-place deformation test. Extreme shoulder lifts and individual finger poses need their own checks. Tested in Blender and by decoding the GLBs, pending Unreal integration and performance testing.

Build tools are under tools/P035_ZombieLook_WaveFour/boots.
""",encoding='utf8')
files=['Play.glb','Near.glb','Play.fbx','Near.fbx','Play.blend','Near.blend','Stagger.gif','Wire.png','Study.jpg','Compare.jpg','Readme.txt']
assert all((temp/file).is_file() for file in files)
assert Image.open(temp/'Stagger.gif').n_frames==24
for file in files:
 target=stage/file
 dest=wave/('zombie_w4_Boots_'+file)
 copyfile(temp/file,target)
 if not dest.exists():os.link(target,dest)
 assert dest.samefile(target)
 print(dest.name,dest.stat().st_size)
for f in ['Study.jpg','Compare.jpg','Wire.png']:
 im=Image.open(temp/f)
 im.thumbnail((1000,860))
 im.save(temp.parent/('proof_'+f))

