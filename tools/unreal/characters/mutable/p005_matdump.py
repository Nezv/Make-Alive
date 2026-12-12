import unreal
from pathlib import Path
ROOT = Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())).parent
MEL = unreal.MaterialEditingLibrary
MP = unreal.MaterialProperty
out = []
def desc(e):
    c = e.get_class().get_name().replace("MaterialExpression", "")
    extra = ""
    for p in ("parameter_name", "coordinate_index", "u_tiling", "v_tiling", "const_b", "constant", "default_value"):
        try:
            extra += " %s=%s" % (p, e.get_editor_property(p))
        except Exception:
            pass
    return c + extra
def walk(m, e, depth, seen):
    if e is None:
        return
    out.append("  " * depth + desc(e) + (" (seen)" if id(e) in seen else ""))
    if id(e) in seen or depth > 14:
        return
    seen.add(id(e))
    for inp in MEL.get_inputs_for_material_expression(m, e):
        walk(m, inp, depth + 1, seen)
for path in ("/Game/Authored/Characters/Mutable/M_SurvivorGarment",):
    m = unreal.load_asset(path)
    out.append("MATERIAL %s blend=%s shading=%s two_sided=%s" % (path, m.get_editor_property("blend_mode"), m.get_editor_property("shading_model"), m.get_editor_property("two_sided")))
    for prop in (MP.MP_BASE_COLOR, MP.MP_NORMAL, MP.MP_ROUGHNESS, MP.MP_OPACITY_MASK, MP.MP_AMBIENT_OCCLUSION):
        n = MEL.get_material_property_input_node(m, prop)
        out.append("== %s" % prop)
        walk(m, n, 1, set())
(ROOT / "library/gated/characters/M1_pilot/matdump.txt").write_text("\n".join(out), encoding="utf-8")
unreal.log("P005 matdump %d" % len(out))
