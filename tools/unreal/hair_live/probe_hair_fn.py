"""P156 probe 2: pins of the MetaHuman hair material functions and how M_hair_v4 wires them -> library/gated/S109/_work/hair_fn_probe2.txt"""
import unreal
from pathlib import Path
ROOT = Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())).parent
OUT = ROOT / "library/gated/S109/_work/hair_fn_probe2.txt"
lib = unreal.MaterialEditingLibrary
L = []
def w(s):
    L.append(str(s)); OUT.write_text("\n".join(L), encoding="utf-8")
B = "/Game/Characters/Hero/MetaHumans/Common/Materials/"
def desc(e):
    if e is None: return "None"
    d = type(e).__name__.replace("MaterialExpression", "")
    for a in ("parameter_name", "input_name"):
        try:
            v = str(e.get_editor_property(a))
            if v and v != "None": d += "(%s)" % v
        except Exception: pass
    try:
        f = e.get_editor_property("material_function")
        if f: d += "[%s]" % f.get_name()
    except Exception: pass
    return d
m = unreal.load_asset(B + "M_hair_v4")
exprs = lib.get_material_expressions(m)
for i, e in enumerate(exprs):
    if type(e).__name__ not in ("MaterialExpressionMaterialFunctionCall", "MaterialExpressionHairColor", "MaterialExpressionHairAttributes", "MaterialExpressionSetMaterialAttributes", "MaterialExpressionShadingModel", "MaterialExpressionFeatureLevelSwitch"):
        continue
    w("--- #%d %s" % (i, desc(e)))
    try:
        for a in ("function_inputs", "function_outputs"):
            arr = e.get_editor_property(a)
            names = []
            for x in arr:
                try: names.append(str(x.get_editor_property("input").get_editor_property("input_name") if a == "function_inputs" else x.get_editor_property("output").get_editor_property("output_name")))
                except Exception as err:
                    try: names.append(str(x.get_editor_property("input_name")))
                    except Exception: names.append("?")
            w("   %s: %s" % (a, names))
    except Exception as err:
        w("   pins err %s" % str(err)[:100])
    try:
        srcs = lib.get_inputs_for_material_expression(m, e)
        w("   connected sources: %s" % [desc(s) for s in srcs])
    except Exception as err:
        w("   srcs err %s" % str(err)[:100])
w("DONE")
unreal.log("PROBE2 written")
if "LIVE" not in globals():
    unreal.SystemLibrary.quit_editor()
