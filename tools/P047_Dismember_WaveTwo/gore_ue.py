"""P047 W2: the gore assets into /Game/Authored/Characters/SlowWalker/Gore (Zombie.md, "Dismemberment & Gore").

Run as a commandlet through the Unreal slot (not live.py):
  python tools/night/turn.py --ue -- "<UE>/Engine/Binaries/Win64/UnrealEditor-Cmd.exe" unreal/MakeAlive.uproject
      -run=pythonscript -script=tools/P047_Dismember_WaveTwo/gore_ue.py -nullrhi -unattended -nosplash -nosound -stdout
Input: work/gated/dismember/bake (bake_gore.py). Makes:
  SK_GorePiece_* / SK_GoreStump_*  skeletal meshes on SK_SlowWalker's skeleton and physics asset
  SM_GoreChunk_0..2, SM_GoreDrop    static debris (no collision; drawn as instances by UMADismemberFxSubsystem)
  M_GoreFlesh                       vertex-colour flesh (caps, chunks, drops)
  M_WalkerCut, M_BootsCut           copies of M_Walker / M_Boots that discard the bind pose beyond each active cut
"""
import unreal as u
from pathlib import Path

ROOT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).parent
SRC = ROOT / 'work/gated/dismember/bake'
WALKER = '/Game/Authored/Characters/SlowWalker'
DEST = WALKER + '/Gore'
lib = u.EditorAssetLibrary
tools = u.AssetToolsHelpers.get_asset_tools()
m = u.MaterialEditingLibrary
MP = u.MaterialProperty
CUTS = 5


def log(s):
    u.log('GORE ' + s)


def node(mat, cls, x, y, **props):
    e = m.create_material_expression(mat, cls, x, y)
    for k, v in props.items():
        e.set_editor_property(k, v)
    return e


def connect(a, out, b, ins):
    for name in ins:
        if m.connect_material_expressions(a, out, b, name):
            return
    raise RuntimeError('cannot connect %s.%s -> %s %s' % (a.get_name(), out, b.get_name(), ins))


def fresh_material(name):
    path = DEST + '/' + name
    if lib.does_asset_exist(path):
        mat = u.load_asset(path)
        m.delete_all_material_expressions(mat)
        return mat
    return tools.create_asset(name, DEST, u.Material, u.MaterialFactoryNew())


def flesh_material():
    mat = fresh_material('M_GoreFlesh')
    mat.set_editor_property('two_sided', True)
    for flag in ('used_with_skeletal_mesh', 'used_with_instanced_static_meshes', 'used_with_static_lighting'):
        try:
            mat.set_editor_property(flag, True)
        except Exception:
            pass
    vc = node(mat, u.MaterialExpressionVertexColor, -600, 0)
    k = node(mat, u.MaterialExpressionMultiply, -350, 0)
    k.set_editor_property('const_b', 1.0)
    connect(vc, '', k, ['A'])
    m.connect_material_property(k, '', MP.MP_BASE_COLOR)
    r = node(mat, u.MaterialExpressionConstant, -350, 200, r=0.32)
    m.connect_material_property(r, '', MP.MP_ROUGHNESS)
    s = node(mat, u.MaterialExpressionConstant, -350, 300, r=0.6)
    m.connect_material_property(s, '', MP.MP_SPECULAR)
    m.recompile_material(mat)
    lib.save_loaded_asset(mat, False)
    log('material M_GoreFlesh')
    return mat


def cut_code():
    """HLSL for the Custom node: 0 = discard, 1 = keep, 1..2 = keep near a cut (the bloody rim)."""
    lines = ['float keep = 1.0;', 'float edge = 0.0;', 'float3 pa, ba; float h;']
    for i in range(CUTS):
        A, B, C, D = ('Cut%d%s' % (i, s) for s in 'ABCD')
        lines.append(f'''if ({D}.w > 0.5)
{{
	float3 a = {A}.xyz, b = {B}.xyz, c = {C}.xyz, d = {D}.xyz;
	float3 n = normalize(b - a);
	float3 q = P - a;
	float3 u0 = normalize(abs(n.z) < 0.9 ? cross(n, float3(0, 0, 1)) : cross(n, float3(1, 0, 0)));
	float3 v0 = cross(n, u0);
	float ang = atan2(dot(q, v0), dot(q, u0));
	float j = Jag * (0.55 * sin(ang * 7.0 + {i * 1.7:.2f}) + 0.3 * sin(ang * 13.0 + 2.1) + 0.15 * sin(ang * 23.0 + 0.7) + 0.2 * sin(dot(P, float3(0.9, 1.3, 0.7))));
	float s = dot(q, n) - j;
	pa = P - a; ba = b - a; h = saturate(dot(pa, ba) / max(dot(ba, ba), 1e-3)); float d1 = length(pa - ba * h) - {A}.w;
	pa = P - b; ba = c - b; h = saturate(dot(pa, ba) / max(dot(ba, ba), 1e-3)); float d2 = length(pa - ba * h) - {B}.w;
	pa = P - c; ba = d - c; h = saturate(dot(pa, ba) / max(dot(ba, ba), 1e-3)); float d3 = length(pa - ba * h) - {C}.w;
	float dc = min(d1, min(d2, d3));
	if (dc < 0.0 && s > 0.0) keep = 0.0;
	if (dc < 3.0) edge = max(edge, 1.0 - saturate(abs(s) / 3.5));
}}''')
    lines.append('return keep > 0.5 ? 1.0 + edge : 0.0;')
    return '\n'.join(lines)


def cut_material(source_name, cut_name):
    src = WALKER + '/' + source_name
    dst = DEST + '/' + cut_name
    if lib.does_asset_exist(dst):
        lib.delete_asset(dst)
    mat = lib.duplicate_asset(src, dst)
    assert mat, dst
    mat.set_editor_property('blend_mode', u.BlendMode.BLEND_MASKED)
    mat.set_editor_property('two_sided', True)
    mat.set_editor_property('used_with_skeletal_mesh', True)
    mat.set_editor_property('opacity_mask_clip_value', 0.5)

    base = m.get_material_property_input_node(mat, MP.MP_BASE_COLOR)
    base_out = m.get_material_property_input_node_output_name(mat, MP.MP_BASE_COLOR) if base else ''

    pos = node(mat, u.MaterialExpressionPreSkinnedPosition, -1500, 600)
    interp = node(mat, u.MaterialExpressionVertexInterpolator, -1300, 600)
    connect(pos, '', interp, ['', 'Input', 'VS'])

    custom = node(mat, u.MaterialExpressionCustom, -700, 600)
    custom.set_editor_property('output_type', u.CustomMaterialOutputType.CMOT_FLOAT1)
    custom.set_editor_property('description', 'P047 cut')
    names = ['P'] + ['Cut%d%s' % (i, s) for i in range(CUTS) for s in 'ABCD'] + ['Jag']
    inputs = []
    for n in names:
        ci = u.CustomInput()
        ci.set_editor_property('input_name', n)
        inputs.append(ci)
    custom.set_editor_property('inputs', inputs)
    custom.set_editor_property('code', cut_code())
    connect(interp, 'PS', custom, ['P'])
    for k, n in enumerate(names[1:-1]):
        p = node(mat, u.MaterialExpressionVectorParameter, -1100, 800 + k * 60, parameter_name=n,
                 default_value=u.LinearColor(0, 0, 0, 0))
        p.set_editor_property('group', 'Cut')
        connect(p, 'RGBA', custom, [n])
    jag = node(mat, u.MaterialExpressionScalarParameter, -1100, 800 + 21 * 60, parameter_name='CutJag', default_value=1.6)
    jag.set_editor_property('group', 'Cut')
    connect(jag, '', custom, ['Jag'])
    m.connect_material_property(custom, '', MP.MP_OPACITY_MASK)

    # The rim darkens to blood; the inside (back faces) is dark flesh.
    sub = node(mat, u.MaterialExpressionSubtract, -450, 420)
    sub.set_editor_property('const_b', 1.0)
    connect(custom, '', sub, ['A'])
    sat = node(mat, u.MaterialExpressionSaturate, -300, 420)
    connect(sub, '', sat, ['', 'Input'])
    amount = node(mat, u.MaterialExpressionMultiply, -180, 420)
    amount.set_editor_property('const_b', 0.92)
    connect(sat, '', amount, ['A'])
    blood = node(mat, u.MaterialExpressionConstant3Vector, -450, 300, constant=u.LinearColor(0.035, 0.003, 0.002, 1))
    lerp1 = node(mat, u.MaterialExpressionLinearInterpolate, -60, 250)
    if base:
        connect(base, base_out, lerp1, ['A'])
    connect(blood, '', lerp1, ['B'])
    connect(amount, '', lerp1, ['Alpha'])
    sign = node(mat, u.MaterialExpressionTwoSidedSign, -450, 520)
    neg = node(mat, u.MaterialExpressionMultiply, -300, 520)
    neg.set_editor_property('const_b', -1.0)
    connect(sign, '', neg, ['A'])
    back = node(mat, u.MaterialExpressionSaturate, -180, 520)
    connect(neg, '', back, ['', 'Input'])
    flesh = node(mat, u.MaterialExpressionConstant3Vector, -180, 620, constant=u.LinearColor(0.11, 0.008, 0.006, 1))
    lerp2 = node(mat, u.MaterialExpressionLinearInterpolate, 80, 300)
    connect(lerp1, '', lerp2, ['A'])
    connect(flesh, '', lerp2, ['B'])
    connect(back, '', lerp2, ['Alpha'])
    m.connect_material_property(lerp2, '', MP.MP_BASE_COLOR)

    m.recompile_material(mat)
    lib.save_loaded_asset(mat, False)
    log('material %s from %s (base node %s.%s)' % (cut_name, source_name, base.get_name() if base else None, base_out))
    return mat


def fbx_options(skeletal, skeleton=None, physics=None):
    o = u.FbxImportUI()
    o.set_editor_property('automated_import_should_detect_type', False)
    o.import_mesh = True
    o.import_as_skeletal = skeletal
    o.import_materials = False
    o.import_textures = False
    o.import_animations = False
    o.mesh_type_to_import = u.FBXImportType.FBXIT_SKELETAL_MESH if skeletal else u.FBXImportType.FBXIT_STATIC_MESH
    if skeletal:
        o.skeleton = skeleton
        o.create_physics_asset = False
        o.physics_asset = physics
        d = o.skeletal_mesh_import_data
        d.set_editor_property('normal_import_method', u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS)
        d.set_editor_property('vertex_color_import_option', u.VertexColorImportOption.REPLACE)
        d.set_editor_property('import_morph_targets', False)
    else:
        d = o.static_mesh_import_data
        d.set_editor_property('combine_meshes', True)
        d.set_editor_property('auto_generate_collision', False)
        d.set_editor_property('vertex_color_import_option', u.VertexColorImportOption.REPLACE)
        d.set_editor_property('normal_import_method', u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS)
    return o


def fetch(name, opts):
    task = u.AssetImportTask()
    task.filename = str(SRC / (name + '.fbx'))
    task.destination_path = DEST
    task.destination_name = name
    task.automated = True
    task.replace_existing = True
    task.replace_existing_settings = True
    task.save = False
    task.options = opts
    tools.import_asset_tasks([task])
    got = u.load_asset(DEST + '/' + name)
    assert got, name
    return got


def assign(mesh, walker, boots, flesh, skeletal):
    key = 'materials' if skeletal else 'static_materials'
    slots = list(mesh.get_editor_property(key))
    names = []
    for s in slots:
        slot = str(s.get_editor_property('material_slot_name'))
        names.append(slot)
        mat = flesh if 'Gore' in slot or not skeletal else boots if 'Workwear' in slot else walker
        s.set_editor_property('material_interface', mat)
    mesh.set_editor_property(key, slots)
    return names


def run():
    lib.make_directory(DEST)
    walker = u.load_asset(WALKER + '/M_Walker')
    boots = u.load_asset(WALKER + '/M_Boots')
    body = u.load_asset(WALKER + '/SK_SlowWalker')
    sk = body.get_editor_property('skeleton')
    physics = body.get_editor_property('physics_asset')
    assert walker and boots and sk and physics
    log('body physics %s' % physics.get_path_name())

    flesh = flesh_material()
    cut_material('M_Walker', 'M_WalkerCut')
    cut_material('M_Boots', 'M_BootsCut')

    for kind in ('Piece', 'Stump'):
        for cut in ('ArmL', 'ArmR', 'LegL', 'LegR', 'Neck'):
            name = 'SK_Gore%s_%s' % (kind, cut)
            mesh = fetch(name, fbx_options(True, sk, physics))
            slots = assign(mesh, walker, boots, flesh, True)
            mesh.set_editor_property('physics_asset', physics)
            assert mesh.get_editor_property('skeleton') == sk, name
            lib.save_loaded_asset(mesh, False)
            log('%s slots=%s bounds=%s' % (name, slots, mesh.get_bounds().box_extent))
    for name in ('SM_GoreChunk_0', 'SM_GoreChunk_1', 'SM_GoreChunk_2', 'SM_GoreDrop'):
        mesh = fetch(name, fbx_options(False))
        assign(mesh, walker, boots, flesh, False)
        try:
            mesh.set_editor_property('body_setup', None)
        except Exception:
            pass
        lib.save_loaded_asset(mesh, False)
        log('%s bounds=%s' % (name, mesh.get_bounds().box_extent))
    # The body's physics asset must not have been touched by the imports.
    log('body physics after %s' % body.get_editor_property('physics_asset').get_path_name())
    lib.save_directory(DEST, only_if_is_dirty=False, recursive=True)
    log('IMPORT COMPLETE')


flag = 'Interchange.FeatureFlags.Import.FBX'
initial = u.SystemLibrary.get_console_variable_int_value(flag)
u.SystemLibrary.execute_console_command(None, flag + ' 0')
try:
    run()
finally:
    u.SystemLibrary.execute_console_command(None, flag + ' ' + str(initial))
