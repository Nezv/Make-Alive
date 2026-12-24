"""P360: the experiments. Each is (label, commands on, commands that take it back); one thing at a time. plan(name) lays
them out as steps for session.py, with the unchanged baseline measured again after every EVERY experiments."""
EVERY = 4
AA_BACK = ["r.ScreenPercentage 0", "r.NGX.DLSS.Enable 0", "r.AntiAliasingMethod 2"]


def cv(label, name, on, off):
    return (label, [f"{name} {on}"], [f"{name} {off}"])


def dlss(label, percent):
    return (label, ["r.AntiAliasingMethod 4", "r.NGX.DLSS.Enable 1", f"r.ScreenPercentage {percent}"], AA_BACK)


UPSCALE = [
    dlss("DLSS Quality 67", 66.7), dlss("DLSS Balanced 58", 58), dlss("DLSS Performance 50", 50), dlss("DLAA 100", 100),
    ("TSR 100", ["r.NGX.DLSS.Enable 0", "r.AntiAliasingMethod 4"], AA_BACK),
    ("TSR 67", ["r.NGX.DLSS.Enable 0", "r.AntiAliasingMethod 4", "r.ScreenPercentage 66.7"], AA_BACK),
    ("TAA upscaling 67", ["r.NGX.DLSS.Enable 0", "r.ScreenPercentage 66.7"], AA_BACK),
    ("TAA upscaling 80", ["r.NGX.DLSS.Enable 0", "r.ScreenPercentage 80"], AA_BACK),
]

# what each part of the picture costs: taken out whole
OUT = [
    cv("no clouds", "r.VolumetricCloud", 0, 1),
    cv("no volumetric fog", "r.VolumetricFog", 0, 1),
    cv("no grass", "MA.City.Grass", 0, 2),
    cv("grass low", "MA.City.Grass", 1, 2),
    cv("no instanced meshes", "ShowFlag.InstancedStaticMeshes", 0, 2),
    cv("no decals", "ShowFlag.Decals", 0, 2),
    cv("no translucency", "ShowFlag.Translucency", 0, 2),
    cv("no skeletal meshes", "ShowFlag.SkeletalMeshes", 0, 2),
    cv("no hair strands", "r.HairStrands.Enable", 0, 1),
    cv("no Nanite buildings", "ShowFlag.NaniteMeshes", 0, 2),
    cv("Nanite off fallback", "r.Nanite", 0, 1),
    cv("no SSAO", "r.AmbientOcclusionLevels", 0, -1),
    cv("no distance field AO", "r.DistanceFieldAO", 0, 1),
    cv("no distance field shadows", "r.DistanceFieldShadowing", 0, 1),
    cv("no skin scattering", "r.SubsurfaceScattering", 0, 1),
    cv("no shadows", "r.ShadowQuality", 0, 5),
]

# settings that keep the thing and make it cheaper (SM5 look)
TUNE = [
    cv("SSR off", "r.SSR.Quality", 0, 3),
    cv("SSR low", "r.SSR.Quality", 1, 3),
    cv("HZB occlusion", "r.HZBOcclusion", 1, 0),
    cv("1 shadow cascade", "r.Shadow.CSM.MaxCascades", 1, 2),
    cv("shadow distance 0.35", "r.Shadow.DistanceScale", 0.35, 0.5),
    cv("shadow radius 0.08", "r.Shadow.RadiusThreshold", 0.08, 0.04),
    cv("view distance 0.7", "r.ViewDistanceScale", 0.7, 1),
    cv("mesh LOD 1.5x sooner", "r.StaticMeshLODDistanceScale", 1.5, 1),
    cv("mesh LOD 2.5x sooner", "r.StaticMeshLODDistanceScale", 2.5, 1),
    cv("body LOD bias 1", "r.SkeletalMeshLODBias", 1, 0),
    cv("cloud samples 0.5", "r.VolumetricCloud.ViewRaySampleMaxCount", 128, 768),
    cv("cloud low-res target", "r.VolumetricRenderTarget.Mode", 1, 0),
    cv("light distance 0.5", "r.LightMaxDrawDistanceScale", 0.5, 1),
    cv("bloom quality 3", "r.BloomQuality", 3, 5),
    cv("AO quality 1", "r.AmbientOcclusionMaxQuality", 20, 100),
    cv("anisotropy 4", "r.MaxAnisotropy", 4, 8),
]

# Lighting=6: the look with Lumen and virtual shadows
FULL = [
    cv("Lumen light off", "r.DynamicGlobalIlluminationMethod", 0, 1),
    cv("Lumen reflections to SSR", "r.ReflectionMethod", 2, 1),
    ("old shadows for virtual", ["r.Shadow.Virtual.Enable 0", "r.Shadow.DistanceScale 0.5"], ["r.Shadow.Virtual.Enable 1", "r.Shadow.DistanceScale 1"]),
    cv("GI quality High (2)", "sg.GlobalIlluminationQuality", 2, 3),
    cv("GI quality Medium (1)", "sg.GlobalIlluminationQuality", 1, 3),
    cv("reflections High (2)", "sg.ReflectionQuality", 2, 3),
    cv("reflections half res", "r.Lumen.Reflections.DownsampleFactor", 2, 1),
    cv("reflections only shiny", "r.Lumen.Reflections.MaxRoughnessToTrace", 0.2, -1),
    cv("light probes 32", "r.Lumen.ScreenProbeGather.DownsampleFactor", 32, 16),
    cv("no detail tracing", "r.Lumen.TraceMeshSDFs.Allow", 0, 1),
    cv("Lumen scene light /2", "r.LumenScene.DirectLighting.UpdateFactor", 64, 32),
    cv("shadow pages bias 0", "r.Shadow.Virtual.ResolutionLodBiasDirectional", 0, -1.5),
    cv("shadow pages bias 1", "r.Shadow.Virtual.ResolutionLodBiasDirectional", 1, -1.5),
    cv("shadow rays 4", "r.Shadow.Virtual.SMRT.RayCountDirectional", 4, 8),
    cv("shadow page pool 2048", "r.Shadow.Virtual.MaxPhysicalPages", 2048, 4096),
    cv("no grass (full look)", "MA.City.Grass", 0, 2),
    cv("shadow small things out", "r.Shadow.RadiusThreshold", 0.1, 0.04),
    cv("no page redraws (test)", "r.Shadow.Virtual.Cache.DebugSkipDynamicPageInvalidation", 1, 0),
]

# second round, SM5 look: what the repeated meshes and the clouds cost and how they get cheaper
MORE = [
    cv("whole screen (100 %)", "r.ScreenPercentage", 100, 0),
    cv("instances hidden behind", "r.InstanceCulling.OcclusionCull", 1, 0),
    cv("instances to 80 m", "foliage.MaxEndCullDistance", 8000, 0),
    cv("instances to 150 m", "foliage.MaxEndCullDistance", 15000, 0),
    cv("instance LOD sooner", "foliage.LODDistanceScale", 0.5, 1),
    cv("no small instances", "foliage.MinimumScreenSize", 0.005, 0.000005),
    cv("full depth pass", "r.EarlyZPassOnlyMaterialMasking", 0, 1),
    cv("cloud shadow rays 8", "r.VolumetricCloud.Shadow.ViewRaySampleMaxCount", 8, 80),
    cv("cloud rays 32", "r.VolumetricCloud.ViewRaySampleMaxCount", 32, 768),
    cv("cloud rays far 45 km", "r.VolumetricCloud.DistanceToSampleMaxCount", 45, 15),
    cv("clouds eighth size", "r.VolumetricRenderTarget.Scale", 0.5, 1),
    cv("clouds without rebuild", "r.VolumetricRenderTarget.Mode", 3, 0),
]
CHEAP5 = [("r.ViewDistanceScale", 0.7, 1), ("r.AmbientOcclusionMaxQuality", 20, 100), ("r.BloomQuality", 3, 5),
          ("r.VolumetricCloud.ViewRaySampleMaxCount", 32, 768)]
OLD_SHADOWS = [("r.Shadow.Virtual.Enable", 0, 1), ("r.Shadow.DistanceScale", 0.5, 1)]
GI1, SSR = [("sg.GlobalIlluminationQuality", 1, 3)], [("r.ReflectionMethod", 2, 1)]
BIAS = [("r.Shadow.Virtual.ResolutionLodBiasDirectional", 0, -1.5)]
R2 = [("sg.ReflectionQuality", 2, 3)]


def many(label, *groups):
    all_ = [c for g in groups for c in g]
    return (label, [f"{n} {on}" for n, on, _ in all_], [f"{n} {off}" for n, _, off in all_])


FULL_SCREEN = [("r.ScreenPercentage", 100, 0)]
DLSS_P = [("r.AntiAliasingMethod", 4, 2), ("r.NGX.DLSS.Enable", 1, 0), ("r.ScreenPercentage", 50, 0)]
SETS5 = [
    many("SM5 set", CHEAP5),
    many("SM5 set at 100 %", CHEAP5, FULL_SCREEN),
    many("SM5 at 100 %", FULL_SCREEN),
    many("SM5 set + DLSS 50", CHEAP5, DLSS_P),
]
SETS6 = [
    many("full at 100 %", FULL_SCREEN),
    many("light Lumen", GI1),
    many("light Lumen + pages", GI1, BIAS),
    many("light Lumen + SSR", GI1, SSR),
    many("light Lumen + old shadows", GI1, OLD_SHADOWS),
    many("the set", GI1, OLD_SHADOWS, SSR, CHEAP5),
    many("the set, virtual shadows", GI1, BIAS, R2, CHEAP5),
    many("the set at 100 %", GI1, OLD_SHADOWS, SSR, CHEAP5, FULL_SCREEN),
    many("light Lumen + DLSS 50", GI1, BIAS, DLSS_P),
    many("the set + DLSS 50", GI1, OLD_SHADOWS, SSR, CHEAP5, DLSS_P),
]

# third round: hidden instances left out (nothing seen changes), and the two sets worth recommending
HIDDEN = [("r.InstanceCulling.OcclusionCull", 1, 0)]
CLOUDS = [("r.VolumetricCloud.DistanceToSampleMaxCount", 45, 15)]
AO = [("r.AmbientOcclusionMaxQuality", 20, 100)]
FIX5 = HIDDEN + CLOUDS + AO
FIX6 = FIX5 + GI1 + BIAS + R2
NEAR = [many("hidden instances out", HIDDEN), many("hidden out at 100 %", HIDDEN, FULL_SCREEN), many("at 100 %", FULL_SCREEN)]
VIEWS5 = NEAR + [many("fix", FIX5), many("fix at 100 %", FIX5, FULL_SCREEN), many("fix, distance 0.7, at 100 %", FIX5, FULL_SCREEN, CHEAP5[:1])]
VIEWS6 = NEAR + [many("light Lumen", GI1), many("fix", FIX6), many("fix at 100 %", FIX6, FULL_SCREEN),
                 many("fix, old shadows", FIX5, GI1, R2, OLD_SHADOWS), many("fix, old shadows, at 100 %", FIX5, GI1, R2, OLD_SHADOWS, FULL_SCREEN),
                 many("fix, old shadows + SSR", FIX5, GI1, SSR, OLD_SHADOWS)]

QUIET = ["MA.Zombie.PoolSize 0", "MA.Zombie.ActiveCap 0", "MA.NPC.Groups 0"]  # given in the menu: the pool is read once when the city starts


# printed into the log at the start of every plan, so the "back" values above can be checked against the game's own
ASK = """r.SSR.Quality r.HZBOcclusion r.Shadow.CSM.MaxCascades r.Shadow.DistanceScale r.Shadow.RadiusThreshold r.ViewDistanceScale
r.StaticMeshLODDistanceScale r.SkeletalMeshLODBias r.VolumetricCloud.ViewRaySampleMaxCount r.VolumetricRenderTarget.Mode
r.VolumetricRenderTarget r.LightMaxDrawDistanceScale r.BloomQuality r.AmbientOcclusionMaxQuality r.AmbientOcclusionLevels r.MaxAnisotropy
r.VolumetricFog r.VolumetricFog.GridSizeZ r.Shadow.MaxCSMResolution MA.City.Grass r.DistanceFieldAO r.DistanceFieldShadowing
r.SubsurfaceScattering r.ShadowQuality r.HairStrands.Enable r.Nanite r.AntiAliasingMethod r.NGX.DLSS.Enable r.ScreenPercentage
r.Shadow.Virtual.Enable r.DynamicGlobalIlluminationMethod r.ReflectionMethod r.Streaming.PoolSize r.Shadow.Virtual.MaxPhysicalPages
r.Shadow.Virtual.ResolutionLodBiasDirectional r.Lumen.ScreenProbeGather.DownsampleFactor r.Lumen.HardwareRayTracing
r.Lumen.TraceMeshSDFs.Allow r.LumenScene.SurfaceCache.AtlasSize r.LumenScene.DirectLighting.UpdateFactor MA.Zombie.ActiveCap
r.Shadow.Virtual.SMRT.RayCountDirectional r.Lumen.Reflections.DownsampleFactor r.Lumen.AsyncCompute t.MaxFPS r.Lumen.Reflections.MaxRoughnessToTrace
sg.ShadowQuality sg.GlobalIlluminationQuality sg.ReflectionQuality sg.TextureQuality r.Lumen.FinalGatherMethod r.VSync
foliage.MinimumScreenSize foliage.LODDistanceScale foliage.MaxEndCullDistance r.InstanceCulling.OcclusionCull r.EarlyZPassOnlyMaterialMasking
r.VolumetricCloud.Shadow.ViewRaySampleMaxCount r.VolumetricCloud.DistanceToSampleMaxCount r.VolumetricRenderTarget.Scale r.EarlyZPass""".split()


def steps(experiments):
    out, back = [{"label": "base", "cmds": ["MA.Dev.GodMode 1"] + ASK}], []
    for i, (label, on, off) in enumerate(experiments):
        if i and i % EVERY == 0:
            out.append({"label": f"base {i // EVERY + 1}", "cmds": back})
            back = []
        out.append({"label": label, "cmds": back + on})
        back = off
    out.append({"label": "base end", "cmds": back})
    return out


# the game thread: more zombies step by step, then what each part of them costs
CROWD = [
    {"label": "as played", "cmds": ["MA.Dev.GodMode 1"] + ASK},
    {"label": "as played 2", "cmds": []},
    {"label": "32 more hunt", "cmds": ["MA.SpawnZombies 32 mix hunt"]},
    {"label": "32 more hunt 2", "cmds": ["MA.ZombieList"]},
    {"label": "64 more hunt", "cmds": ["MA.SpawnZombies 32 mix hunt"]},
    {"label": "64 more hunt 2", "cmds": ["MA.ZombieList"]},
    {"label": "crowd: anim half rate", "cmds": ["a.URO.Enable 1", "a.URO.ForceAnimRate 2"]},
    {"label": "crowd: anim back", "cmds": ["a.URO.ForceAnimRate 0"]},
    {"label": "crowd: frozen", "cmds": ["MA.Dev.FreezeZombies 1"]},
    {"label": "crowd: unfrozen", "cmds": ["MA.Dev.FreezeZombies 0"]},
    {"label": "crowd: all killed", "cmds": ["MA.KillAllZombies"]},
    {"label": "after the kill", "cmds": []},
    {"label": "after the kill 2", "cmds": []},
]

PLAY = [("as played", ["MA.Dev.GodMode 1"], []), ("as played 2", [], [])]


def row(experiments):
    """Steps in order without going back to the unchanged game: for sessions that are compared with another session."""
    out, back = [], []
    for label, on, off in experiments:
        out.append({"label": label, "cmds": back + on})
        back = off
    return out




def abab(on_label, switches, turns=6):
    """One switch, live, many short turns against the unchanged game: the card's clock jumps with its heat."""
    on = many(on_label, switches)
    out = [("base", ["MA.Dev.GodMode 1"] + ASK, [])]
    for i in range(turns):
        out += [(f"{on_label} {i + 1}", on[1], on[2]), (f"base {i + 2}", [], [])]
    return out


def toggled(experiments):
    out, back = [], []
    for label, on, off in experiments:
        out.append({"label": label, "cmds": back + on})
        back = off
    return out


# a build against the one before it: the street as played, then a fight in it
FIGHT = row(PLAY + [("fight", ["MA.SpawnZombies 24 mix hunt"], []), ("fight 2", [], [])])



def pan(label, *cmds):
    """The camera swings 80 degrees and steps 6 m aside in 40 frames, a picture every fourth: what pops in late?"""
    return {"label": label, "cmds": list(cmds), "at": [(30, "MA.Verify.Pan 2 15 40")] + [(30 + i, "Shot") for i in range(4, 40, 4)]}


PAN = [pan("all drawn", "MA.Dev.GodMode 1", "r.InstanceCulling.OcclusionCull 0"), pan("hidden out", "r.InstanceCulling.OcclusionCull 1"),
       pan("all drawn again", "r.InstanceCulling.OcclusionCull 0")]

# many ragdolls at once, at 30 FPS (the longest step one physics pass takes): pictures as they fall and after
RAGDOLLS = [{"label": "come", "cmds": ["MA.Dev.GodMode 1", "t.MaxFPS 30", "MA.SpawnZombies 24 mix hunt"]},
            {"label": "killed", "cmds": ["MA.KillAllZombies"], "at": [(i, "Shot") for i in (4, 10, 20, 40, 90, 200)]}]

PLANS = {
    "ragdolls": RAGDOLLS,
    "pan": PAN,
    "fight": FIGHT,
    "row3": toggled(abab("hidden instances out", HIDDEN)),
    "row6": toggled(abab("clouds and AO", CLOUDS + AO)),
    "row6long": toggled(abab("clouds and AO", CLOUDS + AO, 16)),
    "row4": toggled(abab("light Lumen", GI1)),
    "crowd": CROWD,
    "play5": row(PLAY + [many("fix", FIX5), many("fix at 100 %", FIX5, FULL_SCREEN)]),
    "play6": row(PLAY + [many("fix", FIX6), many("fix at 100 %", FIX6, FULL_SCREEN)]),
    "base": steps([cv("at 100 %", "r.ScreenPercentage", 100, 0)]),
    "more": steps(MORE + SETS5),
    "views5": steps(VIEWS5),
    "views6": steps(VIEWS6),
    "sets6": steps(SETS6),
    "trace": [{"label": "as played", "cmds": ["MA.Dev.GodMode 1", "Trace.Resume"]},
              {"label": "horde comes", "cmds": ["MA.SpawnZombies 32 mix hunt", "MA.SpawnZombies 32 mix hunt"]},
              {"label": "horde", "cmds": []}, {"label": "stopped", "cmds": ["Trace.Stop"]}],
    # the processor's side of the full look: the fixed picture first, then what lightens the render thread
    "render6": row([("fix", ["MA.Dev.GodMode 1", "Trace.Resume"] + many("", FIX6)[1], []), ("stopped", ["Trace.Stop"], [])]) + steps([
        cv("hair cards for strands", "r.HairStrands.Enable", 0, 1),
        cv("shadow small things out", "r.Shadow.RadiusThreshold", 0.1, 0.04),
        many("old shadows", OLD_SHADOWS),
        cv("Nanite off", "r.Nanite", 0, 1),
        cv("view distance 0.6", "r.ViewDistanceScale", 0.6, 1),
        cv("no distance field shadows", "r.DistanceFieldShadowing", 0, 1),
        cv("no grass", "MA.City.Grass", 0, 2),
        cv("no Lumen light", "r.DynamicGlobalIlluminationMethod", 0, 1),
    ]),
    "loading": [{"label": "loading", "cmds": ["Trace.Resume"]}, {"label": "stopped", "cmds": ["Trace.Stop"]}],
    "upscale": steps(UPSCALE),
    "out": steps(OUT),
    "tune": steps(TUNE),
    "full": steps(FULL),
    "sm5": steps(UPSCALE + OUT + TUNE),
    "sm6": steps(FULL + UPSCALE[:4] + OUT[:10]),
}
