# S090 · Street Acoustics: how it joins the game

## Joining
1. Copy `tools/night/S090/Plugin/StreetAcoustics/` into `unreal/Plugins/`. It enables Epic's Synthesis plugin (the
   convolution reverb) by itself. No Content, no change to the game's code or maps.
2. Packaging: add `Resources/` to the staged files, or the packaged game finds no impulse responses:
   in `StreetAcoustics.Build.cs`, `RuntimeDependencies.Add("$(PluginDir)/Resources/...");` (not tried packaged).

## What it does by itself
`UStreetAcousticsSubsystem` (one per game world) takes in every playing `UAudioComponent` that is not a UI sound:
`SpawnSound2D`, `SpawnSoundAtLocation`, `SpawnSoundAttached`, components on actors. It sets the component's sends
to its five reverb submixes, and for sounds placed in the world its low pass and fader (`AdjustVolume`) by the
walls in between. **A plugin that plays sounds needs to know nothing about it.**

Two things a sound plugin must keep to:
- **Spawn, don't fire and forget.** `PlaySoundAtLocation` / `PlaySound2D` make no component and stay dry.
- Leave `AdjustVolume`, the component's low pass and its sends to these five submixes alone.
- A sound that must stay dry (music, UI): set `bIsUISound`.

## Gun events (S095) and gun sounds (S096)
Nothing here binds to the gun events and nothing depends on another plugin. S096 plays each gun sound with
`SpawnSound2D` (own gun: gets the reverb of where the player is, never muffled) or `SpawnSoundAtLocation`
(placed: the reverb of where it and the player are, muffled through walls), so both are picked up as they are.
S096's own recorded `tail_indoor` / `tail_open` / `tail_street` layers, if it plays them, would double this
reverb: play one or the other.

## Calls, if wanted
| Call | Gives |
|---|---|
| `Adopt(Component)` | take a sound in now instead of at the next tick |
| `Probe(Location)` | roofed, open sky, distance to walls, slopes, floor height, and the five weights |
| `Occlusion(Ear, Source)` | walls between, share of detours through, gain, cutoff |
| `ListenerSpace()` | the place the player is in: for footsteps, ambience, zombie hearing |

## How a place is told
Traces against world-static collision: roofed (indoors) or not; indoors, stair flights around (sloped
surfaces) make a stairwell; outdoors, a high floor under open sky is a roof, walls closer than about 5 m are
between buildings, the rest is open street. The weights are soft, so doorways cross-fade.

## The impulse responses
`tools/night/S090/simulate.py` ray traces the built street's collision meshes (Blender, a few minutes) and
writes `Resources/IR/*.wav` and `spots.json`. Run it again when the street's shapes change much. One response
per kind of place, measured at one spot each: not per room.

## Check again
    python tools/night/S090/dry.py
    python tools/night/S090/run.py setup compile demo
    python tools/night/S090/plots.py
