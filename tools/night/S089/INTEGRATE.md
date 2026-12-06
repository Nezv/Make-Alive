# Lighting (S089): how it joins the game

## Steps
1. Copy `tools/night/S089/Plugin/MALighting/` to `unreal/Plugins/MALighting/` (a project plugin is on by itself).
2. Compile (`tools\unreal.ps1 -Compile`).
3. After `build_street.py` has built `/Game/Maps/Street`, run `tools/night/S089/place.py` in a **full editor**, not
   the `pythonscript` commandlet: it needs the static mesh editor subsystem. `run.py place` shows how
   (`init_unreal.py` copied to `Content/Python`, `MA_JOB` = the script, `-RenderOffScreen`). Set `MA_STREET` to
   `models/street`. It also needs `materials.py` and `street_data.py` beside it.
4. The packaged game cooks the plugin's materials because the rig in the map refers to them.

`place.py` removes the grey street's own sun, sky light, atmosphere and exposure volume and puts in one actor,
`MALightingRig`. It also sets the building meshes' glass slot to a see-through stand-in and raises their distance
field resolution (2.0) and Lumen card count (96).

## Using it
| What | How |
|---|---|
| The switch, day and night | key **N**; `AMALightingRig::ToggleNight()` |
| Any time | `MA.Time noon\|sunrise\|night [seconds]`; `SetTime(EMATime, Seconds)`; `-MATime=night` at start |
| Read the time | `GetTime()`, `GetNightAmount()` (0 day, 1 night), event `OnTimeChanged(Time, NightAmount)` |
| Tune | on the rig: `LampCandelas`, `RoomCandelas`, `RoomLightCount`, `FlickerLamp` (-1 for none), `FillCandelas` (the faint shadowless light that follows the eye indoors at night so a dark room stays readable; 0 for none) |

## What it expects of others
- **Exposure belongs here.** Another unbound post process volume that sets exposure will fight it (this one has
  priority 1). Muzzle flashes (S095), headlamps and lightning (S094) should be ordinary lights in candelas/lux:
  the scale is noon sun 6 lux, moon 0.07, street lamp 26 cd, a lit room 3 cd. A flash of 100 to 400 cd reads well
  at night.
- **Glass (S092):** replace `M_MAGlass` freely, but glass must not block light (translucent, or no shadow and not
  in Lumen's scene), or the rooms go black. Lit windows are separate panes 4 mm outside the glass, one-sided.
- **Fog:** the rig owns the only exponential height fog (volumetric). Rain or mist should ask for density through
  the rig rather than add a second one.
- N is taken.

## Not included
- No change to `unreal/` and no change to the game's own code.
- The packaged game's walk check does not see the lamp posts' places; posts have collision and stand at the
  pavement edge.
