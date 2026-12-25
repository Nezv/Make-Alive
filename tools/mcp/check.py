"""Does the door still keep its promises? python tools/mcp/check.py   (after a new engine, or a change here; about a minute with the editor open)

The address Epic's server listens on, a web page's call, what is off, a save without leave, one with it, undo, and delete."""
import json
import re
import subprocess
import time

import door

ROOM = "/Game/ToolsCheck"
MAKE = '''import unreal
lib = unreal.EditorAssetLibrary
P = "%s/M_Check"
m = unreal.load_asset(P) if lib.does_asset_exist(P) else unreal.AssetToolsHelpers.get_asset_tools().create_asset("M_Check", "%s", unreal.Material, unreal.MaterialFactoryNew())
''' % (ROOM, ROOM)
bad = []


def say(what, ok, more=""):
    print("%-6s %s %s" % ("ok" if ok else "WRONG", what, more), flush=True)
    if not ok:
        bad.append(what)


def ask(name, args):
    said, wrong = door.call(name, args)
    return "\n".join(p.get("text", "") for p in said), wrong


def script(code):
    return ask("editor", {"code": MAKE + code})[0]


def tool(name, **args):
    return ask("call_tool", {"tool_name": name, "arguments": args})


def main():
    text, wrong = tool("EditorToolset.AssetToolset.Exists", path="/Engine/BasicShapes/Cube")
    say("Epic's tools answer", not wrong and "true" in text, text[:200] if wrong else "")
    port = int((door.LIVE / "mcp.port").read_text())
    rows = [ln.split() for ln in subprocess.run(["netstat", "-ano", "-p", "TCP"], capture_output=True, text=True).stdout.splitlines() if "LISTENING" in ln]
    heard = [r[1] for r in rows if r[1].endswith(":%d" % port)]
    say("listens on this PC only", heard == ["127.0.0.1:%d" % port], str(heard))
    import http.client
    link = http.client.HTTPConnection("127.0.0.1", port, timeout=20)
    link.request("POST", "/mcp", b"{}", {"Content-Type": "application/json", "Origin": "https://example.com"})
    code = link.getresponse().status
    say("a web page is turned away", code == 403, str(code))

    out = door.OUT / "check_names.json"
    script('''import json
open(r"%s", "w").write(json.dumps([t["name"] for s in json.loads(unreal.ToolsetRegistry.get_all_toolset_json_schemas()) for t in s["tools"]]))
''' % out)
    names = json.loads(out.read_text())
    out.unlink()
    off = json.loads((door.HERE / "policy.json").read_text(encoding="utf-8"))["off"]
    on = [n for n in names if any(o.lower() in n.lower() for o in off)]
    say("what is off is off", not on and len(names) > 500, "%d tools on%s" % (len(names), "; " + ", ".join(on[:5]) if on else ""))
    more = [n for n in names if re.search(r"(Asset|File|Shell|Project|Plugin)\w*\.(Delete|Run|Write|Download)\w*$", n)]
    print("       worth a look:", ", ".join(more) or "nothing")

    save = 'print("SAVED", lib.save_asset(P, only_if_is_dirty=False))\n'
    say("no save without save_to", "SAVED False" in script(save))
    ask("save_to", {"paths": [ROOM], "who": "the door's own check"})
    first = script('m.set_editor_property("two_sided", True)\n' + save)
    second = script('m.set_editor_property("two_sided", False)\n' + save)
    say("a save inside its paths", "SAVED True" in first and "SAVED True" in second)
    say("none outside them", "SAVED False" in script('o = unreal.load_asset("/Game/Authored/Environment/Doors/M_DoorLeaf")\nprint("SAVED", lib.save_loaded_asset(o, False))\n'))
    saves = json.loads(json.loads(tool("PythonTypes.MakeAliveTools.list_saves", contains=ROOM)[0].splitlines()[0])["returnValue"])
    tool("PythonTypes.MakeAliveTools.undo_save", id=saves[-1]["id"])
    say("undo", "SIDES True" in script('print("SIDES", unreal.load_asset(P).get_editor_property("two_sided"))'))
    gone = 'print("GONE", lib.delete_asset(P))\n'
    say("no delete without leave", "GONE False" in script(gone))
    ask("save_to", {"paths": [ROOM], "who": "the door's own check", "delete": True})
    say("delete with it", "GONE True" in script(gone + 'lib.delete_directory("%s")\n' % ROOM))
    door.CHAT.give_back()
    print("all kept" if not bad else "%d WRONG" % len(bad))
    return 1 if bad else 0


if __name__ == "__main__":
    began = time.time()
    end = main()
    print("%d s" % (time.time() - began))
    raise SystemExit(end)
