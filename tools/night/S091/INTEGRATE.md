# S091 scopes: how it joins the game

**Joined (S091, second pass).** The live plugin is `unreal/Plugins/MakeAliveScope` (this folder's `Plugin/` is the
scratch copy, and also keeps `ScopeDemo`, which the game does not need). The join is `unreal/Source/MakeAlive/ScopeJoin.*`
(a world subsystem of the Street): it puts a `UScopeComponent` on the pawn, turns `bFlatScope` off, and in the
component's new `BeforeTick` hook feeds it the gun, the lens place, the raise (nothing lags a frame) and the night's
reticle light; a `Shot` event of a scoped gun calls `NotifyShot`. The walker's Look mapping carries a
`UScopeLookModifier`. `tools\unreal.ps1 -Night` copies `Plugin/Content/M_Scope.uasset` into the live plugin's
(not in git) Content. Own runs of the game: `-ScopeShots=<folder>` (pictures and logs) and `-ScopeBench` (frame
times), on `/Game/Maps/Street -game -RenderOffScreen -ResX=1920 -ResY=1080 -ForceRes -NoVSync`.
`python tools/night/S091/game_pics.py` makes the sheets from the folder.

The steps below are how the join was first described; they are now done.

Plugin `MakeAliveScope` (`Plugin/`): copy to `unreal/Plugins/MakeAliveScope`, enable it in the `.uproject`.
It compiles on its own and depends on no other night plugin.

## What it is

| Piece | What it does |
|---|---|
| `UScopeComponent` | On the local player's pawn. A second camera (picture in picture) while the sights are up, magnified 6x (t5000) or 4x (dragunov), drawn in a round eyepiece with reticle, black tube ring, dimmed and blurred surround. Costs nothing at the hip. |
| `Content/M_Scope` | The eyepiece material (post process, after tonemapping). Rebuild after editing `scope.hlsl`: `python tools/night/S091/run.py content`. |
| `UScopeCameraModifier` | Added by the component: draws the material over the player's view only, so the second camera never paints it into itself. |
| `UScopeLookModifier` | An Enhanced Input modifier: the mouse turns 6 or 4 times slower through the scope. |

The component owns no input and moves no gun.

## Joining with the working guns (S095, `UNightGunsComponent`)

1. Add `"MakeAliveScope"` to the module that does the join, and put a `UScopeComponent` on the pawn.
2. Turn the stand-in off: `Guns->bFlatScope = false;`
3. `Scope->NakedFov = 105.f;` (the walker's field of view). S095 narrows the camera when aiming; for a scoped gun
   the view around the eyepiece must stay as the eye sees it, or the two zooms multiply. This holds it.
4. When the gun changes: `Scope->SetGun(Guns->GunId(), nullptr);`
5. Every frame, after the guns' tick:
   ```cpp
   FTransform Lens;
   if (Guns->ScopeLens(Lens)) { Scope->SetLensWorld(Lens.GetLocation()); }
   Scope->SetAimAlpha(Guns->IsReloading() ? 0.f : Guns->AimAlpha()); // the plain raise: the scope does the bolt's break itself
   ```
6. On `UNightGunEvents` `Shot`: `Scope->NotifyShot();`
7. Mouse, in `AWalker::SetupPlayerInputComponent`:
   `Mapping->MapKey(LookAction, EKeys::Mouse2D).Modifiers.Add(NewObject<UScopeLookModifier>(this));`
   (or multiply by `Scope->GetLookScale()` where the look is applied). S095 must not also slow the mouse for these two guns.

Everything hung on the pawn's camera (gun, arms, flash planes) is left out of the second camera's picture by itself.
A muzzle flash's light still lights what the scope sees.

Without a gun plugin: `SetGun(Id, GunRoot)` + `SetAiming(true/false)` is enough (the component times the raise:
0.36 s / 0.2 s T-5000, 0.32 / 0.19 Dragunov); the lens place is built in for the imported `assets/guns/*.glb`.

## Settings

| Console variable | Values |
|---|---|
| `ma.Scope.Quality` | 0 no second camera (the whole view zooms), 1 low, 2 medium (default), 3 high |
| `ma.Scope.MainViewPercent` | 0 (default): leave it. Else, while scoped, `r.ScreenPercentage` for the dimmed world around the eyepiece |

The graphics page should offer `ma.Scope.Quality` as "Scope picture". `SetReticleLight(0..1)`: turn it up at night
(S089's day and night switch).

## Others

- Packaging: the component holds a hard reference to `/MakeAliveScope/M_Scope`, so it is cooked with the code.
- Auto exposure (S089): the second camera exposes its own picture. With the game's fixed exposure the two match;
  if S089 turns adaptation on, the eyepiece adapts to what it sees (as an eye would), check the day-night switch.
- S092 (lens reflections): the eyepiece is drawn over the gun at full aim, so its glass only shows at the hip and
  during the raise.
- Rain or other post process materials set in a volume also show in the scope's picture.
- `ScopeDemo` is the test run behind `-ScopeShots=<folder>` / `-ScopeBench`; it does not exist without those flags
  and may be left out when joining.

## Test

`python tools/night/S091/run.py setup compile content shots bench`, then `python tools/night/S091/check.py` and
`pics.py`. Scratch project in `models/night/S091/proj`.
