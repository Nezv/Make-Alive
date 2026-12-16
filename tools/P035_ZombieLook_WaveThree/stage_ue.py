"""Editor script (unreal_run.ps1): a throwaway stage in /Game/_ZombieMH to photograph the Stage 0 head in the running
game. stage.ps1 runs it, takes the pictures and deletes the folder again (P318)."""
from pathlib import Path

import unreal

ROOT = Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())).parent
SOURCE = ROOT / 'work/gated/zombie_mh'
FOLDER = '/Game/_ZombieMH'
NOW = '/Game/Authored/Characters/BodyWave2/SKM_W2_Zombie'    # the zombie the game spawns today (Modes.cpp)
COLOURS = {'skin': ((0.11, 0.085, 0.065), 0.55), 'teeth': ((0.45, 0.37, 0.21), 0.35),
           'tongue': ((0.10, 0.015, 0.012), 0.35), 'eyes': ((0.015, 0.012, 0.01), 0.15),
           'wall': ((0.035, 0.035, 0.035), 0.9)}

tools = unreal.AssetToolsHelpers.get_asset_tools()
assets = unreal.EditorAssetLibrary
levels = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)


def material(name):
    colour, rough = COLOURS[name]
    m = tools.create_asset(f'M_{name}', FOLDER, unreal.Material, unreal.MaterialFactoryNew())
    lib = unreal.MaterialEditingLibrary
    c = lib.create_material_expression(m, unreal.MaterialExpressionConstant3Vector, -300, 0)
    c.set_editor_property('constant', unreal.LinearColor(*colour, 1.0))
    lib.connect_material_property(c, '', unreal.MaterialProperty.MP_BASE_COLOR)
    r = lib.create_material_expression(m, unreal.MaterialExpressionConstant, -300, 200)
    r.set_editor_property('r', rough)
    lib.connect_material_property(r, '', unreal.MaterialProperty.MP_ROUGHNESS)
    lib.recompile_material(m)
    assets.save_loaded_asset(m)
    return m


def import_mesh(state, mats):
    task = unreal.AssetImportTask()
    task.filename = str(SOURCE / f'SM_Lorenzo_{state}.fbx')
    task.destination_path = f'{FOLDER}/{state}'
    task.automated, task.replace_existing, task.save = True, True, False
    tools.import_asset_tasks([task])
    found = [assets.load_asset(p.split('.')[0]) for p in assets.list_assets(f'{FOLDER}/{state}', recursive=True)]
    mesh = next(a for a in found if isinstance(a, unreal.StaticMesh))
    nanite = mesh.get_editor_property('nanite_settings')    # on by import: the game would draw its cut-down stand-in
    nanite.set_editor_property('enabled', False)
    mesh.set_editor_property('nanite_settings', nanite)
    for i, slot in enumerate(mesh.static_materials):
        name = str(slot.material_slot_name).split('.')[0].lower()
        mesh.set_material(i, mats[name])
    box = mesh.get_bounding_box()
    unreal.log(f'ZMH {state}: slots {[str(s.material_slot_name) for s in mesh.static_materials]} '
               f'height {box.max.z - box.min.z:.1f} cm')
    for a in found:
        assets.save_loaded_asset(a)
    return mesh


def spawn(cls, at, yaw=0.0, pitch=0.0):
    a = actors.spawn_actor_from_class(cls, unreal.Vector(*at))
    a.set_actor_rotation(unreal.Rotator(roll=0.0, pitch=pitch, yaw=yaw), False)
    return a


def figure(mesh, x, yaw):
    if isinstance(mesh, unreal.StaticMesh):
        a = spawn(unreal.StaticMeshActor, (x, 0, 0), yaw)
        a.static_mesh_component.set_static_mesh(mesh)
    else:
        a = spawn(unreal.SkeletalMeshActor, (x, 0, 0), yaw)
        a.skeletal_mesh_component.set_skeletal_mesh_asset(mesh)


def stage(name, figures, centre, width, aspect, mats):
    """Figures face +Y; the camera looks back along -Y and sees `width` cm, screen left is low x."""
    assert levels.new_level(f'{FOLDER}/{name}')
    cube = assets.load_asset('/Engine/BasicShapes/Cube')
    for at, scale, mat in [((0, 0, -50), (40, 40, 1), None), ((0, -250, 200), (40, 0.5, 8), mats['wall'])]:
        a = spawn(unreal.StaticMeshActor, at)
        a.static_mesh_component.set_static_mesh(cube)
        a.set_actor_scale3d(unreal.Vector(*scale))
        if mat:
            a.static_mesh_component.set_material(0, mat)
    for mesh, x, yaw in figures:
        if mesh:
            figure(mesh, x, yaw)
    spawn(unreal.SkyAtmosphere, (0, 0, 0))
    for yaw, pitch, lux in [(-128.0, -38.0, 5.0), (-48.0, -15.0, 1.5)]:
        sun = spawn(unreal.DirectionalLight, (0, 0, 500), yaw, pitch)
        sun.light_component.set_mobility(unreal.ComponentMobility.MOVABLE)
        sun.light_component.set_editor_property('intensity', lux)
        sun.light_component.set_editor_property('atmosphere_sun_light', lux > 3)
    sky = spawn(unreal.SkyLight, (0, 0, 300))
    sky.light_component.set_mobility(unreal.ComponentMobility.MOVABLE)
    sky.light_component.set_editor_property('real_time_capture', True)
    distance = width / 2 / (0.17633 * aspect * 9 / 16)    # 20 degree lens; the game keeps the 16:9 height
    camera = spawn(unreal.CameraActor, (0, distance, centre), -90.0)
    camera.camera_component.set_editor_property('field_of_view', 20.0)
    camera.camera_component.set_editor_property('constrain_aspect_ratio', False)
    camera.set_editor_property('auto_activate_for_player', unreal.AutoReceiveInput.PLAYER0)
    spawn(unreal.PlayerStart, (0, distance + 600, 200), -90.0)
    world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    world.get_world_settings().set_editor_property('default_game_mode', unreal.GameModeBase)
    assert levels.save_current_level()


try:
    if assets.does_directory_exist(FOLDER):
        assets.delete_directory(FOLDER)
    mats = {n: material(n) for n in COLOURS}
    meshes = {s: import_mesh(s, mats) for s in ('Before', 'Scream') if (SOURCE / f'SM_Lorenzo_{s}.fbx').exists()}
    before, lean = meshes.get('Before'), meshes['Scream']    # Before: a kept copy of the last round, if any
    now = assets.load_asset(NOW)
    stage('L_Torso', [(before, -123, 0), (lean, -41, 0), (lean, 41, 40), (lean, 123, 180)], 135, 330, 2800 / 1100, mats)
    stage('L_Figures', [(now, -240, 0), (before, -120, 0), (lean, 0, 0), (lean, 120, 40), (lean, 240, 90)], 94, 600,
          2800 / 1000, mats)
    unreal.log('ZMH stage ready')
finally:
    unreal.SystemLibrary.quit_editor()
