class_name Missions
## The five Joinville missions, one per city POI (ids are CityData.POIS keys). What the menu shows.
## `sky` is the mission's time of day (TimeOfDay). A mission with a `map` plays on that compact map
## (S325) with its own objectives, whatever mode the menu has lit; the others host the city map
## with everyone at its POI and the mode's objectives.

const ORDER := ["terminal", "hospital", "prefeitura", "batalhao", "mirante"]

const INFO := {
	"terminal": { "sky": "dusk", "title": "TERMINAL CENTRAL", "kind": "RUN", "difficulty": 2,
		"brief": "Start in the bus terminal and fight your way north-east through the centre to the Prefeitura. Long street run, one checkpoint halfway.",
		"start": "Bus platforms", "goal": "Prefeitura steps" },
	"hospital": { "sky": "night", "title": "HOSPITAL DONA HELENA", "kind": "EXTRACTION", "difficulty": 3,
		"map": "hospital",
		"brief": "Start in the street and fight your way up through the hospital to the helicopter on the roof. Kills earn points; spend them on the doors between the wards. The first one up gets everyone out.",
		"start": "Rue de l'Hôpital", "goal": "Rooftop helipad" },
	"prefeitura": { "sky": "storm", "title": "PREFEITURA DE JOINVILLE", "kind": "DEFEND", "difficulty": 3,
		"brief": "Hold city hall by the river until the helicopter arrives. Barricade the windows; three waves, each bigger than the last.",
		"start": "Main hall", "goal": "Survive three waves" },
	"batalhao": { "sky": "overcast", "title": "62º BATALHÃO DE INFANTARIA", "kind": "DEFEND", "difficulty": 4,
		"brief": "Defend the barracks' parade ground until the helicopter lands. Ammo crates in the armoury, a mounted position on the guard tower, soldiers who turned.",
		"start": "Main gate", "goal": "Hold the parade ground" },
	"mirante": { "sky": "night", "title": "MIRANTE DE JOINVILLE", "kind": "EXTRACTION", "difficulty": 5,
		"brief": "Start at the gate at the foot of Morro da Boa Vista and fight your way up the switchback road through the forest and up the lookout tower to the helicopter. The first one up gets everyone out.",
		"start": "Gate at the foot of the hill", "goal": "Helicopter at the tower deck, 230 m" },
}


## The compact map a mission plays on ("" = the city at its POI).
static func own_map(id: String) -> String:
	return String(INFO.get(id, {}).get("map", ""))
