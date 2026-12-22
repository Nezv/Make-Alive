"""Unreal editor: the fitted garments as skeletal meshes for the survivors' Mutable objects (P258, Wave Four).

  python tools/unreal/live.py run tools/P258_Clothes_WaveFour/garment/import_skm.py [ONLY=jacket,sweatshirt] [SEX=FM] [HIDE_ONLY=1]

Into /Game/Authored/Characters/Mutable/Wave4/, for each garment and sex (export.py's FBXs, work/gated/P258_fit/fbx/):
  SKM_<Item>_<S>       skeletal mesh on the MetaHuman skeleton, LOD0..3, one material slot, the body shapes as morph targets
  SM_hide_<Item>_<S>   the closed volume Mutable's Clip With Mesh takes everything under the garment away with
  MI_W4_<Item>         (one for both sexes) an instance of M_SurvivorGarment_W4 with the garment's baked textures
                       (/Game/Authored/Clothes/<Item>/<item>_basecolor, _normal, _orm, from import_ue.py)
M_SurvivorGarment_W4 (built when missing, FORCE_MASTER=1 rebuilds it): base colour, normal and occlusion-roughness-metal
maps, two-sided, masked; the Mutable object's Dirt, Blood and TearMask (and Colour with TintStrength, 0 by default:
the baked colours stay) work on it as on the wave 3 garments.
"""
import os
import sys
from pathlib import Path

import unreal

sys.path.insert(0, str(Path(__file__).resolve().parent))
from import_shapes import shape  # noqa: E402
from items import ITEMS as ALL, ROOT  # noqa: E402

FBX = ROOT / 'work/gated/P258_fit/fbx'
DIR = '/Game/Authored/Characters/Mutable'
DEST = DIR + '/Wave4'
SKELETON = '/Game/Characters/Hero/MetaHumans/Common/Female/Medium/NormalWeight/Body/metahuman_base_skel'
NOISE = DIR + '/T_Survivor_Noise'
ITEMS = ['jacket', 'sweatshirt', 'zippered']
MEL = unreal.MaterialEditingLibrary
MP = unreal.MaterialProperty
assets = unreal.EditorAssetLibrary
tools = unreal.AssetToolsHelpers.get_asset_tools()
log = lambda *a: unreal.log('[P258 W4] ' + ' '.join(str(x) for x in a))  # noqa: E731


def cap(item):
    return item[:1].upper() + item[1:]


def sampler_for(tx):
    """The sampler a texture needs (a mismatch fails the material's compile)."""
    T = unreal.TextureCompressionSettings
    S = unreal.MaterialSamplerType
    comp = tx.get_editor_property('compression_settings')
    if comp == T.TC_NORMALMAP:
        return S.SAMPLERTYPE_NORMAL
    if comp == T.TC_MASKS:
        return S.SAMPLERTYPE_MASKS
    if comp == T.TC_GRAYSCALE:
        return S.SAMPLERTYPE_GRAYSCALE if tx.get_editor_property('srgb') else S.SAMPLERTYPE_LINEAR_GRAYSCALE
    return S.SAMPLERTYPE_COLOR if tx.get_editor_property('srgb') else S.SAMPLERTYPE_LINEAR_COLOR


def master():
    path = DEST + '/M_SurvivorGarment_W4'
    if assets.does_asset_exist(path):
        if not os.environ.get('FORCE_MASTER'):
            return unreal.load_asset(path)
        assets.delete_asset(path)
    m = tools.create_asset('M_SurvivorGarment_W4', DEST, unreal.Material, unreal.MaterialFactoryNew())
    m.set_editor_property('two_sided', True)
    m.set_editor_property('blend_mode', unreal.BlendMode.BLEND_MASKED)
    m.set_editor_property('used_with_skeletal_mesh', True)
    node = lambda cls, x, y: MEL.create_material_expression(m, cls, x, y)  # noqa: E731

    def tex(name, y, default):
        t = node(unreal.MaterialExpressionTextureSampleParameter2D, -1600, y)
        t.set_editor_property('parameter_name', name)
        tx = unreal.load_asset(default)
        t.set_editor_property('sampler_type', sampler_for(tx))
        t.set_editor_property('texture', tx)
        return t

    def scalar(name, v, x, y):
        s = node(unreal.MaterialExpressionScalarParameter, x, y)
        s.set_editor_property('parameter_name', name)
        s.set_editor_property('default_value', v)
        return s

    def const3(c, x, y):
        k = node(unreal.MaterialExpressionConstant3Vector, x, y)
        k.set_editor_property('constant', unreal.LinearColor(c[0], c[1], c[2], 1.0))
        return k

    def op(cls, a, b, x, y, ai='', bi=''):
        n = node(cls, x, y)
        MEL.connect_material_expressions(a, ai, n, 'A')
        MEL.connect_material_expressions(b, bi, n, 'B')
        return n

    def lerp(a, b, alpha, x, y, ai='', bi='', ali=''):
        n = node(unreal.MaterialExpressionLinearInterpolate, x, y)
        MEL.connect_material_expressions(a, ai, n, 'A')
        MEL.connect_material_expressions(b, bi, n, 'B')
        MEL.connect_material_expressions(alpha, ali, n, 'Alpha')
        return n

    def mask(chan, amount, gain, x, y):
        """saturate((noise.<chan> + amount - 1) * gain): nothing at 0, more patches as amount grows."""
        a = op(unreal.MaterialExpressionAdd, noise, amount, x, y, chan, '')
        s = node(unreal.MaterialExpressionSubtract, x + 150, y)
        MEL.connect_material_expressions(a, '', s, 'A')
        s.set_editor_property('const_b', 1.0)
        g = node(unreal.MaterialExpressionMultiply, x + 300, y)
        MEL.connect_material_expressions(s, '', g, 'A')
        g.set_editor_property('const_b', gain)
        sat = node(unreal.MaterialExpressionSaturate, x + 450, y)
        MEL.connect_material_expressions(g, '', sat, '')
        return sat

    src = f'/Game/Authored/Clothes/{cap(ITEMS[0])}/{ITEMS[0]}_'     # the defaults: the first garment's maps (all are alike)
    base = tex('BaseMap', 0, src + 'basecolor')
    nrm = tex('NormalMap', 300, src + 'normal')
    orm = tex('ORMMap', 600, src + 'orm')
    uv = node(unreal.MaterialExpressionTextureCoordinate, -1900, 900)
    uv.set_editor_property('u_tiling', 4.0)
    uv.set_editor_property('v_tiling', 4.0)
    noise = tex('Overlay Noise', 900, NOISE)
    MEL.connect_material_expressions(uv, '', noise, 'UVs')
    colour = node(unreal.MaterialExpressionVectorParameter, -1600, -300)
    colour.set_editor_property('parameter_name', 'Colour')
    colour.set_editor_property('default_value', unreal.LinearColor(1, 1, 1, 1))
    tint_k = scalar('TintStrength', 0.0, -1600, -150)
    one = const3((1, 1, 1), -1300, -300)
    tint = lerp(one, colour, tint_k, -1100, -300)
    c = op(unreal.MaterialExpressionMultiply, base, tint, -900, 0, 'RGB', '')
    dirt = mask('R', scalar('Dirt', 0.0, -1300, 1100), 3.0, -1300, 1200)
    dk = node(unreal.MaterialExpressionMultiply, -500, 1200)
    MEL.connect_material_expressions(dirt, '', dk, 'A')
    dk.set_editor_property('const_b', 0.8)
    c = lerp(c, const3((0.12, 0.10, 0.07), -700, 150), dk, -400, 0)
    blood = mask('G', scalar('Blood', 0.0, -1300, 1400), 4.0, -1300, 1500)
    c = lerp(c, const3((0.12, 0.01, 0.01), -400, 150), blood, -200, 0)
    MEL.connect_material_property(c, '', MP.MP_BASE_COLOR)
    MEL.connect_material_property(nrm, 'RGB', MP.MP_NORMAL)
    MEL.connect_material_property(orm, 'R', MP.MP_AMBIENT_OCCLUSION)
    MEL.connect_material_property(orm, 'G', MP.MP_ROUGHNESS)
    MEL.connect_material_property(orm, 'B', MP.MP_METALLIC)
    MEL.connect_material_property(scalar('Specular', 0.5, -1300, 700), '', MP.MP_SPECULAR)
    tear = mask('B', scalar('TearMask', 0.0, -1300, 1700), 10.0, -1300, 1800)
    keep = node(unreal.MaterialExpressionOneMinus, -400, 1800)
    MEL.connect_material_expressions(tear, '', keep, '')
    MEL.connect_material_property(keep, '', MP.MP_OPACITY_MASK)
    MEL.recompile_material(m)
    assets.save_loaded_asset(m)
    log('master', path)
    return m


def instance(item, parent):
    name = f'MI_W4_{cap(item)}'
    path = f'{DEST}/{name}'
    mi = unreal.load_asset(path) if assets.does_asset_exist(path) else tools.create_asset(
        name, DEST, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    mi.set_editor_property('parent', parent)
    src = f'/Game/Authored/Clothes/{cap(item)}/{item}_'
    for p, t in (('BaseMap', 'basecolor'), ('NormalMap', 'normal'), ('ORMMap', 'orm')):
        tx = unreal.load_asset(src + t)
        if tx is None:
            raise RuntimeError(f'{src}{t}: missing (run import_ue.py for {item})')
        log(item, t, 'srgb', tx.get_editor_property('srgb'), 'flip_green', tx.get_editor_property('flip_green_channel'),
            'compression', tx.get_editor_property('compression_settings'))
        MEL.set_material_instance_texture_parameter_value(mi, p, tx)
    MEL.set_material_instance_texture_parameter_value(mi, 'Overlay Noise', unreal.load_asset(NOISE))
    MEL.set_material_instance_scalar_parameter_value(mi, 'Specular', ALL[item].get('specular', 0.5))
    MEL.update_material_instance(mi)
    assets.save_loaded_asset(mi)
    lying = unreal.load_asset(f'/Game/Authored/Clothes/{cap(item)}/SM_{cap(item)}')     # the same cloth off the body: glTF's own
    if lying.get_material(0) != mi:                                                      # material came out black
        lying.set_material(0, mi)
        assets.save_loaded_asset(lying)
    return mi


def import_mesh(item, s, skeleton, mi):
    name = f'SKM_{cap(item)}_{s}'
    path = f'{DEST}/{name}'
    if assets.does_asset_exist(path):
        assets.delete_asset(path)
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
    task.filename = str(FBX / f'{name}_LOD0.fbx')
    task.destination_path = DEST
    task.destination_name = name
    task.automated = True
    task.replace_existing = True
    task.options = options
    tools.import_asset_tasks([task])
    mesh = unreal.load_asset(path)
    if not isinstance(mesh, unreal.SkeletalMesh):
        raise RuntimeError(f'{name}: no skeletal mesh came in')
    if mesh.get_editor_property('skeleton') != skeleton:
        raise RuntimeError(f'{name}: not on the MetaHuman skeleton')
    sub = unreal.get_editor_subsystem(unreal.SkeletalMeshEditorSubsystem)
    for lod in (1, 2, 3):
        got = sub.import_lod(mesh, lod, str(FBX / f'{name}_LOD{lod}.fbx'))
        if got != lod:
            raise RuntimeError(f'{name}: LOD{lod} import returned {got}')
    slots = list(mesh.get_editor_property('materials'))
    for sl in slots:
        sl.set_editor_property('material_interface', mi)
    mesh.set_editor_property('materials', slots)
    shape(mesh, s)
    box = mesh.get_bounds()
    log(name, 'lods', sub.get_lod_count(mesh), 'slots', len(slots),
        'z %.0f..%.0f cm' % (box.origin.z - box.box_extent.z, box.origin.z + box.box_extent.z))


def import_hide(item, s):
    name = f'SM_hide_{cap(item)}_{s}'
    options = unreal.FbxImportUI()
    options.import_mesh = True
    options.import_as_skeletal = False
    options.mesh_type_to_import = unreal.FBXImportType.FBXIT_STATIC_MESH
    options.import_materials = False
    options.import_textures = False
    options.import_animations = False
    data = options.static_mesh_import_data
    data.set_editor_property('combine_meshes', True)
    data.set_editor_property('auto_generate_collision', False)
    for k, v in (('remove_degenerates', False), ('generate_lightmap_u_vs', False), ('build_reversed_index_buffer', False)):
        try:
            data.set_editor_property(k, v)
        except Exception as e:  # noqa: BLE001
            log('hide import property', k, e)
    task = unreal.AssetImportTask()
    task.filename = str(FBX / f'{name}.fbx')
    task.destination_path = DEST
    task.destination_name = name
    task.automated = True
    task.replace_existing = True
    task.replace_existing_settings = True
    task.save = True
    task.options = options
    tools.import_asset_tasks([task])
    sm = unreal.load_asset(f'{DEST}/{name}')
    if not isinstance(sm, unreal.StaticMesh):
        raise RuntimeError(f'{name}: no static mesh')
    b = sm.get_bounds()
    log(name, 'z %.0f..%.0f x %.0f..%.0f' % (b.origin.z - b.box_extent.z, b.origin.z + b.box_extent.z,
                                            b.origin.x - b.box_extent.x, b.origin.x + b.box_extent.x))


if 'LIVE' in globals():
    assets.make_directory(DEST)
    unreal.SystemLibrary.execute_console_command(None, 'Interchange.FeatureFlags.Import.FBX 0')
    parent = master()
    skeleton = unreal.load_asset(SKELETON)
    for item in [x for x in os.environ.get('ONLY', '').split(',') if x] or ITEMS:
        mi = instance(item, parent)
        for s in os.environ.get('SEX', 'FM'):
            import_hide(item, s)
            if not os.environ.get('HIDE_ONLY'):
                import_mesh(item, s, skeleton, mi)
    log('done')
