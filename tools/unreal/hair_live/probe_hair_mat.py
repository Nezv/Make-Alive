"""P156 probe: dumps MetaHuman hair material + functions (params, expressions, pins) to library/gated/S109/_work/hair_mat_probe.txt"""
import unreal
from pathlib import Path
ROOT = Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())).parent
OUT = ROOT / "library/gated/S109/_work/hair_fn_probe.txt"
OUT.parent.mkdir(parents=True, exist_ok=True)
lib = unreal.MaterialEditingLibrary
L = []
def w(s): L.append(str(s))
B = "/Game/Characters/Hero/MetaHumans/Common/Materials/"
def dump_mat(path):
    m = unreal.load_asset(path)
    w("=== %s (%s)" % (path, type(m).__name__))
    if isinstance(m, unreal.Material):
        for p in ("shading_model","blend_mode","two_sided","used_with_hair_strands","used_with_skeletal_mesh","used_with_morph_targets","opacity_mask_clip_value","dithered_lod_transition","material_domain","use_material_attributes","allow_negative_emissive_color","tangent_space_normal"):
            try: w("  %s = %s" % (p, m.get_editor_property(p)))
            except Exception as e: w("  %s ? %s" % (p, str(e)[:60]))
        try:
            exprs = unreal.MaterialEditingLibrary.get_material_expressions(m) if hasattr(lib, "get_material_expressions") else None
        except Exception as e:
            exprs = None; w("  exprs err %s" % e)
        if exprs is None:
            try: exprs = m.get_editor_property("expressions")
            except Exception as e: w("  expressions err %s" % str(e)[:80]); exprs = []
        w("  n expressions %d" % len(exprs))
        for e in exprs:
            d = type(e).__name__
            extra = ""
            for a in ("parameter_name","group","default_value","description","code","output_type"):
                try:
                    v = e.get_editor_property(a)
                    if v not in ("", None): extra += " %s=%s" % (a, str(v)[:400].replace("\n"," | "))
                except Exception: pass
            try:
                fn = e.get_editor_property("material_function")
                if fn: extra += " fn=%s" % fn.get_path_name()
            except Exception: pass
            try:
                t = e.get_editor_property("texture")
                if t: extra += " tex=%s" % t.get_path_name()
            except Exception: pass
            w("  - %s%s" % (d, extra))
        for name in ("scalar","vector","texture","static_switch"):
            try:
                names = getattr(lib, "get_%s_parameter_names" % name)(m)
                w("  %s params: %s" % (name, [str(n) for n in names]))
            except Exception as e:
                w("  %s params err %s" % (name, str(e)[:60]))
    elif isinstance(m, unreal.MaterialInstanceConstant):
        w("  parent %s" % m.get_editor_property("parent").get_path_name())
        for s in m.get_editor_property("scalar_parameter_values"):
            w("  scalar %s = %s" % (s.parameter_info.name, s.parameter_value))
        for s in m.get_editor_property("vector_parameter_values"):
            w("  vector %s = %s" % (s.parameter_info.name, s.parameter_value))
        for s in m.get_editor_property("texture_parameter_values"):
            w("  tex %s = %s" % (s.parameter_info.name, s.parameter_value.get_path_name() if s.parameter_value else None))
        for s in m.get_editor_property("static_parameters").static_switch_parameters if hasattr(m.get_editor_property("static_parameters"), "static_switch_parameters") else []:
            w("  switch %s = %s" % (s.parameter_info.name, s.value))
    elif isinstance(m, unreal.MaterialFunction):
        try:
            exprs = m.get_editor_property("function_expressions")
        except Exception as e:
            exprs = []; w("  fe err %s" % str(e)[:80])
        w("  n expressions %d" % len(exprs))
        for e in exprs:
            d = type(e).__name__
            extra = ""
            for a in ("input_name","output_name","parameter_name","default_value","description","code","preview_value","input_type","sort_priority","material_function"):
                try:
                    v = e.get_editor_property(a)
                    if v not in ("", None): extra += " %s=%s" % (a, str(v)[:300].replace("\n"," | "))
                except Exception: pass
            w("  - %s%s" % (d, extra))
import os
for p in os.environ.get("PROBE_LIST","MF_HairAnisotropic,MF_Hair_Color,MF_Hair_ColorBlending,MF_Hair_SecondaryColors,MF_Hair_SaltAndPeper,MF_RedHairBoost,MF_Variation").split(","):
    try: dump_mat(B + p)
    except Exception as e: w("ERR %s %s" % (p, e))
    OUT.write_text("\n".join(L), encoding="utf-8")
OUT.write_text("\n".join(L), encoding="utf-8")
unreal.log("PROBE written %s" % OUT)
if "LIVE" not in globals():
    unreal.SystemLibrary.quit_editor()
