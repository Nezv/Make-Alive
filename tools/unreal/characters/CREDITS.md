# Assets and licences (S099)

Everything the hero is made of ships inside Unreal Engine 5.8 (`C:\Program Files\Epic Games\UE_5.8`). Nothing was
downloaded and nothing from the web is used.

| What | Where | Licence |
|---|---|---|
| MetaHuman Creator plugin, face model, body parametric model, skin texture synthesis | `Engine\Plugins\MetaHuman\MetaHumanCharacter` | Epic's: see below |
| Face presets Aoi, Sook-ja, Tuya (their face coefficients are blended) | `MetaHumanCharacter\Content\Optional\Presets` | Epic's: see below |
| Hair `WI_Hair_M_BobBangs`, eyebrows `WI_Eyebrows_M_Natural`, peach fuzz `WI_Peachfuzz_M_Thin`, eyelashes (ThickCurl) | `MetaHumanCharacter\Content\Optional\Grooms` | Epic's: see below |
| Skin, eye, teeth materials and the default body textures | `MetaHumanCharacter\Content\Lookdev_UHM`, `Optional\BodyTextures` | Epic's: see below |
| Face rig and texture sources | Epic's cloud service, after sign-in | Epic's: see below |

## The MetaHuman licence, read honestly
No licence text is shipped with the engine: searched `Engine\Plugins\MetaHuman`, `HairStrands`, `HairCardGenerator`,
`Mutable` and the engine root for licence, EULA and terms files, and found none (only code that asks the cloud whether the
account has accepted the MetaHuman EULA: `MetaHumanServiceRequest.cpp`, result `EulaNotAccepted`). The licence is shown
online on first sign-in, so it has not been read here and **this file cannot say whether it allows a sold game**.
What I remember (unverified, from before this session): Epic's MetaHuman terms allow MetaHuman characters in games and
other products made with Unreal Engine, commercial ones included, under the engine's own licence. Nez reads and accepts
the text at the sign-in (NOTES.md, "What Nez must do") and that decides. Until then nothing of this goes into a build Nez sells.

## Fabric textures (S100): ambientCG, CC0 (public domain), 1K JPG colour / normal GL / roughness
Fabric060 (jersey), Fabric032 (poplin), Fabric077 (denim), Fabric028 (fleece), Fabric063 (canvas), Fabric036 (twill),
Leather026 (leather). Source: https://ambientcg.com/get?file=<id>_1K-JPG.zip (6.8 to 10 MB each). Fetched by
`garments/fetch_fabrics.py` into `library/reference/fabrics/` (not in git). The Body meshes are Blender Studio's Human Base Meshes (CC0), as S098.
