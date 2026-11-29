extends TestCase
## The attack library (ZombieAttacks): grabs and bites with many variants, picked the same on
## every peer, the mouth reaching the victim when the host deals the damage; and the head's
## flickers, short twitches instead of a head that keeps twisting round.

const STEP := 1.0 / 60.0


## Play attack `name` on a fresh rig up to `u` of the swing and give it back.
func _attack_at(name: String, u: float, id := 11) -> Humanoid:
	var rig := Characters.zombie(id, Zombie.Type.WALKER)
	add_child(rig)
	rig.set_anim(Humanoid.Anim.IDLE)
	for i in 30:
		rig.update(STEP, 0.0)
	rig.force_attack = name
	rig.set_anim(Humanoid.Anim.ATTACK)
	while rig.anim_t < u * Config.ZOMBIE_ATTACK_TIME:
		rig.update(STEP, 0.0)
	return rig


func test_every_attack_runs_from_the_start_to_the_end_of_the_swing() -> void:
	assert_gt(ZombieAttacks.ATTACKS.size(), 8, "a library, not one move")
	for name: String in ZombieAttacks.ATTACKS:
		var keys := ZombieAttacks._keys(name)
		assert_eq(float(keys[0][0]), 0.0, "%s starts at 0" % name)
		assert_eq(float(keys[keys.size() - 1][0]), 1.0, "%s ends at 1" % name)
		var last := -1.0
		var bites := false
		for k: Array in keys:
			assert_gt(float(k[0]), last, "%s keys in order" % name)
			last = float(k[0])
			if absf(float(k[0]) - ZombieAttacks.HIT) < 0.08:
				bites = true
		assert_true(bites, "%s has a key where the damage lands" % name)


func test_the_mouth_reaches_forward_when_the_damage_lands() -> void:
	for name: String in ZombieAttacks.ATTACKS:
		var rest := _attack_at(name, 0.0)
		var head_rest := rest.to_local(rest.neck.global_position)
		rest.free()
		var rig := _attack_at(name, ZombieAttacks.HIT + 0.04)
		var head := rig.to_local(rig.neck.global_position)
		assert_lt(head.z, head_rest.z - 0.1, "%s: the head goes in for the bite (models face -Z)" % name)
		assert_gt(head.y, 0.9, "%s: at the victim's chest or higher, not at its knees" % name)
		rig.free()


func test_armed_attacks_hold_on_with_both_hands_in_front() -> void:
	for name: String in ZombieAttacks.ATTACKS:
		if not ZombieAttacks.ATTACKS[name].get("arms", true):
			continue
		var rig := _attack_at(name, ZombieAttacks.HIT + 0.04)
		var chest := rig.to_local(rig.spine.global_position)
		for elbow: Node3D in [rig.elbow_l, rig.elbow_r]:
			assert_lt(rig.to_local(elbow.global_position).z, chest.z - 0.1, "%s: hands out in front, gripping" % name)
		rig.free()


func test_each_zombie_varies_its_attacks_and_every_peer_picks_the_same() -> void:
	var seen := {}
	for id in 40:
		var own := {}
		for n in range(1, 7):
			var a := ZombieAttacks.pick(id, n, false, true)
			assert_eq(a, ZombieAttacks.pick(id, n, false, true), "the same pick for the same id and count")
			assert_true(a in ZombieAttacks.WALKER, "a walker uses a walker's attack")
			own[a] = true
			seen[a] = true
		assert_gt(own.size(), 1, "zombie %d doesn't repeat one move" % id)
	assert_eq(seen.size(), ZombieAttacks.WALKER.size(), "the horde uses the whole list")
	for n in range(1, 7):
		assert_true(ZombieAttacks.pick(5, n, true, true) in ZombieAttacks.RUNNER, "a runner its own")
		assert_eq(ZombieAttacks.pick(5, n, false, false), "snap", "no arms: it only bites")
	var a1 := Characters.zombie(9, Zombie.Type.WALKER)
	var a2 := Characters.zombie(9, Zombie.Type.WALKER)
	add_child(a1)
	add_child(a2)
	for n in 4:
		for rig: Humanoid in [a1, a2]:
			rig.set_anim(Humanoid.Anim.ATTACK)
			rig.update(STEP, 0.0)
			rig.set_anim(Humanoid.Anim.WALK)
		assert_eq(a1.attack_name, a2.attack_name, "two peers' copies of zombie 9 play the same attack")
	a1.free()
	a2.free()


func test_losing_both_arms_turns_the_attack_into_a_snap() -> void:
	var rig := Characters.zombie(4, Zombie.Type.WALKER)
	add_child(rig)
	Humanoid.discard(rig.sever(Humanoid.Part.ARM_L))
	Humanoid.discard(rig.sever(Humanoid.Part.ARM_R))
	rig.set_anim(Humanoid.Anim.ATTACK)
	assert_eq(rig.attack_name, "snap")
	rig.free()


func test_the_head_flickers_instead_of_twisting() -> void:
	var rig := Characters.zombie(7, Zombie.Type.RUNNER)
	add_child(rig)
	var still := 0
	var run := 0.0
	var longest := 0.0
	var biggest := 0.0
	var samples := 0
	var t := 0.0
	while t < 30.0:
		var f := rig._flicker(t)
		samples += 1
		if f.length() < 0.001:
			still += 1
			run = 0.0
		else:
			run += 0.005
			longest = maxf(longest, run)
			biggest = maxf(biggest, f.length())
		t += 0.005
	assert_gt(float(still) / samples, 0.7, "still most of the time")
	assert_lt(longest, 0.2, "each twitch is over in a fifth of a second")
	assert_gt(biggest, 0.15, "but it is a real twitch")
	assert_lt(biggest, 0.6, "and never wrenches the head round")
	rig.set_anim(Humanoid.Anim.IDLE)
	var turned := 0.0
	for i in 600:
		rig.update(STEP, 0.0)
		turned = maxf(turned, absf(rig._cur[Humanoid.J.NECK_YAW]))
	assert_lt(turned, 0.35, "the eased head itself only drifts")
	rig.free()
