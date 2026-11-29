class_name Points
extends RefCounted
## What each player has to spend (S324), kept by the host, no nodes: hits, kills, headshots,
## limbs and revives earn (Config.POINTS), bought doors cost. Everyone starts with
## Config.POINTS_START. `Game.earn_points` / `spend_points` change it and tell every peer.

var _p := {}


func join(id: int) -> void:
	if not _p.has(id):
		_p[id] = Config.POINTS_START


func of(id: int) -> int:
	return int(_p.get(id, Config.POINTS_START))


func add(id: int, n: int) -> void:
	join(id)
	_p[id] = maxi(0, int(_p[id]) + n)


## Earn what `reason` (a key of Config.POINTS) pays; returns it.
func earn(id: int, reason: String) -> int:
	var n := int(Config.POINTS.get(reason, 0))
	add(id, n)
	return n


## Take `n` if the player has it; false (nothing taken) if not.
func spend(id: int, n: int) -> bool:
	join(id)
	if int(_p[id]) < n:
		return false
	_p[id] = int(_p[id]) - n
	return true


func get_state() -> Dictionary:
	return _p.duplicate()
