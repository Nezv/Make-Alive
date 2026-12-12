import unreal
G = unreal.MutableGraphLib
for g in ("polo", "jeans", "boots", "overcoat"):
    for s in "FM":
        m = unreal.load_asset("/Game/Authored/Characters/Mutable/Wave3_M1/SKM_%s_%s" % (g, s))
        unreal.log("TRICHK %s_%s %s" % (g, s, list(G.triangle_counts(m))))
