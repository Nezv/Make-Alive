"""Copied into the scratch project's Content/Python: Unreal runs it when the editor starts. With MA_JOB set
to a script's path, runs it once the editor is up and quits. (Paths with spaces break -ExecCmds.)"""
import os
import runpy
import traceback

import unreal

if os.environ.get("MA_JOB"):
    state = {"ticks": 0}

    def tick(_dt):
        state["ticks"] += 1
        if state["ticks"] != 60:
            return
        try:
            runpy.run_path(os.environ["MA_JOB"], run_name="__main__")
        except Exception:
            unreal.log_error("MAJOB failed: " + traceback.format_exc())
        unreal.unregister_slate_post_tick_callback(state["handle"])
        unreal.SystemLibrary.quit_editor()

    state["handle"] = unreal.register_slate_post_tick_callback(tick)
