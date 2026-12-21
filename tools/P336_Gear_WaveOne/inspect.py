"""Background Blender: what is inside a gear GLB or a survivor rig (P336, Wave One).

  blender -b --factory-startup --python-exit-code 1 --python tools/P336_Gear_WaveOne/inspect.py -- --glb <file.glb> [...]
  blender -b --factory-startup --python-exit-code 1 --python tools/P336_Gear_WaveOne/inspect.py -- --blend <file.blend>

GLB: one line per object: verts, triangles, the bounding box in metres (x, y, z of the file, Y up as glTF has it, then
Blender's z up after the import), the UV layers, the materials and their images with their pixel sizes, and the detached
pieces (islands by shared vertices, with their triangle counts and their centre).
Blend: the objects, and for an armature its bones with their rest heads/tails and parents.
Read only: nothing is written.
"""
import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np


def args():
    argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    out = {'glb': [], 'blend': []}
    key = None
    for a in argv:
        if a in ('--glb', '--blend'):
            key = a[2:]
        elif key:
            out[key].append(a)
    return out


def islands(me):
    """Connected pieces of the mesh by shared vertices: [(triangles, centre)] biggest first."""
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.verts.ensure_lookup_table()
    seen = set()
    out = []
    for v in bm.verts:
        if v.index in seen:
            continue
        stack, comp = [v], []
        seen.add(v.index)
        while stack:
            cur = stack.pop()
            comp.append(cur)
            for e in cur.link_edges:
                o = e.other_vert(cur)
                if o.index not in seen:
                    seen.add(o.index)
                    stack.append(o)
        tris = sum(len(f.verts) - 2 for vv in comp for f in vv.link_faces)
        c = np.mean([vv.co for vv in comp], axis=0) if comp else np.zeros(3)
        out.append((tris, len(comp), tuple(round(float(x), 3) for x in c)))
    bm.free()
    out.sort(reverse=True)
    return out


def do_glb(path):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(path))
    print(f'\n== {Path(path).name}', flush=True)
    for o in bpy.context.scene.objects:
        if o.type != 'MESH':
            print(f'  object {o.name} ({o.type}) loc={tuple(round(x, 4) for x in o.location)} '
                  f'scale={tuple(round(x, 4) for x in o.scale)}', flush=True)
            continue
        me = o.data
        V = np.array([v.co[:] for v in me.vertices]) if me.vertices else np.zeros((0, 3))
        tris = sum(len(p.vertices) - 2 for p in me.polygons)
        lo = V.min(0) if len(V) else np.zeros(3)
        hi = V.max(0) if len(V) else np.zeros(3)
        print(f'  object {o.name}: {len(me.vertices)} verts, {tris} tris, '
              f'{len(me.uv_layers)} uv layers, {len(o.vertex_groups)} vertex groups, {len(me.materials)} materials',
              flush=True)
        print(f'    bbox x {lo[0]:+.3f}..{hi[0]:+.3f}  y {lo[1]:+.3f}..{hi[1]:+.3f}  z {lo[2]:+.3f}..{hi[2]:+.3f}'
              f'   size {hi[0]-lo[0]:.3f} x {hi[1]-lo[1]:.3f} x {hi[2]-lo[2]:.3f} m', flush=True)
        print(f'    object matrix world scale={tuple(round(x, 4) for x in o.matrix_world.to_scale())}', flush=True)
        for m in me.materials:
            if not m or not m.use_nodes:
                print(f'    material {m.name if m else None}: no nodes', flush=True)
                continue
            for n in m.node_tree.nodes:
                if n.type == 'TEX_IMAGE' and n.image:
                    im = n.image
                    print(f'    material {m.name}: image {im.name} {im.size[0]}x{im.size[1]} '
                          f'{im.file_format} packed={bool(im.packed_file)}', flush=True)
        isl = islands(me)
        print(f'    islands: {len(isl)} (triangles, verts, centre): {isl[:12]}', flush=True)
    for im in bpy.data.images:
        if im.size[0]:
            print(f'  image {im.name}: {im.size[0]}x{im.size[1]} {im.file_format} '
                  f'packed={bool(im.packed_file)} src={im.source}', flush=True)


def do_blend(path):
    bpy.ops.wm.open_mainfile(filepath=str(path))
    print(f'\n== {Path(path).name}', flush=True)
    for o in bpy.context.scene.objects:
        line = f'  object {o.name} ({o.type})'
        if o.type == 'MESH':
            tris = sum(len(p.vertices) - 2 for p in o.data.polygons)
            line += (f' {len(o.data.vertices)} verts, {tris} tris, {len(o.vertex_groups)} groups,'
                     f' mods={[m.type for m in o.modifiers]}, parent={o.parent.name if o.parent else None}')
        if o.type == 'ARMATURE':
            line += (f' {len(o.data.bones)} bones,'
                     f' mods={[m.type for m in o.modifiers] if hasattr(o, "modifiers") else ""}')
        print(line, flush=True)
    for o in bpy.context.scene.objects:
        if o.type == 'ARMATURE':
            print(f'  armature {o.name} bones:', flush=True)
            for b in o.data.bones:
                h, t = b.head_local, b.tail_local
                print(f'    {b.name:<32} parent={b.parent.name if b.parent else "-":<28} '
                      f'head=({h.x:+.3f},{h.y:+.3f},{h.z:+.3f}) tail=({t.x:+.3f},{t.y:+.3f},{t.z:+.3f})', flush=True)
            print(f'  pose bone rotation modes: {sorted({pb.rotation_mode for pb in o.pose.bones})}', flush=True)
            print(f'  armature scale={tuple(round(x, 4) for x in o.matrix_world.to_scale())} '
                  f'unit={bpy.context.scene.unit_settings.scale_length}', flush=True)
    print(f'  scene frame {bpy.context.scene.frame_current}, actions: {[a.name for a in bpy.data.actions]}', flush=True)
    for o in bpy.context.scene.objects:
        if o.type == 'MESH' and len(o.vertex_groups):
            names = [g.name for g in o.vertex_groups]
            print(f'  {o.name} groups ({len(names)}): {names}', flush=True)
            break


a = args()
for p in a['glb']:
    do_glb(p)
for p in a['blend']:
    do_blend(p)
print('\nINSPECT done', flush=True)
