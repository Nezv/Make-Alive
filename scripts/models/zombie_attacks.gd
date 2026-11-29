class_name ZombieAttacks
## The zombies' attack library: how a zombie goes for someone, as keyframed poses.
##
## Every attack is a list of keys over the swing (`u` = 0..1 of `Config.ZOMBIE_ATTACK_TIME`), each
## naming only the joints that change; a joint a key leaves out holds where the last key put it.
## Between keys the pose eases in and out (smoothstep), and the rig eases toward that on top, so
## nothing snaps. The strike always lands on `Config.ZOMBIE_ATTACK_HIT_AT`: that is when the
## host deals the damage, so it is the key at `HIT`.
##
## They are grabs and bites, not punches: the hands get hold (shoulders, collar, waist) and pull
## the victim in, and the mouth does the damage; after the bite the head worries the wound, a
## shake that dies away (`worry` on the attack, added by `Humanoid`). Which attack a zombie uses
## comes from its id and how many it has made (`pick`), so every peer plays the same one. One
## that has lost both arms only snaps with its teeth.
##
## Joints are `Humanoid.J`; positive limb angles swing forward, PITCH leans forward / tips the
## head down, NECK_ROLL tilts the head to its left, OUT spreads the arm away from the body.
## `--attack-rack` plays every attack side on.

const J := Humanoid.J
const H := 0.92 # Humanoid.HIP_HEIGHT: standing hips
## Where in the swing the bite or the grab lands (the host's damage moment).
const HIT := 0.3 / 0.7

## The stance every attack starts from: weight on the left foot forward, hunched, arms half up.
const STANCE := {
	J.HIPS_Y: H - 0.05, J.HIP_L: 0.3, J.KNEE_L: -0.3, J.HIP_R: -0.2, J.KNEE_R: -0.15,
	J.SPINE_PITCH: 0.32, J.NECK_PITCH: -0.2, J.SH_L_X: 1.15, J.SH_R_X: 1.1,
	J.SH_L_OUT: 0.12, J.SH_R_OUT: 0.12, J.EL_L: 0.45, J.EL_R: 0.5,
}

## name -> { keys: [[u, {joint: value}], ...], worry: how hard the head shakes after the bite,
## arms: false if it needs no arms, frantic: true for a runner's }.
const ATTACKS := {
	# Both hands out for the shoulders, clamp, pull in and bite the neck, wrench the head back.
	"grab_bite": { "worry": 1.0, "keys": [
		[0.0, {}],
		[0.22, { J.SPINE_PITCH: 0.2, J.NECK_PITCH: -0.45, J.SH_L_X: 1.55, J.SH_R_X: 1.5,
			J.SH_L_OUT: 0.35, J.SH_R_OUT: 0.32, J.EL_L: 0.2, J.EL_R: 0.25 }],
		[HIT, { J.HIPS_Z: -0.2, J.HIP_L: 0.5, J.KNEE_L: -0.45, J.SPINE_PITCH: 0.4,
			J.NECK_PITCH: 0.05, J.NECK_YAW: 0.2, J.NECK_ROLL: -0.25, J.SH_L_X: 1.45, J.SH_R_X: 1.4,
			J.SH_L_OUT: -0.12, J.SH_R_OUT: -0.1, J.EL_L: 1.05, J.EL_R: 1.0 }],
		[0.68, { J.HIPS_Z: -0.1, J.SPINE_PITCH: 0.28, J.SPINE_YAW: -0.12, J.NECK_PITCH: -0.3,
			J.NECK_YAW: 0.4, J.EL_L: 1.2, J.EL_R: 1.25 }],
		[1.0, { J.HIPS_Z: 0.0, J.SPINE_PITCH: 0.35, J.SPINE_YAW: 0.0, J.NECK_PITCH: -0.2,
			J.NECK_YAW: 0.1, J.NECK_ROLL: 0.0, J.SH_L_OUT: 0.1, J.SH_R_OUT: 0.1, J.EL_L: 0.6, J.EL_R: 0.6 }],
	]},
	# The left hand takes the collar, the right the arm; the head tips sideways and bites down
	# into the shoulder, then tears away with a twist.
	"shoulder_bite": { "worry": 1.2, "keys": [
		[0.0, {}],
		[0.2, { J.SPINE_YAW: 0.25, J.SH_L_X: 1.85, J.SH_L_OUT: 0.25, J.EL_L: 0.35,
			J.SH_R_X: 1.0, J.SH_R_OUT: 0.4, J.EL_R: 0.9, J.NECK_PITCH: -0.4, J.NECK_ROLL: 0.15 }],
		[HIT, { J.HIPS_Z: -0.18, J.SPINE_PITCH: 0.38, J.SPINE_YAW: -0.1, J.SH_L_X: 1.7,
			J.SH_L_OUT: -0.05, J.EL_L: 1.1, J.SH_R_X: 1.25, J.SH_R_OUT: -0.15, J.EL_R: 1.35,
			J.NECK_PITCH: 0.45, J.NECK_ROLL: 0.55, J.NECK_YAW: -0.25 }],
		[0.7, { J.SPINE_YAW: 0.2, J.SPINE_PITCH: 0.3, J.NECK_PITCH: 0.05, J.NECK_ROLL: 0.2,
			J.NECK_YAW: 0.45, J.EL_L: 1.3 }],
		[1.0, { J.HIPS_Z: 0.0, J.SPINE_YAW: 0.0, J.SPINE_PITCH: 0.35, J.NECK_PITCH: -0.2,
			J.NECK_ROLL: 0.05, J.NECK_YAW: 0.0, J.SH_L_X: 1.2, J.SH_L_OUT: 0.1, J.EL_L: 0.6,
			J.SH_R_X: 1.1, J.SH_R_OUT: 0.1, J.EL_R: 0.6 }],
	]},
	# Hands up to the collar from above, a yank down that folds the victim in, the bite.
	"pull_down": { "worry": 0.8, "keys": [
		[0.0, {}],
		[0.24, { J.HIPS_Y: H - 0.02, J.SPINE_PITCH: 0.1, J.NECK_PITCH: -0.5, J.SH_L_X: 2.25,
			J.SH_R_X: 2.2, J.SH_L_OUT: 0.2, J.SH_R_OUT: 0.18, J.EL_L: 0.55, J.EL_R: 0.6 }],
		[HIT, { J.HIPS_Y: H - 0.07, J.HIPS_Z: -0.15, J.KNEE_L: -0.45, J.KNEE_R: -0.3,
			J.SPINE_PITCH: 0.45, J.NECK_PITCH: 0.2, J.SH_L_X: 1.25, J.SH_R_X: 1.2,
			J.SH_L_OUT: -0.05, J.SH_R_OUT: -0.05, J.EL_L: 1.45, J.EL_R: 1.4 }],
		[0.72, { J.SPINE_PITCH: 0.42, J.NECK_PITCH: 0.0, J.NECK_YAW: -0.3, J.EL_L: 1.3, J.EL_R: 1.55 }],
		[1.0, { J.HIPS_Y: H - 0.05, J.HIPS_Z: 0.0, J.KNEE_L: -0.3, J.KNEE_R: -0.15,
			J.SPINE_PITCH: 0.38, J.NECK_PITCH: -0.2, J.NECK_YAW: 0.0, J.SH_L_X: 1.15,
			J.SH_R_X: 1.1, J.SH_L_OUT: 0.1, J.SH_R_OUT: 0.1, J.EL_L: 0.55, J.EL_R: 0.6 }],
	]},
	# A loose swipe from the side that hooks the victim's arm and drags it in to the teeth.
	"hook_drag": { "worry": 0.9, "keys": [
		[0.0, {}],
		[0.24, { J.SPINE_YAW: 0.45, J.SPINE_ROLL: 0.1, J.SH_R_X: 0.9, J.SH_R_OUT: 1.1,
			J.EL_R: 0.35, J.SH_L_X: 1.35, J.EL_L: 0.7, J.NECK_YAW: -0.2, J.NECK_PITCH: -0.35 }],
		[0.38, { J.SPINE_YAW: -0.3, J.SH_R_X: 1.5, J.SH_R_OUT: -0.25, J.EL_R: 0.8 }],
		[HIT + 0.06, { J.HIPS_Z: -0.16, J.SPINE_YAW: -0.05, J.SPINE_PITCH: 0.38, J.SH_R_X: 1.1,
			J.SH_R_OUT: -0.1, J.EL_R: 1.5, J.SH_L_X: 1.4, J.SH_L_OUT: -0.1, J.EL_L: 1.2,
			J.NECK_PITCH: 0.2, J.NECK_YAW: 0.15, J.NECK_ROLL: -0.3 }],
		[0.75, { J.SPINE_PITCH: 0.32, J.NECK_PITCH: -0.15, J.NECK_YAW: -0.35, J.EL_R: 1.3 }],
		[1.0, { J.HIPS_Z: 0.0, J.SPINE_YAW: 0.0, J.SPINE_ROLL: 0.0, J.SPINE_PITCH: 0.35,
			J.SH_R_X: 1.1, J.SH_R_OUT: 0.1, J.EL_R: 0.55, J.SH_L_X: 1.15, J.SH_L_OUT: 0.1,
			J.EL_L: 0.5, J.NECK_PITCH: -0.2, J.NECK_YAW: 0.0, J.NECK_ROLL: 0.0 }],
	]},
	# A stumbling lurch that clutches at the waist with both hands and bites at the chest.
	"lurch_clutch": { "worry": 1.0, "keys": [
		[0.0, {}],
		[0.25, { J.HIPS_Z: 0.05, J.SPINE_PITCH: 0.45, J.SPINE_ROLL: -0.12, J.NECK_PITCH: -0.55,
			J.SH_L_X: 1.0, J.SH_R_X: 0.85, J.SH_L_OUT: 0.45, J.SH_R_OUT: 0.5, J.EL_L: 0.9, J.EL_R: 1.0 }],
		[HIT, { J.HIPS_Z: -0.25, J.HIP_L: 0.6, J.KNEE_L: -0.6, J.HIP_R: -0.4, J.HIPS_Y: H - 0.1,
			J.SPINE_PITCH: 0.52, J.SPINE_ROLL: 0.05, J.NECK_PITCH: -0.2, J.NECK_ROLL: 0.3,
			J.SH_L_X: 0.95, J.SH_R_X: 0.95, J.SH_L_OUT: -0.25, J.SH_R_OUT: -0.25, J.EL_L: 1.2, J.EL_R: 1.25 }],
		[0.7, { J.SPINE_PITCH: 0.45, J.NECK_PITCH: -0.15, J.NECK_YAW: 0.3, J.NECK_ROLL: 0.1 }],
		[1.0, { J.HIPS_Z: 0.0, J.HIP_L: 0.3, J.KNEE_L: -0.3, J.HIP_R: -0.2, J.HIPS_Y: H - 0.05,
			J.SPINE_PITCH: 0.38, J.SPINE_ROLL: 0.0, J.NECK_PITCH: -0.2, J.NECK_YAW: 0.0,
			J.NECK_ROLL: 0.0, J.SH_L_X: 1.15, J.SH_R_X: 1.1, J.SH_L_OUT: 0.12, J.SH_R_OUT: 0.12,
			J.EL_L: 0.5, J.EL_R: 0.5 }],
	]},
	# One hand on the victim's face pushing it aside, the head darts in under it for the throat.
	"face_shove_bite": { "worry": 1.1, "keys": [
		[0.0, {}],
		[0.22, { J.SH_R_X: 1.75, J.SH_R_OUT: 0.05, J.EL_R: 0.2, J.SH_L_X: 0.8, J.SH_L_OUT: 0.3,
			J.EL_L: 1.1, J.SPINE_PITCH: 0.25, J.SPINE_YAW: -0.2, J.NECK_PITCH: -0.45 }],
		[HIT, { J.HIPS_Z: -0.15, J.SH_R_X: 1.7, J.SH_R_OUT: 0.35, J.EL_R: 0.15, J.SH_L_X: 1.2,
			J.SH_L_OUT: -0.15, J.EL_L: 1.3, J.SPINE_PITCH: 0.38, J.SPINE_YAW: 0.15,
			J.NECK_PITCH: 0.05, J.NECK_YAW: -0.3, J.NECK_ROLL: -0.4 }],
		[0.7, { J.SPINE_YAW: -0.1, J.NECK_PITCH: -0.25, J.NECK_YAW: 0.25, J.NECK_ROLL: -0.1 }],
		[1.0, { J.HIPS_Z: 0.0, J.SH_R_X: 1.1, J.SH_R_OUT: 0.12, J.EL_R: 0.5, J.SH_L_X: 1.15,
			J.SH_L_OUT: 0.12, J.EL_L: 0.45, J.SPINE_PITCH: 0.32, J.SPINE_YAW: 0.0,
			J.NECK_PITCH: -0.2, J.NECK_YAW: 0.0, J.NECK_ROLL: 0.0 }],
	]},
	# No arms to hold with: the head cocks back and snaps forward twice.
	"snap": { "worry": 0.6, "arms": false, "keys": [
		[0.0, {}],
		[0.25, { J.SPINE_PITCH: 0.15, J.NECK_PITCH: -0.7, J.NECK_ROLL: 0.2 }],
		[HIT, { J.HIPS_Z: -0.22, J.SPINE_PITCH: 0.48, J.NECK_PITCH: 0.0, J.NECK_ROLL: -0.1 }],
		[0.56, { J.HIPS_Z: -0.08, J.SPINE_PITCH: 0.4, J.NECK_PITCH: -0.5 }],
		[0.72, { J.HIPS_Z: -0.2, J.SPINE_PITCH: 0.45, J.NECK_PITCH: 0.05, J.NECK_YAW: 0.25 }],
		[1.0, { J.HIPS_Z: 0.0, J.SPINE_PITCH: 0.35, J.NECK_PITCH: -0.2, J.NECK_YAW: 0.0, J.NECK_ROLL: 0.0 }],
	]},

	# --- A runner's: it arrives at full tilt, so the body carries on into the victim. ---
	# Leaps the last step, arms wrap round the shoulders, face buried in the neck.
	"pounce_wrap": { "worry": 1.4, "frantic": true, "keys": [
		[0.0, { J.HIPS_Y: H - 0.16, J.HIP_L: 0.55, J.KNEE_L: -0.85, J.HIP_R: 0.2, J.KNEE_R: -0.9,
			J.HIPS_PITCH: 0.2, J.SPINE_PITCH: 0.7, J.NECK_PITCH: -0.7, J.SH_L_X: 0.9, J.SH_R_X: 0.85,
			J.SH_L_OUT: 0.6, J.SH_R_OUT: 0.6, J.EL_L: 1.3, J.EL_R: 1.3 }],
		[0.24, { J.HIPS_Y: H - 0.04, J.HIPS_Z: -0.35, J.HIP_L: 0.9, J.KNEE_L: -0.6, J.HIP_R: -0.6,
			J.KNEE_R: -0.3, J.HIPS_PITCH: 0.3, J.SPINE_PITCH: 0.35, J.NECK_PITCH: -0.55,
			J.SH_L_X: 1.75, J.SH_R_X: 1.7, J.SH_L_OUT: 0.45, J.SH_R_OUT: 0.45, J.EL_L: 0.25, J.EL_R: 0.3 }],
		[HIT, { J.HIPS_Y: H - 0.08, J.HIPS_Z: -0.45, J.HIP_L: 0.7, J.KNEE_L: -0.7, J.HIP_R: -0.45,
			J.SPINE_PITCH: 0.4, J.NECK_PITCH: 0.15, J.NECK_ROLL: -0.4, J.NECK_YAW: 0.2,
			J.SH_L_X: 1.55, J.SH_R_X: 1.5, J.SH_L_OUT: -0.35, J.SH_R_OUT: -0.3, J.EL_L: 1.35, J.EL_R: 1.3 }],
		[0.75, { J.HIPS_Z: -0.35, J.SPINE_PITCH: 0.5, J.SPINE_YAW: 0.15, J.NECK_PITCH: 0.1,
			J.NECK_YAW: -0.2 }],
		[1.0, { J.HIPS_Z: -0.15, J.SPINE_PITCH: 0.45, J.SPINE_YAW: 0.0, J.NECK_PITCH: -0.3,
			J.NECK_ROLL: 0.0, J.NECK_YAW: 0.0, J.SH_L_OUT: 0.15, J.SH_R_OUT: 0.15, J.EL_L: 0.8, J.EL_R: 0.8 }],
	]},
	# Drives in low at the waist like a tackle, arms locking round, biting the flank.
	"tackle": { "worry": 1.3, "frantic": true, "keys": [
		[0.0, { J.HIPS_Y: H - 0.12, J.HIP_L: 0.6, J.KNEE_L: -0.7, J.HIP_R: -0.3, J.KNEE_R: -0.5,
			J.HIPS_PITCH: 0.3, J.SPINE_PITCH: 0.75, J.NECK_PITCH: -0.75, J.SH_L_X: 0.6, J.SH_R_X: 0.55,
			J.SH_L_OUT: 0.55, J.SH_R_OUT: 0.55, J.EL_L: 0.9, J.EL_R: 0.9 }],
		[0.26, { J.HIPS_Y: H - 0.14, J.HIPS_Z: -0.3, J.HIP_L: 0.85, J.KNEE_L: -0.95, J.HIP_R: -0.5,
			J.KNEE_R: -0.3, J.HIPS_PITCH: 0.3, J.SPINE_PITCH: 0.55, J.NECK_PITCH: -0.6,
			J.SH_L_X: 1.2, J.SH_R_X: 1.15, J.SH_L_OUT: 0.3, J.SH_R_OUT: 0.3, J.EL_L: 0.4, J.EL_R: 0.4 }],
		[HIT, { J.HIPS_Z: -0.36, J.SPINE_PITCH: 0.55, J.SPINE_YAW: 0.25, J.NECK_PITCH: -0.1,
			J.NECK_ROLL: 0.5, J.SH_L_X: 1.0, J.SH_R_X: 1.05, J.SH_L_OUT: -0.35, J.SH_R_OUT: -0.3,
			J.EL_L: 1.5, J.EL_R: 1.45 }],
		[0.75, { J.HIPS_Z: -0.3, J.SPINE_YAW: -0.1, J.NECK_PITCH: -0.25, J.NECK_YAW: 0.3 }],
		[1.0, { J.HIPS_Y: H - 0.08, J.HIPS_Z: -0.15, J.HIP_L: 0.5, J.KNEE_L: -0.5, J.HIP_R: -0.3,
			J.KNEE_R: -0.2, J.HIPS_PITCH: 0.2, J.SPINE_PITCH: 0.55, J.SPINE_YAW: 0.0,
			J.NECK_PITCH: -0.4, J.NECK_ROLL: 0.0, J.NECK_YAW: 0.0, J.SH_L_OUT: 0.2, J.SH_R_OUT: 0.2,
			J.EL_L: 0.8, J.EL_R: 0.8 }],
	]},
	# Grabs high, hauls itself up the victim's front and bites down from above.
	"climb_bite": { "worry": 1.2, "frantic": true, "keys": [
		[0.0, { J.HIPS_Y: H - 0.1, J.SPINE_PITCH: 0.55, J.NECK_PITCH: -0.7, J.SH_L_X: 1.6,
			J.SH_R_X: 1.5, J.EL_L: 0.6, J.EL_R: 0.7 }],
		[0.22, { J.HIPS_Y: H - 0.02, J.HIPS_Z: -0.25, J.HIP_L: 0.6, J.KNEE_L: -0.5, J.HIP_R: -0.3,
			J.SPINE_PITCH: 0.15, J.NECK_PITCH: -0.65, J.SH_L_X: 2.35, J.SH_R_X: 2.3,
			J.SH_L_OUT: 0.2, J.SH_R_OUT: 0.2, J.EL_L: 0.3, J.EL_R: 0.35 }],
		[HIT, { J.HIPS_Y: H + 0.04, J.HIPS_Z: -0.38, J.HIP_L: 1.0, J.KNEE_L: -1.2, J.HIP_R: -0.1,
			J.KNEE_R: -0.4, J.SPINE_PITCH: 0.45, J.NECK_PITCH: 0.55, J.NECK_ROLL: 0.3,
			J.SH_L_X: 1.95, J.SH_R_X: 1.9, J.SH_L_OUT: -0.1, J.SH_R_OUT: -0.1, J.EL_L: 1.4, J.EL_R: 1.35 }],
		[0.72, { J.NECK_PITCH: 0.3, J.NECK_YAW: -0.3, J.SPINE_YAW: 0.15 }],
		[1.0, { J.HIPS_Y: H - 0.06, J.HIPS_Z: -0.1, J.HIP_L: 0.4, J.KNEE_L: -0.4, J.HIP_R: -0.2,
			J.KNEE_R: -0.2, J.SPINE_PITCH: 0.45, J.NECK_PITCH: -0.35, J.NECK_ROLL: 0.0,
			J.NECK_YAW: 0.0, J.SPINE_YAW: 0.0, J.SH_L_X: 1.3, J.SH_R_X: 1.25, J.SH_L_OUT: 0.15,
			J.SH_R_OUT: 0.15, J.EL_L: 0.7, J.EL_R: 0.7 }],
	]},
}

## The names in the order `pick` and the rack use them.
const WALKER := ["grab_bite", "shoulder_bite", "pull_down", "hook_drag", "lurch_clutch", "face_shove_bite"]
const RUNNER := ["pounce_wrap", "tackle", "climb_bite", "grab_bite", "lurch_clutch"]

static var _baked := {} ## name -> [[u, PackedFloat32Array full pose], ...]


## Which attack a zombie makes: from its id and its count of attacks (every peer counts the same
## attacks), from the runner's or the walker's list; without arms always the snap. Each zombie
## favours three of its list (by id), so one keeps a manner of its own.
static func pick(sid: int, count: int, frantic: bool, has_arms: bool) -> String:
	if not has_arms:
		return "snap"
	var pool: Array = RUNNER if frantic else WALKER
	var start := posmod(sid * 7 + 3, pool.size())
	var step := posmod(count * 5 + sid * 3 + (count * count) % 3, 3)
	return pool[(start + step) % pool.size()]


## The full pose of attack `name` at `u` (0..1 of the swing), eased between its keys.
static func pose(name: String, u: float) -> PackedFloat32Array:
	var keys := _keys(name)
	u = clampf(u, 0.0, 1.0)
	for i in range(1, keys.size()):
		var k1: Array = keys[i]
		if u <= float(k1[0]) or i == keys.size() - 1:
			var k0: Array = keys[i - 1]
			var span := maxf(float(k1[0]) - float(k0[0]), 0.0001)
			var x := smoothstep(0.0, 1.0, clampf((u - float(k0[0])) / span, 0.0, 1.0))
			var a: PackedFloat32Array = k0[1]
			var b: PackedFloat32Array = k1[1]
			var out := PackedFloat32Array()
			out.resize(J.COUNT)
			for j in J.COUNT:
				out[j] = lerpf(a[j], b[j], x)
			return out
	var only: Array = keys[0]
	return only[1]


static func worry(name: String) -> float:
	var a: Dictionary = ATTACKS.get(name, {})
	return float(a.get("worry", 1.0))


## Each key as a full pose: the stance, then every key's joints carried forward.
static func _keys(name: String) -> Array:
	if _baked.has(name):
		return _baked[name]
	var cur := PackedFloat32Array()
	cur.resize(J.COUNT)
	for j: int in STANCE:
		cur[j] = STANCE[j]
	var out := []
	var a: Dictionary = ATTACKS[name]
	for key: Array in a.keys:
		var changes: Dictionary = key[1]
		for j: int in changes:
			cur[j] = changes[j]
		out.append([float(key[0]), cur.duplicate()])
	_baked[name] = out
	return out
