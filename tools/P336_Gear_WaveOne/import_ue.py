"""Unreal editor: wave5 gear (P336) as skeletal meshes with LOD0..3, textures and material instances.

    python tools/unreal/live.py run tools/P336_Gear_WaveOne/import_ue.py [ONLY=vest_0_0,backpack] [SEX=FM]

For every built item (fit json in work/gated/P336/fit/) and sex, into /Game/Authored/Gear/Wave5/<Cap>/:
  T_<prefix>_{BC,N,ORM}   the three maps (BC sRGB default; N normal map with green flipped from glTF's OpenGL convention;
                          ORM masks: R AO, G roughness, B metallic)
  MI_<Cap>                instance of M_Gear_Wave5 (built once in /Game/Authored/Gear/Wave5, two-sided, skeletal)
  SKM_<Cap>_<Sex>         skeletal mesh on the MetaHuman base skeleton, imported from
                          assets/garments/wave5/<item>/SKM_<Cap>_<Sex>_LOD0..3.fbx (the survivor rig: same 341 bones),
                          one material slot wearing MI_<Cap>.
The backpack's weights are all on spine_03, so as a skeletal mesh on the same skeleton it follows the spine; if the game
spawns it as a separate component, attach it to the spine_03 socket instead.

Follows tools/P258_Clothes_WaveFour/garment/import_skm.py (FBX skeletal import, LODs via SkeletalMeshEditorSubsystem) and
tools/unreal/city_land.py (texture import). NOT RUN by worker P336b (no Unreal slot); the orchestrator runs it.
"""
import os
import sys
import traceback
from pathlib import Path

import unreal

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import gear  # noqa: E402

DEST = '/Game/Authored/Gear/Wave5'
MASTER = DEST + '/M_Gear_Wave5'
SKELETON = '/Game/Characters/Hero/MetaHumans/Common/Female/Medium/NormalWeight/Body/metahuman_base_skel'
LODS = 4
TEX = (('BC', True, unreal.TextureCompressionSettings.TC_DEFAULT),
       ('N', False, unreal.TextureCompressionSettings.TC_NORMALMAP),
       ('ORM', False, unreal.TextureCompressionSettings.TC_MASKS))
assets = unreal.EditorAssetLibrary
tools = unreal.AssetToolsHelpers.get_asset_tools()
MEL = unreal.MaterialEditingLibrary
log = lambda *a: unreal.log('[P336] ' + ' '.join(str(x) for x in a))  # noqa: E731


def sampler_for(tx):
    T = unreal.TextureCompressionSettings
    S = unreal.MaterialSamplerType
    comp = tx.get_editor_property('compression_settings')
    if comp == T.TC_NORMALMAP:
        return S.SAMPLERTYPE_NORMAL
    if comp == T.TC_MASKS:
        return S.SAMPLERTYPE_MASKS
    return S.SAMPLERTYPE_COLOR if tx.get_editor_property('srgb') else S.SAMPLERTYPE_LINEAR_COLOR


def master(defaults):
    """The shared gear material; defaults are the asset paths of one item's three maps (for sampler types)."""
    if assets.does_asset_exist(MASTER):
        return unreal.load_asset(MASTER)
    m = tools.create_asset('M_Gear_Wave5', DEST, unreal.Material, unreal.MaterialFactoryNew())
    m.set_editor_property('two_sided', True)
    m.set_editor_property('blend_mode', unreal.BlendMode.BLEND_OPAQUE)
    m.set_editor_property('used_with_skeletal_mesh', True)
    mp = unreal.MaterialProperty
    nodes = {}
    for i, (pin, default) in enumerate(defaults.items()):
        t = MEL.create_material_expression(m, unreal.MaterialExpressionTextureSampleParameter2D, -1400, i * 300)
        t.set_editor_property('parameter_name', pin)
        tx = unreal.load_asset(default)
        if tx is not None:
            t.set_editor_property('sampler_type', sampler_for(tx))
            t.set_editor_property('texture', tx)
        nodes[pin] = t
    MEL.connect_material_property(nodes['BaseMap'], 'RGB', mp.MP_BASE_COLOR)
    MEL.connect_material_property(nodes['NormalMap'], 'RGB', mp.MP_NORMAL)
    MEL.connect_material_property(nodes['ORMMap'], 'R', mp.MP_AMBIENT_OCCLUSION)
    MEL.connect_material_property(nodes['ORMMap'], 'G', mp.MP_ROUGHNESS)
    MEL.connect_material_property(nodes['ORMMap'], 'B', mp.MP_METALLIC)
    MEL.recompile_material(m)
    assets.save_loaded_asset(m)
    log('master', MASTER)
    return m


def import_textures(item, f, cap, folder):
    """Import the item's three maps and return {slot: Texture2D}."""
    tex = {}
    for slot, srgb, comp in TEX:
        src = gear.OUT / f['textures'][slot]
        prefix = 'vest' if item.startswith('vest_') else item
        name = f'T_{prefix}_{slot}'
        task = unreal.AssetImportTask()
        task.filename = str(src)
        task.destination_path = folder
        task.destination_name = name
        task.automated = True
        task.replace_existing = True
        task.save = False
        tools.import_asset_tasks([task])
        tx = assets.load_asset(f'{folder}/{name}')
        if not isinstance(tx, unreal.Texture2D):
            raise RuntimeError(f'{src}: no Texture2D at {folder}/{name}')
        tx.set_editor_property('compression_settings', comp)
        tx.set_editor_property('srgb', srgb)
        if slot == 'N':
            tx.set_editor_property('flip_green_channel', True)   # glTF normal map is OpenGL (+Y); Unreal wants DirectX
        assets.save_loaded_asset(tx)
        tex[slot] = tx
        log(item, slot, src.name, 'srgb', srgb, 'compression', comp)
    return tex


def instance(item, cap, folder, parent, tex):
    name = f'MI_{cap}'
    path = f'{folder}/{name}'
    if assets.does_asset_exist(path):
        assets.delete_asset(path)
    mi = tools.create_asset(name, folder, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    mi.set_editor_property('parent', parent)
    for pin, slot in (('BaseMap', 'BC'), ('NormalMap', 'N'), ('ORMMap', 'ORM')):
        MEL.set_material_instance_texture_parameter_value(mi, pin, tex[slot])
    MEL.update_material_instance(mi)
    assets.save_loaded_asset(mi)
    return mi


def import_mesh(item, sex, cap, folder, mi, skeleton):
    name = f'SKM_{cap}_{sex}'
    path = f'{folder}/{name}'
    if assets.does_asset_exist(path):
        assets.delete_asset(path)
    fbx = gear.OUT / item
    options = unreal.FbxImportUI()
    options.import_mesh = True
    options.import_as_skeletal = True
    options.mesh_type_to_import = unreal.FBXImportType.FBXIT_SKELETAL_MESH
    options.skeleton = skeleton
    options.import_animations = False
    options.import_materials = False
    options.import_textures = False
    options.create_physics_asset = False
    data = options.skeletal_mesh_import_data
    data.set_editor_property('update_skeleton_reference_pose', False)
    data.set_editor_property('normal_import_method', unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS)
    data.set_editor_property('import_morph_targets', False)
    task = unreal.AssetImportTask()
    task.filename = str(fbx / f'{name}_LOD0.fbx')
    task.destination_path = folder
    task.destination_name = name
    task.automated = True
    task.replace_existing = True
    task.save = True
    task.options = options
    tools.import_asset_tasks([task])
    mesh = unreal.load_asset(path)
    if not isinstance(mesh, unreal.SkeletalMesh):
        raise RuntimeError(f'{name}: no skeletal mesh came in')
    if mesh.get_editor_property('skeleton') != skeleton:
        raise RuntimeError(f'{name}: not on the survivor MetaHuman skeleton')
    sub = unreal.get_editor_subsystem(unreal.SkeletalMeshEditorSubsystem)
    for lod in range(1, LODS):
        got = sub.import_lod(mesh, lod, str(fbx / f'{name}_LOD{lod}.fbx'))
        if got != lod:
            raise RuntimeError(f'{name}: LOD{lod} import returned {got}')
    slots = list(mesh.get_editor_property('materials'))
    for sl in slots:
        sl.set_editor_property('material_interface', mi)
    mesh.set_editor_property('materials', slots)
    assets.save_loaded_asset(mesh)
    lods = sub.get_lod_count(mesh)
    tris = None
    if hasattr(sub, 'get_lod_triangle_count'):
        try:
            tris = [sub.get_lod_triangle_count(mesh, i) for i in range(lods)]
        except Exception:
            tris = None
    log(name, 'lods', lods, 'triangles', tris, 'slots', len(slots))
    return mesh


def run():
    import json
    only = [x for x in os.environ.get('ONLY', '').split(',') if x]
    sexes = os.environ.get('SEX', 'FM')
    assets.make_directory(DEST)
    skeleton = unreal.load_asset(SKELETON)
    if skeleton is None:
        raise RuntimeError(f'skeleton missing: {SKELETON}')
    parent = None
    for item, it in gear.ITEMS.items():
        if only and item not in only:
            continue
        fits = {s: gear.WORK / 'fit' / f'{item}_{s}.json' for s in 'FM'}
        if not any(p.exists() for p in fits.values()):
            log(item, 'not built, skipped')
            continue
        cap = it['cap']
        folder = f'{DEST}/{cap}'
        assets.make_directory(folder)
        f0 = json.loads(next(p for p in fits.values() if p.exists()).read_text(encoding='utf-8'))
        prefix = 'vest' if item.startswith('vest_') else item
        # textures are the same for F and M in this wave; import once per item
        names = {slot: f'{folder}/T_{prefix}_{slot}' for slot, _, _ in TEX}
        if assets.does_asset_exist(names['BC']) and assets.does_asset_exist(names['N']) and assets.does_asset_exist(names['ORM']):
            tex = {slot: unreal.load_asset(path) for slot, path in names.items()}
        else:
            tex = import_textures(item, f0, cap, folder)
        if parent is None:
            parent = master({'BaseMap': names['BC'], 'NormalMap': names['N'], 'ORMMap': names['ORM']})
        mi = instance(item, cap, folder, parent, tex)
        for s in 'FM':
            if s not in sexes or not fits[s].exists():
                continue
            import_mesh(item, s, cap, folder, mi, skeleton)
    log('done')


try:
    run()
except Exception:
    unreal.log_error('[P336] import failed:\n' + traceback.format_exc())
    raise
