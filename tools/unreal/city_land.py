"""Unreal editor: the seeded city's photo ground and its grass clumps (P320) into /Game/CityKit. city_kit.py runs it
after its own ground().

    /Game/CityKit/Ground/T_Ground_{Colour,Normal,Rough}   one surface each, from assets/textures/ground (fetch.py;
                                                           P333 adds four from tools/P333_Ground_WaveTwo/convert.py)
    /Game/CityKit/Materials/M_CityLand                    the ground: the surfaces blended by the mesh's vertex colours
                                                          (FMACityGroundMap) and by slope, rock triplanar on
                                                          the steep, a wet band at the water. MI_CityGrass (the land),
                                                          MI_CityLawn, MI_CityPasture and MI_CityDirt are its instances
                                                          (MI_CityDirt, what the runtime's dirt roads and farm tracks
                                                          ask for, draws the gravel layer since P333)
    /Game/CityKit/Materials/M_CityBlade, MI_CityBlade_*   the clumps: two-sided, in the wind, parted by whoever walks
    /Game/CityKit/Grass/<kit>[_lod1]/<kit>[_lod1]         turf patches (assets/foliage/turf, turf.py) and two tufts
                                                          of assets/foliage/groundcover (P141)
    /Game/CityKit/Materials/M_CityRoad                   P339: the asphalt roads: the same arrays' worn asphalt (8)
                                                          with cracked/damaged patches (9), world-space, across-road
                                                          wheel wear and dust, 4 base samples + 2 inside broken
                                                          patches (P346; MACityRuntimeParts.cpp Dress prefers it,
                                                          M_Road stays the fallback)
"""
from pathlib import Path

import unreal

ROOT = Path(__file__).resolve().parents[2]
TEXTURES = ROOT / "assets/textures/ground"
FOLIAGE = ROOT / "assets/foliage"
GROUND = "/Game/CityKit/Ground"
GRASS = "/Game/CityKit/Grass"
MATERIALS = "/Game/CityKit/Materials"
MPC = "/Game/Authored/Environment/Foliage/MPC_FoliageInteraction"

assets = unreal.EditorAssetLibrary
mel = unreal.MaterialEditingLibrary
tools = unreal.AssetToolsHelpers.get_asset_tools()
MP = unreal.MaterialProperty

# the layers, in the shader's order: how many metres one picture covers, and its tint (linear). The tints take each
# photo's own mean (fetch.py's sets) to a daylight albedo: green grass, a pale stony trail, mossy forest floor, pale dry
# river pebbles, grey layered rock (library/references/ref_terrain_{1,2}.png). Nothing overrides them at run time.
# P333 appends four layers after the first six, so indices 0-5 (and Only 0-5) mean what they always did:
#   6 gravel           farm tracks, dirt roads (MI_CityDirt = Only 6) and their shoulders
#   7 forest_floor     where the wood is (vertex colour green); layer 3 stays for Only = 3
#   8 asphalt_worn     old road edges and lot aprons (the bare axis' 0.88-0.94 plateau)
#   9 asphalt_damaged  broken patches inside the asphalt (the bare axis' 0.955-1 plateau)
LAYERS = (
    ("meadow", 2.4, (0.47, 0.80, 0.50)),          # forrest_ground_01 -> ~(0.135, 0.20, 0.06)
    ("lawn", 2.2, (0.37, 0.79, 0.48)),            # leafy_grass       -> ~(0.115, 0.185, 0.05)
    ("dirt", 2.6, (1.10, 1.30, 1.50)),            # rocky_trail       -> ~(0.33, 0.29, 0.22)
    ("forest", 3.0, (0.38, 0.62, 0.88)),          # forest_leaves_02  -> ~(0.11, 0.11, 0.05)
    ("shore", 3.2, (1.25, 1.40, 1.55)),           # ganges_river_pebbles, a little larger than life: cobbles
    ("rock", 6.0, (2.60, 3.10, 3.70)),            # dark_rock_02 (very dark) -> ~(0.11, 0.105, 0.095); triplanar
    ("gravel", 2.8, (1.35, 2.44, 4.05)),          # gravel_road       -> ~(0.26, 0.24, 0.205)  (P333)
    ("forest_floor", 3.0, (0.31, 0.48, 0.60)),    # forest_floor      -> ~(0.115, 0.108, 0.062) (P333)
    ("asphalt_worn", 4.0, (1.41, 2.05, 2.78)),    # worn_asphalt      -> ~(0.088, 0.084, 0.078) (P333)
    ("asphalt_damaged", 4.5, (0.53, 0.53, 0.50)), # AsphaltDamage001  -> ~(0.125, 0.120, 0.112) (P333)
)
# the slabs that are one surface only: instance -> layer. P333: MI_CityDirt is what MACityRuntime.cpp dresses the
# dirt roads and farm tracks with, and it now draws the gravel road (6); the old dirt photo (2) is still the land's
# worn verges and stony patches.
SLABS = {"Grass": -1, "Lawn": 1, "Pasture": 0, "Dirt": 6}

# Inputs: Position (world), Normal (vertex), Depth, VC (vertex colour: R lawn, G wood, B shore, A the bare-ground axis),
# Only (-1: blend; else that layer alone), Tile0..9 (metres), Tint0..9, and the three texture arrays.
# Outputs: the colour, OutNormal (world), OutRough, OutSpec.
LAND_CODE = """struct FLand
{
	float H(float2 C)
	{
		uint2 Q = uint2(int2(C)) * uint2(1597334673u, 3812015801u);
		return float((Q.x ^ Q.y) * 1597334673u) * (1.0 / 4294967295.0);
	}
	float N(float2 P)
	{
		float2 I = floor(P), F = P - I;
		F = F * F * (3.0 - 2.0 * F);
		return lerp(lerp(H(I), H(I + float2(1, 0)), F.x), lerp(H(I + float2(0, 1)), H(I + float2(1, 1)), F.x), F.y);
	}
};
FLand G;
float3 Wp = Position;
float2 P = Wp.xy;
float3 Dp = ddx(Wp), Ep = ddy(Wp);
float3 Nv = normalize(Normal);
OutNormal = Nv;
OutRough = 0.9;
OutSpec = 0.22;
float W[10] = { 0, 0, 0, 0, 0, 0, 0, 0, 0, 0 };
float Wet = 0.0;
// the blend's edges broken up, so the 10 m corners they are kept on do not show (P339: shared with parks)
float Ragged = (G.N(P / 420.0) - 0.5) * 0.7 + (G.N(P / 110.0 + 31.0) - 0.5) * 0.4;
if (Only < -0.5)
{
	float Lawn = smoothstep(0.3, 0.7, VC.r + Ragged);
	// P339: forest floor reaches out sooner under the trees so the wood's floor reads at a glance
	float Wood = smoothstep(0.20, 0.55, VC.g + Ragged);
	float Shore = smoothstep(0.3, 0.7, VC.b + Ragged * 0.6);
	// P333: the alpha byte is a bare-ground axis: 0 grass, 0-0.70 earth (the old worn verges and stony patches),
	// 0.70-0.74 fade to gravel, 0.74-0.84 gravel, 0.84-0.88 fade to worn asphalt, 0.88-0.94 worn asphalt,
	// 0.94-0.955 fade to damaged asphalt, 0.955-1 damaged asphalt. FMACityGroundMap::Blend packs the kinds into
	// it with a lerp chain; a fade from one kind to grass wears through the next (asphalt, gravel, earth).
	float Bn = (G.N(P / 130.0 + 9.0) - 0.5) * 0.022 + (G.N(P / 31.0 + 23.0) - 0.5) * 0.012;
	float V = saturate(Bare) + Bn;
	float Gravel = smoothstep(0.70, 0.74, V) * (1.0 - smoothstep(0.84, 0.88, V));
	float Worn = smoothstep(0.84, 0.88, V) * (1.0 - smoothstep(0.94, 0.955, V));
	float Broken = smoothstep(0.94, 0.955, V);
	float Dirt = smoothstep(0.3, 0.7, Bare + Ragged) * (1.0 - smoothstep(0.70, 0.74, V));
	// steep hillsides show earth where no bare-ground layer was laid
	Dirt = max(Dirt, smoothstep(0.90, 0.80, Nv.z + Ragged * 0.05) * (1.0 - saturate(Gravel + Worn + Broken)));
	float Rock = smoothstep(0.84, 0.72, Nv.z + Ragged * 0.06);
	float Left = 1.0;
	W[5] = Rock * Left;	Left -= W[5];
	W[4] = Shore * Left;	Left -= W[4];
	// the bare ground lies over the meadow grass and under the wood
	W[2] = Dirt * Left;		Left -= W[2];
	W[6] = Gravel * Left;	Left -= W[6];
	W[8] = Worn * Left;		Left -= W[8];
	W[9] = Broken * Left;	Left -= W[9];
	// P333: under the trees the forest floor (7); layer 3 keeps its place for Only = 3
	W[7] = Wood * Left;	Left -= W[7];
	W[1] = Lawn * Left;	Left -= W[1];
	W[0] = Left;
	// the waterline: VC.b is highest at the water's edge (FMACityGroundMap), the sea's or a river's up in the hills
	Wet = smoothstep(0.62, 0.97, VC.b + Ragged * 0.12);
}
else
{
	W[clamp(int(Only + 0.5), 0, 9)] = 1.0;
	// P339: park greensward (MI_CityLawn has Park = 1): lawn broken by leaf-litter forest floor under the park's
	// trees and worn earth/gravel footpaths, from world-space noise (a slab has no per-corner blend of its own)
	[branch]
	if (Park > 0.5)
	{
		float Leaf = smoothstep(0.50, 0.70, G.N(P / 190.0 + 5.0) * 0.55 + G.N(P / 52.0 + 11.0) * 0.45 + Ragged * 0.45);
		float Path = smoothstep(0.60, 0.72, G.N(P / 110.0 + 29.0) * 0.60 + G.N(P / 26.0 + 7.0) * 0.40 + Ragged * 0.25);
		for (int j = 0; j < 10; j++)
		{
			W[j] = 0.0;
		}
		W[2] = Path * 0.70;
		W[6] = Path * 0.30;
		W[7] = Leaf * (1.0 - Path);
		W[1] = (1.0 - Leaf) * (1.0 - Path);
	}
}
float Tile[10] = { Tile0, Tile1, Tile2, Tile3, Tile4, Tile5, Tile6, Tile7, Tile8, Tile9 };
float3 Tint[10] = { Tint0, Tint1, Tint2, Tint3, Tint4, Tint5, Tint6, Tint7, Tint8, Tint9 };
float Far = smoothstep(1200.0, 6000.0, Depth);
// rock is projected from all three sides (triplanar), so a cliff is never a smear
float3 Tri = pow(abs(Nv), 4.0);
Tri /= max(Tri.x + Tri.y + Tri.z, 0.0001);
float3 C = float3(0, 0, 0);
float3 Lean = float3(0, 0, 0);
float Rough = 0.0;
// P346: two samples per active layer (colour + bump). The second, large colour picture and the roughness
// sample are gone: the broad world noise below hides the repeat and roughness comes from the colour's luminosity.
[unroll]
for (int i = 0; i < 10; i++)
{
	[branch]
	if (W[i] > 0.004)
	{
		float Cm = Tile[i] * 100.0;
		float3 Ci = float3(0, 0, 0);
		float3 Li = float3(0, 0, 0);
		float Ri = 0.0;
		float Si = 0.0;
		[branch]
		if (i == 5)
		{
			// rock: projected from the three sides (triplanar), colour + bump per side
			[unroll]
			for (int k = 0; k < 3; k++)
			{
				float Wk = k == 0 ? Tri.x : (k == 1 ? Tri.y : Tri.z);
				[branch]
				if (Wk > 0.02)
				{
					// the picture's two axes in the world: across (U) and, on a wall, downwards (V)
					float3 Au = k == 0 ? float3(0, Nv.x < 0.0 ? -1.0 : 1.0, 0) : (k == 1 ? float3(Nv.y < 0.0 ? 1.0 : -1.0, 0, 0) : float3(1, 0, 0));
					float3 Av = k == 2 ? float3(0, 1, 0) : float3(0, 0, -1);
					float2 Q = float2(dot(Wp, Au), dot(Wp, Av)) / Cm;
					float2 Qx = float2(dot(Dp, Au), dot(Dp, Av)) / Cm;
					float2 Qy = float2(dot(Ep, Au), dot(Ep, Av)) / Cm;
					float3 Cs = Colour.SampleGrad(ColourSampler, float3(Q, i), Qx, Qy).rgb;
					float2 Bump = Bumps.SampleGrad(BumpsSampler, float3(Q, i), Qx, Qy).rg * 2.0 - 1.0;
					Ci += Wk * Cs;
					Li += Wk * (Bump.x * Au + Bump.y * Av);
					Si += Wk;
				}
			}
			float Lum = dot(Ci / max(Si, 0.0001), float3(0.2126, 0.7152, 0.0722));
			Ri = saturate(0.80 - Lum * 0.9);
		}
		else
		{
			float2 Q = P / Cm;
			float2 Qx = Dp.xy / Cm;
			float2 Qy = Ep.xy / Cm;
			float3 Cs = Colour.SampleGrad(ColourSampler, float3(Q, i), Qx, Qy).rgb;
			float2 Bump = Bumps.SampleGrad(BumpsSampler, float3(Q, i), Qx, Qy).rg * 2.0 - 1.0;
			Ci = Cs;
			Li = float3(Bump.x, Bump.y, 0.0);
			Si = 1.0;
			float Lum = dot(Cs, float3(0.2126, 0.7152, 0.0722));
			Ri = saturate(0.50 + (0.32 - Lum) * 1.15);
		}
		Si = max(Si, 0.0001);
		Ri /= Si;
		// dry pebbles stay matt
		Ri = i == 4 ? lerp(0.78, 0.88, Ri) : Ri;
		C += W[i] * Tint[i] * (Ci / Si);
		Lean += W[i] * (Li / Si);
		Rough += W[i] * Ri;
	}
}
// wide, slow changes of light and dryness, kept green
float Broad = G.N(P / 2600.0 + 71.0) * 0.65 + G.N(P / 850.0 + 13.0) * 0.35;
C *= lerp(float3(0.84, 0.86, 0.84), float3(1.14, 1.12, 1.04), Broad);
// the wet band along the water: darker, glossier, a little more specular, the gaps filled
C *= lerp(1.0, 0.48, Wet);
Lean *= lerp(1.0, 0.25, Far) * (1.0 - 0.35 * Wet);
float3 Flat = Lean - Nv * dot(Lean, Nv);
// P339: stronger relief and matte/glossy contrast so the photo layers do not read as flat paint
OutNormal = normalize(Nv + Flat * 1.35);
OutRough = lerp(saturate(0.5 + (Rough - 0.5) * 1.18), 0.18, Wet);
OutSpec = lerp(0.22, 0.55, Wet);
return C;"""

# P339: the asphalt roads (M_CityRoad). Two slices of the same arrays: 8 worn asphalt, 9 damaged/cracked asphalt.
# P346 diet: four always-on samples (worn colour, normal, roughness + damaged colour) and two damaged normal/roughness
# samples inside a [branch] on Dmg (only broken patches execute them), world-space so slabs, junctions and rotated road
# segments join without seams; across-road wheel tracks and edge dust from the cube's local Y; broken patches from
# value noise gathered along edges and wheel tracks. TintWorn/TintDamaged are LAYERS 8/9 tints.
ROAD_CODE = """struct FRoad
{
	float H(float2 C)
	{
		uint2 Q = uint2(int2(C)) * uint2(1597334673u, 3812015801u);
		return float((Q.x ^ Q.y) * 1597334673u) * (1.0 / 4294967295.0);
	}
	float N(float2 P)
	{
		float2 I = floor(P), F = P - I;
		F = F * F * (3.0 - 2.0 * F);
		return lerp(lerp(H(I), H(I + float2(1, 0)), F.x), lerp(H(I + float2(0, 1)), H(I + float2(1, 1)), F.x), F.y);
	}
};
FRoad R;
float3 Wp = Position;
float2 P = Wp.xy;
float3 Nv = normalize(Normal);
// turned, slightly elongated tile so neighbouring road segments never line up on the same grid
float2 UvA = float2(P.x * 0.82 - P.y * 0.57, P.x * 0.57 + P.y * 0.82) / float2(400.0, 520.0);
float2 UvB = float2(P.x * 0.50 + P.y * 0.87, -P.x * 0.87 + P.y * 0.50) / 450.0 + 0.37;
float2 DxA = ddx(UvA), DyA = ddy(UvA);
float2 DxB = ddx(UvB), DyB = ddy(UvB);
// P346: four base samples (worn colour/bump/rough + damaged colour); the two damaged bump/rough samples are
// taken only inside broken patches below (P339 keeps its six-sample contract, the shader executes ~4 per pixel).
float3 WornC = Colour.SampleGrad(ColourSampler, float3(UvA, 8.0), DxA, DyA).rgb;
float2 WornB = Bumps.SampleGrad(BumpsSampler, float3(UvA, 8.0), DxA, DyA).rg * 2.0 - 1.0;
float WornR = Rougher.SampleGrad(RougherSampler, float3(UvA, 8.0), DxA, DyA).r;
float3 DamC = Colour.SampleGrad(ColourSampler, float3(UvB, 9.0), DxB, DyB).rgb;
// across the slab: 0 at the crown, 1 at the kerb (a road is a cube stretched along local X)
float V = saturate(abs(Local.y) / 50.0);
float2 Off = (float2(V, V) - float2(0.22, 0.78)) / 0.085;
float Track = (exp(-Off.x * Off.x) + exp(-Off.y * Off.y)) * (0.7 + 0.3 * R.N(P / 300.0 + 41.0));
// broad wear: big dark/bleached blotches hide the 4 m repeat of the photo
float Broad = R.N(P / 1700.0 + 71.0) * 0.6 + R.N(P / 480.0 + 13.0) * 0.4;
// cracked/damaged patches gather along the edges and wheel tracks
float DmgN = R.N(P / 820.0 + 17.0) * 0.55 + R.N(P / 260.0 + 43.0) * 0.45 + (R.N(P / 47.0 + 61.0) - 0.5) * 0.12;
float EdgePush = smoothstep(0.52, 0.95, V) * 0.10 + Track * 0.09;
float Dmg = smoothstep(0.60, 0.68, DmgN + EdgePush);
float2 DamB = WornB;
float DamR = saturate(WornR + 0.05);
[branch]
if (Dmg > 0.05)
{
	DamB = Bumps.SampleGrad(BumpsSampler, float3(UvB, 9.0), DxB, DyB).rg * 2.0 - 1.0;
	DamR = Rougher.SampleGrad(RougherSampler, float3(UvB, 9.0), DxB, DyB).r;
}
float3 C = lerp(WornC * TintWorn, DamC * TintDamaged, Dmg);
C *= lerp(float3(0.80, 0.82, 0.84), float3(1.16, 1.14, 1.10), Broad);
// damp/oil patches: dark and glossy, gathered in the middle of each lane
float Oil = smoothstep(0.62, 0.80, R.N(P / 460.0 + 300.0)) * (0.6 + 0.4 * Broad) * (1.0 - Dmg * 0.6);
C *= 1.0 - 0.12 * Track;
C *= 1.0 - 0.30 * Oil;
// pale dust and grit along the road edges
float Dust = smoothstep(0.82, 1.0, V) * (0.55 + 0.45 * R.N(P / 90.0 + 8.0));
C = lerp(C, C * float3(1.35, 1.25, 1.08) + float3(0.012, 0.011, 0.009), Dust * 0.55);
// the slab's vertical sides stay dark plain asphalt
C = lerp(float3(0.043, 0.041, 0.038), C, saturate(Nv.z));
float2 Lean2 = lerp(WornB, DamB, Dmg);
float3 Flat = float3(Lean2.x, -Lean2.y, 0.0);
Flat -= Nv * dot(Flat, Nv);
OutNormal = normalize(Nv + Flat * lerp(1.35, 1.9, Dmg));
float Rr = lerp(WornR * 0.88, DamR * 0.94, Dmg);
Rr += (R.N(P / 650.0 + 31.0) - 0.5) * 0.30 + (Broad - 0.5) * 0.10;
Rr -= Track * 0.22 + Oil * 0.30;
OutRough = clamp(Rr, 0.20, 0.97);
OutSpec = lerp(0.26, 0.46, saturate(Oil * 0.8 + Track * 0.3));
return C;"""

# The clumps. VC: the kit's wind weights (B: height, 0 at the root), sRGB on the way in (as the bushes').
SWAY_CODE = """
float3 Stored = saturate(VC.rgb);
float Root = lerp(Stored.b / 12.92, pow((Stored.b + 0.055) / 1.055, 2.4), step(0.04045, Stored.b));
float2 Dir = WindA.xy;
float Strength = saturate(WindA.z / 8.0);
float Calm = 0.15 + 0.85 * Strength;
float Phase = dot(VertPos.xy, float2(0.0029, 0.0021));
float Front = dot(VertPos.xy, Dir) * 0.004;
float Lean = sin(TimeSec * 1.8 - Front + Phase) * 0.6 + sin(TimeSec * 3.7 + Phase * 2.3) * 0.25 + 0.5 * Strength;
float3 Move = float3(Dir * (Lean * 11.0 * Calm), 0.0) * Root * Root;
float4 P[8] = {P0, P1, P2, P3, P4, P5, P6, P7};
float2 Pushed = float2(0.0, 0.0);
float Down = 0.0;
[unroll]
for (int i = 0; i < 8; i++)
{
    if (P[i].w > 1.0)
    {
        float2 D = VertPos.xy - P[i].xy;
        float Dist = length(D);
        if (Dist < P[i].w && abs(VertPos.z - P[i].z) < 160.0)
        {
            float T = 1.0 - Dist / P[i].w;
            float Amount = T * T * (3.0 - 2.0 * T) * Root * 34.0;
            Pushed += (Dist > 2.0 ? D / Dist : Dir) * Amount;
            Down += Amount;
        }
    }
}
Move.xy += Pushed;
Move.z -= min(Down, 34.0) * 0.6;
// the furthest sink into the ground, so none pops into being
float Gone = smoothstep(FadeFromCm, FadeToCm, distance(VertPos.xy, Eye.xy));
Move.z -= Root * 75.0 * Gone;
return Move;
"""

SHADE_CODE = """
float3 Stored = saturate(VC.rgb);
float Root = lerp(Stored.b / 12.92, pow((Stored.b + 0.055) / 1.055, 2.4), step(0.04045, Stored.b));
float2 P = Position.xy / 850.0;
float Broad = sin(P.x * 1.7 + sin(P.y * 0.9) * 2.0) * sin(P.y * 1.3 + sin(P.x * 0.7) * 2.0) * 0.5 + 0.5;
return Tint * lerp(0.6, 1.25, saturate(Root)) * lerp(0.82, 1.18, Rand) * lerp(float3(0.88, 0.96, 0.88), float3(1.15, 1.12, 0.95), Broad);
"""

# the kits the game stands on the ground (MACityGrass.cpp) and where they are, and their material slots (linear)
USED = {"turf": "turf", "turf_dry": "turf", "tall_verge_grass": "groundcover", "coastal_dune_grass": "groundcover"}
# sunlit natural greens to match the meadow and lawn layers (P326), and straw for the dry clumps
BLADES = {"grass_dark": (0.050, 0.085, 0.030), "grass_light": (0.105, 0.165, 0.050), "dry": (0.200, 0.180, 0.090)}


def made(path, cls, factory):
    """The asset at path, made if it is not there."""
    if assets.does_asset_exist(path):
        return assets.load_asset(path)
    folder, name = path.rsplit("/", 1)
    asset = tools.create_asset(name, folder, cls, factory)
    if not asset:
        raise RuntimeError(f"cannot make {path}")
    return asset


def save(asset):
    if not assets.save_loaded_asset(asset, only_if_is_dirty=False):
        raise RuntimeError(f"Failed to save {asset.get_name()}")


def imported(path, folder, name):
    task = unreal.AssetImportTask()
    task.filename = str(path)
    task.destination_path = folder
    task.destination_name = name
    task.automated = True
    task.replace_existing = True
    task.save = False
    tools.import_asset_tasks([task])
    tex = assets.load_asset(f"{folder}/{name}")
    if not tex:
        raise RuntimeError(f"cannot import {path}")
    return tex


def arrays():
    """The three texture arrays, a slice per layer."""
    out = {}
    packs = (("Colour", "colour", True, unreal.TextureCompressionSettings.TC_DEFAULT),
             ("Normal", "normal", False, unreal.TextureCompressionSettings.TC_NORMALMAP),
             ("Rough", "rough", False, unreal.TextureCompressionSettings.TC_MASKS))
    for title, suffix, srgb, compression in packs:
        slices = []
        for surface, _, _ in LAYERS:
            tex = imported(TEXTURES / f"{surface}_{suffix}.jpg", f"{GROUND}/Source", f"T_{surface}_{suffix}")
            tex.set_editor_property("compression_settings", compression)
            tex.set_editor_property("srgb", srgb)
            save(tex)
            slices.append(tex)
        array = made(f"{GROUND}/T_Ground_{title}", unreal.Texture2DArray, unreal.Texture2DArrayFactory())
        array.set_editor_property("compression_settings", compression)
        array.set_editor_property("srgb", srgb)
        array.set_editor_property("source_textures", slices)
        save(array)
        out[title] = array
    return out


class Graph:
    def __init__(self, mat):
        self.mat = mat
        self.y = 0
        mel.delete_all_material_expressions(mat)

    def node(self, kind, **values):
        out = mel.create_material_expression(self.mat, getattr(unreal, "MaterialExpression" + kind), -1100, self.y)
        self.y += 110
        for key, value in values.items():
            out.set_editor_property(key, value)
        return out

    def scalar(self, name, default):
        return self.node("ScalarParameter", parameter_name=name, default_value=default)

    def vector(self, name, value):
        return self.node("VectorParameter", parameter_name=name, default_value=unreal.LinearColor(*value, 1.0))

    def custom(self, code, inputs, kind, extra=()):
        """inputs: (name, node, output pin); extra: (name, type) of further outputs."""
        pins = []
        for name, _, _ in inputs:
            pin = unreal.CustomInput()
            pin.set_editor_property("input_name", name)
            pins.append(pin)
        outputs = []
        for name, output_type in extra:
            one = unreal.CustomOutput()
            one.set_editor_property("output_name", name)
            one.set_editor_property("output_type", output_type)
            outputs.append(one)
        out = self.node("Custom", code=code, output_type=kind, inputs=pins, additional_outputs=outputs)
        for name, source, pin in inputs:
            if not mel.connect_material_expressions(source, pin, out, name):
                raise RuntimeError(f"{self.mat.get_name()}: cannot wire {name}")
        return out

    def finish(self):
        errors = mel.recompile_material(self.mat)
        if errors:
            raise RuntimeError(f"{self.mat.get_name()} does not compile: {list(errors)}")
        save(self.mat)


def land(textures):
    mat = made(f"{MATERIALS}/M_CityLand", unreal.Material, unreal.MaterialFactoryNew())
    mat.set_editor_property("used_with_instanced_static_meshes", True)
    mat.set_editor_property("tangent_space_normal", False)
    g = Graph(mat)
    colour = g.node("VertexColor")
    inputs = [("Position", g.node("WorldPosition"), ""), ("Normal", g.node("VertexNormalWS"), ""),
              ("Depth", g.node("PixelDepth"), ""), ("VC", colour, ""), ("Bare", colour, "A"), ("Only", g.scalar("Only", -1.0), ""),
              ("Park", g.scalar("Park", 0.0), "")]
    for i, (_, tile, tint) in enumerate(LAYERS):
        inputs.append((f"Tile{i}", g.scalar(f"Tile{i}", tile), ""))
        inputs.append((f"Tint{i}", g.vector(f"Tint{i}", tint), ""))
    samplers = {"Colour": ("Colour", unreal.MaterialSamplerType.SAMPLERTYPE_COLOR),
                "Bumps": ("Normal", unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL),
                "Rougher": ("Rough", unreal.MaterialSamplerType.SAMPLERTYPE_MASKS)}
    for pin, (title, sampler) in samplers.items():
        inputs.append((pin, g.node("TextureObjectParameter", parameter_name=title, texture=textures[title],
                                   sampler_type=sampler), ""))
    one, three = unreal.CustomMaterialOutputType.CMOT_FLOAT1, unreal.CustomMaterialOutputType.CMOT_FLOAT3
    shader = g.custom(LAND_CODE, inputs, three, (("OutNormal", three), ("OutRough", one), ("OutSpec", one)))
    for pin, prop in (("return", MP.MP_BASE_COLOR), ("OutNormal", MP.MP_NORMAL), ("OutRough", MP.MP_ROUGHNESS),
                      ("OutSpec", MP.MP_SPECULAR)):
        if not mel.connect_material_property(shader, "" if pin == "return" else pin, prop):
            raise RuntimeError(f"M_CityLand: cannot connect {pin}")
    g.finish()

    for surface, only in SLABS.items():
        mi = made(f"{MATERIALS}/MI_City{surface}", unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
        mel.set_material_instance_parent(mi, mat)
        mel.clear_all_material_instance_parameters(mi)
        mel.set_material_instance_scalar_parameter_value(mi, "Only", float(only))
        # P339: the park greensward slabs (MI_CityLawn) blend lawn, leaf-litter forest floor and footpaths
        if surface == "Lawn":
            mel.set_material_instance_scalar_parameter_value(mi, "Park", 1.0)
        mel.update_material_instance(mi)
        save(mi)


def road(textures):
    """P339: M_CityRoad, the photo asphalt for asphalt roads (MACityRuntimeParts.cpp Dress loads it; M_Road is the
    fallback). P346: 4 base array samples (worn colour/bump/rough, damaged colour) + 2 damaged bump/rough in a branch;
    worn (slice 8) and damaged (slice 9)."""
    mat = made(f"{MATERIALS}/M_CityRoad", unreal.Material, unreal.MaterialFactoryNew())
    mat.set_editor_property("used_with_instanced_static_meshes", True)
    mat.set_editor_property("tangent_space_normal", False)
    g = Graph(mat)
    worn, damaged = LAYERS[8], LAYERS[9]
    inputs = [("Position", g.node("WorldPosition"), ""), ("Local", g.node("LocalPosition"), ""),
              ("Normal", g.node("VertexNormalWS"), ""),
              ("TintWorn", g.vector("TintWorn", worn[2]), ""), ("TintDamaged", g.vector("TintDamaged", damaged[2]), "")]
    samplers = {"Colour": ("Colour", unreal.MaterialSamplerType.SAMPLERTYPE_COLOR),
                "Bumps": ("Normal", unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL),
                "Rougher": ("Rough", unreal.MaterialSamplerType.SAMPLERTYPE_MASKS)}
    for pin, (title, sampler) in samplers.items():
        inputs.append((pin, g.node("TextureObjectParameter", parameter_name=title, texture=textures[title],
                                   sampler_type=sampler), ""))
    one, three = unreal.CustomMaterialOutputType.CMOT_FLOAT1, unreal.CustomMaterialOutputType.CMOT_FLOAT3
    shader = g.custom(ROAD_CODE, inputs, three, (("OutNormal", three), ("OutRough", one), ("OutSpec", one)))
    for pin, prop in (("return", MP.MP_BASE_COLOR), ("OutNormal", MP.MP_NORMAL), ("OutRough", MP.MP_ROUGHNESS),
                      ("OutSpec", MP.MP_SPECULAR)):
        if not mel.connect_material_property(shader, "" if pin == "return" else pin, prop):
            raise RuntimeError(f"M_CityRoad: cannot connect {pin}")
    g.finish()


def blades():
    mpc = assets.load_asset(MPC)
    if not mpc:
        raise RuntimeError(f"no {MPC}: run tools\\P141_Foliage_WaveOne\\foliage_unreal\\build_foliage_materials.py")
    mat = made(f"{MATERIALS}/M_CityBlade", unreal.Material, unreal.MaterialFactoryNew())
    mat.set_editor_property("used_with_instanced_static_meshes", True)
    mat.set_editor_property("two_sided", True)
    mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE)
    mat.set_editor_property("tangent_space_normal", False)
    g = Graph(mat)
    colour, position = g.node("VertexColor"), g.node("WorldPosition")
    three = unreal.CustomMaterialOutputType.CMOT_FLOAT3
    sway = [("VC", colour, ""), ("VertPos", position, ""), ("TimeSec", g.node("Time"), ""),
            ("Eye", g.node("CameraPositionWS"), ""),
            ("WindA", g.node("CollectionParameter", collection=mpc, parameter_name="WindDirectionSpeedGust"), ""),
            ("FadeFromCm", g.scalar("FadeFromCm", 3600.0), ""), ("FadeToCm", g.scalar("FadeToCm", 4600.0), "")]
    for i in range(8):
        sway.append((f"P{i}", g.node("CollectionParameter", collection=mpc, parameter_name=f"InteractorPosRadius_{i}"), ""))
    mel.connect_material_property(g.custom(SWAY_CODE, sway, three), "", MP.MP_WORLD_POSITION_OFFSET)
    shade = g.custom(SHADE_CODE, [("VC", colour, ""), ("Position", position, ""), ("Rand", g.node("PerInstanceRandom"), ""),
                                  ("Tint", g.vector("Tint", BLADES["grass_light"]), "")], three)
    mel.connect_material_property(shade, "", MP.MP_BASE_COLOR)
    mel.connect_material_property(shade, "", MP.MP_SUBSURFACE_COLOR)
    # lit as the ground is: blades that face sideways would go black under a high sun
    normal = g.custom("return normalize(lerp(normalize(Normal), float3(0, 0, 1), 0.8));",
                      [("Normal", g.node("VertexNormalWS"), "")], three)
    mel.connect_material_property(normal, "", MP.MP_NORMAL)
    mel.connect_material_property(g.scalar("Roughness", 0.85), "", MP.MP_ROUGHNESS)
    mel.connect_material_property(g.node("Constant", r=0.1), "", MP.MP_SPECULAR)
    g.finish()

    out = {}
    for slot, tint in BLADES.items():
        mi = made(f"{MATERIALS}/MI_CityBlade_{slot}", unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
        mel.set_material_instance_parent(mi, mat)
        mel.set_material_instance_vector_parameter_value(mi, "Tint", unreal.LinearColor(*tint, 1.0))
        mel.update_material_instance(mi)
        save(mi)
        out[slot] = mi
    return out


def clumps(materials):
    meshes = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
    count = 0
    for file in (FOLIAGE / folder / f"{kit}{detail}.glb" for kit, folder in USED.items() for detail in ("", "_lod1")):
        name = file.stem
        path = f"{GRASS}/{name}/{name}"
        if not assets.does_asset_exist(path):
            scratch = f"{GRASS}/_import_{name}"
            task = unreal.AssetImportTask()
            task.filename = str(file)
            task.destination_path = scratch
            task.automated = True
            task.replace_existing = True
            task.save = False
            tools.import_asset_tasks([task])
            found = [assets.load_asset(p) for p in assets.list_assets(scratch, recursive=True)]
            mesh = next((a for a in found if isinstance(a, unreal.StaticMesh)), None)
            if not mesh or not assets.rename_asset(mesh.get_path_name().split(".")[0], path):
                raise RuntimeError(f"{name}: import failed")
            assets.delete_directory(scratch)
        mesh = assets.load_asset(path)
        nanite = mesh.get_editor_property("nanite_settings")
        nanite.set_editor_property("enabled", False)
        mesh.set_editor_property("nanite_settings", nanite)
        meshes.remove_collisions(mesh)
        for i, slot in enumerate(mesh.get_editor_property("static_materials")):
            label = str(slot.get_editor_property("imported_material_slot_name")).lower()
            key = next((k for k in materials if k in label), None)
            if key is None:
                raise RuntimeError(f"{name}: unknown material slot '{label}'")
            mesh.set_material(i, materials[key])
        save(mesh)
        count += 1
    return count


def build():
    missing = [f"{s}_{m}.jpg" for s, _, _ in LAYERS for m in ("colour", "normal", "rough")
               if not (TEXTURES / f"{s}_{m}.jpg").exists()]
    if missing:
        raise RuntimeError(f"no ground textures ({missing[0]} ...): python -I tools/P320_Ground_WaveOne/fetch.py")
    textures = arrays()
    land(textures)
    road(textures)
    count = clumps(blades())
    unreal.log(f"CITYLAND built: {len(LAYERS)} ground surfaces, M_CityRoad, {count} grass clumps")
    return count
