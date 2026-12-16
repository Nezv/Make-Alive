"""S127: M_SurvivorGarment = Wave 2's M_Garment (copied, never edited) + Dirt / Blood / TearMask overlays, and MI_Pilot_Cloth (the one material
every pilot garment shares, so Mutable can merge their sections: 1 draw call for all the clothes).
Run in the live editor: python tools/unreal/live.py run tools/P258_Clothes_WaveThree/characters/mutable/build_garment_mat.py"""
import unreal

MEL = unreal.MaterialEditingLibrary
MP = unreal.MaterialProperty
DIR = "/Game/Authored/Characters/Mutable"
NOISE = "/Game/Authored/Characters/Mutable/T_Survivor_Noise"


def build_master():
    path = DIR + "/M_SurvivorGarment"
    if unreal.EditorAssetLibrary.does_asset_exist(path):
        # deleting a referenced asset opens a modal dialog: the instance is parked on the Dice master first
        mi = unreal.load_asset(DIR + "/MI_Pilot_Cloth")
        if mi:
            mi.set_editor_property("parent", unreal.load_asset("/Game/Dice/Fabric/M_Garment")); unreal.EditorAssetLibrary.save_loaded_asset(mi)
        unreal.EditorAssetLibrary.delete_asset(path)
    unreal.EditorAssetLibrary.duplicate_asset("/Game/Dice/Fabric/M_Garment", path)
    m = unreal.load_asset(path)
    def node(cls, x, y):
        return MEL.create_material_expression(m, cls, x, y)
    def scalar(name, v, y):
        s = node(unreal.MaterialExpressionScalarParameter, -1800, y)
        s.set_editor_property("parameter_name", name); s.set_editor_property("default_value", v)
        return s
    def lerp(a, a_out, b, alpha, x, y):
        l = node(unreal.MaterialExpressionLinearInterpolate, x, y)
        MEL.connect_material_expressions(a, a_out, l, "A"); MEL.connect_material_expressions(b, "", l, "B"); MEL.connect_material_expressions(alpha, "", l, "Alpha")
        return l
    base = MEL.get_material_property_input_node(m, MP.MP_BASE_COLOR)
    base_out = MEL.get_material_property_input_node_output_name(m, MP.MP_BASE_COLOR)
    rough = MEL.get_material_property_input_node(m, MP.MP_ROUGHNESS)
    rough_out = MEL.get_material_property_input_node_output_name(m, MP.MP_ROUGHNESS)
    dirt, blood, tear = scalar("Dirt", 0.0, 2000), scalar("Blood", 0.0, 2100), scalar("TearMask", 0.0, 2200)
    uv = node(unreal.MaterialExpressionTextureCoordinate, -1800, 2400); uv.set_editor_property("u_tiling", 2.5); uv.set_editor_property("v_tiling", 2.5)
    noise = node(unreal.MaterialExpressionTextureSampleParameter2D, -1500, 2400)
    noise.set_editor_property("parameter_name", "Overlay Noise"); noise.set_editor_property("texture", unreal.load_asset(NOISE))
    MEL.connect_material_expressions(uv, "", noise, "UVs")
    def grow(amount, y):  # saturate(noise + 2 * amount - 1): nothing at 0, everything at 1, in blotches
        two = node(unreal.MaterialExpressionMultiply, -1200, y); MEL.connect_material_expressions(amount, "", two, "A"); two.set_editor_property("const_b", 2.0)
        s = node(unreal.MaterialExpressionAdd, -1050, y); MEL.connect_material_expressions(noise, "R", s, "A"); MEL.connect_material_expressions(two, "", s, "B")
        o = node(unreal.MaterialExpressionAdd, -900, y); MEL.connect_material_expressions(s, "", o, "A"); o.set_editor_property("const_b", -1.0)
        sat = node(unreal.MaterialExpressionSaturate, -750, y); MEL.connect_material_expressions(o, "", sat, "")
        return sat
    dm, bm = grow(dirt, 2000), grow(blood, 2100)
    dcol = node(unreal.MaterialExpressionConstant3Vector, -900, 2500); dcol.set_editor_property("constant", unreal.LinearColor(0.08, 0.06, 0.045, 1))
    bcol = node(unreal.MaterialExpressionConstant3Vector, -900, 2600); bcol.set_editor_property("constant", unreal.LinearColor(0.22, 0.012, 0.01, 1))
    unreal.log("GARMENTMAT base=%s out='%s' rough=%s out='%s'" % (base.get_class().get_name() if base else None, base_out, rough.get_class().get_name() if rough else None, rough_out))
    c1 = lerp(base, base_out, dcol, dm, -500, 0)
    c2 = lerp(c1, "", bcol, bm, -300, 0)
    MEL.connect_material_property(c2, "", MP.MP_BASE_COLOR)
    r1 = lerp(rough, rough_out, scalar("Blood Roughness", 0.25, 2700), bm, -300, 300)
    MEL.connect_material_property(r1, "", MP.MP_ROUGHNESS)
    # tears: holes where the noise is under the TearMask strength (masked, two sided)
    m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_MASKED)
    m.set_editor_property("two_sided", True)
    # OpacityMaskClipValue is 0.3333: the gate sits at noise + 0.35 with no tear (nothing clipped), and drops by 1.05 per unit of TearMask
    tear_k = node(unreal.MaterialExpressionMultiply, -750, 2850)
    MEL.connect_material_expressions(tear, "", tear_k, "A"); tear_k.set_editor_property("const_b", 1.05)
    step = node(unreal.MaterialExpressionSubtract, -600, 2800)
    MEL.connect_material_expressions(noise, "R", step, "A"); MEL.connect_material_expressions(tear_k, "", step, "B")
    gate = node(unreal.MaterialExpressionAdd, -450, 2800)
    MEL.connect_material_expressions(step, "", gate, "A"); gate.set_editor_property("const_b", 0.35)
    MEL.connect_material_property(gate, "", MP.MP_OPACITY_MASK)
    MEL.recompile_material(m)
    unreal.EditorAssetLibrary.save_loaded_asset(m)
    return m


def build_instance(name, textures_from):
    path = DIR + "/" + name
    if unreal.EditorAssetLibrary.does_asset_exist(path):  # in place: deleting a referenced asset opens a modal dialog
        mi = unreal.load_asset(path)
    else:
        mi = unreal.AssetToolsHelpers.get_asset_tools().create_asset(name, DIR, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    mi.set_editor_property("parent", unreal.load_asset(DIR + "/M_SurvivorGarment"))
    if textures_from:
        src = unreal.load_asset(textures_from)
        for t in ("FoldNormal", "DetailMap", "FabricN", "FabricC"):
            MEL.set_material_instance_texture_parameter_value(mi, t, MEL.get_material_instance_texture_parameter_value(src, t))
    # Mutable only feeds textures the instance itself overrides, so the tear mask's noise is set explicitly too
    MEL.set_material_instance_texture_parameter_value(mi, "Overlay Noise", unreal.load_asset(NOISE))
    # neutral defaults (the game's dye palette sets these at runtime; blacks, greys, off-whites, browns only)
    for k, c in (("Colour", (0.36, 0.33, 0.29)), ("Colour2", (0.30, 0.28, 0.25)), ("Colour3", (0.42, 0.39, 0.34)), ("Thread", (0.26, 0.24, 0.21))):
        MEL.set_material_instance_vector_parameter_value(mi, k, unreal.LinearColor(c[0], c[1], c[2], 1.0))
    MEL.update_material_instance(mi)
    unreal.EditorAssetLibrary.save_loaded_asset(mi)


if "LIVE" in globals():
    unreal.EditorAssetLibrary.make_directory(DIR)
    build_master()
    build_instance("MI_Pilot_Cloth", "/Game/Dice/Clothes/MI_polo2")
    unreal.log("GARMENTMAT built")
