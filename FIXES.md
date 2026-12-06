# Make Alive · Fixes

Repairs to finished work, kept outside the plan: "If a thread is a fix then it's not a step, it's F### and doesn't count to the project bigger picture, hotfixes can't appear in the project graph." (Nez · chat 2026-12-03)

## Format

- `## [ ] F### · name` is a fix (`[x]` merged, `[~]` started). The `> ` line under it: `fixes` (the items it repairs), `thread`, `branch`, `see`, separated by ` | `.
- `- ` bullets say what was wrong and what changed.
- A fix's thread is titled with its id (`F002 City textured`). A fix never adds, ticks or reopens anything in PROGRESS.md; its checks go to VERIFY.md like any other.

## [x] F001 · The ragdolls come to rest every time
> fixes: S025 | thread: #34 | branch: s025-combat (merged a19e9a0)
- Wrong: the whole check failed now and then on "it comes to rest by itself in 5.0 s". A light limb jittered against the kerb, the ground or a nearly locked joint, so the body never counted as still and was only frozen by the 5 s cutoff.
- Changed: limb weights closer together, joints allowed a little twist, no heavy damping while settling, stillness judged by the torso and the limbs still off the ground, a brake after 2.5 s. The test kills eight zombies of every kind; each must rest by itself in under 4 s.
- Proved: three more combat runs (slowest 1.98, 1.9, 2.27 s) and the whole check pass.

## [x] F002 · The whole city textured, and the pictures of it
> fixes: S015, S027 | thread: #36 | branch: s028-city (merged 4b1d91b) | see: library/gated/F002/
- Wrong (Master's audit 2026-12-03): the street's own boxes (the walls closing each end and the lots' backs, the two blocks beyond each end, the snack bar's tables) were flat colours with no texture and no weather; the props (lamp posts, benches, bins, bollards, awnings) had textures but never got wet or snowy.
- Changed: the boxes wear S015's materials (the blocks beyond the ends read as buildings); the props take the weather and keep their textures; a check that every drawn surface wears a textured, weather-aware material; the shot script `tools/shots/F002.gd` (night, rain, rain at night, morning dew with fog, across the whole city).
- Asked by Nez · chat 2026-12-03: "take screenshots during the night, raining, morning dew fog, the entire city should be textured."
- Also found by the new check and fixed: the gun wall's board and the manhole lids. The blocks beyond each end are now two of the street's own low buildings, drawn only (no collision).
- Proved: the whole check passes on main after the merge.

## [x] F003 · Night, mist, the city beyond, skies, colour fringes, the gun pictures
> fixes: S023, S024, S025, F002 | thread: #38 | branch: f003-look (worktree .worktrees/f003-look) | see: library/gated/F003/
- Wrong (Master's look at the 105 pictures, 2026-12-03): night too bright (a purple dusk); a glowing strip of mist on the road in almost every picture, even at clear noon; beyond the street a flat patchwork of coloured squares, not a city; daytime skies burn out to white, washing out the gun pictures; colour fringes at the picture edges; S025's gun pictures stand against a shop wall and the scopes look at bricks instead of a zombie.
- Changed (merged 2026-12-04): night dark (a weak moon, a black-blue sky, the eye adjusts less, so the lamps carry it); the low mist a fifth as dense and following the weather and the hour; about 1,800 plain buildings in blocks out to nearly half a kilometre, some windows lit at night (`game/world/far_city.gd`, drawn only); bright skies keep their colour; colour fringes off in every preset; the gun pictures in the open street, scopes on a zombie. Pictures wait for a window run (VERIFY: f003-*).

## [~] F004 · Rounder bodies: twice the triangles, the face kept
> fixes: S029 | thread: #48 | branch: f004-body-density (worktree .worktrees/f004-body-density, from s029-bodies) | see: library/gated/F004/
- Asked by Nez · chat 2026-12-04, on the petite pass: "What happens if we double the triangles? Except the face, it's at it's limits" Then: "Alright, send the F### worker."
- Wrong: of the adult woman's 3,176 triangles the torso and legs have about 870 (head 1,038, arms and hands 1,272), so the shoulder tips are angular, a dark crease shows under the breasts, and the hips, buttocks and thighs are faceted.
- To change: the face and hands kept; the torso, chest, shoulders, hips, buttocks and legs three to four times denser, near 5,500 to 6,000 triangles, the new points on MakeHuman's own body surface; density a setting of the builder, today's mesh kept as the light copy for crowds and distance. Supersedes the S029 note "The cap stays near 5,000 until the petite pass is judged."

## [x] F005 · Play button starts the Unreal game
> fixes: S038 | merged 68d94e6
- Wrong: tools/play.ps1 still starts the old Godot game, so it shows no Unreal guns or night lighting

## [~] F006 · Street and world finished
> fixes: S097,S089
- Wrong: packaged game's first view draws no buildings (only lit windows float); buildings bare clay; lit windows flat cards; noon washed blue; picture camera inside the head; loading text in shots; rain, ground water and glass not joined

## [~] F007 · Guns and player finished
> fixes: S097,S095
- Wrong: muzzle flash lights the whole street; guns black at night; block hands; no gun in third person; scopes, reverb and silencers not joined; never played with keys or heard
