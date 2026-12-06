# Make Alive · To verify by a person

What a person must judge by eye, ear or hand, and no test can. `ws verify` draws the page (`.ws/verify.html`): every check with its pictures, sounds and pages, OK / Issue and a note kept in the browser, and "Copy verdicts" to paste them back.

## Format (ws verify reads it)

- `## name` is a section of the page.
- `- [ ] **id** · title (S001) — what to judge` is one check; `[x]` once Nez has passed it. Only Nez ticks.
- Under a check: `- see: glob, glob` (pictures, `.wav` sounds, `.html` pages, from the project folder), `- ref: glob` (references shown beside them), `- make: command` (how to remake what it shows; for a play check, the exact command that starts it), `- src: glob` (the sources: a picture older than them is stale), `- note: text`, `- issue: text` (Nez's Issue verdict, until it is fixed).
- Every check has a path: what to look at under `see:`, or for a play check the command under `make:`.

## Checks

## Graphics (S006) · Esc, Settings, "Graphics"

Headless Godot draws nothing, so none of these looks has been seen in Godot yet: the tests only prove each option reaches the engine. The pictures in `renders/graphics/` are Blender's approximation of Low and Ultra. Every check below is yours to judge in the game window (`make:`).

- [ ] **gfx-page** · The Graphics section of the settings page (S006) — Esc, scroll to "Graphics": a "Graphics preset" row, then a heading per effect with its cost, each with a switch and its sliders. Changing anything must take effect at once, and Save as default must keep it.
  - make: & "C:\Users\Nez\Desktop\GitHub\Make Alive\tools\play.ps1"
  - see: renders/graphics/textures.png
  - note: textures.png is the decal marks, lens dirt and the four colour looks, drawn in code.
- [ ] **gfx-presets** · Low, Medium, High, Ultra (S006) — pick each and judge the look against the speed; is High the right factory setting? Depth of field and motion blur stay off in all four.
  - make: & "C:\Users\Nez\Desktop\GitHub\Make Alive\tools\play.ps1"
  - see: renders/graphics/compare_street_day.png, renders/graphics/compare_street_night.png, renders/graphics/compare_shops_night.png
  - src: game/fx/graphics_defs.gd, tools/render_graphics.py
  - note: Low on the left, Ultra on the right, by Blender: the game's own picture can differ.
- [ ] **gfx-light** · Lighting: tonemapper, auto exposure, SSAO, SDFGI, SSIL, SSR (S006) — try the four tonemappers by day and night; switch each of the others on and off and say which are worth their cost.
  - make: & "C:\Users\Nez\Desktop\GitHub\Make Alive\tools\play.ps1"
  - note: SDFGI, SSIL and the high SSR and SSAO qualities are the expensive ones.
- [ ] **gfx-wet** · Wet street, puddles and marks (S006) — the road should darken and mirror the sky and the lamps; puddles sit in it; the grime, leaks, cracks and blood on walls and road should read as part of the street, not stickers.
  - make: & "C:\Users\Nez\Desktop\GitHub\Make Alive\tools\play.ps1"
  - see: renders/graphics/compare_shops_night.png, renders/graphics/textures.png
  - note: Since S023 the wet road and its puddles are the ground's own and follow the weather; the Esc rows are now Water detail and Reflection probes (checks terrain-*).
- [ ] **gfx-fog** · Fog, shafts and low mist (S006) — the volumetric fog with the lamps' light shafts at night, the low mist along the road, the depth fog and aerial perspective by day. Too thick or too faint?
  - make: & "C:\Users\Nez\Desktop\GitHub\Make Alive\tools\play.ps1"
  - see: renders/graphics/compare_street_night.png
- [ ] **gfx-screen** · Bloom, lens flare and dirt, aberration, vignette, grain, sharpening (S006) — each should be subtle at its default and clearly visible when raised. The flare and dirt show when looking at a lamp or the sun.
  - make: & "C:\Users\Nez\Desktop\GitHub\Make Alive\tools\play.ps1"
  - see: renders/graphics/compare_street_night.png
- [ ] **gfx-aa** · Anti-aliasing and render scale (S006) — FXAA, SMAA, TAA, MSAA 2x/4x/8x, and render scale with bilinear, FSR 1 and FSR 2: edges, shimmer, speed.
  - make: & "C:\Users\Nez\Desktop\GitHub\Make Alive\tools\play.ps1"
- [ ] **gfx-shadows** · Shadows (S006) — map size, filter, distance, lamp shadows, contact shadows and the soft sun: look at the shadow edges by day and under the lamps at night.
  - make: & "C:\Users\Nez\Desktop\GitHub\Make Alive\tools\play.ps1"
  - see: renders/graphics/compare_street_day.png
- [ ] **gfx-grade** · Colour grading (S006) — neutral, bleak, warm, night cold and automatic (warm by day, cold at night), with brightness, contrast and saturation.
  - make: & "C:\Users\Nez\Desktop\GitHub\Make Alive\tools\play.ps1"
  - see: renders/graphics/textures.png
- [ ] **gfx-particles** · GPU particles (S006) — dust motes, ash, flies round the zombies, steam from the manholes, sparks and dust where bullets land, blood mist on a hit; each has its own switch.
  - make: & "C:\Users\Nez\Desktop\GitHub\Make Alive\tools\play.ps1"
- [ ] **gfx-flicker** · Lamp flicker, halos, signs (S006) — at night (press T or use the time slider): some lamps and signs stutter, every lit lamp has a halo.
  - make: & "C:\Users\Nez\Desktop\GitHub\Make Alive\tools\play.ps1"
  - see: renders/graphics/compare_street_night.png
- [ ] **gfx-sky** · Sky and atmosphere (S006) — cloud cover and stars, the physical sky by day (the painted one takes over at night).
  - make: & "C:\Users\Nez\Desktop\GitHub\Make Alive\tools\play.ps1"
- [ ] **gfx-off** · Depth of field, near blur when aiming, motion blur (S006) — all off by default; switch each on and judge it.
  - make: & "C:\Users\Nez\Desktop\GitHub\Make Alive\tools\play.ps1"
- [ ] **gfx-cost** · What each effect costs (S006) — on your PC, which switches cost frames you notice? Their headings say what was expected.
  - make: & "C:\Users\Nez\Desktop\GitHub\Make Alive\tools\play.ps1"

## Buildings: Windows and doors (S008)

- [ ] **openings-kit** · Every window and door family, close up (S008) — 14 window kinds (1 to 14) and 12 door kinds (15 to 26) in clay on a piece of wall. Is each one convincing: depth into the wall, frame, sill, lintel? Name by number any that look wrong or too thin.
  - see: library/gated/buildings/S008/kit_sheet.png, library/gated/buildings/S008/kit_windows.png, library/gated/buildings/S008/kit_doors.png
  - ref: library/reference/ref_quality_building_model_*.png
  - make: & "$env:LOCALAPPDATA\Programs\blender-5.3.0-windows-x64\blender.exe" -b --factory-startup --python "C:\Users\Nez\Desktop\GitHub\Make Alive\tools\buildings\kit_sheet.py" -- --only kit
  - src: tools/buildings/openings.py, tools/buildings/kit_sheet.py
  - note: Doors stand open so you can walk in. Glass is a shade darker here only so the bars read.
- [ ] **openings-facades** · Where windows and doors go (S008) — a house, shops with flats above, and an office tower, on plain walls with nothing else (no cornices, roofs or balconies: those are the exterior's). Judge the rhythm, the ground floors and the centred door.
  - see: library/gated/buildings/S008/facades.png
  - ref: library/reference/ref_quality_building_model_*.png
  - make: & "$env:LOCALAPPDATA\Programs\blender-5.3.0-windows-x64\blender.exe" -b --factory-startup --python "C:\Users\Nez\Desktop\GitHub\Make Alive\tools\buildings\kit_sheet.py" -- --only facades
  - src: tools/buildings/openings.py, tools/buildings/kit_sheet.py
  - note: These three are the hand-written examples with no style of their own, so they vary less than generated buildings will.

## Buildings: Exterior model at the references' quality (S009)

- [ ] **exterior-pairs** · Nine buildings' outer shells, each beside the reference it answers (S009) — walls, cornices, quoins, roofs with tanks and rails, balconies, the tower's glass and its setback top, the pavement with lamps and bins. Which ones fall short of their reference, and on what?
  - see: library/gated/buildings/S009/sheet.png, library/gated/buildings/S009/pair_fx_walkup.png, library/gated/buildings/S009/pair_b102.png, library/gated/buildings/S009/pair_b104.png
  - ref: library/reference/ref_quality_building_model_*.png
  - make: python "C:\Users\Nez\Desktop\GitHub\Make Alive\tools\buildings\exterior_sheet.py"
  - src: tools/buildings/exterior.py, tools/buildings/exterior_sheet.py, tools/buildings/check_exterior.py
  - note: Fire escapes are made, but mostly on back walls, so these front views rarely show one (the corner block in S011's object.png and aerial.png has them). Reference 1's hanging sign lettering is not made.

## Buildings: Empty rooms inside, all open (S010)

- [ ] **interior-cutaways** · Inside the three examples, roof and front wall off (S010) — floors, rooms, open doorways and the stair from the street to the roof. Could you walk through this? Is anything the wrong size?
  - see: library/gated/buildings/S010/cut_fx_walkup.png, library/gated/buildings/S010/cut_fx_tower.png, library/gated/buildings/S010/cut_fx_small.png, library/gated/buildings/S010/stair_fx_walkup.png, library/gated/buildings/S010/floor_fx_walkup.png
  - ref: library/reference/ref_quality_building_model_*.png
  - make: python "C:\Users\Nez\Desktop\GitHub\Make Alive\tools\buildings\interior_sheet.py" --renders
  - src: tools/buildings/interior.py, tools/buildings/interior_sheet.py
- [ ] **interior-plans** · Floor plans with every room named (S010) — are the flats, shops and offices laid out the way you want (sizes, a bathroom per flat, where the hall goes)?
  - see: library/gated/buildings/S010/plans_fx_walkup.png, library/gated/buildings/S010/plans_fx_tower.png, library/gated/buildings/S010/plans_b14.png, library/gated/buildings/S010/plans_b20.png
  - ref: library/reference/ref_quality_building_model_*.png
  - make: python "C:\Users\Nez\Desktop\GitHub\Make Alive\tools\buildings\interior_sheet.py" --plans
  - src: tools/buildings/interior.py, tools/buildings/interior_sheet.py

## The street, from procedural buildings (S012–S014)

The game street is now built from the procedural buildings: 11 of them on seed 2611, still in clay with the old street's wall colours (real colours come in S015, night lights in S016, new pictures in S017).

- [ ] **street-plan** · The new shop street from above (S012) — two rows of buildings behind the old pavements, a side street halfway, corner buildings on it and at the far end, one tower. Is the mix right for a shop street (sizes, how many buildings, where the tower stands), and are the doors (red) where shops should be?
  - see: library/gated/buildings/S012/street_plan_seed2611.png
  - make: python tools/buildings/spec.py --street --seed 2611 --write models/street/street.json; python tools/buildings/street_plan.py
  - src: tools/buildings/spec.py, tools/buildings/street_plan.py
  - note: The buildings start where the old pavement ended, so the street between the house fronts is now 18–21 m instead of 14 m (the lots keep their own pavement strip).
- [ ] **street-shop** · Walking into a shop (S014) — from the gun wall, walk down the street (no name boards now), find the snack bar's tables, and walk in through a street door. Do the doors, steps and ground floors feel right? Anything you bump into that you can't see, or walk through that should be solid?
  - make: & "C:\Users\Nez\Desktop\GitHub\Make Alive\tools\play.ps1"
  - src: game/street.gd, tools/buildings/collision.py
  - note: Glass is not solid on purpose: windows and shopfronts can be walked or shot through.
- [ ] **street-roof** · Climbing to a roof (S014) — go into the first building on the left (b2711001), find the stair at the back, climb all four floors and step out of the stair box onto the roof; look down the street; come back down and out. Try the tower too (16 floors).
  - make: & "C:\Users\Nez\Desktop\GitHub\Make Alive\tools\play.ps1"
  - src: game/street.gd, tools/buildings/collision.py, tools/buildings/exterior.py
  - note: The stairs are smooth ramps underneath (the player cannot step up stairs), so climbing feels like a slope.

- [ ] **street-fire-escapes** · Fire escapes on the side walls (S014) — none on a street front, none over a door. Is that where you want them? A building whose side wall has a door under its windows gets none (b3111000, middle).
  - see: library/gated/buildings/S014/fire_escapes.png
  - make: & "C:\Users\Nez\Desktop\GitHub\Make Alive\tools\play.ps1"
  - src: tools/buildings/spec.py, tools/buildings/exterior.py

## The ground: road, pavements, soil, grass and puddles (S023)

The street's ground is new: asphalt with wear, mended patches, cracks, oil, painted lines, concrete gutters and drain grates; pavements in concrete slabs, granite setts or calçada portuguesa (black waves on white) depending on the sector of the building behind; granite kerbs; soil and gravel in the yards and along the side street; grass verges cut into the pavement by the kerb. The weather moves all of it through its six values: puddles fill and dry, rain rings the water and runs down the gutters, snow and dew settle. Headless Godot draws nothing, so the game pictures need a window: the shot script below makes them (the Master runs it, with your OK). The plan picture is made without a window.

- [ ] **terrain-plan** · Where the puddles lie, from above (S023) — left: the grounds (dark road, grey pavements by pattern, brown soil, green grass, red drains); middle: puddles half full; right: full. Do the puddles sit where water would gather (along the gutters, in hollows), and are there too many or too few?
  - see: library/gated/S023/puddle_plan.png
  - make: & (& "C:\Users\Nez\Desktop\GitHub\Make Alive\tools\godot.ps1") --headless --path "C:\Users\Nez\Desktop\GitHub\Make Alive" --script res://tools/shots/S023_plan.gd
  - src: game/world/terrain.gd, game/world/terrain_ground.gdshader, game/world/terrain_grass.gdshader, game/world/vegetation.gd
- [ ] **terrain-dry** · The dry street at noon (S023) — at eye level on the road, by the kerb, and from a roof. Does the asphalt look worn and real, never tiled? Do the slabs, setts and calçada and the kerbs read right? Is the grass in the verges and the yards believable?
  - see: library/gated/S023/dry_noon_*.png
  - make: & (& "C:\Users\Nez\Desktop\GitHub\Make Alive\tools\godot.ps1" -Window) --path "C:\Users\Nez\Desktop\GitHub\Make Alive" --resolution 1920x1080 --script res://tools/shots/S023.gd -- "C:\Users\Nez\Desktop\GitHub\Make Alive\library\gated\S023"
  - src: game/world/terrain.gd, game/world/terrain_ground.gdshader, game/world/terrain_grass.gdshader, game/world/vegetation.gd
- [ ] **terrain-rain-night** · Rain at night (S023) — the quality bar: wet asphalt mirroring the lamps, as in the night ambience pictures. Do the puddles mirror the lamps and buildings, do the rain rings show, does the gutter water run into the drains?
  - see: library/gated/S023/rain_night_*.png
  - ref: library/reference/ref_city_night_in_game_ambience_*.png
  - make: & (& "C:\Users\Nez\Desktop\GitHub\Make Alive\tools\godot.ps1" -Window) --path "C:\Users\Nez\Desktop\GitHub\Make Alive" --resolution 1920x1080 --script res://tools/shots/S023.gd -- "C:\Users\Nez\Desktop\GitHub\Make Alive\library\gated\S023"
- [ ] **terrain-after-rain** · After the rain, half dry (S023) — the puddles shrunk to smaller pools with damp patches round them, the rest of the road drying lighter.
  - see: library/gated/S023/after_rain_*.png
  - make: & (& "C:\Users\Nez\Desktop\GitHub\Make Alive\tools\godot.ps1" -Window) --path "C:\Users\Nez\Desktop\GitHub\Make Alive" --resolution 1920x1080 --script res://tools/shots/S023.gd -- "C:\Users\Nez\Desktop\GitHub\Make Alive\library\gated\S023"
- [ ] **terrain-snow** · Snow (S023) — snow thicker on the verges, kerbs and soil, thin grey slush in the wheel tracks, grass whitened and pressed down.
  - see: library/gated/S023/snow_*.png
  - ref: library/reference/ref_city_night_in_game_ambience_1.png
  - make: & (& "C:\Users\Nez\Desktop\GitHub\Make Alive\tools\godot.ps1" -Window) --path "C:\Users\Nez\Desktop\GitHub\Make Alive" --resolution 1920x1080 --script res://tools/shots/S023.gd -- "C:\Users\Nez\Desktop\GitHub\Make Alive\library\gated\S023"
- [ ] **terrain-dew** · Dew at sunrise (S023) — a fine sheen on the grass and the ground in the low sun.
  - see: library/gated/S023/dew_sunrise_*.png
  - make: & (& "C:\Users\Nez\Desktop\GitHub\Make Alive\tools\godot.ps1" -Window) --path "C:\Users\Nez\Desktop\GitHub\Make Alive" --resolution 1920x1080 --script res://tools/shots/S023.gd -- "C:\Users\Nez\Desktop\GitHub\Make Alive\library\gated\S023"
- [ ] **terrain-play** · Walk it, and the cost (S023) — in the game, Esc → Graphics → "7 · Water on the ground": Water detail (Low to Ultra) and Reflection probes change only how finely the water is drawn, not how wet it is (that is the weather's, S024). On Ultra, does the street run as smoothly as before?
  - make: & "C:\Users\Nez\Desktop\GitHub\Make Alive\tools\play.ps1"
  - note: Until the weather (S024) is merged the street is dry in the game: the wet states are only in the shot pictures.

## Buildings: Assembly, export and the gated sheets (S011)

- [ ] **buildings-sheet** · Our clay renders beside the three references (S011) — judge the light, the soft shadows and the camera angles: does it read like the references? Now with the real outer walls, roofs, balconies and roof clutter.
  - see: library/gated/buildings/S011/sheet.png, library/gated/buildings/S011/object.png, library/gated/buildings/S011/like_ref2.png, library/gated/buildings/S011/like_ref3.png, library/gated/buildings/S011/aerial.png
  - ref: library/reference/ref_quality_building_model_*.png
  - make: & "C:\Users\Nez\Desktop\GitHub\Make Alive\tools\buildings.ps1"
  - src: tools/buildings.ps1, tools/buildings/build.py, tools/buildings/render.py
- [ ] **buildings-variety** · 15 buildings, every sector and use, sizes 1 to 5 (S011) — do they look like different buildings at a glance? Name any two that look alike, or any that looks wrong for its label.
  - see: library/gated/buildings/S011/catalogue.png
  - ref: library/reference/ref_quality_building_model_*.png
  - make: & "C:\Users\Nez\Desktop\GitHub\Make Alive\tools\buildings.ps1"
  - src: tools/buildings/spec.py, tools/buildings/openings.py, tools/buildings/render.py
- [ ] **buildings-street** · From the street and cut open (S011) — the view at eye height (1.7 m): are door, window and storey sizes right for a person? In the cutaway, do the rooms and floors look like a place you could walk through?
  - see: library/gated/buildings/S011/street.png, library/gated/buildings/S011/cutaway.png
  - ref: library/reference/ref_quality_building_model_*.png
  - make: & "C:\Users\Nez\Desktop\GitHub\Make Alive\tools\buildings.ps1"
  - src: tools/buildings/build.py, tools/buildings/render.py, tools/buildings/interior.py

## Buildings: colours and materials (S015)

Headless Godot draws nothing: the game's own look of the materials has not been seen yet. The Blender sheet is Blender's version of the same patterns and palettes; the shots are the game's.

- [ ] **s015-sheet** · Every material on a facade and a cube, and the sector palettes (S015) — do brick, plaster, stone, concrete, wood, metal, roof tiles, tar and glass read as what they are? Are the old town's colours warm and old enough, the centre's clean, homes more coloured than shops?
  - see: library/gated/S015/materials_walls.png, library/gated/S015/materials_roofs_metal_glass.png, library/gated/S015/palettes.png
  - ref: library/reference/ref_quality_building_model_*.png
  - make: & "$env:LOCALAPPDATA\Programs\blender-5.3.0-windows-x64\blender.exe" -b --factory-startup --python "C:\Users\Nez\Desktop\GitHub\Make Alive\tools\buildings\material_sheet.py"
  - src: game/world/materials.gd, tools/buildings/material_sheet.py
- [ ] **s015-shots** · The street's buildings in the game: three close, the street wide; day, night, rain, snow (S015) — judge against the references: brick, stone and the glass tower up close; wet facades darker and glossier with rain running down; snow only on roofs, sills and ledges; the glass reflecting the sky and the lamps and showing the rooms behind it.
  - make: & (& "C:\Users\Nez\Desktop\GitHub\Make Alive\tools\godot.ps1" -Window) --path "C:\Users\Nez\Desktop\GitHub\Make Alive" --resolution 1920x1080 --script res://tools/shots/S015.gd -- "C:\Users\Nez\Desktop\GitHub\Make Alive\renders\S015" 3
  - see: renders/S015/*.png
  - ref: library/reference/ref_quality_building_model_*.png, library/reference/ref_city_night_in_game_ambience_*.png
  - src: game/world/building.gdshader, game/world/glass.gdshader, game/world/weather.gdshaderinc, game/world/materials.gd
  - note: Opens a window (the Master runs it, with Nez's OK). 20 pictures, about a minute. Rebuild the street first after the merge (tools\buildings.ps1 -Street).
- [ ] **s015-play** · Walk the street on Ultra (S015) — up close the brick and stone should hold together without shimmer; far walls calm; the frame rate no worse than before the materials. Look through a window into a room, and out of one.
  - make: & "C:\Users\Nez\Desktop\GitHub\Make Alive\tools\play.ps1"
  - src: game/world/building.gdshader, game/world/glass.gdshader

## Buildings: Categories, lots and building specs (S007)

- [ ] **spec-plan** · 30 lots from above (S007) — five streets of six, one per district. Are the lot sizes, footprint shapes, corner lots, gaps between buildings and pavement strips what you want in each district? The stair core (dark square) should never sit on a street wall.
  - see: library/gated/buildings/S007/plan_sheet.png
  - ref: library/reference/ref_quality_building_model_*.png
  - make: & "$env:LOCALAPPDATA\Programs\blender-5.3.0-windows-x64\blender.exe" -b --factory-startup --python "C:\Users\Nez\Desktop\GitHub\Make Alive\tools\buildings\plan_sheet.py"
  - src: tools/buildings/spec.py, tools/buildings/plan_sheet.py
  - note: Lots in a street sit side by side so the pavement runs on; it is the buildings that keep apart (at least 1.5 m).
- [ ] **spec-massing** · The same 30 buildings as plain blocks (S007) — are heights and bulk right for each district and size, and do neighbours look different enough before any windows or detail? Which district looks wrong?
  - see: library/gated/buildings/S007/massing.png
  - ref: library/reference/ref_quality_building_model_*.png
  - make: & "$env:LOCALAPPDATA\Programs\blender-5.3.0-windows-x64\blender.exe" -b --factory-startup --python "C:\Users\Nez\Desktop\GitHub\Make Alive\tools\buildings\plan_sheet.py"
  - src: tools/buildings/spec.py, tools/buildings/plan_sheet.py

## Weather (S024) · Esc, Settings, "Daytime", Weather

Headless Godot draws nothing: the tests prove the numbers (each weather's wetness, puddles, snow, dew, rain and wind; the sky's cloud, sun and fog; smooth changes; the cover map; Auto repeating with its seed). How it looks needs the game window. The shot script writes 28 pictures (seven weathers, four views) into library/gated/S024/: the Master runs it with your OK, as it opens a window.

- [ ] **weather-states** · The six weathers (S024) — sunny, rain, winter, dew, sunrise, sunshine, each from the spawn, the middle of the street and a roof. Does each read as itself at a glance? Rain: a grey lid, slanting streaks, splashes, haze. Winter: cold pale light, snow drifting, breath. Dew: a still cool morning, low mist. Sunrise: dawn colours, a low sun, long shadows, mist in the low parts. Sunshine: bright sun with rays in the haze between the buildings.
  - see: library/gated/S024/*_street.png, library/gated/S024/*_mid.png, library/gated/S024/*_roof.png
  - make: & (& "C:\Users\Nez\Desktop\GitHub\Make Alive\tools\godot.ps1" -Window) --path "C:\Users\Nez\Desktop\GitHub\Make Alive" --resolution 1920x1080 --script res://tools/shots/S024.gd -- "C:\Users\Nez\Desktop\GitHub\Make Alive\library\gated\S024" 3
  - src: game/fx/weather.gd, game/fx/weather_particles.gd, game/fx/weather_mist.gd, game/fx/sky_dome.gd, tools/shots/S024.gd
- [ ] **weather-transition** · Half way from sunny to rain (S024) — clouds rolled in, the first rain, puddles starting. Smooth, nothing popping?
  - see: library/gated/S024/sunny_to_rain_*.png
  - make: & (& "C:\Users\Nez\Desktop\GitHub\Make Alive\tools\godot.ps1" -Window) --path "C:\Users\Nez\Desktop\GitHub\Make Alive" --resolution 1920x1080 --script res://tools/shots/S024.gd -- "C:\Users\Nez\Desktop\GitHub\Make Alive\library\gated\S024" 3
  - src: game/fx/weather.gd, tools/shots/S024.gd
- [ ] **weather-cover** · No rain or snow indoors or under cover (S024) — pick Rain, then Winter on the Esc page: walk into a shop, stand under an awning and a balcony. Nothing should fall there, and splashes should land on the roofs and awnings above.
  - make: & "C:\Users\Nez\Desktop\GitHub\Make Alive\tools\play.ps1"
  - note: The drops stop on a height field of the street seen from above; the materials read the cover map (a top-down height map of roofs, balconies and awnings, made at load).
- [ ] **weather-arcade-dry** · Under the arcade it stays dry in rain (S027) — in the rain pictures from under cover, the pavement and walls under the arcade are dry while the street beyond is dark, glossy and puddled; in the winter ones no snow lies there. No hard or odd-looking edge where dry meets wet?
  - see: library/gated/S024/rain_cover.png, library/gated/S024/winter_cover.png
  - make: & (& "C:\Users\Nez\Desktop\GitHub\Make Alive\tools\godot.ps1" -Window) --path "C:\Users\Nez\Desktop\GitHub\Make Alive" --resolution 1920x1080 --script res://tools/shots/S024.gd -- "C:\Users\Nez\Desktop\GitHub\Make Alive\library\gated\S024" 3
  - src: game/fx/weather_cover.gdshaderinc, game/world/weather.gdshaderinc, game/world/terrain_ground.gdshader, tools/shots/S024.gd
- [ ] **weather-auto** · Auto: the weather changes by itself (S024) — leave Weather on Auto (the default) for half an hour: a calm start of about five minutes, then events: clouds roll in, light then heavy rain, it stops, clears and the street dries; or cold clouds, snow that settles, then a thaw; or a hazy spell of sunshine. Are the pace and the mix right? With the clock at dawn (Dawn button) on a clear sky, sunrise mist and dew should come by themselves.
  - make: & "C:\Users\Nez\Desktop\GitHub\Make Alive\tools\play.ps1"
  - note: The same seed gives the same weather every run; --weather-seed=<n> picks another, --weather=<state> starts in one state.
- [ ] **weather-particles** · Rain, snow and mist amounts (S024) — Graphics, Particles, Amount: the rain, snow and wisps thin out with it. Is the heavy rain dense enough at High, light enough on Low?
  - make: & "C:\Users\Nez\Desktop\GitHub\Make Alive\tools\play.ps1"

## Combat feel (S025) · hits, ragdolls, aiming, scopes

Headless Godot draws nothing: the tests (group `combat`) prove the numbers: a head shot and a leg shot move the body differently, a shotgun shoves hardest, a death gives one ragdoll that starts at the pose and comes to rest by itself (1 to 3 s; every one of eight deaths of each kind under 4 s), at most 10 simulate at once; every gun's sight is centred fully aimed (0.00 px off at 1080p); the T-5000 magnifies 6x and the Dragunov 4x through the scope, and the mouse turns that many times slower. How it looks and feels needs the window: the shot script writes 26 pictures into library/gated/S025/ (the Master runs it with your OK).

- [ ] **combat-aim** · Each gun at the hip and fully aimed (S025) — aimed, does the sight sit right on the middle of the picture with the gun looking held, not floating? At the hip, does each gun sit naturally?
  - see: library/gated/S025/*_hip.png, library/gated/S025/*_aimed.png
  - make: & (& "C:\Users\Nez\Desktop\GitHub\Make Alive\tools\godot.ps1" -Window) --path "C:\Users\Nez\Desktop\GitHub\Make Alive" --resolution 1920x1080 --script res://tools/shots/S025.gd -- "C:\Users\Nez\Desktop\GitHub\Make Alive\library\gated\S025" 3
  - src: game/guns/viewmodel.gd, game/guns/weapons.gd, tools/shots/S025.gd
- [ ] **combat-scope** · Through the scope (S025) — the T-5000 (6x, a fine crosshair with thick posts) and the Dragunov (4x, the PSO chevrons): a sharp reticle, the world magnified inside, a black tube edge, the rest dimmed and blurred. The `_low` pictures are the cheaper version (Graphics "Scope picture" off: the whole view zooms). Does it read as a real scope?
  - see: library/gated/S025/scope_*.png
  - make: & (& "C:\Users\Nez\Desktop\GitHub\Make Alive\tools\godot.ps1" -Window) --path "C:\Users\Nez\Desktop\GitHub\Make Alive" --resolution 1920x1080 --script res://tools/shots/S025.gd -- "C:\Users\Nez\Desktop\GitHub\Make Alive\library\gated\S025" 3
  - src: game/guns/scope_view.gd, game/player/player.gd
  - note: The eyepiece follows the gun's scope; once the new gun models (S026) mark each scope's lens, the eye lines up with it by itself.
- [ ] **combat-hits** · A zombie mid-stagger and a ragdoll (S025) — a shotgun blast to the chest (thrown back, arms wide), rifle rounds to the left leg (down on that knee), a body thrown by a blast and the same body at rest. Do the poses look like hits, and the body like it fell, not dropped?
  - see: library/gated/S025/stagger_torso.png, library/gated/S025/stagger_leg.png, library/gated/S025/ragdoll_fall.png, library/gated/S025/ragdoll_rest.png
  - make: & (& "C:\Users\Nez\Desktop\GitHub\Make Alive\tools\godot.ps1" -Window) --path "C:\Users\Nez\Desktop\GitHub\Make Alive" --resolution 1920x1080 --script res://tools/shots/S025.gd -- "C:\Users\Nez\Desktop\GitHub\Make Alive\library\gated\S025" 3
  - src: game/zombies/hit_reaction.gd, game/zombies/zombie.gd, game/zombies/humanoid.gd, game/fx/ragdoll.gd, game/fx/gore.gd
- [ ] **combat-play** · Shoot and aim in the game (S025) — take guns off the wall and shoot zombies: head shots snap the head back, shoulder shots spin them, leg shots buckle the knee, a few rifle rounds or one shotgun blast make them reel. Kill some: they fall along the shot, limbs swinging, and come to rest without twitching, even on top of each other. Hold right-click: the raise is smooth, lowering quicker; the sight sways a little and breathes (more after a sprint or while walking); a shot kicks it up and it settles back; strafing tilts the gun. Take the T-5000 or the Dragunov and aim: look through the scope and turn (slower in the scope). Then Esc, Graphics, "23 · Rifle scopes": switch "Scope picture" off and aim again.
  - make: & "C:\Users\Nez\Desktop\GitHub\Make Alive\tools\play.ps1"

## Guns: the nine models at the reference's quality (S026)

The guns are now real models built in Blender (tools/guns/), not boxes: rounded and bevelled, with sights, pins and screws, serrations, rails, grip texture, magazines, suppressors and scopes with glass. Dark gunmetal and polymer like your reference, with the barrels and worn edges in bright bare steel; steel and aluminium reflect the sky by day and the lamps at night. The tests prove every gun loads with its magazine and action as separate parts, its hand and sight points where they were, metal that reflects, and the scopes' eyepieces for the scope view. The in-game pictures need a window: the Master runs the shot script with your OK.

- [ ] **guns-sheet** · The nine guns beside your reference (S026) — each gun from the side and three-quarter front, the same studio light as your picture. Curvy and detailed enough? Is each one true to its own silhouette? Which gun needs more work?
  - see: library/gated/S026/guns_sheet.png
  - ref: library/reference/ref_quality_weapon_model_1.png
  - make: & "C:\Users\Nez\Desktop\GitHub\Make Alive\tools\guns.ps1" -Sheet
  - src: tools/guns/models.py, tools/guns/kit.py, tools/guns/materials.py
- [ ] **guns-in-hand** · Each gun in hand, at the hip and aimed, day and night (S026) — by day the steel should catch the sky; at night, under a street lamp, bright highlights on the edges and the barrel while the polymer stays matte. Do the guns look solid and right in your hands?
  - see: library/gated/S026/shots/*_day_*.png, library/gated/S026/shots/*_night_*.png
  - make: & (& "C:\Users\Nez\Desktop\GitHub\Make Alive\tools\godot.ps1" -Window) --path "C:\Users\Nez\Desktop\GitHub\Make Alive" --resolution 1920x1080 --script res://tools/shots/S026.gd -- "C:\Users\Nez\Desktop\GitHub\Make Alive\library\gated\S026\shots" 3
  - src: game/guns/guns.gd, game/guns/gun.gdshader, game/guns/gun_glass.gdshader, game/guns/gun_materials.gd, tools/shots/S026.gd
- [ ] **guns-play** · Reload, fire and the scopes with the new models (S026) — take each gun from the wall: reload (the magazine comes out as its own part), fire (the slide, bolt or pump moves), aim the T-5000 and the Dragunov through their scopes. Anything floating, clipping into the hands, or in the wrong place?
  - make: & "C:\Users\Nez\Desktop\GitHub\Make Alive\tools\play.ps1"
  - note: In rain the guns get wet like the street; under a roof they stay dry.

## The whole city textured (F002) · night, rain, dew

Everything you see on the street now wears a textured material that takes the weather, not just the buildings and the ground: the walls closing the street's ends and the backs of the lots are board-marked concrete with a cap; beyond each end stand two real buildings (copies of the street's own, in other colours) instead of the plain blocks; the snack bar's tables and chairs, the gun wall's board and the manhole lids wear the same materials. The lamp posts, benches, bins, bollards and awnings keep their own pictures but now get wet in rain, take snow on top, catch the morning dew, and stay dry under cover; the lamps still glow at night. A new test walks every drawn surface of the street and fails on any without the weather (only the things that move or only shine are left out: zombies, particles, tracers, casings, gore, the muzzle flash, your own hands, the labels, the lamp halos). The pictures need a window: the Master runs the shot script with your OK.

- [ ] **city-textured** · The whole city at night, in rain, in rain at night and in the morning dew with its mist — seven views each: the spawn looking down the street, the middle looking back, the side street, the far end looking back, a roof, and from 25 m up behind each end. Does every surface look like a real material, wet in the rain and dewy in the morning? Do the buildings beyond the ends read as buildings? Do the lamp posts and benches shine wet in rain, and stay dry under the awnings?
  - see: library/gated/F002/*.png
  - make: & (& "C:\Users\Nez\Desktop\GitHub\Make Alive\tools\godot.ps1" -Window) --path "C:\Users\Nez\Desktop\GitHub\Make Alive" --resolution 1920x1080 --script res://tools/shots/F002.gd -- "C:\Users\Nez\Desktop\GitHub\Make Alive\library\gated\F002" 3
  - src: game/street.gd, game/world/prop.gd, game/world/prop.gdshader, game/guns/gun_panel.gd, tools/shots/F002.gd, tools/materials_check.gd

## New Game and Load Game (S028)

The title screen's Start is now two buttons, New Game and Load Game. New Game opens the street until the new-game screen (S030) is there. Load Game stays greyed out with "No saved games yet" until something writes a save.

- [ ] **s028-menu** · The two buttons and the Load Game list (S028) — are New Game and Load Game right, stacked in the middle, and is the greyed Load Game with its hint clear? Once there are saves: does the list (name and date, newest first, Back or Esc to return) read well?
  - see: game/menu.tscn
  - make: & "C:\Users\Nez\Desktop\GitHub\Make Alive\tools\play.ps1"
  - note: The command starts the main folder's game: it shows these once the branch is merged.

## Survivors: the new-game screen (S030)

The new-game screen shows three survivors side by side, each a body turning slowly with their stats under it; the die at the bottom centre rolls all three at once; "Start with these three" saves them and opens the street. The bodies are stubs (the zombies' skeleton and round body dressed as living people) until the survivor bodies (S029) are talked over. Headless Godot draws nothing: the tests prove the numbers, the layout and that the die, Back and Start work. The pictures need a window: the Master runs the shot script with your OK.

- [ ] **s030-new-game** · Three survivors and the die (S030) — can you read each one at a glance: name, age, the four skills as stars, the fifth skill, good traits (green) apart from bad (red), health and stamina? Do the three read as different people? Is the die where you want it, and is `rolling.png` a roll you like? Are the names, skills and traits the kind you meant?
  - see: library/gated/S030/*.png
  - make: & (& "C:\Users\Nez\Desktop\GitHub\Make Alive\tools\godot.ps1" -Window) --path "C:\Users\Nez\Desktop\GitHub\Make Alive" --resolution 1920x1080 --script res://tools/shots/S030.gd -- "C:\Users\Nez\Desktop\GitHub\Make Alive\library\gated\S030"
  - src: game/new_game.gd, game/survivors/*.gd, tools/shots/S030.gd

## Night, mist, the city beyond, skies, colour fringes, the gun pictures (F003)

Six things the 105 pictures showed wrong. Night is now dark: a weak moon, a black-blue sky, and the eye adjusts far less in the dark, so the street lamps carry the night. The low mist is a fifth as dense and follows the weather: almost nothing at a clear noon, a real bank in the morning dew and at night. Beyond the walls the city goes on as about 1,800 plain buildings in blocks out to nearly half a kilometre, with streets between them, a shop row on each street floor and rows of windows above, some lit at night; past them the sky's town is soft instead of a patchwork. Bright skies no longer burn to white (the picture's white point was raised, mid-tones kept the same). Colour fringes are off in every preset (and a third as strong when switched on). The gun pictures now stand in the open street, with a zombie held ahead for the scopes. The tests prove the numbers (mist, exposure, the far city's blocks, lights and shadows, the same city every time); how it looks needs a window: the Master runs the two shot scripts with your OK.

- [ ] **f003-night** · Night (F003) — dark, not a purple dusk: does the street read as night, lit mostly by its lamps, with the far city's windows lit here and there?
  - see: library/gated/F003/night_*.png
  - make: & (& "C:\Users\Nez\Desktop\GitHub\Make Alive\tools\godot.ps1" -Window) --path "C:\Users\Nez\Desktop\GitHub\Make Alive" --resolution 1920x1080 --script res://tools/shots/F003.gd -- "C:\Users\Nez\Desktop\GitHub\Make Alive\library\gated\F003" 3
  - src: game/fx/time_of_day.gd, game/fx/graphics.gd
- [ ] **f003-mist** · The low mist (F003) — at a clear noon no glowing strip on the road; in the morning dew still a soft bank of mist.
  - see: library/gated/F003/noon_*.png, library/gated/F003/dew_*.png
  - make: & (& "C:\Users\Nez\Desktop\GitHub\Make Alive\tools\godot.ps1" -Window) --path "C:\Users\Nez\Desktop\GitHub\Make Alive" --resolution 1920x1080 --script res://tools/shots/F003.gd -- "C:\Users\Nez\Desktop\GitHub\Make Alive\library\gated\F003" 3
  - src: game/fx/weather_mist.gd, game/fx/graphics.gd
- [ ] **f003-city-beyond** · The city beyond the street (F003) — from a roof and from 25 m up: blocks of buildings with windows and streets between them, fading into the haze, not flat coloured squares. Does it read as a city?
  - see: library/gated/F003/*_roof.png, library/gated/F003/*_above_spawn.png, library/gated/F003/*_above_far.png, library/gated/F003/*_side.png
  - make: & (& "C:\Users\Nez\Desktop\GitHub\Make Alive\tools\godot.ps1" -Window) --path "C:\Users\Nez\Desktop\GitHub\Make Alive" --resolution 1920x1080 --script res://tools/shots/F003.gd -- "C:\Users\Nez\Desktop\GitHub\Make Alive\library\gated\F003" 3
  - src: game/world/far_city.gd, game/world/building.gdshader, game/fx/sky_shader.gd
- [ ] **f003-sky** · Daytime skies (F003) — at noon and in rain, a blue or grey sky with clouds, not burnt out to white; the street not darker than before.
  - see: library/gated/F003/noon_*.png, library/gated/F003/rain_*.png, library/gated/F003/S025/*.png
  - make: & (& "C:\Users\Nez\Desktop\GitHub\Make Alive\tools\godot.ps1" -Window) --path "C:\Users\Nez\Desktop\GitHub\Make Alive" --resolution 1920x1080 --script res://tools/shots/F003.gd -- "C:\Users\Nez\Desktop\GitHub\Make Alive\library\gated\F003" 3
  - src: game/fx/graphics.gd, game/fx/graphics_defs.gd
- [ ] **f003-fringes** · No colour fringes at the picture's edges (F003) — look at the corners of any picture: no red and blue edges.
  - see: library/gated/F003/*.png
  - make: & (& "C:\Users\Nez\Desktop\GitHub\Make Alive\tools\godot.ps1" -Window) --path "C:\Users\Nez\Desktop\GitHub\Make Alive" --resolution 1920x1080 --script res://tools/shots/F003.gd -- "C:\Users\Nez\Desktop\GitHub\Make Alive\library\gated\F003" 3
  - src: game/fx/graphics_defs.gd, game/fx/graphics_post.gd
- [ ] **f003-gun-pictures** · The gun pictures (F003) — each gun in the open street, not against a shop wall; through the scopes, a zombie down the street instead of bricks.
  - see: library/gated/F003/S025/*.png
  - make: & (& "C:\Users\Nez\Desktop\GitHub\Make Alive\tools\godot.ps1" -Window) --path "C:\Users\Nez\Desktop\GitHub\Make Alive" --resolution 1920x1080 --script res://tools/shots/S025.gd -- "C:\Users\Nez\Desktop\GitHub\Make Alive\library\gated\F003\S025" 3
  - src: tools/shots/S025.gd
- [ ] **f003-play** · Play at noon and at night (F003) — Esc, Settings, "Daytime": set noon, then night. Climb to a roof and look out over the city. Does the night feel dark, and the city go on?
  - make: & "C:\Users\Nez\Desktop\GitHub\Make Alive\tools\play.ps1"

## Survivor bodies (S029)

- [x] **s029-pair-smooth** · The standard female and male bodies, smooth finish (S029) — passed by Nez in chat, 2026-12-05
  - see: library/gated/S029/standard_pair/*

## Workflow: token spend (S036)

- [ ] **s036-token-spend** · Where the Make Alive threads' tokens go (S036) — read the ranking and the short answer; do you want the three bigger levers (the 128k window, smaller standing text, shorter threads) done?
  - see: library/gated/S036/token_spend.md
  - make: python library/reference/S036_token_spend.py

## Tools (S037)

- [ ] **s037-voices** · Qwen3-TTS sample lines (S037) — do the three voices (woman, man, kid) sound like characters you'd keep? hi, follow, warning
  - see: library/gated/S037/voices/*
  - make: & "$env:LOCALAPPDATA\Programs\qwen3-tts\.venv\Scripts\python.exe" tools\voices\lines.py

## The standard male face shell (S029)

- [x] **s029-face-male** · The standard male face shell (S029) — passed; a baseline, ready to use, not final (Nez · chat 2026-12-05); perfected in S061
  - see: library/gated/S029/face/*.png
  - make: blender -b models/base/male_realistic.blend --python tools/standard_face/build.py

## The standard female face shell (S029)

- [x] **s029-face-female** · The standard female face shell (S029) — passed as a baseline, ready to use, not final (Nez · chat 2026-12-05: "Ship it this way, as a baseline"); perfected in S061
  - see: library/gated/S029/face_female/*.png
  - make: blender -b models/base/female_realistic.blend --python tools/standard_face/build.py

## The grey street in Unreal (S039) (S039)

- [ ] **s039-ue-street** · The grey street in Unreal (S039) (S039) — is this your street: every building there, in place, facades whole? Shade reads blue under the sky: fine or too blue? Streets ends are open and the ground is flat (end walls, end buildings, far city not ported).
  - see: library/gated/S039/*.png
  - make: & "C:\Users\Nez\Desktop\GitHub\Make Alive\.worktrees\game\tools\unreal.ps1" -Build -Render
  - note: Play it: & "C:\Users\Nez\Desktop\GitHub\Make Alive\.worktrees\game\tools\unreal.ps1" -Play

## Play the grey game from the Desktop (S038, S001) (S038)

- [ ] **s038-play-desktop** · Play the grey game from the Desktop (S038, S001) (S038) — double-click Make Alive, press Start. Do mouse speed, walking, sprinting (Shift), jumping (Space), crouching (Ctrl or C) and the view's width feel right? Can you go in through the doors and up the stairs to a roof (stairs are not machine-tested)? Is it smooth? Esc: menu; Esc again: quit.
  - see: library/gated/S038/*.png
  - make: & "C:\Users\Nez\Desktop\GitHub\Make Alive\.worktrees\game\tools\unreal.ps1" -Build -Package
  - note: Play: the Desktop shortcut "Make Alive", or & "$env:LOCALAPPDATA\Programs\MakeAlive\Windows\MakeAlive.exe"

## Faces, wave two (S061)

- [ ] **s061-faces-wave-two** · Faces, wave two: neutral female with open eyes, more sliders, male lips (S061) — is the female neutral enough to vary from? Do the example variants read as different women? Anything lumpy or too far? Are the male's lips right? (library/gated/S061/female/ and male/: before_after first)
  - see: library/gated/S061/*/*.png
  - make: blender -b models/base/female_realistic.blend --python tools/standard_face/wave2/build.py

## The two survivors walking in the street (faces on, Unreal skeleton) (S029)

- [ ] **s029-walking** · The two survivors walking in the street (faces on, Unreal skeleton) (S029) — double-click Make Alive, press Start: the man walks on the left pavement, the woman on the right. Walk around them. Judge: size against the doors, the faces, the neck join (the man keeps a faint line at the back), shoulders, hips, knees and elbows in motion, whether the feet slide, and the shape against your references. They are grey; the man's hands stay fists and fingers don't move.
  - see: library/gated/S029/ingame/*.png
  - make: & "C:\Users\Nez\Desktop\GitHub\Make Alive\.worktrees\game\tools\unreal.ps1" -Build -Package
  - note: Play: the Desktop shortcut "Make Alive", or & "$env:LOCALAPPDATA\Programs\MakeAlive\Windows\MakeAlive.exe"

## Player view: first and third person (S064)

- [ ] **s064-views** · First and third person (S064) — open Make Alive, Start. V switches views. Judge: where the camera sits behind you, running and strafing in both, what you see of yourself looking down, and the camera against walls and indoors. Crouching only lowers the view: the body stays upright.
  - see: library/gated/S064/*.png
  - make: & "C:\Users\Nez\Desktop\GitHub\Make Alive\.worktrees\game\tools\unreal.ps1" -Package
  - note: Play: the Desktop shortcut "Make Alive", or & "$env:LOCALAPPDATA\Programs\MakeAlive\Windows\MakeAlive.exe"

## Stairs and ladders (S065)

- [ ] **s065-climbing** · Stairs and fire escapes (S065) — walk in a front door, find the stair and climb to the roof. The fire escapes are on two buildings' side walls (the first on the left from the start, and one far down on the left): walk into the wall under the hanging ladder and keep holding W up to the roof; on the roof walk back into the same spot to go down; S backs up. Judge: how climbing feels, the speed, and getting on and off. There is no climbing animation.
  - see: library/gated/S064/player_view.png
  - make: & "C:\Users\Nez\Desktop\GitHub\Make Alive\.worktrees\game\tools\unreal.ps1" -Build -Package
  - note: Play: the Desktop shortcut "Make Alive", or & "$env:LOCALAPPDATA\Programs\MakeAlive\Windows\MakeAlive.exe"
