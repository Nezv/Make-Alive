import unreal
from pathlib import Path
ROOT = Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())).parent
MEL = unreal.MaterialEditingLibrary
m = unreal.load_asset("/Game/Authored/Characters/Mutable/M_SurvivorGarment")
out = []
for prop in (unreal.MaterialProperty.MP_BASE_COLOR, unreal.MaterialProperty.MP_NORMAL):
    seen = set()
    def walk(e):
        if e is None or id(e) in seen: return
        seen.add(id(e))
        if e.get_class().get_name().endswith("Custom"):
            out.append("CUSTOM code=\n" + e.get_editor_property("code"))
            out.append("inputs=%s" % [str(i.get_editor_property("input_name")) for i in e.get_editor_property("inputs")])
        for i in MEL.get_inputs_for_material_expression(m, e): walk(i)
    walk(MEL.get_material_property_input_node(m, prop))
(ROOT / "library/gated/characters/M1_pilot/matdump2.txt").write_text("\n".join(out), encoding="utf-8")
