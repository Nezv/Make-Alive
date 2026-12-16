"""Compiles CO_Survivor_Pilot_F and _M (run build_pilot.py first) and logs the parameters. Mutable keeps only the parameters a compiled graph uses."""
import time
import unreal
G = unreal.MutableGraphLib
for s in ("F", "M"):
    co = unreal.load_asset("/Game/Authored/Characters/Mutable/CO_Survivor_Pilot_" + s)
    t = time.time(); ok = G.compile_now(co, False)
    unreal.log("COMPILE %s ok=%s %.1fs params=%s" % (s, ok, time.time() - t, sorted(l.split(" :")[0] for l in G.list_parameters(co))))
    unreal.EditorAssetLibrary.save_loaded_asset(co)
