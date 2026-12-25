# How the game's code is laid out (P350, 2026-12-21)

Read this before writing C++ in `unreal\Source\MakeAlive`. It says where a thing goes and which mechanism does it.
**One mechanism per problem.** If the one below does not fit, extend it; do not add a second one beside it.

## Mechanisms

| You need | Use | Not |
|---|---|---|
| Something the player uses with E | Implement `IMAInteractable` (`Interaction/MAInteractable.h`) on the actor: `GetInteractions` offers, `ExecuteInteraction` does it on the server | Polling a key, your own RPC, your own search for the player, your own prompt |
| AI using the same thing | `UMAInteractionComponent::Interact(Target, Verb, Index)` on the server, or the actor's own server function | A copy of the player's code |
| "Am I in the menu, the city, a test map?" | `MAWorld::KindOf(World)` (`Game/MAWorldKind.h`, P352) | Comparing the map's name |
| A mesh, sound, material or effect | A soft path in a `UDeveloperSettings` class, set in `DefaultGame.ini` (example: `Items/MALootSettings.h`), or a DataAsset in `/Game/Authored/Data` | `TEXT("/Game/...")` in a `.cpp` |
| A sound | `MASound::Play` with a slot name (`Audio/MASoundSettings.h`, P353) | A `USoundBase*` property nobody sets |
| Something heard by zombies | `UMAAcousticSubsystem::Emit` | `UAISense_Hearing` calls of your own |
| All actors of a kind, often | A subsystem they register with in `BeginPlay` | `TActorIterator` in a tick |
| Something a chat does in the editor, often | A tool in our toolset in Epic's registry, `tools/mcp/make_alive_tools.py`, if Epic has none (`list_toolsets`) | A server, port or queue of your own |
| Editor-only C++ | The module `MakeAliveAutomationEditor` of the plugin `MakeAliveAutomation` | Editor code in `MakeAlive`; an engine plugin for editor work without `"TargetAllowList": [ "Editor" ]` in `MakeAlive.uproject` |
| A level layout, a building, a room | The C++ generator in `City/Generate` | A Python copy of it |

## Folders

`Data` depends on nothing. `Interaction` depends on the engine only. Everything may use those two.

| Folder | What | May include |
|---|---|---|
| `Items`, `City/Interactables`, `Vehicles` | Things in the world | `Data`, `Interaction`, `Physics` |
| `City/Generate` | Layout from a seed, no actors | `Data` |
| `City/Runtime` | The layout as actors | `City/Generate`, `Items`, `Vehicles` |
| `Combat`, `Survivor`, `Zombies` | Characters | All of the above |
| `Game`, `UI` | Rules, screens | All of the above |
| `PluginJoins` | The only code that knows both the game and a plugin | Anything |
| `Dev` | Probes and cheats, never needed by the game | Anything; nothing includes `Dev` |

Today many files break this table. Do not add to it; when you touch such a file, leave it with fewer.

## Rules

1. **No silent fallback.** If an asset or table is missing, log one `Error` that names it and do nothing. A placeholder
   cube or a made-up item hides the fault from everyone after you.
2. **Replace, then delete.** A change that supersedes code removes the old code in the same commit.
3. **The server decides**, clients see replicated state. The player, companions and NPCs go through the same function.
4. **A file is about one thing.** Over about 800 lines, split it before adding.
5. `python tools\arch_check.py` passes before every commit. It counts the patterns this page forbids; the count may
   only go down. After lowering it: `python tools\arch_check.py --update`.

## Moving to another engine version

The engine is the one `unreal\MakeAlive.uproject` names (`EngineAssociation`, 5.9 now); every tool finds it through `tools\exe_paths.py`. For the next version:

1. Tag the last state (`last-ue5.9`). Copy what no script makes again: `unreal\Content\Characters` and `Dice` (MetaHumans). Do not save assets in the new engine without a reason: an old engine cannot open them.
2. Change `EngineAssociation` and the two `Target.cs` files, then `tools\dlss.ps1` with NVIDIA's zip for that engine, `tools\P375_Port_WaveOne\optional_content.py --from <old engine> --copy`, and `-Compile`.
3. `tools\P375_Port_WaveOne\load_all.py` loads every asset: 0 failed. Then compare pictures of the same seeds and cameras with the old engine's (`verify.py --group-seed 7 --city-seed 2611 --views <the old run's views.json>`): editor with editor and package with package, because the two make slightly different cities.
4. Epic's AI tools are experimental and change with the engine: `python tools\mcp\check.py`, and "When the engine moves" in `tools\mcp\README.md`.
5. `tools\P375_Port_WaveOne\new_games.py 10` (New Game again and again) and `timed.py` (frame times at a fixed laptop mode) on both.

## Checking in the game

| What | Command |
|---|---|
| The game starts, pictures, frame rate, one shot kills | `python tools\verify.py` |
| E: search, take, doors, cars | `python tools\P325_PropsLoot_WaveOne\loot_probe.py` |

## The repo is public

Decided by Nez on 12-21. Only files that may be handed out go in git: our own, CC0, or generated for us.
Assets that may be used in a game but not shared as files (the Fab Standard License, for one) stay on this PC: the source under a git-ignored path in `assets/`, the imported `.uasset` in `/Game/<Folder>` (never `/Game/Authored`), and a script in `tools/` that remakes them. Every pack gets a note of its source and licence.
