"""Run with tools/unreal/live.py. Import ambientCG Asphalt 021, CC0.
https://ambientcg.com/view?id=Asphalt021
ASPHALT_ZIP may override the source location. No replacement of CityKit materials.
"""
from pathlib import Path
import os
import sys
import zipfile
import unreal

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools/unreal"))
import city_land as land

DEST = "/Game/Authored/Environment/Road332"
SOURCE = "Asphalt021_2K-PNG"
folder = ROOT / "work/gated/verify/P332/asphalt"
folder.mkdir(exist_ok=True, parents=True)
archive = Path(os.getenv("ASPHALT_ZIP", str(ROOT / "library/sources/textures" / (SOURCE + ".zip"))))
channels = [
    ("Color", "Aggregate", "TC_DEFAULT", "SAMPLERTYPE_COLOR"),
    ("NormalDX", "Bumps", "TC_NORMALMAP", "SAMPLERTYPE_NORMAL"),
    ("Roughness", "Finish", "TC_MASKS", "SAMPLERTYPE_MASKS"),
]
textures = []
with zipfile.ZipFile(archive) as z:
    for suffix, pin, compression, sampler in channels:
        name = SOURCE + "_" + suffix + ".png"
        path = folder / name
        path.write_bytes(z.read(name))
        tex = land.imported(path, DEST, "T_Road_" + suffix)
        tex.set_editor_property("compression_settings", getattr(unreal.TextureCompressionSettings, compression))
        tex.set_editor_property("srgb", suffix == "Color")
        land.save(tex)
        textures.append((tex, pin, sampler))

mat = land.made(DEST + "/M_Road", unreal.Material, unreal.MaterialFactoryNew())
mat.set_editor_property("used_with_instanced_static_meshes", True)
mat.set_editor_property("tangent_space_normal", False)
g = land.Graph(mat)
inputs = [("PosWS", g.node("WorldPosition"), ""), ("N", g.node("VertexNormalWS"), "")]
for tex, pin, sampler in textures:
    node = g.node("TextureObjectParameter", parameter_name=pin, texture=tex,
                  sampler_type=getattr(unreal.MaterialSamplerType, sampler))
    inputs.append((pin, node, ""))
# XY in cm keeps asphalt size and orientation consistent across scaled road segments.
# A second, broad sample from the same texture varies wear across long straight roads.
code = """
float2 uv = PosWS.xy / 440.0;
float3 base = Aggregate.Sample(AggregateSampler, uv).rgb;
float2 slope = Bumps.Sample(BumpsSampler, uv).rg * 2.0 - 1.0;
float rough = Finish.Sample(FinishSampler, uv).r;
float2 broad = float2(uv.x + uv.y, uv.y - uv.x) * 0.143;
float wear = saturate(Finish.Sample(FinishSampler, broad).r * 3.0 - 1.55);
float top = saturate(N.z);
WorldNormal = normalize(N + float3(slope * 0.72 * top, 0));
RoadRough = clamp(rough * 0.84 + wear * 0.18, 0.34, 0.96);
return lerp(float3(0.047,0.045,0.042), base * lerp(0.51,0.91,wear), top);
"""
one = unreal.CustomMaterialOutputType.CMOT_FLOAT1
three = unreal.CustomMaterialOutputType.CMOT_FLOAT3
shader = g.custom(code, inputs, three, (("WorldNormal", three), ("RoadRough", one)))
for pin, prop in (("", land.MP.MP_BASE_COLOR), ("WorldNormal", land.MP.MP_NORMAL), ("RoadRough", land.MP.MP_ROUGHNESS)):
    if not land.mel.connect_material_property(shader, pin, prop):
        raise RuntimeError("Cannot wire " + pin)
g.finish()
unreal.log("P332 road material saved")
