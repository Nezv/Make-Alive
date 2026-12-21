"""Probe: prints the SlowWalker rig (bones, rest heads) and what the UAL GLB contains (armature, bones, actions).
$b = & tools\\blender.ps1; python tools\\night\\turn.py -- $b -b --factory-startup --python-exit-code 1 --python tools/P337_ZombieAnim_WaveOne/probe_source.py
"""
import bpy
import sys
from pathlib import Path

root = Path(__file__).resolve().parents[2]
out = root / 'work/gated/P337'
out.mkdir(parents=True, exist_ok=True)

# ---------------------------------------------------------------- SlowWalker
bpy.ops.wm.open_mainfile(filepath=str(root / 'work/gated/slow_walkers/SlowWalker.blend'))
rig = bpy.data.objects['Armature']
print('WALKER armature=%s scale=%s fps=%d unit=%s actions=%s' % (
    rig.name, tuple(round(v, 4) for v in rig.scale), bpy.context.scene.render.fps,
    bpy.context.scene.unit_settings.scale_length, [a.name for a in bpy.data.actions]))
print('WALKER objects:', [(o.name, o.type) for o in bpy.context.scene.objects])
for b in rig.data.bones:
    h = b.head_local
    print('WBONE %-16s parent=%-14s head=(%.2f,%.2f,%.2f) len=%.2f' % (
        b.name, b.parent.name if b.parent else '-', h.x, h.y, h.z, b.length))

# ---------------------------------------------------------------- UAL GLB
glb = root / 'work/gated/P337/sources/Universal Animation Library[Standard]/Unreal-Godot/UAL1_Standard.glb'
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=str(glb))
print('UAL objects:', [(o.name, o.type) for o in bpy.data.objects])
arms = [o for o in bpy.data.objects if o.type == 'ARMATURE']
print('UAL armatures:', [(a.name, len(a.data.bones), tuple(round(v, 3) for v in a.scale), tuple(round(v, 3) for v in a.rotation_euler)) for a in arms])
for a in arms:
    for b in a.data.bones:
        h = b.head_local
        print('UBONE %-22s parent=%-22s head=(%.1f,%.1f,%.1f) len=%.1f' % (
            b.name, b.parent.name if b.parent else '-', h.x, h.y, h.z, b.length))
print('UAL actions:', len(bpy.data.actions))
for a in bpy.data.actions:
    print('UACT %-28s frames=%s slots=%s' % (a.name, tuple(round(v, 1) for v in a.frame_range), [s.identifier for s in a.slots] if hasattr(a, 'slots') else '?'))
for a in arms:
    ad = a.animation_data
    print('UAL nla tracks:', [(t.name, [(s.name, s.action.name if s.action else None) for s in t.strips]) for t in ad.nla_tracks] if ad else None)
    print('UAL active action:', ad.action.name if ad and ad.action else None)
sys.stdout.flush()
