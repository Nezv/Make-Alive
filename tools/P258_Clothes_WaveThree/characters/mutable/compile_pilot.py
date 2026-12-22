"""Compiles CO_Survivor_Pilot_F and _M (run build_pilot.py first) and logs the parameters. Mutable keeps only the parameters a compiled graph uses."""
import time
import unreal
G = unreal.MutableGraphLib
for s in ("F", "M"):
    co = unreal.load_asset("/Game/Authored/Characters/Mutable/CO_Survivor_Pilot_" + s)
    co.modify(); unreal.EditorAssetLibrary.save_loaded_asset(co)  # a new version id: the game keeps compiled data in the DDC by it and took a stale one (P258)
    # full optimisation, as a package has: the hide volumes' masks are worked out here and not for every survivor in the game
    t = time.time(); ok = G.compile_now(co, True)
    unreal.log("COMPILE %s ok=%s %.1fs params=%s" % (s, ok, time.time() - t, sorted(l.split(" :")[0] for l in G.list_parameters(co))))
    unreal.EditorAssetLibrary.save_loaded_asset(co)
