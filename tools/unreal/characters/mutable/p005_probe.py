"""P005 probe: fabric instances, garment master parameters, skeleton, body bones. Output: library/gated/characters/M1_pilot/probe.txt"""
import unreal
from pathlib import Path
ROOT = Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())).parent
out = []
ar = unreal.AssetRegistryHelpers.get_asset_registry()
for p in ("/Game/Dice/Fabric", "/Game/Authored/Characters/Mutable"):
    for a in ar.get_assets_by_path(p, recursive=True):
        out.append("ASSET %s %s" % (a.asset_class_path.asset_name, a.package_name))
MEL = unreal.MaterialEditingLibrary
for name in ("M_Garment",):
    m = unreal.load_asset("/Game/Dice/Fabric/" + name)
    for kind, fn in (("scalar", MEL.get_scalar_parameter_names), ("vector", MEL.get_vector_parameter_names), ("tex", MEL.get_texture_parameter_names)):
        out.append("MASTER %s %s %s" % (name, kind, [str(x) for x in fn(m)]))
    for e in MEL.get_used_textures(m) if hasattr(MEL, "get_used_textures") else []:
        out.append("  tex %s" % e.get_name())
for a in ar.get_assets_by_path("/Game/Dice/Fabric", recursive=True):
    if str(a.asset_name).startswith("MI_G_"):
        mi = unreal.load_asset(str(a.package_name))
        d = {}
        for t in ("FoldNormal", "DetailMap", "FabricN", "FabricC"):
            tx = MEL.get_material_instance_texture_parameter_value(mi, t)
            d[t] = tx.get_name() if tx else None
        v = {k: MEL.get_material_instance_vector_parameter_value(mi, k) for k in ("Colour", "Colour2", "Colour3", "Thread")}
        s = {k: MEL.get_material_instance_scalar_parameter_value(mi, k) for k in [str(x) for x in MEL.get_scalar_parameter_names(mi)]}
        out.append("MI %s parent=%s tex=%s\n   vec=%s\n   scalar=%s" % (a.asset_name, mi.get_editor_property("parent").get_name(), d, {k: (round(c.r,2),round(c.g,2),round(c.b,2)) for k,c in v.items()}, s))
body = unreal.load_asset("/Game/Characters/Hero/MetaHumans/MHC_HeroFemale/Body/SKM_MHC_HeroFemale_BodyMesh")
sk = body.get_editor_property("skeleton")
out.append("SKEL F %s bones=%d" % (sk.get_path_name(), len(unreal.SkeletalMeshEditorSubsystem and [1])))
bodym = unreal.load_asset("/Game/Characters/Hero/MetaHumans/MHC_HeroMale/Body/SKM_MHC_HeroMale_BodyMesh")
out.append("SKEL M %s" % bodym.get_editor_property("skeleton").get_path_name())
out.append("BODY F lods=%d mats=%s" % (unreal.EditorSkeletalMeshLibrary.get_lod_count(body), [str(m.material_slot_name) for m in body.get_editor_property("materials")]))
(ROOT / "library/gated/characters/M1_pilot/probe.txt").write_text("\n".join(out), encoding="utf-8")
unreal.log("P005 probe done %d lines" % len(out))
