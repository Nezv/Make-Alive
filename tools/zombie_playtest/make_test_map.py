"""Unreal editor (commandlet): the zombie test arena, /Game/Maps/Test/ZombieTest (Zombie.md, "Playtest & Packaging").

    python tools\\night\\turn.py --ue -- "C:\\Program Files\\Epic Games\\UE_5.8\\Engine\\Binaries\\Win64\\UnrealEditor-Cmd.exe" ^
        "<repo>\\unreal\\MakeAlive.uproject" -run=pythonscript "-script=<repo>/tools/zombie_playtest/make_test_map.py" -unattended -nosplash -nopause -NoSound

Safe to run again: an existing map is loaded and its dressing is rebuilt (every actor of the folders "Arena" and "Zombies" is
destroyed first), never duplicated.

What the map holds (cm, Z up; the floor's top is Z=0):
- an 80 x 80 m floor, a lighting rig (the project's own sun, sky and exposure), a nav mesh bounds volume (the mesh is built when the game
  starts: Dev/MAZombieCheats.cpp) and the survivor's PlayerStart at (-2500, 0) looking +X;
- cover on the way to the east: concrete barriers, crates, a low wall, an L of two walls;
- a hut 8 x 6 m at (0, 1800) with a door in its north and south walls (AMADoorActor, closed: zombies bash them);
- six TargetPoints tagged "ZombieSpawn" at X = 1800..2200 (MA.SpawnZombies puts its zombies on them).
Its game mode is the project default (AStreetMode: the zombie pool is warmed in its BeginPlay, the survivors spawn at the
PlayerStart). It is in DefaultGame.ini's MapsToCook.
"""
import unreal

MAP = "/Game/Maps/Test/ZombieTest"
CUBE = "/Engine/BasicShapes/Cube.Cube"
FOLDERS = ("Arena", "Zombies", "Sky")

level = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
assets = unreal.EditorAssetLibrary
cube = assets.load_asset(CUBE)


def put(cls, x, y, z, yaw=0.0, label=None, folder="Arena"):
    actor = actors.spawn_actor_from_class(cls, unreal.Vector(x, y, z), unreal.Rotator(0.0, 0.0, yaw))
    if label:
        actor.set_actor_label(label)
    actor.set_folder_path(folder)
    return actor


def block(label, cx, cy, sx, sy, sz, yaw=0.0):
    """A cube-shaped solid standing on the floor: centre (cx, cy), size (sx, sy, sz) cm."""
    actor = put(unreal.StaticMeshActor, cx, cy, sz / 2.0, yaw, label)
    comp = actor.static_mesh_component
    comp.set_static_mesh(cube)
    actor.set_actor_scale3d(unreal.Vector(sx / 100.0, sy / 100.0, sz / 100.0))
    return actor


def wall_x(label, y, x0, x1, height=300.0, thick=20.0):
    block(label, (x0 + x1) / 2.0, y, x1 - x0, thick, height)


def main():
    if cube is None:
        raise RuntimeError("ZOMBIETESTMAP no /Engine/BasicShapes/Cube")
    if assets.does_asset_exist(MAP):
        if not level.load_level(MAP):
            raise RuntimeError(f"ZOMBIETESTMAP could not load {MAP}")
    elif not level.new_level(MAP):
        raise RuntimeError(f"ZOMBIETESTMAP could not make {MAP}")

    # Rebuild from nothing: everything the earlier run made (and any stray default light) goes.
    for actor in actors.get_all_level_actors():
        if str(actor.get_folder_path()) in FOLDERS or isinstance(
                actor, (unreal.DirectionalLight, unreal.SkyLight, unreal.SkyAtmosphere, unreal.PostProcessVolume,
                        unreal.ExponentialHeightFog, unreal.MALightingRig, unreal.PlayerStart, unreal.NavMeshBoundsVolume,
                        unreal.RecastNavMesh)):
            actors.destroy_actor(actor)

    # --- lighting: the project's rig, as the city map has it (no windows or lamp posts) ---
    unreal.AssetRegistryHelpers.get_asset_registry().scan_paths_synchronous(["/MALighting/Materials"], True)
    rig = actors.spawn_actor_from_class(unreal.MALightingRig, unreal.Vector())
    rig.set_actor_label("Lighting")
    rig.set_folder_path("Sky")
    for prop in ("windows", "buildings", "lamp_posts"):
        rig.set_editor_property(prop, [])
    for prop, name in (("window_material", "M_MAWindow"), ("lamp_glow_material", "M_MALampGlass"), ("pole_material", "M_MAPole")):
        mat = assets.load_asset(f"/MALighting/Materials/{name}")
        if mat:
            rig.set_editor_property(prop, mat)

    # --- the floor, 80 x 80 m, top at Z = 0 ---
    floor = block("Floor", 0.0, 0.0, 8000.0, 8000.0, 100.0)
    floor.set_actor_location(unreal.Vector(0.0, 0.0, -50.0), False, True)

    # --- the survivor ---
    put(unreal.PlayerStart, -2500.0, 0.0, 100.0, 0.0, "PlayerStart")

    # --- cover on the way east (barriers 3 m x 0.6 m x 1.1 m, crates 1.2 m, walls 0.3 m thick) ---
    for i, (x, y, yaw) in enumerate([(-1500, -300, 90), (-1500, 300, 90), (-700, -700, 0), (-700, 700, 0), (200, 0, 90),
                                     (900, -900, 20), (900, 900, -20)]):
        block(f"Barrier_{i}", x, y, 300.0, 60.0, 110.0, yaw)
    for i, (x, y) in enumerate([(-1100, 0), (-1050, 130), (-1000, -120), (500, -400), (520, -270), (1200, 350)]):
        block(f"Crate_{i}", x, y, 120.0, 120.0, 120.0, 12.0 * i)
    block("LowWall", 1300.0, -700.0, 30.0, 700.0, 130.0)
    block("LWall_A", 400.0, 800.0, 30.0, 500.0, 220.0)
    block("LWall_B", 650.0, 1050.0, 500.0, 30.0, 220.0)

    # --- the hut: 8 x 6 m at (0, 1800), walls 3 m high, a door in the north (y=1500) and the south (y=2100) wall ---
    cx, cy = 0.0, 1800.0
    block("Hut_West", cx - 400.0, cy, 20.0, 620.0, 300.0)
    block("Hut_East", cx + 400.0, cy, 20.0, 620.0, 300.0)
    for tag, y in (("South", cy - 300.0), ("North", cy + 300.0)):
        wall_x(f"Hut_{tag}_A", y, cx - 410.0, cx - 60.0)
        wall_x(f"Hut_{tag}_B", y, cx + 60.0, cx + 410.0)
        block(f"Hut_{tag}_Lintel", cx, y, 120.0, 20.0, 85.0).set_actor_location(unreal.Vector(cx, y, 215.0 + 42.5), False, True)
        put(unreal.MADoorActor, cx - 55.0, y, 0.0, 0.0, f"Door_{tag}")  # hinge at the left jamb, the leaf runs +X 110 cm
    block("Hut_Table", cx, cy, 160.0, 80.0, 75.0)

    # --- the zombies' spawn points: six, 18-22 m east, spread across the arena ---
    for i, (x, y) in enumerate([(2000, -2200), (2200, -1300), (1900, -400), (2000, 500), (2200, 1400), (1900, 2300)]):
        point = put(unreal.TargetPoint, float(x), float(y), 100.0, 180.0, f"ZombieSpawn_{i}", "Zombies")
        point.set_editor_property("tags", ["ZombieSpawn"])

    # --- navigation: one volume over the arena. The nav mesh itself is made when the game starts (MAZombieCheats.cpp,
    #     SetUpArenaNav: dynamic, built in a moment) ---
    bounds = unreal.NavMeshBoundsVolume
    put(bounds, 0.0, 0.0, 0.0, 0.0, "NavBounds")  # a scripted brush has no model: the game gives it a 90 x 90 x 20 m box
    # The commandlet made a RecastNavMesh for the volume: saved, it would keep DynamicModifiersOnly and never gather the floor's
    # geometry. The game makes its own, dynamic (Dev/MAZombieCheats.cpp).
    for actor in actors.get_all_level_actors():
        if isinstance(actor, unreal.RecastNavMesh):
            actors.destroy_actor(actor)
    level.save_current_level()
    unreal.log(f"ZOMBIETESTMAP done: {MAP} actors={len(actors.get_all_level_actors())}")


main()
