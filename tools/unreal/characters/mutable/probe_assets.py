"""S127 M1: the MetaHuman body and the Wave 2 garments as Mutable will see them (skeleton, LODs, sections, materials)."""
import unreal
from pathlib import Path
ROOT = Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())).parent
OUT = ROOT / "library/gated/characters/M1_mutable_foundation/probe_assets.txt"
L = []
H = "/Game/Characters/Hero/MetaHumans/"
paths = [H + "MHC_HeroFemale/Body/SKM_MHC_HeroFemale_BodyMesh", H + "MHC_HeroMale/Body/SKM_MHC_HeroMale_BodyMesh",
         H + "MHC_HeroFemale/Face/SKM_MHC_HeroFemale_FaceMesh"]
for ex in ("SK_polo2", "SK_jeans2", "SK_boots", "SK_jacket_work_j2", "SK_tee2", "SK_hoodie"):
    paths.append("/Game/Dice/Clothes/" + ex)
paths += [a for a in unreal.EditorAssetLibrary.list_assets("/Game/Dice/Male", recursive=True) if "SK_" in a][:12]
for p in paths:
    a = unreal.load_asset(p)
    if not a:
        L.append("MISSING " + p); continue
    L.append("== %s %s" % (a.get_class().get_name(), p))
    if isinstance(a, unreal.SkeletalMesh):
        L.append("  skeleton %s" % a.get_editor_property("skeleton").get_path_name())
        L.append("  materials %s" % [ (m.get_editor_property("material_slot_name"), m.get_editor_property("material_interface").get_path_name() if m.get_editor_property("material_interface") else None) for m in a.get_editor_property("materials")])
        try:
            L.append("  lods %s  morphs %s" % (unreal.SkeletalMeshEditorSubsystem().get_lod_count(a), len(a.get_editor_property("morph_targets"))))
        except Exception as e:
            L.append("  lods err %s" % e)
        try:
            L.append("  bounds %s" % a.get_bounds())
        except Exception: pass
mats = [H + "MHC_HeroFemale/Body/Materials/MI_Body_Baked", H + "MHC_HeroFemale/Face/Materials/MI_Face_Skin_Baked_LOD1", "/Game/Dice/Clothes/MI_polo2", "/Game/Dice/Clothes/M_Cloth"]
for p in mats:
    m = unreal.load_asset(p)
    L.append("== MAT %s %s" % (p, m))
    if m:
        try:
            parent = m.get_editor_property("parent")
            L.append("  parent %s" % (parent.get_path_name() if parent else None))
            L.append("  scalars %s" % [(x.get_editor_property("parameter_info").get_editor_property("name"), x.get_editor_property("parameter_value")) for x in m.get_editor_property("scalar_parameter_values")])
            L.append("  textures %s" % [(x.get_editor_property("parameter_info").get_editor_property("name"), x.get_editor_property("parameter_value").get_path_name() if x.get_editor_property("parameter_value") else None) for x in m.get_editor_property("texture_parameter_values")])
            L.append("  vectors %s" % [(x.get_editor_property("parameter_info").get_editor_property("name"), x.get_editor_property("parameter_value")) for x in m.get_editor_property("vector_parameter_values")])
        except Exception as e:
            L.append("  err %s" % e)
OUT.write_text("\n".join(L), encoding="utf-8")
unreal.log("PROBE written")
