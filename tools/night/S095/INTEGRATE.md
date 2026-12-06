# NightGuns (S095): how to join it to the game and to the other plugins

A plugin of its own: `Plugin/NightGuns/`. Copy that folder into `unreal/Plugins/` (nothing else needs to change).
It depends on nothing but the engine (EnhancedInput). The game's code is not touched.

## What it does by itself

`UNightGunsSubsystem` (a world subsystem) puts a `UNightGunsComponent` on the local player's pawn as soon as the
pawn has a camera. The component builds the view model (gun, magazine and action as separate parts, two arms),
binds its own keys, draws its own HUD (name, mode, rounds, a dot, the flat scope) and sends the events below.

Keys: left mouse fire, right mouse aim, R reload, B selector, 1 to 9 or the wheel switch gun, Shift sprint is read
from the walker (the guns lower while it runs). The walker's own mapping is not touched: the guns add theirs on top.

## Content

`tools/night/S095/build_content.py` makes the plugin's content (`/NightGuns/`) from `assets/guns/*.glb`:
three meshes a gun (`<id>_body`, `<id>_mag`, `<id>_action`; two for the SPAS-12), a master material with the five
slot instances, the flame, smoke, spark and bullet-hole materials. Run it with
`python tools/night/S095/run.py content` (no window), or in the editor from the Python console. The content is
generated (not in git): rebuild it after copying the plugin.

`gen_data.py` writes `Private/GunData.gen.h` (anchors read from the .glb: muzzle, sight, grip, support, magazine,
port, lens) so no number is typed by hand. Run it again if a gun model changes.

## Events: where sound, scopes and rooms hook on

`UNightGunEvents` (a world subsystem, `NightGunsEvents.h`): bind `OnGunEvent` (Blueprint or C++), or poll
`Count(Type)`. `FNightGunEvent` carries `Type`, `GunId` (the id of `assets/guns/guns.json`), `Transform`, `Detail`,
`HitActor`, `Surface`, `bSuppressed`. It needs no other plugin; the other plugins only read it.

| Type | When | Transform | Detail |
|---|---|---|---|
| Shot | one per trigger round (not per pellet) | the muzzle, X along the shot | |
| DryClick | trigger on an empty gun | the gun | |
| ReloadStart / ReloadEnd | the reload begins / the magazine (or last shell) is in | the gun | `empty` or `partial` |
| Handling | each step of a reload, a pump or a bolt | the gun | `mag_release mag_out mag_in mag_slap bolt_rack shell_in pump_back pump_fwd bolt_up bolt_back bolt_fwd bolt_down selector draw holster` |
| Impact | one per pellet that hits | the hit point, X the surface normal | `HitActor`, `Surface` (the physical material) |
| Casing | a spent case leaves the port | the port | `pistol rifle shell sniper` |
| CasingLand | that case first touches something | the case | the kind |
| MagLand | the dropped magazine first touches something | the magazine | |

The room (reverb, S090) can read the muzzle's transform from `Shot`; the scope (S091) reads the live state from
the component:

```
UNightGunsComponent* G = Pawn->FindComponentByClass<UNightGunsComponent>();
G->GunId(); G->AimAlpha(); G->ScopeLens(Transform); G->Muzzle();
G->bFlatScope = false;   // a real scope plugin draws the eyepiece itself: the flat one goes away
```

## The muzzle light (S089, night)

A shot lights the world with one ordinary `UPointLightComponent` on the muzzle (shadow casting, 1 to 2 frames,
70 to 170 cd by the kind of flame; the AS Val has none: it is suppressed). It is a real light: street, walls, the
gun and the arms take it. If a lighting plugin wants to take over, set `FlashLight->SetIntensity(0)` or read
`UNightGunsComponent::FlashLeft`.

## Cost

See `library/gated/S095/REPORT.md`.
