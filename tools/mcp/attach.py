"""In the editor, once after it opens (tools/unreal/live.py runs it): our own toolset into Epic's registry."""
import sys
import types
from pathlib import Path

import unreal

NAME = "make_alive"
path = Path(__file__).resolve().parent / "make_alive_tools.py"
# Not an import: live_editor.py forgets the modules of tools/ after every script, and Epic's registry drops a toolset whose class is gone.
module = types.ModuleType(NAME)
sys.modules[NAME] = module
exec(compile(path.read_text(encoding="utf-8"), str(path), "exec"), module.__dict__)
unreal.ToolsetRegistry.register_toolset_class(module.MakeAliveTools)
unreal.log("MATOOLS registered %s" % NAME)
