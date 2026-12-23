# D07 · Weapons & Combat

## S01 · Reloading
> 2026-12-22 · #199

The hands work each gun's own magazine, bolt or loading port; the shoulders and head follow Unreal's reload clip while the legs keep walking. The magazine leaves and enters with the hand. An empty gun drops the old magazine and is racked; a part-used magazine is kept. The reload times did not change, and Shooting still shortens them.

![In the game: the P90, AK-47, bolt-action T-5000 and SPAS-12 being loaded](pictures/weapons_reload.jpg)

### Details

| Gun | Seconds | How it loads |
|---|---|---|
| P19 | `1.4` | magazine in the grip, slide |
| P90 | `2.2` | magazine along the top |
| Type 95 | `2.4` | bullpup: magazine behind the grip |
| AK-47 · AS Val · Dragunov | `2.5` · `2.2` · `2.8` | magazine in front of the grip, handle on the right |
| USAS-12 | `3.0` | drum of shells as a box magazine |
| SPAS-12 | `0.5` a shell | shell by shell from the belt, pump after an empty gun |
| Orsis T-5000 | `3.2` | box magazine; the right hand works the bolt |

## S02 · Recoil
> 2026-12-22 · #199

Every shot kicks the gun, the shoulders and the view, and the aim comes most of the way back.

### Details

| Thing | Current value |
|---|---|
| Gun in the hands | kicks back, up and round on a spring; back in about a third of a second; shoulders and spine give with it |
| Aim | each shot climbs and drifts; `35%` stays until the burst ends, then `80%` of that comes back; the camera takes the rest as a jolt |
| Less when | aiming (`×0.6`), crouched (`×0.75`), Shooting stars (`−7%` each) |
| Cost | `0.02` – `0.08` ms of game thread a frame while firing, on average |

### Open

- Only the gun of the survivor you control is drawn: companions and other players show no gun, reload or recoil.
- The first-person reload was not looked at.
- In some reload frames a patch of skin and collar shows past the jacket at one shoulder.
