"""P005 Stage B probe: can the Extend Mesh Section modifier be created, and what does it take? Throwaway CO, deleted at the end."""
import unreal
G = unreal.MutableGraphLib
DIR = "/Game/Authored/Characters/Mutable"
p = unreal.NewCustomizableObjectParameters(); p.package_path = DIR; p.asset_name = "CO_P005_ExtendProbe"
co = unreal.CustomizableObjectEditorFunctionLibrary.new_customizable_object(p)
for cls in ("CONodeModifierExtendSkeletalMeshSection", "CONodeSkeletalMeshSection"):
    try:
        n = G.add_node(co, cls, 0, 0)
        unreal.log("EXT %s pins: %s" % (cls, " | ".join(G.list_pins(n))))
    except Exception as e:
        unreal.log("EXT %s FAILED %s" % (cls, e))
unreal.EditorAssetLibrary.delete_asset(DIR + "/CO_P005_ExtendProbe")
