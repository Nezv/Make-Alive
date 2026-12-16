"""Runs the rain's asset script inside an open editor window (so Nez can watch), writes the outcome to the log, quits.

    UnrealEditor.exe <project> -ExecCmds="py '<this file>'"
"""
import os
import runpy
import traceback

import unreal

HERE = os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals() else "C:/Users/Nez/Desktop/GitHub/Make Alive/tools/P246_RainAndGlass_WaveOne/S094"
try:
    runpy.run_path(os.path.join(HERE, "assets.py"), run_name="__main__")
    unreal.log("RAINRUN ok")
except Exception:
    unreal.log_error("RAINRUN FAILED\n" + traceback.format_exc())
unreal.SystemLibrary.execute_console_command(unreal.EditorLevelLibrary.get_editor_world(), "QUIT_EDITOR")
