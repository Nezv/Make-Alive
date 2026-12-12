import unreal
from pathlib import Path
ROOT = Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())).parent
OUT = ROOT / "library/gated/characters/M1_mutable_foundation/step1.txt"
G = unreal.MutableGraphLib
L = []
def log(s): L.append(str(s)); unreal.log("S1 " + str(s))
name = "CO_Step1"
path = "/Game/Authored/Characters/Mutable/" + name
if unreal.EditorAssetLibrary.does_asset_exist(path):
    unreal.EditorAssetLibrary.delete_asset(path)
p = unreal.NewCustomizableObjectParameters(); p.package_path = "/Game/Authored/Characters/Mutable"; p.asset_name = name
co = unreal.CustomizableObjectEditorFunctionLibrary.new_customizable_object(p)
base = G.get_nodes(co)[0]
body = "/Game/Characters/Hero/MetaHumans/MHC_HeroFemale/Body/SKM_MHC_HeroFemale_BodyMesh.SKM_MHC_HeroFemale_BodyMesh"
def need(err):
    if err: log("ERR " + err)
comp = G.add_node(co, "CONodeComponentSkeletalMesh", 300, 0)
need(G.set_property(comp, "ReferenceSkeletalMesh", body))
need(G.connect(comp, "Component", base, "Components"))
nm = G.add_node(co, "CustomizableObjectNodeStaticString", 0, 0); need(G.set_property(nm, "Value", "Body"))
for l in G.list_pins(nm): log("static " + l)
need(G.connect(nm, "String", comp, "Name"))
make = G.add_node(co, "CONodeSkeletalMeshObjectMake", 300, 200)
need(G.connect(make, "Passthrough", comp, "Passthrough"))
mk2 = G.add_node(co, "CONodeSkeletalMeshMake_V2", 600, 200)
need(G.connect(mk2, "Skeletal Mesh", make, "Skeletal Mesh"))
nm2 = G.add_node(co, "CustomizableObjectNodeStaticString", 0, 200); need(G.set_property(nm2, "Value", "BodyMesh"))
for l in G.list_pins(make): log("make " + l)
need(G.connect(nm2, "String", make, "Name"))
sm = G.add_node(co, "CustomizableObjectNodeSkeletalMesh", 900, 200)
need(G.set_property(sm, "SkeletalMesh", body))
G.reconstruct(sm)
for l in G.list_pins(sm): log("skmesh " + l)
sec = G.add_node(co, "CONodeSkeletalMeshSection", 900, 400)
mat = unreal.load_asset("/Game/Characters/Hero/MetaHumans/MHC_HeroFemale/Body/Materials/MI_Body_Baked")
need(G.set_property(sec, "Material", mat.get_path_name()))
G.reconstruct(sec)
for l in G.list_pins(sec): log("section " + l)
for l in G.list_pins(mk2): log("mk2 " + l)
OUT.write_text("\n".join(L), encoding="utf-8")
unreal.EditorAssetLibrary.save_loaded_asset(co)
