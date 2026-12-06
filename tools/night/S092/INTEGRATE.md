# NightGlass (S092): how it joins the game

## What it is
A plugin, `Plugin/NightGlass`, with no dependency on any other night plugin.

- **Materials**, made by `build_assets.py` into the plugin's own `Content/Materials/` (generated, not in git):
  - `MI_NG_Window`: windows and shop fronts. Thin translucent, lit per pixel. Panes below `ShopTop` (360 cm) are
    shop glass: flatter and clearer. Panes above sit a hair off true, so the reflection breaks pane to pane.
  - `MI_NG_ScopeLens`, `MI_NG_Spectacle`: coated lenses.
  - `MI_NG_metal`, `metal_worn`, `polymer`, `wood`, `rubber`: the gun slots, procedural, numbers from
    `game/guns/gun_materials.gd`. Vertex colour = finish, alpha = wear, UV.x = surface pattern.
  - `MPC_NightGlass`: shared values (below).
- **`UNightGlassSubsystem`**: in every game world it dresses meshes by material slot name, at begin play and when
  an actor is spawned. It turns on Lumen's front-layer reflections (cvars and its own post process volume).

## Joining
1. Copy `Plugin/NightGlass` to `unreal/Plugins/NightGlass` and compile (`tools\unreal.ps1 -Compile`).
2. Run `build_assets.py` once in the editor (no window), and after every content rebuild that removes the plugin's
   Content:
   `UnrealEditor-Cmd.exe <uproject> -ExecCmds="py '<path>/build_assets.py'" -unattended -nosplash -nopause -RenderOffScreen`
3. For packaging, add `+DirectoriesToAlwaysCook=(Path="/NightGlass/Materials")` under
   `[/Script/UnrealEd.ProjectPackagingSettings]`: the materials are loaded by name.

Nothing in `build_street.py` has to change: the buildings' slots named `glass` are found at run time.

## Slot names it acts on
| Slot name contains | On a gun | Elsewhere |
|---|---|---|
| `spectacle` | spectacle lens | spectacle lens |
| `glass`, `lens*` | scope lens | window |
| `metal_worn`, `metal`, `polymer`, `wood`, `rubber` | gun materials | left alone |

A **gun** is an actor with a `metal_worn`, `polymer` or `rubber` slot, or tagged `Gun` (actor or component).
A mesh built at run time after its actor was spawned (S095): call `UNightGlassLibrary::DressMesh(Component)`
(BlueprintCallable), or tag and spawn it with its materials already in place.

Gun import must keep **vertex colours** and the slot names.

## Values other effects can set (`MPC_NightGlass`)
| Name | 0..1 | Meant for |
|---|---|---|
| `Wetness` | gun metal darker and glossier, beads on panes | S094 |
| `Rain` | drops running down panes | S094 |
| `Dew` | fogged panes | S089 / S093 |
| `LitShare` | share of upper panes lit from inside (default 0) | S089 |
| `LitStrength` | their brightness (default 3) | S089 |

## Overlaps to settle when joining
- **S089 (lit windows):** if it also replaces the `glass` slot's material, only one can win. Use `LitShare` here,
  or move its lit-pane code into `M_NG_Window`.
- **S089 (lamp globes):** wall-lamp globes use the `glass` slot too and become window glass. Give them an emissive
  material after this one, or rename their slot in `tools/buildings/exterior.py`.
- **S091 (scopes):** it replaces the eyepiece with its picture while aiming; `MI_NG_ScopeLens` is for the glass
  otherwise.
- **S094 (rain):** rain under roofs: panes use `Rain` everywhere; they have no cover map.

## Switches
- `NightGlass.Reflections 0`: no front-layer reflections (cheaper). Read when a world starts.
