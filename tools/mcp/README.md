# The tools of a chat that works on Make Alive

`.mcp.json` in the project's root gives every Claude chat opened here one server, `game`: `tools/mcp/door.py` (P377). Behind it are
**Epic's own AI tools** of Unreal 5.9 (about 2,300, in 118 toolsets) and a few of ours for what Epic's cannot do.

| You want to | Use |
|---|---|
| Read or change something in the editor: assets, materials, meshes, textures, Mutable, animation and other Blueprints, levels, Niagara, console variables | Epic's: `list_toolsets` → `describe_toolsets` (its tools) → `describe_tools` (their arguments) → `call_tool` with the full name, `EditorToolset.AssetToolset.FindAssets` |
| Do the same thing to many assets, import, or what no tool does | `editor`: Python in that same editor, as code or as a script of the project |
| Know a seed's city, or get cameras in its rooms for `look`; undo a save | Our toolset among Epic's: `PythonTypes.MakeAliveTools` (`city_summary`, `room_views`, `list_saves`, `undo_save`) |
| See what a player sees | `look`: a new game with seeds, your own cameras, `cars`, `combat`, `world`, or the installed game |
| Run one of the project's checks | `check`: gaits, companions, save, loot, camera, new_games |
| Build | `compile` (C++), `blender`, `package` (only when your task says so) |
| Save an asset | `save_to` first, see below |

`list_toolsets` and the two `describe_` tools remember their answers: finding a tool opens no editor and waits for nobody.

## One Unreal for everyone

This laptop runs one Unreal at a time. Every call takes its place in the queue (`tools/night/turn.py`), waits as long as it takes, opens the
headless editor when there is none (a minute or two) and gives it back: between two of your calls as soon as someone else waits, and after
5 idle minutes. So change and save in one go: **what is not saved is gone when the editor closes** (the answer says so when it has happened).
`look`, `check`, `compile` and `package` need Unreal for themselves and close the editor. Everything is logged in `work\gated\tools\`
(the last 60), pictures in its `pictures\`.

## Saving

Most of `unreal\Content` is not in git. So a chat saves nowhere until it calls `save_to` with the assets or folders of its task and a few words on
who it is. Any other save is refused, whichever way it is tried (Epic's tools, Python, an import): `MASaveGuard.cpp` in the plugin
`MakeAliveAutomation` sits where Unreal writes a package. The file from before is copied to `work\gated\tools\undo\` (the newest 1.5 GB), every save
is a line in its `saves.jsonl`, and `undo_save` brings a file back. Deleting an asset needs `save_to` with `delete: true`; it is kept too.
Not covered: a script that writes or removes files itself (`os.remove`), and programs outside the door (`city.ps1`, `live.py run` by hand), which save as before.

**Off for every chat** (`policy.json`; Epic's registry hides them): files, shell, other MCP servers, source control, project and plugin settings, live
coding, game features, knowledge bases, asset delete, move and redirectors, tag delete and rename, quitting the editor. To turn one on, take its line out;
the next editor that opens reads it. Ask Nez first.

## Who can reach it

Epic's server listens on `127.0.0.1:8917` (the next free port up to 8936; `unreal\Saved\Live\mcp.port`) and only while our editor is open. Other machines
cannot connect; a web page gets 403. Any program on this PC can, without a password: that is how Epic built it. The save guard does not know such a caller
and treats it like a script run by hand. The door itself opens no port. In the packaged game none of this exists: the four plugins are
`"TargetAllowList": [ "Editor" ]` in `MakeAlive.uproject` (5.9 has them on by default for games too).

## The files

| File | What |
|---|---|
| `door.py` | The server: queue, editor, pass-through, our tools. By hand: `python tools\mcp\door.py call_tool '{"tool_name": "…", "arguments": {…}}'`, several in a row as one chat |
| `lease.py` | Runs in the editor while a chat calls Epic's tools, so that `live_editor.py`'s queue knows it is taken |
| `attach.py`, `make_alive_tools.py` | Our toolset, registered when the editor opens. A new tool: one more `@toolset_registry.tool_call` function; it is there from the next editor on |
| `policy.json` | What is off |
| `epic_tools.json` | Epic's four tools as their server describes them; the door writes it again when they change |

A chat open since before a change has the old door until it is started again.

## Where ours stays, and why

- `look` and `check`: a played game needs Unreal for itself, and Epic's tools only play inside the editor (PIE). `AgentLook` (Epic's fixed cameras) moves
  the camera only; our city loads around the survivor, so the survivor has to be put there too, which `verify.py` does. For a small level without streaming it is fine.
- `editor` beside Epic's `execute_python`: it takes the project's script files, their settings and pictures, and `LIVE`. Same rights, same guard.
- `compile`: Epic's live coding cannot add a class or a property, and it patches the open editor only.

## When the engine moves

All of Epic's part is experimental. Look at: the two command-line flags and `BlockedNames` in `live.py: epic_server()`; `/mcp` and the session header in
`door.py: Chat.post`; `toolset_registry.tool_call` and `register_toolset_class` in our two files; `IsPackageOKToSaveDelegate` and `OnAssetsCanDelete` in
`MASaveGuard.cpp`; the names in `policy.json` (a renamed toolset is on again: compare with `list_toolsets`); which plugins are on by default.
Then `python tools\mcp\check.py`: address, web page, what is off, refusal, undo.
