"""Runs build_hero.py in the editor itself, in a window (CLAUDE.md), not in the commandlet: the MetaHuman build bakes textures with
TextureGraph, which a commandlet never starts ('TextureGraph engine is not initialised'), so the build left only the Blueprint behind.
Waits for the editor to be up, builds, lets the baking finish, saves, closes the editor.
In the editor kept open (tools/unreal/live.py) it stays open. A rebuild starts from a fresh one: live.py stop, delete
unreal/Content/Characters/Hero/MetaHumans, then live.py run this script."""
import runpy
import traceback
from pathlib import Path

import unreal

HERE = Path(__file__).resolve().parent
state = {'ticks': 0, 'built': False}
KEPT = globals().get('LIVE')
done = KEPT.defer() if KEPT else None


def tick(_dt):
    state['ticks'] += 1
    if not state['built']:
        if state['ticks'] < 120:  # the editor finishes opening first
            return
        state['built'], state['ticks'] = True, 0
        try:
            runpy.run_path(str(HERE / 'build_hero.py'), run_name='__main__')
        except Exception:
            unreal.log_error(traceback.format_exc())
        return
    if state['ticks'] < 900:  # the texture bakes and mesh builds that go on in the background
        return
    unreal.unregister_slate_post_tick_callback(handle)
    unreal.EditorAssetLibrary.save_directory('/Game/Characters/Hero', only_if_is_dirty=True, recursive=True)
    unreal.log('HERO window run done')
    if done:
        done()
    else:
        unreal.SystemLibrary.quit_editor()


handle = unreal.register_slate_post_tick_callback(tick)
