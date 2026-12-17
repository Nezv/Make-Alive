"""P319b: the glass instance of every static vehicle in /Game/Vehicles by state, without importing a mesh again:
intact -> MI_VehicleGlass (a little dirt), crashed -> MI_VehicleGlass_Broken (cracks), burned -> MI_VehicleGlass_Burned (soot, cracks).

    python tools/unreal/live.py run tools/P202_Vehicles_WaveOne/vehicles_unreal/apply_glass.py"""
import unreal

PKG = "/Game/Vehicles"
INST = "/Game/Authored/Environment/Vehicles/Instances"
assets = unreal.EditorAssetLibrary
WANT = {"intact": "MI_VehicleGlass", "crashed": "MI_VehicleGlass_Broken", "burned": "MI_VehicleGlass_Burned"}


def run():
    done = 0
    for path in assets.list_assets(PKG, recursive=False):
        name = path.split(".")[0].split("/")[-1]
        state = name.rsplit("_", 1)[-1]
        if state not in WANT:
            continue
        mesh = assets.load_asset(path.split(".")[0])
        mat = assets.load_asset(f"{INST}/{WANT[state]}")
        if not isinstance(mesh, unreal.StaticMesh) or mat is None:
            continue
        for i, slot in enumerate(mesh.get_editor_property("static_materials")):
            sname = str(slot.get_editor_property("material_slot_name")).lower()
            if sname.startswith("glass") and not sname.startswith("glass_far"):
                mesh.set_material(i, mat)
        assets.save_loaded_asset(mesh)
        done += 1
    unreal.log(f"[vehicles] glass instances applied to {done} vehicles")


run()
