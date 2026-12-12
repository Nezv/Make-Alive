import unreal, time
from pathlib import Path
ROOT = Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())).parent
OUT = ROOT / "library/gated/characters/M1_mutable_foundation/step3.txt"
G = unreal.MutableGraphLib
L = []
def log(s): L.append(str(s)); unreal.log("S3 " + str(s))
def need(err):
    if err: log("ERR " + err)
import os; name = os.environ.get("NAME", "CO_Step3")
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
def part(mesh_path, mat_path, lods, x, y):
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
need(G.connect(make, "Passthrough", comp, "Passthrough"))
need(G.connect(string("BodyMesh", 900, 200), "Value", make, "Name"))
mk2 = part(body, H + "Body/Materials/MI_Body_Baked", 4, 0, 400)
need(G.connect(mk2, "Skeletal Mesh", make, "Skeletal Mesh"))
grp = G.add_node(co, "CustomizableObjectNodeObjectGroup", 1200, 600)
need(G.set_property(grp, "GroupType", "COGT_ONE_OR_NONE"))
need(G.connect(string("InnerTop", 900, 600), "Value", grp, "Name"))
need(G.connect(grp, "Group", base, "Children"))
child = G.add_node(co, "CustomizableObjectNodeObject", 1200, 800)
need(G.set_property(child, "bIsBase", "False")); G.reconstruct(child)
need(G.connect(child, "Object", grp, "Objects"))
need(G.connect(string("Polo", 900, 800), "Value", child, "Name"))
mod = G.add_node(co, "CONodeModifierMutableSkeletalMeshMerge", 900, 1000)
need(G.connect(string("BodyMesh", 600, 1000), "Value", mod, "Skeletal Mesh Name"))
need(G.connect(mod, "Modifier", child, "Modifiers"))
gm = part("/Game/Dice/Clothes/SK_polo2.SK_polo2", "/Game/Dice/Clothes/MI_polo2", 1, 300, 1200)
need(G.connect(gm, "Skeletal Mesh", mod, "Added"))
unreal.EditorAssetLibrary.save_loaded_asset(co)
t0 = time.time()
ok = G.compile_now(co, False)
log("compile ok=%s %.1fs" % (ok, time.time() - t0))
for l in G.list_parameters(co): log("param " + l)
done = LIVE.defer()
if not ok:
    OUT.write_text("\n".join(L), encoding="utf-8"); done("compile failed")
else:
    inst = co.create_instance()
    log("instance %s" % inst)
    for opt in ("InnerTop",):
        pass
    G.begin_update(inst)
    st = {"h": None, "n": 0}
    def tick(dt):
        st["n"] += 1
        res = unreal.Array(str) if False else None
        r, sec = None, None
        res = G.update_status(inst)  # None while it updates (a false return drops the out values)
        fin = res is not None
        if fin: r, sec = res
        if fin or st["n"] > 4000:
            unreal.unregister_slate_post_tick_callback(st["h"])
            log("update %s %.3fs after %d ticks" % (r, sec or -1, st["n"]))
            m = G.instance_mesh(inst, "Body")
            log("mesh %s" % m)
            if m:
                log("sections %d lods %d" % (len(m.get_editor_property("materials")), m.get_num_lods() if hasattr(m, "get_num_lods") else -1))
                for mat in m.get_editor_property("materials"): log(" mat %s" % mat.material_slot_name)
            OUT.write_text("\n".join(L), encoding="utf-8"); done()
    st["h"] = unreal.register_slate_post_tick_callback(tick)
