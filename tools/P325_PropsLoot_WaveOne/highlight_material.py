"""P325: /Game/Authored/Loot/M_LootHighlight, the overlay laid on an item that can be taken from an opened prop.

Translucent, unlit: a warm rim (fresnel) and a faint fill. `Color` and `Glow` are parameters; the item looked at gets
Glow 2 (ALootContainer::SetFocusedItem). Run in the editor: UnrealEditor-Cmd <uproject> -run=pythonscript -script=<this>.
"""
import unreal

PATH, NAME = "/Game/Authored/Loot", "M_LootHighlight"
full = f"{PATH}/{NAME}"
if unreal.EditorAssetLibrary.does_asset_exist(full):
    unreal.EditorAssetLibrary.delete_asset(full)
tools = unreal.AssetToolsHelpers.get_asset_tools()
m = tools.create_asset(NAME, PATH, unreal.Material, unreal.MaterialFactoryNew())
m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
lib = unreal.MaterialEditingLibrary


def node(cls, x, y, **props):
    n = lib.create_material_expression(m, cls, x, y)
    for k, v in props.items():
        n.set_editor_property(k, v)
    return n


color = node(unreal.MaterialExpressionVectorParameter, -900, -100, parameter_name="Color",
             default_value=unreal.LinearColor(1.0, 0.70, 0.22, 1.0))
glow = node(unreal.MaterialExpressionScalarParameter, -900, 100, parameter_name="Glow", default_value=1.0)
fres = node(unreal.MaterialExpressionFresnel, -900, 250, exponent=2.2, base_reflect_fraction=0.0)
fill = node(unreal.MaterialExpressionConstant, -900, 400, r=0.06)
rim = node(unreal.MaterialExpressionAdd, -650, 300)
lib.connect_material_expressions(fres, "", rim, "A")
lib.connect_material_expressions(fill, "", rim, "B")
lit = node(unreal.MaterialExpressionMultiply, -450, 150)
lib.connect_material_expressions(rim, "", lit, "A")
lib.connect_material_expressions(glow, "", lit, "B")
emit = node(unreal.MaterialExpressionMultiply, -250, 0)
lib.connect_material_expressions(color, "", emit, "A")
lib.connect_material_expressions(lit, "", emit, "B")
bright = node(unreal.MaterialExpressionMultiply, -80, 0, const_b=2.5)
lib.connect_material_expressions(emit, "", bright, "A")
lib.connect_material_property(bright, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
alpha = node(unreal.MaterialExpressionMultiply, -250, 300, const_b=0.35)
lib.connect_material_expressions(lit, "", alpha, "A")
sat = node(unreal.MaterialExpressionSaturate, -80, 300)
lib.connect_material_expressions(alpha, "", sat, "")
lib.connect_material_property(sat, "", unreal.MaterialProperty.MP_OPACITY)
lib.recompile_material(m)
unreal.EditorAssetLibrary.save_asset(full)
print("LOOTHIGHLIGHT built", full)
