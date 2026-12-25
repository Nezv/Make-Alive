"""In HairLab's editor: the two game heads and bodies as FBX for Blender, and the numbers of the stock grooms we have (for thread B)."""
import os
import unreal

OUT = os.environ["OUT"]
HERO = "/Game/Characters/Hero/MetaHumans/"
for sex, name in (("F", "MHC_HeroFemale"), ("M", "MHC_HeroMale")):
    for part, folder in (("head", "Face"), ("body", "Body")):
        mesh = unreal.load_asset(f"{HERO}{name}/{folder}/SKM_{name}_{folder}Mesh")
        task = unreal.AssetExportTask()
        task.object, task.filename = mesh, f"{OUT}/{part}_{sex}.fbx"
        task.automated, task.replace_identical, task.prompt = True, True, False
        task.exporter = unreal.SkeletalMeshExporterFBX()
        opt = unreal.FbxExportOption()
        opt.level_of_detail, opt.collision, opt.export_morph_targets = False, False, False
        task.options = opt
        print("EXPORT", part, sex, unreal.Exporter.run_asset_export_task(task), mesh.get_name())
found = unreal.AssetRegistryHelpers.get_asset_registry().get_assets_by_class(unreal.TopLevelAssetPath("/Script/HairStrandsCore", "GroomAsset"))
for a in found:
    g = a.get_asset()
    for i, info in enumerate(g.get_editor_property("hair_groups_info")):
        r = g.get_editor_property("hair_groups_rendering")[i].get_editor_property("geometry_settings")
        lods = g.get_editor_property("hair_groups_lod")[i].get_editor_property("lods")
        print("GROOM", g.get_name(), i, {k: info.get_editor_property(k) for k in ("num_curves", "num_guides", "num_curve_vertices", "num_guide_vertices", "max_curve_length")},
              {k: round(r.get_editor_property(k), 4) for k in ("hair_width", "hair_root_scale", "hair_tip_scale")}, "override", r.get_editor_property("hair_width_override"))
        print("   LODS", [(str(l.get_editor_property("geometry_type")).split(".")[-1][:8], round(l.get_editor_property("curve_decimation"), 3), round(l.get_editor_property("vertex_decimation"), 3),
                            round(l.get_editor_property("thickness_scale"), 2), round(l.get_editor_property("screen_size"), 3)) for l in lods], g.get_editor_property("lod_mode"))
if os.environ.get("BIND"):       # the stock styles on our heads, the measure of quality: "F:Hair_L_Straight,M:Hair_S_Casual"
    # the head each style was made on, as its shipped binding says
    heads = {n: unreal.load_asset(f"/Game/Epic/SKM_Groom_Head_Legacy0{n}") for n in (1, 2)}
    for pair in os.environ["BIND"].split(","):
        sex, style = pair.split(":")
        who = {"F": "MHC_HeroFemale", "M": "MHC_HeroMale"}[sex]
        made_on = heads[1 if style in ("Hair_L_Straight", "Hair_M_BobCurly") else 2]
        path = f"/Game/Epic/{style}_{sex}_Binding"
        if unreal.EditorAssetLibrary.does_asset_exist(path):
            unreal.EditorAssetLibrary.delete_asset(path)
        b = unreal.GroomLibrary.create_new_groom_binding_asset_with_path(path, unreal.load_asset(f"/Game/Epic/{style}"), unreal.load_asset(f"{HERO}{who}/Face/SKM_{who}_FaceMesh"), 100, made_on, 0)
        unreal.EditorAssetLibrary.save_loaded_asset(b, False)
        print("BOUND", style, sex, b)
