class_name CorpseKit
extends RefCounted
## The dead of a devastated town (S263): bodies lying in the streets, frozen once from the
## zombies' own looks (the outfit models and their bites, `Characters.zombie`) into one static
## mesh each: the rig is posed lying, its rigid pieces (`Humanoid.take_all`) merged into one
## surface, and the rig thrown away. No bones, no animation: a corpse costs one mesh, and many
## of the same look, pose and state are one MultiMesh (`place`).
##
## Looks come from a small pool of ids (`Config.CORPSE_LOOKS`) so copies repeat and batch; poses
## are `POSES` (on the back, face down, curled on a side, slumped sitting); states tint the
## material (`STATES`: fresh, decayed, burnt). Bagged bodies are the `body_bag` element. Where
## they lie is the map's business: `heap`, `row` and `RoadScatter` (by `devastation`) say.
## Everything is seeded: the same corpses on every peer.

const J := Humanoid.J
## Joint values for each pose (the rig's own channels: positive limbs swing forward, knees bend
## negative), and how the whole body is turned to lie.
const POSES := {
	"back": { "turn": Vector3(PI / 2, 0, 0), "j": { J.SH_L_OUT: 0.8, J.SH_R_OUT: 0.45, J.SH_L_X: -0.1, J.EL_L: 0.2, J.EL_R: 0.5,
		J.HIP_L: 0.3, J.KNEE_L: -0.6, J.HIP_R: -0.05, J.NECK_ROLL: 0.3, J.NECK_YAW: 0.6 } },
	"front": { "turn": Vector3(-PI / 2, 0, 0), "j": { J.SH_L_OUT: 0.5, J.SH_L_X: 2.8, J.EL_L: 0.4, J.SH_R_OUT: 0.3,
		J.KNEE_L: -0.4, J.NECK_YAW: 1.2, J.SPINE_ROLL: 0.1 } },
	"side": { "turn": Vector3(0, 0, PI / 2), "j": { J.HIP_L: 1.2, J.HIP_R: 0.9, J.KNEE_L: -1.6, J.KNEE_R: -1.3, J.SH_L_X: 0.9,
		J.SH_R_X: 1.2, J.EL_L: 1.5, J.EL_R: 1.2, J.SPINE_PITCH: 0.4, J.NECK_PITCH: 0.5 } },
	"slumped": { "turn": Vector3.ZERO, "j": { J.HIP_L: 1.5, J.HIP_R: 1.4, J.KNEE_L: -0.1, J.KNEE_R: -0.45, J.SPINE_PITCH: -0.3,
		J.NECK_PITCH: 0.8, J.NECK_ROLL: 0.3, J.SH_L_X: 0.1, J.SH_R_X: 0.3, J.SH_L_OUT: 0.2, J.SH_R_OUT: 0.15, J.EL_L: 0.2, J.EL_R: 0.6 } },
}
## How each state changes the look: a tint over the outfit's albedo.
const STATES := {
	"fresh": Color(1, 1, 1),
	"decayed": Color(0.62, 0.64, 0.50),
	"burnt": Color(0.16, 0.13, 0.11),
}

static var _meshes := {}      ## "id/pose" -> ArrayMesh
static var _materials := {}   ## "material id/state" -> StandardMaterial3D


## The pool of looks: the n-th corpse look's zombie id (seeded, so all peers agree).
static func look_id(n: int) -> int:
	return 7001 + posmod(n, Config.CORPSE_LOOKS) * 131


## One corpse as a static mesh: zombie `id`'s look in `pose`, lying on y = 0, centred on x, z.
static func mesh(id: int, pose: String) -> ArrayMesh:
	var key := "%d/%s" % [id, pose]
	if _meshes.has(key):
		return _meshes[key]
	var rig := Characters.zombie(id, Zombie.Type.WALKER)
	var p: Dictionary = POSES[pose]
	rig._cur.resize(J.COUNT)
	for j in J.COUNT:
		rig._cur[j] = 0.0
	rig._cur[J.HIPS_Y] = Humanoid.HIP_HEIGHT
	var joints: Dictionary = p.j
	for j: int in joints:
		rig._cur[j] = float(joints[j])
	rig._apply()
	var turn: Vector3 = p.turn
	var lay := Transform3D(Basis.from_euler(turn), Vector3.ZERO)
	var st := SurfaceTool.new()
	var material: Material = null
	for seg: Dictionary in rig.take_all():
		var mi: MeshInstance3D = seg.mesh
		if mi.mesh == null:
			continue
		if material == null:
			material = mi.material_override
		var xf := lay * _to_root(mi, rig)
		for s in mi.mesh.get_surface_count():
			st.append_from(mi.mesh, s, xf)
	var out := st.commit()
	# lie on the ground, centred
	var box := out.get_aabb()
	var shift := Vector3(-(box.position.x + box.size.x * 0.5), -box.position.y, -(box.position.z + box.size.z * 0.5))
	var st2 := SurfaceTool.new()
	st2.append_from(out, 0, Transform3D(Basis.IDENTITY, shift))
	out = st2.commit()
	if material:
		out.surface_set_material(0, material)
	rig.free()
	_meshes[key] = out
	return out


static func _to_root(n: Node3D, root: Node3D) -> Transform3D:
	var t := n.transform
	var p := n.get_parent() as Node3D
	while p != null and p != root:
		t = p.transform * t
		p = p.get_parent() as Node3D
	return t


## The corpse material for a state: the look's own albedo tinted, no glowing eyes.
static func material(base: Material, state: String) -> Material:
	var key := "%d/%s" % [base.get_instance_id() if base else 0, state]
	if _materials.has(key):
		return _materials[key]
	var m: StandardMaterial3D = (base as StandardMaterial3D).duplicate() if base is StandardMaterial3D else StandardMaterial3D.new()
	m.emission_enabled = false
	m.albedo_color = STATES.get(state, Color.WHITE)
	m.roughness = 0.9 if state != "burnt" else 1.0
	_materials[key] = m
	return m


## Bodies as nodes: `list` of { look (index into the pool), pose, state, t }. One MultiMesh per
## look, pose and state; capped at Config.CORPSES_MAX (the rest are dropped, the first kept).
static func place(list: Array) -> Node3D:
	var root := Node3D.new()
	root.name = "Corpses"
	var groups := {}
	for i in mini(list.size(), Config.CORPSES_MAX):
		var c: Dictionary = list[i]
		var key := "%d/%s/%s" % [look_id(int(c.look)), c.pose, c.get("state", "fresh")]
		if not groups.has(key):
			groups[key] = []
		(groups[key] as Array).append(c.t)
	for key: String in groups:
		var parts := key.split("/")
		var m := mesh(int(parts[0]), parts[1])
		var mm := MultiMesh.new()
		mm.transform_format = MultiMesh.TRANSFORM_3D
		mm.mesh = m
		var ts: Array = groups[key]
		mm.instance_count = ts.size()
		for k in ts.size():
			mm.set_instance_transform(k, ts[k])
		var mmi := MultiMeshInstance3D.new()
		mmi.name = key.replace("/", "_")
		mmi.multimesh = mm
		mmi.material_override = material(m.surface_get_material(0), parts[2])
		mmi.visibility_range_end = Config.CORPSE_DRAW_RANGE
		mmi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		root.add_child(mmi)
	return root


# --- Arrangements -----------------------------------------------------------------------------

## `n` bodies thrown together at `t` (a barricade that fell, a doorway): lying across each
## other, some face down, turned every way.
static func heap(t: Transform3D, n: int, rng: RandomNumberGenerator, state := "fresh") -> Array:
	var out := []
	for i in n:
		var a := rng.randf() * TAU
		var r := 0.35 * sqrt(float(i))
		var at := Vector3(cos(a) * r, 0.18 * mini(i, 3) * rng.randf_range(0.5, 1.0), sin(a) * r)
		var yaw := rng.randf() * TAU
		out.append({ "look": rng.randi(), "pose": ["back", "front", "side"][rng.randi() % 3], "state": state,
			"t": t * Transform3D(Basis(Vector3.UP, yaw), at) })
	return out


## `n` bodies laid side by side along +x from `t` (a triage floor, the bags' row), each on its
## back, `gap` metres apart.
static func row(t: Transform3D, n: int, rng: RandomNumberGenerator, gap := 0.75, state := "fresh") -> Array:
	var out := []
	for i in n:
		out.append({ "look": rng.randi(), "pose": "back", "state": state,
			"t": t * Transform3D(Basis(Vector3.UP, rng.randf_range(-0.08, 0.08)), Vector3(i * gap, 0, rng.randf_range(-0.1, 0.1))) })
	return out
