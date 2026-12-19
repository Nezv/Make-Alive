"""P324: LOD1-3 for SK_SlowWalker by Unreal's own skeletal reduction (skinning kept).

import_ue.py runs it after every import; on its own: python tools/unreal/live.py run tools/P321_ZombieMotion_WaveOne/lods_ue.py
The settings live in LOD_SlowWalker (a SkeletalMeshLODSettings asset), so the editor shows and keeps them.
"""
import unreal as u

DEST = '/Game/Authored/Characters/SlowWalker'
MESH = DEST + '/SK_SlowWalker'
NAME = 'LOD_SlowWalker'
# (share of LOD0's triangles, screen size). Screen size ~ 1.8 * radius / distance at the game's 90 degree view; the walker's
# bounds radius is about 1.1 m, so 0.30 ~ 6.5 m, 0.15 ~ 13 m, 0.07 ~ 28 m. Medium actors (40-85 m) are forced to LOD3.
LODS = [(1.0, 1.0), (0.5, 0.30), (0.25, 0.15), (0.10, 0.07)]
HYSTERESIS = 0.02

lib = u.EditorAssetLibrary
sub = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem)


def settings_asset():
    path = DEST + '/' + NAME
    if lib.does_asset_exist(path):
        return u.load_asset(path)
    factory = u.DataAssetFactory()
    factory.set_editor_property('data_asset_class', u.SkeletalMeshLODSettings)
    return u.AssetToolsHelpers.get_asset_tools().create_asset(NAME, DEST, u.SkeletalMeshLODSettings, factory)


def triangles(mesh, lod):
    dm = u.DynamicMesh()
    read = u.GeometryScriptMeshReadLOD()
    read.set_editor_property('lod_index', lod)
    u.GeometryScript_AssetUtils.copy_mesh_from_skeletal_mesh(mesh, dm, u.GeometryScriptCopyMeshFromAssetOptions(), read)
    return u.GeometryScript_MeshQueries.get_num_triangle_i_ds(dm)


def run():
    mesh = u.load_asset(MESH)
    assert mesh, MESH
    base = triangles(mesh, 0)
    settings = settings_asset()
    assert settings, NAME
    groups = []
    for share, screen in LODS:
        g = u.SkeletalMeshLODGroupSettings()
        size = u.PerPlatformFloat()
        size.set_editor_property('default', screen)
        g.set_editor_property('screen_size', size)
        g.set_editor_property('lod_hysteresis', HYSTERESIS)
        r = g.get_editor_property('reduction_settings')
        # An absolute count: on this mesh the percentage criterion gave half the share asked for (50% came out as 25%).
        if share < 1:
            r.set_editor_property('termination_criterion', u.SkeletalMeshTerminationCriterion.SMTC_ABS_NUM_OF_TRIANGLES)
            r.set_editor_property('max_num_of_triangles', int(base * share))
        g.set_editor_property('reduction_settings', r)
        groups.append(g)
    settings.set_editor_property('lod_groups', groups)
    lib.save_loaded_asset(settings, False)

    # Make the LOD entries first (the engine fills new ones by halving), then give them the settings, then reduce again.
    sub.regenerate_lod(mesh, len(LODS), True, False)
    mesh.set_editor_property('lod_settings', settings)
    assert sub.regenerate_lod(mesh, len(LODS), True, False)
    assert sub.get_lod_count(mesh) == len(LODS), sub.get_lod_count(mesh)
    tris = [triangles(mesh, i) for i in range(len(LODS))]
    assert tris[0] == base and all(a > b for a, b in zip(tris, tris[1:])), tris
    for t, (share, _) in zip(tris[1:], LODS[1:]):
        assert abs(t / base - share) < 0.03, (tris, share)
    assert lib.save_loaded_asset(mesh, False)
    u.log('SLOW LODS triangles=%s screen=%s' % (tris, [s for _, s in LODS]))


run()
