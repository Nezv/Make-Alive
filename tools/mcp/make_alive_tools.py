"""Make Alive's own toolset in Epic's registry (P377): what the project knows and Epic's tools do not. Runs in the editor (attach.py).

What needs the Unreal slot for itself (a played game, a compile) cannot run in here: those are tools of the door (door.py)."""
import json
import os
import shutil
import sys
from pathlib import Path

import toolset_registry
import unreal

ROOT = Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())).parent
UNDO = ROOT / "work/gated/tools/undo"
CITY = ROOT / "work/gated/tools/city"
READ, WRITE = unreal.ToolAccessMode.READ, unreal.ToolAccessMode.WRITE


def _layout(seed):
    """The city the game makes of this seed, from the game's own generator; kept until the code or the library is newer."""
    path = CITY / ("%d.json" % seed)
    newer = [ROOT / "unreal/Binaries/Win64/UnrealEditor-MakeAlive.dll", ROOT / "models/library/library.json"]
    if not path.is_file() or any(f.stat().st_mtime > path.stat().st_mtime for f in newer):
        CITY.mkdir(parents=True, exist_ok=True)
        code = unreal.MAEditorTools.run_game_commandlet("MACityLayoutDump", '-seed=%d -out="%s"' % (seed, path.as_posix()))
        if code != 0 or not path.is_file():
            raise RuntimeError("the generator failed (%d): see the log" % code)
        whole = json.loads(path.read_text(encoding="utf-8-sig"))   # said the way the game's own layout.json (look) says it, without its windows
        surfaces = whole["surfaces"]
        small = {"seed": seed, "name": whole.get("name"), "spawn": whole.get("spawn"), "plazas": surfaces.get("plazas", []), "roads": surfaces.get("roads", []), "buildings": [
            {"id": b["id"], "mesh": b["archetype"], "use": b.get("use"), "role": b.get("role"), "height": b["height"], "origin": b["placed"]["origin"],
             "rotation": b["placed"]["rot_y"], "footprint": b["lot"]} for b in whole["buildings"]]}
        path.write_text(json.dumps(small), encoding="utf-8")
        for old in sorted(CITY.glob("*.json"), key=lambda f: f.stat().st_mtime)[:-12]:
            old.unlink()
    return json.loads(path.read_text(encoding="utf-8-sig")), path


def _shoot():
    """P367's camera for a room (the one the reports use)."""
    for folder in ("tools", "tools/P367_Interiors_WaveOne"):
        if str(ROOT / folder) not in sys.path:
            sys.path.insert(0, str(ROOT / folder))
    import shoot
    return shoot


def _saves():
    try:
        lines = (UNDO / "saves.jsonl").read_text(encoding="utf-8").splitlines()
    except OSError:
        return []
    found = []
    for line in lines:
        try:
            found.append(json.loads(line))
        except ValueError:   # one bad line must not hide the others: they are how a file comes back
            unreal.log_warning("MATOOLS unreadable line in saves.jsonl: %s" % line[:200])
    return found


@unreal.uclass()
class MakeAliveTools(unreal.ToolsetDefinition):
    """The zombie game Make Alive: the city a seed makes and cameras in its rooms (for the tool `look`), and what the chats saved, with undo."""

    @toolset_registry.tool_call(mode=READ)
    @staticmethod
    def city_summary(seed: int) -> str:
        """What is in the city the editor's build of the game makes of a seed (the installed game makes another one): the kinds of building and how many, roads, and the file with the whole layout.

        Args:
            seed: The city's seed, the same as `look`'s city_seed.
        """
        layout, path = _layout(seed)
        library = {e["id"]: e for e in json.loads((ROOT / "models/library/library.json").read_text(encoding="utf-8-sig"))["entries"]}
        kinds = {}
        for b in layout["buildings"]:
            entry = library.get(b.get("mesh"), {})
            name = entry.get("program") or entry.get("use") or "other"
            kinds[name] = kinds.get(name, 0) + 1
        return json.dumps({"name": layout.get("name"), "spawn": layout.get("spawn"), "buildings": kinds, "roads": len(layout["roads"]), "layout_file": str(path)})

    @toolset_registry.tool_call(mode=READ)
    @staticmethod
    def room_views(seed: int, want: list[str]) -> str:
        """Cameras inside rooms of a seed's city, ready to give to the tool `look` as `views` (with the same city_seed, not `packaged`). Four at most fit in one look.

        Args:
            seed: The city's seed.
            want: What to see, each '<building kind>:<room kind>', the kinds as city_summary names them, e.g. 'gym:gym_floor'.
                With only '<building kind>' the answer names that building's room kinds instead.
        """
        shoot = _shoot()
        layout, _ = _layout(seed)
        library = {e["id"]: e for e in shoot.verify.read_json(shoot.LIBRARY / "library.json")["entries"]}
        cx, cz = shoot.verify.town_centre(layout)
        near = sorted((b for b in layout["buildings"] if b.get("mesh") in library),
                      key=lambda b: (b["origin"][0] - cx) ** 2 + (b["origin"][2] - cz) ** 2)
        views, notes = [], []
        for one in want:
            kind, _, room_kind = one.partition(":")
            here = [b for b in near if kind in (library[b["mesh"]].get("program"), library[b["mesh"]].get("use"), b["mesh"])]
            if not here:
                notes.append("%s: no such building in this city" % kind)
                continue
            if not room_kind:
                found = sorted({r["kind"] for b in here[:6] for r in shoot.sidecar(b["mesh"])["rooms"]["rooms"]})
                notes.append("%s has %s" % (kind, ", ".join(found)))
                continue
            for b in here:
                rooms = [r for r in shoot.sidecar(b["mesh"])["rooms"]["rooms"] if r["kind"] == room_kind and r["floor"] == 0]
                if rooms:
                    view = shoot.view_of(layout, b, max(rooms, key=lambda r: r["area"]), "%s_%s" % (kind, room_kind))
                    views.append(view)
                    notes.append("%s: building %s (%s)" % (one, b["id"], b["mesh"]))
                    break
            else:
                notes.append("%s: no such room on a ground floor" % one)
        return json.dumps({"views": views, "notes": notes})

    @toolset_registry.tool_call(mode=READ)
    @staticmethod
    def list_saves(contains: str = "", most: int = 20) -> str:
        """The assets the chats saved or deleted, newest last, each with the id undo_save wants.

        Args:
            contains: Only those whose path, id or author has this in it.
            most: How many.
        """
        found = [s for s in _saves() if contains.lower() in json.dumps(s).lower()]
        return json.dumps([{k: s[k] for k in ("id", "what", "package", "who")} | {"kept": bool(s["old"]) and Path(s["old"]).is_file(), "was_new": not s["old"]}
                           for s in found[-most:]])

    @toolset_registry.tool_call(mode=WRITE)
    @staticmethod
    def undo_save(id: str) -> str:
        """Puts back the file an asset had before one save or deletion (list_saves). Only inside the paths given to the door's tool save_to.

        Args:
            id: The save's id.
        """
        found = [s for s in _saves() if s["id"] == id]
        if not found:
            raise ValueError("no save %s" % id)
        save = found[-1]
        paths = [p.strip().rstrip("/").lower() for p in os.environ.get("MA_SAVE_PATHS", "").split(";") if p.strip()]
        name = save["package"].lower()
        if not any(name == p or name.startswith(p + "/") for p in paths):
            raise PermissionError("%s is outside this chat's paths: call save_to first" % save["package"])
        if not save["old"]:
            raise ValueError("%s was new with that save: there is no older file. Its removal is a person's to do." % save["package"])
        old, file = Path(save["old"]), Path(save["file"])
        if not old.is_file():
            raise FileNotFoundError("the old file is no longer in the undo store")
        if file.is_file():   # what is there now is kept too, so an undo can be undone
            kept = UNDO / ("undo_of_%s%s" % (id, file.suffix))
            shutil.copy2(file, kept)
            with open(UNDO / "saves.jsonl", "a", encoding="utf-8") as f:
                f.write(json.dumps({"id": "undo_of_" + id, "what": "undo", "package": save["package"], "file": save["file"], "old": str(kept), "who": os.environ.get("MA_SAVE_WHO", "")}) + "\n")
        package = unreal.find_package(save["package"])
        if package:
            unreal.EditorLoadingAndSavingUtils.unload_packages([package])
        shutil.copy2(old, file)
        unreal.AssetRegistryHelpers.get_asset_registry().scan_files_synchronous([str(file)], True)
        unreal.load_package(save["package"])
        return "%s is as it was before %s" % (save["package"], id)
