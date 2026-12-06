# Make Alive: how the code works

A Godot 4.7 single-player FPS: one street of procedurally generated buildings to walk into and climb, zombies that
wander it, nine guns on a wall. Godot loads; Blender builds the buildings. The plan is PROGRESS.md, repairs to finished work
are FIXES.md (`F###`, outside the plan), what Nez must judge is VERIFY.md. There is no SPECS.md yet: decisions are the `Nez · chat` notes in PROGRESS.md.

**The game is Unreal now (the Unreal section below); the Godot game was removed on 2026-12-06 (S062).** What the
sections below say about `game/`, the `.gd` checks and shot scripts, and `assets/models`, `props`, `luts` is history:
find those files in git. Still here because other tools read or call them: `game/guns/gun_materials.gd`
(`tools/guns`), `game/world/materials.gd` (`material_sheet.py`), `tools/godot.ps1` (the load check in
`buildings.ps1`), `tools/check.ps1` (only `-Quick` works).

## Waves

Nez · chat 2026-12-05: "we ought to carry different implementation waves, for example I made a female face model, shipped it, the other agents can use it, render and so on, but then Wave Two could happen, and ship a new model, better." "We might actually want to keep a Wave-one mark for everything in PROGRESS.md, agents will register Wave-two when they are approached."

- **Wave one ships.** The first version Nez passes is in use: build on it, render it, depend on it. Do not hold it back or keep polishing it.
- **A later wave is its own item.** When Nez or a task approaches shipped work for a better version, the agent registers a new item in PROGRESS tagged `#wave2` (then `#wave3`), with `needs:` or a note naming the earlier item (S061, faces, is the first). The earlier item stays ticked.
- **Never overwrite a shipped wave.** Its files stay in use until Nez passes the new one; build the new one beside them.
- **Every new item carries its wave tag**, `#wave1` unless it improves something shipped.

## Where things live

| Where | What |
|---|---|
| `game/menu.*`, `game/street.*` | The title screen (New Game, Load Game: the saves in `user://saves/*.json`, the picked one in the root's meta `save_file`); the street: places the buildings, shop dressing, spawn, gun wall, zombies. `build_set` makes everything drawn (renderers call it too) |
| `game/new_game.*`, `game/survivors/` | The new-game screen (S030): three survivors and the die; Start saves and sets the root meta `save_file`. `survivor.gd` (one as data), `survivor_group.gd` (the roll by seed, saves in `user://saves/`), `survivor_tables.gd` (names, looks, traits, fifth skills), `survivor_body.gd` (`SurvivorBody.make`, a stub until S029), `survivor_card.gd`, `star_row.gd`, `dice_button.gd` |
| `game/settings*.gd`, `game/config.gd` | Player settings and the Esc page; tuning numbers |
| `game/player/` | `player.gd` (movement, mouse look, guns), `move_state.gd`, `camera_feel.gd`, `aim_sway.gd` (sway and breath), `controls.gd` (bindings) |
| `game/guns/` | `weapons.gd` (numbers), `guns.gd` (loads the gun models from `assets/guns/`, anchors, TUNING), `gun_materials.gd` + `gun.gdshader`, `gun_glass.gdshader` (the guns' slot materials, through `weather.gdshaderinc`), `viewmodel.gd` (poses, the raise to the sights), `scope_view.gd` (the eyepiece's camera and reticle), `weapon_state.gd`, `gun_panel.gd` |
| `game/zombies/` | `zombie.gd` (wandering, `knock`: pushes and staggers), `humanoid.gd` (rig, animation), `hit_reaction.gd` (the flinch by where a bullet lands), `characters.gd` (outfits), `zombie_attacks.gd` |
| `game/world/` | Models built in code: `mesh_kit.gd`, `props.gd`, `mirante_set.gd`, `vegetation.gd` (also the grass clumps); `prop.gd` loads `assets/props/` and dresses them in `prop.gdshader` (their texture and glow, with the weather, F002). `terrain.gd`: the ground (road, pavements, kerbs, soil, grass, puddle map, the street's one set of reflection probes), drawn by `terrain_ground.gdshader` and `terrain_grass.gdshader`, which read the weather globals. `far_city.gd`: the city beyond the walls (F003), blocks of plain boxes on `building.gdshader` with painted windows (`windows`, lit by `window_glow` at night), drawn only |
| `game/world/materials.gd` | The buildings' materials (S015): kinds, sector palettes, `Materials.apply` dresses a loaded building by its slot names. Shaders: `building.gdshader` (every opaque slot, the pattern a uniform), `glass.gdshader`, both through `weather.gdshaderinc` (the six weather globals: wet, snow, dew, rain; dry under the cover map) |
| `game/fx/` | Sky and time of day; gore and `ragdoll.gd` (bodies from the rig, joint limits, rest and freeze), tracers, casings, muzzle flash; Graphics options: `graphics_defs.gd` (data), `graphics.gd` (applies them), `graphics_post/world/particles/textures.gd` |
| `game/fx/weather*.gd` | The weather (S024): `weather.gd` (states, Auto events, the only writer of the weather globals, dresses the sky), `weather_particles.gd` (rain, splashes, snow, mist wisps, breath), `weather_mist.gd` (low mist FogVolumes), `weather_cover.gd` + `.gdshaderinc` (the cover map materials read) |
| `tools/` | Every command and test (below). `tools/*.gd` run headless in Godot |
| `tools/buildings/` | The building generator, in order: `spec.py` (lots, categories, `make_street`; plain Python), `openings.py` (windows, doors), `exterior.py` (shell, roof, facade), `interior.py` (floors, stairs, rooms), `collision.py`; `build.py` assembles and exports (inside Blender), `render.py` clay pictures. `*_sheet.py`, `street_plan.py` make the gated sheets; `stub.py` and `fixtures/` are hand-made inputs |
| `tools/guns/` | The gun models (S026), inside Blender: `kit.py` (rounded parts, bevels, wear), `models.py` (the nine guns), `materials.py` (Blender's copy of the slot materials), `build.py` (exports), `render.py` + `sheet.py` (the gated sheet) |
| `tools/standard_face/` | The standard face shells (S029; baselines, ready to use, not final: S061 perfects them), from `models/base/<sex>_realistic.blend` into `models/standard_face/<sex>_face.blend`: `sculpt.py` (the brushes and every number of the male's moves toward `ref_face_male.jpg`, plain numpy, topology unchanged), `sculpt_female.py` (the female's, toward `ref_face_female.jpg`), `variants.py` (the shape keys), `build.py` (inside Blender on the base file: multires, neck cut, vertex groups, materials), `render.py` (inside Blender on the built file: pictures). Run lines are in `build.py` and `render.py`. `wave2/` is S061's version beside it (same files, `sculpt.py` shared), into `models/standard_face/wave2/` |
| `tools/body_head/` | Bodies with heads, wave two (S063): `build.py` joins the standard body and the face into one neck, splits it along a ring both models share, rigs and exports the three detail levels; `check.py` (the ring, the neck in every walk and idle frame), `pose.py`, `shots.py`, `sheet.py`. Commands, how it enters the game and what hair must follow: `INTEGRATE.md` |
| `tools/standard_survivor/` | The standard survivors (S098): man and woman on one uncut mesh (the realistic base), the face blended in down the neck, three detail levels (21k, 85k for the game, 339k). `shape.py` holds every measure; run order in `README.md`. Into `models/standard_survivor/<sex>.blend` |
| `assets/` | What the game loads: `models/` (zombie bodies), `guns/` (the nine gun `.glb` and `guns.json`, built by `tools\guns.ps1`; `.gdignore`, loaded at run time), `props/`, `sounds/`, `luts/` |
| `library/reference/` | Reference pictures and `buildings_contract.md` (what the building modules agree on) |
| `library/gated/` | Pictures waiting for Nez's verdict, one folder per item |
| `references/` | Nez's raw inputs: never changed |
| `models/`, `renders/` | Generated, not in git (`models/` also keeps old element cards and props, on this PC only). The game needs `models/street/` (`street.json`, `street_build.json`, one `.glb` per building) |
| `artifacts/`, `git/` | Backup of the previous project, on this PC only. `git/make-alive-all-branches.bundle` holds all its commits (`git clone <bundle> <folder>`); `git/uncommitted_worktrees/` its unsaved files |

## Commands

| Command | What |
|---|---|
| `tools\check.ps1 -Quick` | Every plain-Python check side by side, about 20 s. `-Full` as well: all seeds, minutes |
| `tools\check.ps1 -Filter <group>` | One Godot group, 6 to 12 s: `street zombies settings movement guns walk graphics materials terrain weather combat menu survivors` |
| `tools\check.ps1` | The whole game headless, about 20 to 30 s. Run it before closing an item. It plays in sunny weather (`--weather=sunny`); start the game with `--weather=<state>` (sunny rain winter dew sunrise sunshine auto) and `--weather-seed=<n>` for shots |
| `tools\buildings.ps1 -Street` | Build the game's street into `models\street\` (Blender, then Godot loads each). Unchanged buildings come from the cache (`.ws\cache\street`, keyed by spec, module code and Blender: `tools/buildings/street_cache.py`), about 1 s when nothing changed; `-Fresh` rebuilds all |
| `tools\buildings.ps1 -Street -Only <id or seed>` | Build just that building of the street |
| `tools\buildings.ps1 -Street -Check` | The street built twice from scratch (same meshes?), triangle budget, Godot loads. Minutes |
| `tools\buildings.ps1` | The 15-building sheet into `models\buildings\` and `library\gated\buildings\S011\`; `-Check`, `-Seed`, `-Count`, `-Fixtures`, `-NoRender` (see its header) |
| `tools\render.ps1`, `tools\render_graphics.ps1` | Street pictures without a window (Godot writes, Blender renders) into `renders\` |
| `tools/shots/<item>.gd` | Shot scripts for in-game pictures: open a window, so only the Master runs them, with Nez's OK |
| `blender -b --factory-startup --python tools\buildings\material_sheet.py` | The material sheet and palettes into `library\gated\S015\` (Blender's version of the materials) |
| `tools\guns.ps1` | Build the nine guns into `assets\guns\` (Blender, seconds); `-Only p19,ak47`; `-Sheet` also renders them and makes `library\gated\S026\guns_sheet.png` |
| `tools/shots/S023.gd` | The ground in five weathers (in-game, opens a window: only the Master runs it, with Nez's OK; its command is in VERIFY.md). `tools/shots/S023_plan.gd` is headless: the puddle plan into `library/gated/S023/` |
| `python tools\glb_info.py <glb...>` | Node, mesh and triangle counts (`--nodes` per node) |
| `tools\imports.ps1` | Which `.import` files a run rewrote; `-Restore` puts them back |
| `& "C:\Users\Nez\Desktop\GitHub\Make Alive\tools\play.ps1"` | Starts the packaged Unreal game (the Desktop shortcut's; F005), not Godot. **Nez presses it; agents never run it** (nor `shoot_ultra.gd`, which opens a window) |

Godot and Blender are found by `tools\godot.ps1` (`-Window` for the normal exe) and `tools\blender.ps1`; Python uses
`tools\exe_paths.py`. `$env:GODOT` / `$env:BLENDER` win, else `.ws\tools.json`. Use these, never search.

## Unreal (the port)

| Command | What |
|---|---|
| `tools\unreal.ps1 -Package` | **What Nez runs.** The standalone game into `%LOCALAPPDATA%\Programs\MakeAlive` and the Desktop shortcut "Make Alive"; runs the walk test on the packaged game and keeps the old one if anything fails. Pictures into `library\gated\S038\`. Run it after every change Nez should see (after `-Build` if models changed) |
| `tools\unreal.ps1 -Compile` | The C++ for the editor (`unreal\Source`); needed before `-Build`, `-Check`, `-Render`. Always `-NoUBA`: UBA listens on the network |
| `tools\unreal.ps1 -Build` | `tools\unreal\prep.py` (Blender: a drawn mesh and a collision mesh per building) then `tools\unreal\build_street.py` rebuilds all of `unreal\Content` (the Street and Menu maps) from `models\street`. No window |
| `tools\unreal.ps1 -Survivors` | The standard survivors into `unreal\Content` (also part of `-Build`): `tools\unreal\survivors\` exports Unreal's mannequin, `rig.py` (Blender) joins head to body, skins them to its skeleton and puts them in its stance, `import_survivors.py` imports. Needs the baseline faces in `models\standard_face\baseline\` (copy from the main checkout). `sheet.py` renders them into `library\gated\S029\rigged\` |
| `tools\unreal.ps1 -Check` | No window: Start, checks both survivors walk the pavement with moving legs, then walks in through every building's front door and into a wall, both views, every inner stair to the roof and every fire escape from the pavement up and back |
| `tools\unreal.ps1 -Render` | Five pictures into `library\gated\S039\`, no window |
| `tools\unreal.ps1 -Play` | The game in a window from the editor's files. **Nez presses it; agents never run it** |

The project is `unreal\` (Godot skips it). The game's code is C++ in `unreal\Source\MakeAlive`: `Walker` (the player on
Unreal's CharacterMovement, input made in code) and `Modes` (the Start menu, the street, the test and picture runs).
No Blueprints so far. `Survivor` is a body walking the pavement
(body and head are two skeletal meshes on the mannequin skeleton, the head led by the body; animations are Unreal's). `unreal\Content` is generated and not in git: change the scripts, not the assets. Drawn building
meshes have no collision; each has an unseen `<id>_col` mesh from the generator's `-colonly` nodes. Needs Build Tools
2022 and the .NET Framework 4.8.1 Developer Pack.
`Walker` wears the standard man (first and third person on a spring arm, `ABP_Unarmed`). Fire escapes have no collision:
`AClimbRoute` is a line the player follows, from `tools\unreal\routes.py` (the numbers of `exterior.fire_escape_plan`),
which also gives `RouteCheck` its stair waypoints. `prep.py` makes the collision meshes two-sided: the generator's stair
ramps are wound inwards and Unreal walks into a face seen from behind. `-Package` leaves the new build in
`MakeAlive.next` if the game is running.

Street data is Godot's (metres, Y up); Unreal is `(x, z, y) * 100` and yaw is `-rot_y`. Nanite stays off on the buildings:
with it the facades came out mangled. A commandlet has no editor subsystems for meshes: set the asset's properties.

## Night plugins (S097)

`unreal\Plugins\NightGuns` (the nine guns in hand, events), `MALighting` (night, lamps, lit windows) and `GunSounds` (342 sounds) are project plugins. Their `Content` is generated (not in git) by `tools\unreal.ps1 -Night`, which also places the lighting rig into the Street map: it must run after every `-Build` (`-Build` does it). `UNightJoin` (in `unreal\Source\MakeAlive`) sets night at world start and passes every gun event to the sounds. The scratch copies and checks are in `tools\night\S0xx`; the live code is in `unreal\Plugins`. Not joined yet: rain S094, ground water S093, glass S092 (darkens rooms), scopes S091, reverb S090, silencers S081 (see `library\gated\S097\REPORT.md`).

## Chores (S036): use these, don't write your own

| Command | Instead of |
|---|---|
| `python tools\run_checks.py combat zombies` (`all`, `quick`) | `check.ps1`/`test-turn.ps1` plus filtering: one line a group, then only failures. `--last <group> [--grep <text>]` re-reads the log |
| `python tools\wrapup.py [-m "message"]` | restoring `.import`, line-end checks, `ws pages`, `git status`/`add`/`commit`, one by one |
| `python tools\item.py show S036` | grepping PROGRESS, FIXES, VERIFY. Also `tick 1.5.6.1`, `state S036 done`, `check S036 <id> "title" "judge" --see <path>` |
| `python tools\pics.py sheet out.png a.png b.png` (`crop`, `diff`, `stats`) | a new PIL script for a contact sheet, zoom or before/after |

Edit files with the Edit tool, not a Python replace script: it keeps line endings. `tools/check_workflow.py` tests the four.

## Tests

| Test | Covers |
|---|---|
| `tools/check.gd` | New Game and Load Game, street, lamps, mouse look; groups: zombies, settings page and saving, movement, guns and gore, Esc to menu and a fresh launch |
| `tools/street_walk_check.gd` | Group `walk`: through a street door, up to the roof and back; zombies' places. Alone: `tools/street_walk.gd` |
| `tools/graphics_check.gd` | Group `graphics`: every option reaches the engine, presets, save and load (headless draws nothing) |
| `tools/materials_check.gd` | Group `materials`: every slot gets a material, same seed same colours, the shaders compile (headless Godot still parses shaders) and read the weather, no surface of the street left without its material; every drawn surface of the street on a weather-aware shader (F002: `WEATHER_SHADERS`, things that move in `MOVING`); the far city (F003): off the street, no collision, near ring only casts shadows, windows follow the sky's lights, same city every time |
| `tools/terrain_check.gd` | Group `terrain`: ground pieces and materials, the shaders compile and read the weather, puddles follow `weather_puddles`, same seed same puddles, verges, drains, sectors, grass, probes |
| `tools/shader_check.gd` | Group `materials`: every shader file and include, and the shaders the loaded street wears, compile (headless does compile; a broken one lists no uniforms) |
| `tools/weather_check.gd` | Group `weather`: each state's globals and sky, smooth transitions, puddles and snow over time, the cover map and the dryness under cover, the Esc choice and `--weather=`, Auto repeating with its seed |
| `tools/shots/S024.gd` | The weather pictures (needs a window: Master only, with Nez's OK) |
| `tools/combat_check.gd` | Group `combat`: head and leg hits move the body differently, pushes by gun, one ragdoll per death that rests by itself and stays bounded, every gun's sight centred aimed (1080p), raise and lower times, sway, scope magnification and mouse speed, the low-settings scope |
| `tools/shots/S025.gd` | Guns at the hip and aimed, the scopes, a stagger, a ragdoll (needs a window: Master only, with Nez's OK) |
| `tools/gun_models_check.gd` | Group `guns`: every gun loads with body, magazine and action apart, anchors where they were, one or two draw calls a part, metal that reflects, the scopes' lens, triangles, the gun shaders compile, the probes leave the guns' layer out |
| `tools/shots/S026.gd` | The guns in hand, hip and aimed, day and night (needs a window: Master only, with Nez's OK) |
| `tools/shots/F002.gd` | The whole city at night, in rain, rain at night and morning dew, seven views each (needs a window: Master only, with Nez's OK) |
| `tools/survivors_check.gd` | Group `survivors`: same seed same three, every field in range, trait effects, save and load, the new-game screen (bodies, stats, die, Back, Start); saves go to `user://saves_check_survivors` |
| `tools/shots/S030.gd` | The new-game screen and rolls (needs a window: Master only, with Nez's OK) |
| `tools/shots/F003.gd` | F002's seven views at noon, night, dew and rain: the mist, the night, the far city, the skies (needs a window: Master only, with Nez's OK) |
| `tools/buildings/check_spec.py` | Specs, lots and blocks over hundreds of seeds |
| `tools/buildings/check_openings.py` | Window and door placement, every family's mesh |
| `tools/buildings/check_interior.py` | Rooms, doorways, stairs, reachability |
| `tools/buildings/check_street.py` | `make_street` over many seeds |
| `tools/buildings/check_exterior.py` | The outer shell: clean meshes, real holes, inside the lot, triangles. Needs Blender (not in `-Quick`) |

The zombie walk in `check.gd` is deterministic with a tight limit: add long new game checks after it.

## Rules

- Blender runs have no free-memory floor: start them without checking or waiting (Nez · chat 2026-12-05).
- Pictures for Nez's verdict go to `library/gated/<item>/`, with a check in VERIFY.md.
- `.import` files are tracked. After a Godot run, `git status`; undo rewrites with `tools\imports.ps1 -Restore`. `library/` and `references/` have `.gdignore`: Godot does not import them.
- git: branch `main` tracks GitHub (Nezv/Make-Alive, **public**) and holds source only: `git push` of `main` is fine (Nez · chat 2026-12-06). Never push another branch, and never merge one into `main`: `local-history` and the older branches hold the reference pictures. Bring a change over with `git cherry-pick -n <commit>` and unstage any pictures (not `git checkout <branch> -- <file>`: it overwrites what `main` changed since).
- Several agents share this folder: each keeps to its own files and commits only those (`git add <paths>`, never `-A`).
- **One copy of the project** (Nez · chat 2026-12-06: "I'll have all agents merge their current work to main and stop creating those"): no worktrees and no copies of the project, scratch Unreal projects included. Work in this folder on `main`; one Unreal build at a time. This replaces "One worktree only" of 2026-12-05. The checkouts still in `.worktrees/` are leftovers: bring over only your current work, never merge an old branch whole (it brings the Godot game back).
- Files keep their bytes (`.gitattributes`: no line-ending conversion).
