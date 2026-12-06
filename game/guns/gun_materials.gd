class_name GunMaterials
## The guns' materials (S026): procedural PBR made in code, the way the buildings' library does it
## (game/world/materials.gd, S015), on the same weather include (game/world/weather.gdshaderinc): a gun in the
## rain gets wet, under a roof it stays dry. Two shaders: `gun.gdshader` (every opaque slot, the slot a vertex
## value, so a gun part draws in one call) and `gun_glass.gdshader` (optics).
##
## A gun model (assets/guns/*.glb, built by tools/guns/) carries per vertex:
##   the slot      its surface's material name in the .glb: metal, metal_worn, polymer, wood, rubber, glass
##                 (Guns merges a part's opaque surfaces into one and writes the slot's index in UV2.x)
##   the tint      vertex colour rgb, linear: the finish (gunmetal, tan polymer, walnut...)
##   the wear      vertex colour alpha: 0.5 on flat faces, towards 1 on convex edges (bare, brighter, smoother
##                 metal), towards 0 in creases (grime)
##   the texture   UV.x: 0 plain, 1 stipple, 2 checkering, 3 lines along the gun, 4 lines across, 5 knurl
##
## Metal is metallic 0.9 to 1 with roughness 0.2 to 0.36 (world_contract.md): it shows the sky's radiance and
## the street's reflection probes by day and the lamps' highlights at night (a viewmodel gets no screen-space
## reflections). tools/guns/materials.py reads SLOTS from this file for the Blender pictures, so the two agree:
## keep it plain numbers, one slot a line.

const SLOTS := {
	"metal": {"metallic": 0.9, "rough": 0.36, "edge_metallic": 1.0, "edge_rough": 0.22, "edge": [0.62, 0.62, 0.64], "bare": 1.0, "gain": 1.0, "grain": 0.07, "grime": 0.45, "porous": 0.0},
	"metal_worn": {"metallic": 1.0, "rough": 0.27, "edge_metallic": 1.0, "edge_rough": 0.2, "edge": [0.85, 0.84, 0.82], "bare": 1.0, "gain": 1.0, "grain": 0.08, "grime": 0.35, "porous": 0.0},
	"polymer": {"metallic": 0.0, "rough": 0.62, "edge_metallic": 0.0, "edge_rough": 0.5, "edge": [0.0, 0.0, 0.0], "bare": 0.0, "gain": 1.9, "grain": 0.06, "grime": 0.4, "porous": 0.15},
	"wood": {"metallic": 0.0, "rough": 0.5, "edge_metallic": 0.0, "edge_rough": 0.4, "edge": [0.0, 0.0, 0.0], "bare": 0.0, "gain": 1.45, "grain": 0.05, "grime": 0.45, "porous": 0.8},
	"rubber": {"metallic": 0.0, "rough": 0.88, "edge_metallic": 0.0, "edge_rough": 0.8, "edge": [0.0, 0.0, 0.0], "bare": 0.0, "gain": 1.3, "grain": 0.04, "grime": 0.3, "porous": 0.3},
	"glass": {"metallic": 0.0, "rough": 0.04, "specular": 0.9, "alpha": 0.32, "alpha_edge": 0.9}
}
## The opaque slots in the order of their index (UV2.x).
const OPAQUE := ["metal", "metal_worn", "polymer", "wood", "rubber"]
const TEXTURES := ["plain", "stipple", "checker", "lines_z", "lines_x", "knurl"]
const GUN_SHADER := "res://game/guns/gun.gdshader"
const GLASS_SHADER := "res://game/guns/gun_glass.gdshader"

static var _opaque: ShaderMaterial
static var _glass: ShaderMaterial


## The slot's index for UV2.x, -1 for glass or an unknown name.
static func slot_index(slot: String) -> int:
	return OPAQUE.find(slot)


## Bare steel or aluminium: metallic enough to reflect the sky and the lamps.
static func is_metal(slot: String) -> bool:
	return SLOTS.has(slot) and float(SLOTS[slot].metallic) >= 0.85


## Shared by every opaque gun part.
static func opaque() -> ShaderMaterial:
	if _opaque == null:
		_opaque = ShaderMaterial.new()
		_opaque.resource_name = "gun_opaque"
		_opaque.shader = load(GUN_SHADER)
		for key in ["metallic", "rough", "edge_metallic", "edge_rough", "bare", "gain", "grain", "grime", "porous"]:
			var v := PackedFloat32Array()
			for s in OPAQUE:
				v.append(float(SLOTS[s][key]))
			_opaque.set_shader_parameter("s_" + key, v)
		var edge := PackedVector3Array()
		for s in OPAQUE:
			var c: Array = SLOTS[s].edge
			edge.append(Vector3(c[0], c[1], c[2]))
		_opaque.set_shader_parameter("s_edge", edge)
	return _opaque


## Optics and sight glass: see-through, tinted by the vertex colour, more mirror-like at grazing angles.
static func glass() -> ShaderMaterial:
	if _glass == null:
		var g: Dictionary = SLOTS.glass
		_glass = ShaderMaterial.new()
		_glass.resource_name = "gun_glass"
		_glass.shader = load(GLASS_SHADER)
		_glass.set_shader_parameter("rough", float(g.rough))
		_glass.set_shader_parameter("specular", float(g.specular))
		_glass.set_shader_parameter("alpha_face", float(g.alpha))
		_glass.set_shader_parameter("alpha_edge", float(g.alpha_edge))
	return _glass

