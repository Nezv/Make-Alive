"""S127 / 8B: the smoother survivor skin. M_SurvivorSkin_Smooth (one master) + MI_SurvivorSkin_Smooth_F / _M.
Smoother than the MetaHuman skin: no micro-skin detail, a flattened baked normal, one subsurface shading model.
Overlays only: Dirt 0..1 and Blood 0..1 (scalar parameters), blotchy masks from a tiling noise texture.
Run in the live editor: python tools/unreal/live.py run tools/P258_Clothes_WaveThree/characters/mutable/build_skin.py"""
import unreal

MEL = unreal.MaterialEditingLibrary
DIR = "/Game/Authored/Characters/Mutable"
HERO = "/Game/Characters/Hero/MetaHumans/"
NOISE = "/Game/Authored/Characters/Mutable/T_Survivor_Noise"
MP = unreal.MaterialProperty


def build_master():
    path = DIR + "/M_SurvivorSkin_Smooth"
    if unreal.EditorAssetLibrary.does_asset_exist(path):  # rebuilt in place: deleting a referenced asset opens a modal dialog
        m = unreal.load_asset(path)
        MEL.delete_all_material_expressions(m)
    else:
        m = unreal.AssetToolsHelpers.get_asset_tools().create_asset("M_SurvivorSkin_Smooth", DIR, unreal.Material, unreal.MaterialFactoryNew())
    m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_DEFAULT_LIT)  # MetaHuman's baked scatter is a mask for a subsurface PROFILE: as a Subsurface colour it blasts the skin white
    x = [-1400]
    def node(cls, px, py):
        return MEL.create_material_expression(m, cls, px, py)
    def tex(name, y, normal=False):
        t = node(unreal.MaterialExpressionTextureSampleParameter2D, -1400, y)
        t.set_editor_property("parameter_name", name)
        if normal:
            t.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL)
            # the default texture must itself be a normal map, or the material does not compile ("Sampler type is Normal, should be Color")
            t.set_editor_property("texture", unreal.load_asset("/Game/Characters/Hero/MetaHumans/MHC_HeroFemale/Body/Baked/T_Body_N"))
        return t
    def scalar(name, value, y, px=-1400):
        s = node(unreal.MaterialExpressionScalarParameter, px, y)
        s.set_editor_property("parameter_name", name); s.set_editor_property("default_value", value)
        return s
    def vec(rgb, y, px=-1000):
        c = node(unreal.MaterialExpressionConstant3Vector, px, y)
        c.set_editor_property("constant", unreal.LinearColor(*rgb, 1.0))
        return c
    def lerp(a, b, alpha, px, py):
        l = node(unreal.MaterialExpressionLinearInterpolate, px, py)
        MEL.connect_material_expressions(a, "", l, "A"); MEL.connect_material_expressions(b, "", l, "B"); MEL.connect_material_expressions(alpha, "", l, "Alpha")
        return l
    def mul(a, b, px, py):
        n = node(unreal.MaterialExpressionMultiply, px, py)
        MEL.connect_material_expressions(a, "", n, "A"); MEL.connect_material_expressions(b, "", n, "B")
        return n

    base = tex("Basecolor Baked", 0)
    tone = node(unreal.MaterialExpressionVectorParameter, -1400, 220)
    tone.set_editor_property("parameter_name", "Basecolor Global Multiply Post-Bake")
    tone.set_editor_property("default_value", unreal.LinearColor(1.0, 1.0, 1.0, 1.0))
    tinted_base = mul(base, tone, -1100, 80)
    normal = tex("Normal Baked", 600, True)
    noise_tex = tex("Overlay Noise", 900)
    noise_tex.set_editor_property("texture", unreal.load_asset(NOISE))
    # smoother: the baked normal is flattened (Normal Flatten 0 = full detail, 1 = flat)
    up = vec((0.0, 0.0, 1.0), 800, -1100)
    flat = lerp(normal, up, scalar("Normal Flatten", 0.45, 700), -800, 600)
    MEL.connect_material_property(flat, "", MP.MP_NORMAL)

    dirt = scalar("Dirt", 0.0, 1000); blood = scalar("Blood", 0.0, 1100)
    # two blotch masks: the noise texture sampled at two different tilings
    uv_d = node(unreal.MaterialExpressionTextureCoordinate, -1400, 1200); uv_d.set_editor_property("u_tiling", 4.0); uv_d.set_editor_property("v_tiling", 4.0)
    uv_b = node(unreal.MaterialExpressionTextureCoordinate, -1400, 1300); uv_b.set_editor_property("u_tiling", 2.3); uv_b.set_editor_property("v_tiling", 2.3)
    shift = node(unreal.MaterialExpressionConstant2Vector, -1400, 1400); shift.set_editor_property("r", 0.37); shift.set_editor_property("g", 0.61)
    uv_b2 = node(unreal.MaterialExpressionAdd, -1200, 1300)
    MEL.connect_material_expressions(uv_b, "", uv_b2, "A"); MEL.connect_material_expressions(shift, "", uv_b2, "B")
    nd = node(unreal.MaterialExpressionTextureSampleParameter2D, -1000, 1200); nd.set_editor_property("parameter_name", "Overlay Noise D"); nd.set_editor_property("texture", unreal.load_asset(NOISE))
    nb = node(unreal.MaterialExpressionTextureSampleParameter2D, -1000, 1350); nb.set_editor_property("parameter_name", "Overlay Noise B"); nb.set_editor_property("texture", unreal.load_asset(NOISE))
    MEL.connect_material_expressions(uv_d, "", nd, "UVs"); MEL.connect_material_expressions(uv_b2, "", nb, "UVs")
    def mask(n, amount, py):
        # saturate(noise + amount * 2 - 1): grows from nothing at 0 to everything at 1, in blotches
        two = node(unreal.MaterialExpressionMultiply, -800, py); MEL.connect_material_expressions(amount, "", two, "A"); two.set_editor_property("const_b", 2.0)
        s = node(unreal.MaterialExpressionAdd, -650, py); MEL.connect_material_expressions(n, "R", s, "A"); MEL.connect_material_expressions(two, "", s, "B")
        o = node(unreal.MaterialExpressionAdd, -500, py); MEL.connect_material_expressions(s, "", o, "A"); o.set_editor_property("const_b", -1.0)
        sat = node(unreal.MaterialExpressionSaturate, -350, py); MEL.connect_material_expressions(o, "", sat, "")
        return sat
    dmask = mask(nd, dirt, 1200); bmask = mask(nb, blood, 1350)

    dirt_col = vec((0.10, 0.075, 0.05), 1500); blood_col = vec((0.28, 0.015, 0.012), 1600)
    d_rgb = lerp(tinted_base, dirt_col, mul(dmask, scalar("Dirt Strength", 0.85, 1450, -800), -200, 1200), -150, 0)
    final = lerp(d_rgb, blood_col, bmask, 50, 0)
    MEL.connect_material_property(final, "", MP.MP_BASE_COLOR)
    # roughness: skin, rougher where dirty, wet where bloody
    rough = lerp(lerp(scalar("Roughness", 0.52, 1700), scalar("Dirt Roughness", 0.9, 1800), dmask, -100, 1700), scalar("Blood Roughness", 0.22, 1900), bmask, 100, 1700)
    MEL.connect_material_property(rough, "", MP.MP_ROUGHNESS)
    MEL.connect_material_property(scalar("Specular", 0.4, 2000), "", MP.MP_SPECULAR)
    MEL.recompile_material(m)
    unreal.EditorAssetLibrary.save_loaded_asset(m)
    return m


def build_instance(name, sex, master):
    path = DIR + "/" + name
    if unreal.EditorAssetLibrary.does_asset_exist(path):
        mi = unreal.load_asset(path)
    else:
        mi = unreal.AssetToolsHelpers.get_asset_tools().create_asset(name, DIR, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    mi.set_editor_property("parent", master)
    src = unreal.load_asset(HERO + "MHC_Hero%s/Body/Materials/MI_Body_Baked" % sex)
    for p in ("Basecolor Baked", "Normal Baked"):
        t = MEL.get_material_instance_texture_parameter_value(src, p)
        MEL.set_material_instance_texture_parameter_value(mi, p, t)
    MEL.update_material_instance(mi)
    unreal.EditorAssetLibrary.save_loaded_asset(mi)
    return mi


if "LIVE" in globals() or __name__ == "__main__":
    unreal.EditorAssetLibrary.make_directory(DIR)
    master = build_master()
    for nm, sx in (("MI_SurvivorSkin_Smooth_F", "Female"), ("MI_SurvivorSkin_Smooth_M", "Male")):
        build_instance(nm, sx, master)
        unreal.log("SKIN built %s" % nm)
