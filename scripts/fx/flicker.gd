class_name Flicker
extends Node3D
## A lamp on failing power (S326): its glow and its light stutter together, buzzing in short
## dips, sometimes dead for a second or two before catching again. Worked out from the time and
## the lamp's key, so it needs nothing from the network (a look, local to every peer).

var light: OmniLight3D
var mat: StandardMaterial3D
var energy := 1.0
var glow := 2.2
var key := 0
var _t := 0.0


func _process(dt: float) -> void:
	_t += dt
	var k := level(key, _t)
	if light != null:
		light.light_energy = energy * k
		light.visible = k > 0.02
	if mat != null:
		mat.emission_energy_multiplier = glow * maxf(k, 0.04)


## How lit a flickering lamp is at time `t` (0..1): mostly on, with dips at a buzz and dead spells.
static func level(lamp_key: int, t: float) -> float:
	var spell := MeshKit.hash01(lamp_key, floori(t * 0.6), 1)
	if spell < 0.22:
		return 0.0
	var r := MeshKit.hash01(lamp_key, floori(t * Config.FLICKER_RATE), 2)
	if r < 0.28:
		return r * 1.5
	return 0.85 + 0.15 * r
