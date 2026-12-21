"""Background Blender: build the wave5 gear (P336), one item on one sex per call.

  python tools/night/turn.py -- <blender> -b --factory-startup --python-exit-code 1
      --python tools/P336_Gear_WaveOne/build.py -- <item> <F|M> [<item> <F|M> ...]     (item: jacket, vest_0_0..vest_2_1, backpack, all)
Writes assets/garments/wave5/<item>/ and work/gated/P336/fit/<item>_<S>.json.
"""
import json
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import gear  # noqa: E402
import gearlib as gl  # noqa: E402
import fit_jacket  # noqa: E402
import fit_vest  # noqa: E402
import fit_backpack  # noqa: E402
FIT = {'jacket': fit_jacket, 'vest': fit_vest, 'backpack': fit_backpack}


def build(name, sex):
    it = gear.ITEMS[name]
    cap = it['cap']
    gear.ensure_src()
    src = gear.SRC / it['src']
    out = gear.OUT / name
    out.mkdir(parents=True, exist_ok=True)
    shared = name.startswith('vest_')
    tex = gl.save_textures(src, gear.OUT / '_shared' / 'vest_atlas' if shared else out, 'vest' if shared else name)
    g = gl.load_glb(src)
    V, F, UV = g['V'], g['F'], g['UV']
    Vw0, Fw0, _ = gl.weld(V, F)
    roots, comps = gl.components(Vw0, Fw0)
    keep, frag = gl.remove_fragments(Vw0, Fw0, roots, comps)
    if not keep.all():
        F, UV = F[keep], UV[keep]
        used = np.unique(F)
        remap = -np.ones(len(V), int)
        remap[used] = np.arange(len(used))
        V, F = V[used], remap[F]
    Vw, Fw, inv = gl.weld(V, F)
    gl.log(name, sex, 'source', len(V), 'raw verts', len(F), 'tris -> welded', len(Vw), len(Fw),
           '| fragments', [(f['tris'], f['gap'], f['action']) for f in frag] or 'none')
    bd = gl.load_body(gear.RIG[sex])
    E = np.stack(gl.adjacency(Vw, Fw), 1)
    deg = (np.bincount(E[:, 0], minlength=len(Vw)) + np.bincount(E[:, 1], minlength=len(Vw))).astype(float)
    rest_w, Ww, rep = FIT[it['kind']].fit(name, it, sex, bd, Vw, Fw, E, deg, tex)
    return finish(name, it, sex, bd, Vw, Fw, inv, rest_w, Ww, F, UV, tex, out, frag, rep)


def finish(name, it, sex, bd, Vw, Fw, inv, rest_w, Ww, F, UV, tex, out, frag, rep):
    cap = it['cap']
    rest_raw, W_raw = rest_w[inv], Ww[inv]
    mat = gl.gltf_material(f'M_{cap}', tex)
    lod0 = gl.make_object(f'{name}_{sex}_LOD0', rest_raw, F, UV, mat)
    gl.bind(bd['rig'], lod0, rest_raw, W_raw, bd['groups'])
    lods = [lod0]
    for i, share in enumerate(gear.SHARE[1:], 1):
        o = lod0.copy()
        o.data = lod0.data.copy()
        o.name = o.data.name = f'{name}_{sex}_LOD{i}'
        bpy.context.scene.collection.objects.link(o)
        tri = sum(len(p.vertices) - 2 for p in o.data.polygons)
        mod = o.modifiers.new('reduce', 'DECIMATE')
        mod.decimate_type = 'COLLAPSE'
        mod.use_collapse_triangulate = True
        mod.ratio = share
        bpy.context.view_layer.objects.active = o
        gl.select_only([o], o)
        bpy.ops.object.modifier_apply(modifier='reduce')
        lods.append(o)
    tris = [sum(len(p.vertices) - 2 for p in o.data.polygons) for o in lods]
    bpy.context.preferences.filepaths.save_version = 0
    bpy.context.scene.unit_settings.scale_length = 1.0
    bpy.ops.wm.save_as_mainfile(filepath=str(out / f'{name}_{sex}_master.blend'), compress=True)
    files = []
    for i, o in enumerate(lods):
        gpath = out / f'SKM_{cap}_{sex}_LOD{i}.glb'
        gl.export_glb(bd['rig'], o, gpath)
        fpath = out / f'SKM_{cap}_{sex}_LOD{i}.fbx'
        gl.export_fbx(bd['rig'], o, fpath)
        files += [gpath.name, fpath.name]
    rep = dict(rep, item=name, sex=sex, title=it['title'], kind=it['kind'], lods=tris, files=files,
               fragments=frag, master=f'{name}_{sex}_master.blend',
               textures={k: str(v.relative_to(gear.OUT)).replace('\\', '/') for k, v in tex.items()})
    (gear.WORK / 'fit').mkdir(parents=True, exist_ok=True)
    (gear.WORK / 'fit' / f'{name}_{sex}.json').write_text(json.dumps(rep, indent=1), encoding='utf-8')
    gl.log(name, sex, 'DONE tris', tris, 'bones used', len([g for g in o.vertex_groups]),
           'files', len(files) + 2)
    return rep


if __name__ == '__main__':
    argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    pairs = []
    for a in argv:
        if a == 'all':
            pairs += [(n, s) for n in gear.ITEMS for s in 'FM']
        elif a in gear.ITEMS:
            pairs.append((a, None))
        elif a in ('F', 'M') and pairs and pairs[-1][1] is None:
            pairs[-1] = (pairs[-1][0], a)
    for n, s in pairs:
        for sex in ([s] if s else ['F', 'M']):
            build(n, sex)
