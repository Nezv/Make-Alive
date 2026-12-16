"""Unreal editor: put the lighting into /Game/Maps/Street. Safe to run again.

Needs the street built (tools/unreal.ps1 -Build) and the MALighting plugin compiled. MA_STREET names
models/street or models/city (tools/unreal.ps1 -City); without it, <project>/../models/street.

A city (city.json) also gets automatic LODs and lighter lighting data on its archetypes' meshes, a few material
variants spread over the copies of each, its seawalls and outpost walls in concrete, and the S051 forest
(tools/P141_Foliage_WaveOne/trees/place_outskirts.py).
"""
import importlib
import json
import os
import sys
from pathlib import Path

import unreal

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[1] / "unreal"))  # tools/unreal: the buildings' materials (F006)
sys.path.insert(0, str(HERE.parents[1] / "P141_Foliage_WaveOne" / "trees"))   # tools/P141_Foliage_WaveOne/trees: the city's forest (S051)
import materials  # noqa: E402
import street_data  # noqa: E402
import world_materials  # noqa: E402

importlib.reload(materials)
importlib.reload(street_data)
importlib.reload(world_materials)

assets = unreal.EditorAssetLibrary
# (share of the triangles, the screen size it takes over at): a city's buildings; the one street keeps only LOD0
LODS = ((1.0, 1.0), (0.45, 0.35), (0.15, 0.12))
VARIANTS = 2  # material sets spread over the copies of one archetype


def vector(p):
    return unreal.Vector(p[0], p[1], p[2])


def street_folder():
    if os.environ.get("MA_STREET"):
        return Path(os.environ["MA_STREET"])
    return Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())).parent / "models/street"


def dress_walls(wall):
    """The grey slabs that close the street (its ends and behind the lots), or a city's seawalls and outpost
    walls, in concrete."""
    done = 0
    for actor in unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors():
        if (actor.get_actor_label().startswith(("Wall_", "Seawall_", "MilitaryWall_"))
                and isinstance(actor, unreal.StaticMeshActor)):
            actor.static_mesh_component.set_material(0, wall)
            done += 1
    return done


def auto_lods(meshes, mesh):
    """Sets the mesh's LODs without building it: whoever calls this builds it (set_lod_build_settings)."""
    options = unreal.StaticMeshReductionOptions()
    options.set_editor_property("auto_compute_lod_screen_size", False)
    steps = []
    for share, screen in LODS:
        step = unreal.StaticMeshReductionSettings()
        step.set_editor_property("percent_triangles", share)
        step.set_editor_property("screen_size", screen)
        steps.append(step)
    options.set_editor_property("reduction_settings", steps)
    meshes.set_lods_with_notification(mesh, options, False)  # False: no build yet
    if meshes.get_lod_count(mesh) != len(LODS):
        raise RuntimeError(f"{mesh.get_name()}: {meshes.get_lod_count(mesh)} LODs, expected {len(LODS)}")


def set_materials_unbuilt(mesh, wanted):
    """{slot index: material} into the mesh without building it: set_material builds the whole mesh, once a slot,
    and with the old settings, distance field and all. The caller builds it once afterwards."""
    slots = mesh.get_editor_property("static_materials")
    for i, material in wanted.items():
        slot = slots[i]
        slot.set_editor_property("material_interface", material)
        slots[i] = slot
    mesh.set_editor_property("static_materials", slots, unreal.PropertyAccessChangeNotifyMode.NEVER)
    wrong = [i for i, material in wanted.items() if mesh.get_material(i) != material]
    if wrong:
        raise RuntimeError(f"{mesh.get_name()}: the materials of slots {wrong} did not take")


def dress_buildings(master, glass, specs, city):
    """The drawn building meshes: every slot in the stuff its name, sector and seed give it (F006), see-through
    glass (daylight indoors) and finer data for Lumen, which has to light rooms inside one big mesh. A city's
    meshes get LODs and coarser data: it has many more of them, and a kilometre of them. Building those takes
    minutes a mesh, so a city mesh that has them from an earlier run only gets its materials again."""
    meshes = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
    done = kept = 0
    for path in assets.list_assets("/Game/Street/Buildings", recursive=True):
        mesh = assets.load_asset(path)
        if not isinstance(mesh, unreal.StaticMesh) or mesh.get_name().endswith("_col"):
            continue
        spec = specs.get(mesh.get_name())
        made = world_materials.building_set(master, spec)[0] if spec else {}
        wanted = {}
        for i, slot in enumerate(mesh.get_editor_property("static_materials")):
            name = str(slot.get_editor_property("imported_material_slot_name")).lower()
            if "glass" in name:
                wanted[i] = glass
            elif name in made:
                wanted[i] = made[name]
        fine, cards = 2.0, 96
        lods = bool(city and spec)
        if lods:
            fine, cards = (1.0 if spec.get("size", 0) >= 4 or spec.get("sector") == "centre" else 0.5), 32
        if (lods and meshes.get_lod_count(mesh) == len(LODS)
                and meshes.get_lod_build_settings(mesh, 0).get_editor_property("max_lumen_mesh_cards") == cards):
            for i, material in wanted.items():
                if mesh.get_material(i) != material:
                    mesh.set_material(i, material)
            kept += 1
        else:
            # materials and LODs first, neither building anything; the build settings then build the mesh once
            set_materials_unbuilt(mesh, wanted)
            if lods:
                auto_lods(meshes, mesh)
            build = meshes.get_lod_build_settings(mesh, 0)
            build.set_editor_property("distance_field_resolution_scale", fine)
            build.set_editor_property("max_lumen_mesh_cards", cards)
            meshes.set_lod_build_settings(mesh, 0, build)
        assets.save_loaded_asset(mesh)
        done += 1
    unreal.log(f"MAPLACE meshes: {done - kept} built, {kept} already had their LODs")
    return done


def variant_sets(master, lots):
    """The materials for copies of one archetype in different colours. Variant 0 is the mesh's own, so it needs
    none. -> ({lot id: (archetype, variant)}, {(archetype, variant): {slot name: material}})"""
    seen, which, sets = {}, {}, {}
    for lot in sorted(lots, key=lambda l: l["id"]):
        arch = lot["archetype"]
        variant = lot.get("material_variant", seen.get(arch, 0) % VARIANTS)
        seen[arch] = seen.get(arch, 0) + 1
        if not variant:
            continue
        which[lot["id"]] = (arch, variant)
        if (arch, variant) not in sets:
            spec = dict(lot["spec"])
            spec["id"] = f"{arch}_v{variant}"
            spec["seed"] = spec.get("seed", 0) + 7919 * variant
            sets[(arch, variant)] = world_materials.building_set(master, spec)[0]
    return which, sets


def vary_lots(which, sets):
    """Each of those lots' drawn actors gets its variant's materials over the mesh's own. The glass stays the
    mesh's. -> lots changed"""
    changed = 0
    for actor in unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors():
        label = actor.get_actor_label()
        if label not in which or not isinstance(actor, unreal.StaticMeshActor):
            continue
        made = sets[which[label]]
        comp = actor.static_mesh_component
        for i, slot in enumerate(comp.static_mesh.get_editor_property("static_materials")):
            name = str(slot.get_editor_property("imported_material_slot_name")).lower()
            if "glass" not in name and name in made:
                comp.set_material(i, made[name])
        changed += 1
    return changed


def main():
    made = materials.make()
    folder = street_folder()
    data = street_data.read(folder)
    layout = street_data.layout(folder)
    city = layout.get("layout_type") == "city"
    level = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    # the meshes' specs: a city's archetypes, or the one street's buildings
    specs = ({a["id"]: a for a in layout["archetypes"]} if city
             else {b["id"]: b["spec"] for b in layout["buildings"]})
    if city:
        # The editor starts in the Street map. Every material saved draws a thumbnail, and hundreds of those beside
        # the whole city crashed the graphics card (device reset): make them all with an empty map open.
        unreal.EditorLoadingAndSavingUtils.new_blank_map(False)
    master = world_materials.master()
    dressed = dress_buildings(master, made["glass"], specs, city)
    wall = world_materials.flat_instance(master, "MI_StreetWall", "concrete", "9a948a", age=0.6, seed=3.0)
    which, sets = variant_sets(master, layout["buildings"]) if city else ({}, {})
    level.load_level("/Game/Maps/Street")
    walls = dress_walls(wall)
    if city:
        changed = vary_lots(which, sets)
        unreal.log(f"MAPLACE variants: {changed} of {len(layout['buildings'])} buildings in {len(sets)} other "
                   f"material sets")
    # The rig brings its own sun, sky and exposure; an old rig is replaced.
    gone = (unreal.DirectionalLight, unreal.SkyLight, unreal.SkyAtmosphere, unreal.PostProcessVolume,
            unreal.ExponentialHeightFog, unreal.MALightingRig)
    for actor in actors.get_all_level_actors():
        if isinstance(actor, gone):
            actors.destroy_actor(actor)

    rig = actors.spawn_actor_from_class(unreal.MALightingRig, unreal.Vector())
    rig.set_actor_label("Lighting")
    rig.set_folder_path("Sky")
    panes = []
    for w in data["windows"]:
        s = unreal.MAWindow()
        s.set_editor_property("tris", [vector(p) for p in w["tris"]])
        s.set_editor_property("centre", vector(w["centre"]))
        s.set_editor_property("out", vector(w["out"]))
        s.set_editor_property("floor", w["floor"])
        s.set_editor_property("seed", w["seed"])
        panes.append(s)
    houses = []
    for b in data["buildings"]:
        s = unreal.MABuilding()
        s.set_editor_property("footprint", [unreal.Vector2D(x, y) for x, y in b["footprint"]])
        s.set_editor_property("bottom", b["bottom"])
        s.set_editor_property("top", b["top"])
        houses.append(s)
    rig.set_editor_property("windows", panes)
    rig.set_editor_property("buildings", houses)
    rig.set_editor_property("lamp_posts", [
        unreal.Transform(location=vector(at), rotation=unreal.Rotator(roll=0.0, pitch=0.0, yaw=yaw))
        for at, yaw in data["lamps"]])
    rig.set_editor_property("window_material", made["window"])
    rig.set_editor_property("lamp_glow_material", made["lamp"])
    rig.set_editor_property("pole_material", made["pole"])
    level.save_current_level()
    if city:
        import place_outskirts  # saves the map again, with the forest in it
        importlib.reload(place_outskirts)
        place_outskirts.run(folder)
    unreal.log(f"MAPLACE done: {len(panes)} windows, {len(houses)} buildings, {len(data['lamps'])} lamps, "
               f"{dressed} meshes dressed, {walls} wall slabs")


main()
