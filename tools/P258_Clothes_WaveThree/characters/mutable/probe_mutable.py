"""S127 M1: what Mutable 1.8 offers from Python and what pins its nodes have. Run through live.py:
    python tools/unreal/live.py run tools/P258_Clothes_WaveThree/characters/mutable/probe_mutable.py
Writes work/gated/characters/M1_mutable_foundation/probe.txt."""
import unreal
from pathlib import Path

ROOT = Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())).parent
OUT = ROOT / "work/gated/characters/M1_mutable_foundation/probe.txt"
lines = []
def log(s=""):
    lines.append(str(s))

log("Mutable classes in unreal.*: " + ", ".join(sorted(n for n in dir(unreal) if "Customizable" in n or "Mutable" in n)))
CO = "/Game/Authored/Characters/Mutable/CO_Probe"
if unreal.EditorAssetLibrary.does_asset_exist(CO):
    unreal.EditorAssetLibrary.delete_asset(CO)
p = unreal.NewCustomizableObjectParameters()
p.package_path = "/Game/Authored/Characters/Mutable"
p.asset_name = "CO_Probe"
co = unreal.CustomizableObjectEditorFunctionLibrary.new_customizable_object(p)
log("CO: %s" % co)
for n in unreal.MutableGraphLib.get_nodes(co):
    log("existing node %s %s" % (n.get_class().get_name(), n.get_name()))
    for l in unreal.MutableGraphLib.list_pins(n):
        log("    " + l)
for cls in ("CustomizableObjectNodeObject", "CONodeComponentSkeletalMesh", "CONodeSkeletalMeshObjectMake", "CONodeSkeletalMeshMake_V2",
            "CONodeSkeletalMeshSection", "CustomizableObjectNodeSkeletalMesh", "CONodeSkeletalMeshMerge", "CONodeSkeletalMeshModify",
            "CustomizableObjectNodeEnumParameter", "CustomizableObjectNodeFloatParameter", "CustomizableObjectNodeBoolParameter",
            "CustomizableObjectNodeColorParameter", "CustomizableObjectNodeObjectGroup", "CustomizableObjectNodeModifierRemoveMesh",
            "CustomizableObjectNodeModifierClipMorph", "CustomizableObjectNodeModifierClipWithMesh", "CONodeRemoveMesh",
            "CustomizableObjectNodeMaterialParameter", "CustomizableObjectNodeMaterialVariation", "CONodeMaterialConstant",
            "CustomizableObjectNodeFloatSwitch", "CustomizableObjectNodeSkeletalMeshParameter", "CustomizableObjectNodeMeshMorph",
            "CONodeSkeletalMeshMorph", "CONodeSkeletalMeshSectionSwitch", "CustomizableObjectNodeModifierRemoveMeshBlocks",
            "CONodeClipSkeletalMeshWithSkeletalMesh", "CONodeModifierSkeletalMeshSection", "CONodeModifierEditSkeletalMeshSection",
            "CustomizableObjectNodeModifierMorphMeshSection", "CustomizableObjectNodeBoolParameter", "CONodeMaterialModify"):
    n = unreal.MutableGraphLib.add_node(co, cls, 0, 0)
    log("== %s -> %s" % (cls, n))
    if n:
        for l in unreal.MutableGraphLib.list_pins(n):
            log("    " + l)
OUT.parent.mkdir(parents=True, exist_ok=True)
OUT.write_text("\n".join(lines), encoding="utf-8")
unreal.log("PROBE written %s" % OUT)
