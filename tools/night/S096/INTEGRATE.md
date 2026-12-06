# S096: putting the gun sounds into the game

## What is here

| Where | What |
|---|---|
| `Plugin/` | The `GunSounds` plugin (C++, no dependency on the other night plugins) |
| `library/gated/S096/wav/<folder>/` | The 342 `.wav` files (48 kHz mono 16 bit), the only copy |
| `import_sounds.py` | Editor script: imports them as `/GunSounds/Audio/<folder>/SW_<name>_<n>` (the `.uasset` files are generated, not in git) |
| `sources.py`, `build.py` | Fetch the CC0 recordings and cut the sounds again |
| `check.py`, `demo.py` | Number checks; listening files and plots |
| `run.py` | Scratch project in `models/night/S096/proj/`: setup, compile, content, selftest |

## Steps

1. Copy `Plugin/` to `<project>/Plugins/GunSounds/`.
2. Compile, then import the sounds:
   `UnrealEditor-Cmd.exe <project> -run=pythonscript -script="<repo>/tools/night/S096/import_sounds.py"`
3. The sounds are loaded by name, so the cooker must be told to take them. In `Config/DefaultGame.ini`:
   `[/Script/UnrealEd.ProjectPackagingSettings]` then `+DirectoriesToAlwaysCook=(Path="/GunSounds/Audio")`
4. Bind the gun events (below).

## The gun events (S095 owns them)

The plugin does not include S095's headers. One handler in whatever joins the two passes each `FNightGunEvent`
on to `UGunSoundSubsystem::GunEvent`:

```cpp
void UJoin::Heard(const FNightGunEvent& E)   // bound with UNightGunEvents::OnGunEvent.AddDynamic
{
    // in ENightGunEvent's order
    static const TCHAR* Types[] = { TEXT("shot"), TEXT("dry"), TEXT("reload_start"), TEXT("reload_end"),
        TEXT("handling"), TEXT("impact"), TEXT("casing"), TEXT("casing_land"), TEXT("mag_land") };
    APlayerController* Player = GetWorld()->GetFirstPlayerController();
    GetWorld()->GetSubsystem<UGunSoundSubsystem>()->GunEvent(Types[static_cast<int32>(E.Type)], E.GunId,
        E.Transform, E.Detail, Player ? Player->GetPawn() : nullptr);
}
```

| Event | Gun id | Transform | Detail | What is heard |
|---|---|---|---|---|
| `shot` | yes | muzzle | `suppressed` for a fitted silencer | near crack; far report past 15 m, late by the speed of sound |
| `dry` | yes | gun | | the dry click |
| `handling` | yes | gun | `mag_release mag_out mag_in mag_slap bolt_rack shell_in pump_back pump_fwd bolt_up bolt_back bolt_fwd bolt_down selector draw holster aim_in aim_out` | that part |
| `impact` | yes | hit point, X the normal | | by the surface under it |
| `casing_land` | yes | where it touched | | the case on that ground |
| `mag_land` | yes | where it touched | | the magazine on that ground |
| `reload_start`, `reload_end`, `casing` | | | | silent: S095 sends every part and landing itself |

S095 sends no `aim_in` / `aim_out`: fire them from the aim input if wanted.

A game without its own handling events calls instead: `Shot` (with `bCycle` it times the pump or bolt),
`Reload(bEmpty)` (times the magazine's parts), `ShellIn`, `Casing(port)` and `MagDropped` (they work out when and
on what the thing lands), `Cancel` when the gun is switched.

## Surfaces

`concrete metal wood glass dirt water`, read from the names of the physical material, the first material and the
component that was hit; anything else is concrete. Name the game's materials with these words.

## Reverberation and occlusion (S090)

`UGunSoundSubsystem::OnGunSound` fires with every `UAudioComponent` as it starts: set submix sends, occlusion or
a low-pass there. The shots are kept fairly dry for that; what echo they have is the recording range's own,
turned down.

## Distances and cost

Near shot: full to 5 m, gone by 60 m. Far report: from 15 m, to 640 m. Silenced guns (and the AS Val): gone by
30 m. Handling to 16 m, cases to 19 m, impacts to 52 m. When the shooter is the local player's pawn the gun's
own sounds play flat, not placed.

At most 16 shot, 8 handling, 8 case and 10 impact voices (the oldest stops). Mono waves kept in memory, about
12 MB before compression. No tick; a line trace only for a case, magazine or impact. Expected well under 0.5 ms
of a frame, nearly all on the audio thread: **not measured**, there was no run with an audio device.

## Console

`GunSounds.SelfTest` loads every sound, fires every event, logs `GUNSOUND SELFTEST DONE` and quits.
