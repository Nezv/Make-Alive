"""Run with Blender -b -P legacy_faces.py to make independent survivor copies."""
from pathlib import Path
import bpy
import numpy as np

root = Path(__file__).resolve().parents[4] / 'assets/characters/body_wave2'
out = root / 'LegacyFaces'
out.mkdir(exist_ok=True)
for tag, start in [('Female', 1.415), ('Male', 1.491)]:
    bpy.ops.wm.open_mainfile(filepath=str(root / (tag+'.blend')))
    obj = bpy.data.objects['SKM_W2_'+tag]
    basis, original = obj.data.shape_keys.key_blocks
    def positions(key):
        a = np.empty((len(key.data), 3), dtype='f')
        key.data.foreach_get('co', a.ravel())
        return a
    wave, old = positions(basis), positions(original)
    t = np.clip((old[:, 2:3]-start)/.064, 0, 1)
    fit = wave + (old-wave)*(t*t*(3-2*t))
    assert np.array_equal(fit[t[:,0]==0], wave[t[:,0]==0])
    assert np.allclose(fit[t[:,0]==1], old[t[:,0]==1], atol=1e-7, rtol=0)
    original.value = 0
    tri = np.array([tuple(f.vertices) for f in obj.data.polygons])
    def normals(points):
        a, b, c = points[tri].transpose(1, 0, 2)
        return np.cross(b-a, c-a)
    band = (t[tri,0].max(1)>0) & (t[tri,0].min(1)<1)
    assert ((normals(wave)*normals(fit)).sum(1)[band] > 0).all()
    obj.shape_key_remove(original)
    obj.shape_key_remove(basis)
    obj.data.vertices.foreach_set('co', fit.ravel())
    obj.data.update()

    obj.shape_key_add(name='Basis')
    key = obj.shape_key_add(name='Wave2Face', from_mix=False)
    key.data.foreach_set('co', wave.ravel())
    key.value = 0
    assert np.array_equal(positions(obj.data.shape_keys.key_blocks[0]), fit)
    obj.name += '_Legacy'
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(out/(tag+'.blend')), compress=True)

