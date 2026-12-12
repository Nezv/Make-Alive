import unreal
from pathlib import Path
ROOT = Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())).parent
OUT = ROOT / "library/gated/characters/M1_mutable_foundation/step2.txt"
G = unreal.MutableGraphLib
L = []
def log(s): L.append(str(s)); unreal.log("S2 " + str(s))
def need(err):
    if err: log("ERR " + err)
def pins(n, pre=""):
    return [l for l in G.list_pins(n) if not any(w in l for w in ("Texture Parameter", "passThroughImage", " : float :", " : color :")) ]
name = "CO_Step2"
path = "/Game/Authored/Characters/Mutable/" + name
if unreal.EditorAssetLibrary.does_asset_exist(path):
    unreal.EditorAssetLibrary.delete_asset(path)
p = unreal.NewCustomizableObjectParameters(); p.package_path = "/Game/Authored/Characters/Mutable"; p.asset_name = name
co = unreal.CustomizableObjectEditorFunctionLibrary.new_customizable_object(p)
base = G.get_nodes(co)[0]
H = "/Game/Characters/Hero/MetaHumans/MHC_HeroFemale/"
body = H + "Body/SKM_MHC_HeroFemale_BodyMesh.SKM_MHC_HeroFemale_BodyMesh"
def string(v, x, y):
    n = G.add_node(co, "CustomizableObjectNodeStaticString", x, y); need(G.set_property(n, "Value", v)); return n
def skeletal_part(mesh_path, mat_path, lods, x, y):
    """SkeletalMeshMake_V2 with one section node per LOD; returns the make node."""
    mk2 = G.add_node(co, "CONodeSkeletalMeshMake_V2", x + 600, y)
    for i in range(lods - 1):
        G.add_pin_from_ui(mk2)
    sm = G.add_node(co, "CustomizableObjectNodeSkeletalMesh", x, y)
    need(G.set_property(sm, "SkeletalMesh", mesh_path)); G.reconstruct(sm)
    for i in range(lods):
        sec = G.add_node(co, "CONodeSkeletalMeshSection", x + 300, y + 200 * i)
        need(G.set_property(sec, "Material", mat_path)); G.reconstruct(sec)
        need(G.connect(sm, "LOD %d - Section 0 - Mesh" % i, sec, "Mesh_Input_Pin"))
        need(G.connect(sec, "Mesh Section_Output_Pin", mk2, "LOD %d" % i))
    return mk2
comp = G.add_node(co, "CONodeComponentSkeletalMesh", 1200, 0)
need(G.set_property(comp, "ReferenceSkeletalMesh", body))
need(G.connect(comp, "Component", base, "Components"))
need(G.connect(string("Body", 900, 0), "Value", comp, "Name"))
make = G.add_node(co, "CONodeSkeletalMeshObjectMake", 1200, 200)
need(G.set_property(make, "NumLODs", "4"))
G.reconstruct(make)
need(G.connect(make, "Passthrough", comp, "Passthrough"))
need(G.connect(string("BodyMesh", 900, 200), "Value", make, "Name"))
mk2 = skeletal_part(body, H + "Body/Materials/MI_Body_Baked", 4, 0, 400)
need(G.connect(mk2, "Skeletal Mesh", make, "Skeletal Mesh"))
for l in pins(make): log("make " + l)
# one garment as a child object, merged into BodyMesh
grp = G.add_node(co, "CustomizableObjectNodeObjectGroup", 1200, 600)
need(G.set_property(grp, "GroupType", "COGT_ONE_OR_NONE"))
need(G.set_property(grp, "GroupName", "InnerTop"))
for l in pins(grp): log("group " + l)
need(G.connect(grp, "Group", base, "Children"))
child = G.add_node(co, "CustomizableObjectNodeObjectChild", 1200, 800)
log("child %s" % child)
if child:
    for l in pins(child): log("childnode " + l)
child = G.add_node(co, "CustomizableObjectNodeObject", 1200, 800)
need(G.set_property(child, "bIsBase", "False"))
G.reconstruct(child)
for l in pins(child): log("child " + l)
need(G.connect(child, "Object", grp, "Objects"))
need(G.connect(string("Polo", 900, 800), "Value", child, "Name"))
mod = G.add_node(co, "CONodeModifierMutableSkeletalMeshMerge", 900, 1000)
for l in pins(mod): log("merge " + l)
need(G.connect(mod, "Modifier", child, "Modifiers"))
gm = skeletal_part("/Game/Dice/Clothes/SK_polo2.SK_polo2", "/Game/Dice/Clothes/MI_polo2", 1, 300, 1000)
for l in pins(gm): log("garment_make " + l)
OUT.write_text("\n".join(L), encoding="utf-8")
unreal.EditorAssetLibrary.save_loaded_asset(co)
