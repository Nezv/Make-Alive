# S094 Night Rain: joining it into the game

One plugin, `NightRain`, one actor, `ANightRain`. Put the plugin folder (`tools/night/S094/Plugin/NightRain`) in the
game's `Plugins/`, compile, run `assets.py` once in the editor (below), and place one `ANightRain` in the level (or run with `-NightRain`).
It depends on no other plugin.

## What it does
- Falling rain: two curtains of streaks (near and far) in boxes that follow the camera; all motion is in the vertex shader.
- Splashes (rings and crowns) on whatever surface is highest at that spot.
- Drips off roof edges, sills and awnings, found from the cover map.
- Dry under roofs and indoors: a top-down depth capture of the level (the cover map) tells every drop whether something is above it.
- Lightning: bolt, a directional flash light, a lit-sky shell, two to four flickers; strikes by themselves while `Rain >= StormRain`.

## Reading it from other effects
- `ANightRain::Find(World)`, then `GetRain()`, `GetWetness()` (0..1, rises in about 20 s of rain, dries in about 5 min), `GetFlash()`, `IsUnderCover(Point)`.
- `OnLightning(Direction, DistanceMeters, ThunderDelay)` : S091/S092 play the thunder after `ThunderDelay` seconds.
- Material parameter collection `/NightRain/MPC_Weather`: `Rain`, `Wetness`, `Flash`, `Drip`, `CoverTop`, `Wind`, `CoverRect`, `StrikeDirection`.
- Material function `/NightRain/MF_RainWetness` gives `Wetness` (here, now: zero under cover) and `Open` for any surface material (S092 reflections, S093 ground water).
- Console: `NightRain.Rain <0..1>`, `NightRain.Strike`. Call `RebuildCover()` after buildings are spawned or destroyed.

## Assets
The plugin's materials are made by script, not kept in git: with the plugin in the project run
`UnrealEditor-Cmd <project> -run=pythonscript -script=tools/night/S094/assets.py` (it writes `/NightRain/`).

## Gun events
Rain does not hook any gun event. Nothing in it depends on S095.

## Cost
Not measured yet (see REPORT.md): the plan has a `cost` step that logs the GPU time with rain on and off.
