# D04 · Buildings & Looting

## S01 · City Buildings
> 2026-12-23 · #200

The city has **137** building models, from 1 to 40 floors (before: 66, none of 8, 9 or above 10 floors).

![All 137 models side by side](pictures/city_library.jpg)

![Buildings by number of floors, before and after](pictures/city_floors.png)

![A street before and after, from the same place](pictures/city_streets.jpg)

![Rooms in the new buildings](pictures/city_interiors.jpg)

![Three rooms and a shop, untouched and fully looted](pictures/city_looted.jpg)

### Details

| | Before | Now |
|---|---:|---:|
| Models | 66 | 137 |
| Tallest building, floors | 10 | 40 |
| Models used in one city | 40 – 42 | 115 – 122 |
| The same model among a building's 3 nearest | 37 – 41 % | 4 – 6 % |
| The same model within 70 m | 84 – 86 % | 52 – 55 % |

- **New kinds:** office and flat towers, a hotel, stepped towers, an unfinished tower, a parking garage, houses in several styles, row houses, a farmhouse and barns, a motel, bank, church, library, cinema, gym, diner, bar, laundromat, clothes, hardware and gun shops, pharmacy, garage, petrol station, warehouses, factory, fire station and town hall.
- **Heights** follow the distance to the centre, the street's rank and the district, with chance on top. The size of the city sets how high its middle may go. Towers stand apart, with middling buildings between them.
- **Neighbours:** no two equal models next to each other, except row houses, which repeat along their own side of the street but never next door. Corners get corner buildings, gaps become yards and car parks.
- **Facades:** 28 looks in real materials' weathered colours.
- **What you can enter:** every building's ground floor, every stair up to the roof, and every floor of buildings up to 7 floors. Two of ten floors are open too. In the other 25 of 8 and more floors these are the lobby, one to three floors above it, often one in the middle and the top one; in the unfinished tower 18 of 24. The other floors are shut: a locked steel door on the stair, a dead lift in the lobby, blinds in the windows.
- **From far away** each building has two lighter versions; the lightest is never hidden, so the skyline stays.

### Open

- Some rooms use stand-ins (benches as church pews, chairs as cinema seats): see Missing props.
- The decks of the parking garage have no cars: a car cannot stand indoors yet.

## S02 · Interiors & Looted Levels
> 2026-12-22 · #201

Rooms have their own walls, floors and ceilings (paint, wallpaper, tiles, brick, wood, carpet), and every building has a looted level from its seed: 0, 25, 50, 75 or 100 %. The level decides which containers are already searched, how much is left in the rest, whether furniture is shoved or tipped, how worn the surfaces are and what lies on the floor. Markets, pharmacies and gun shops are usually stripped, homes and schools less so (`[MACityLootedSettings]` in `DefaultGame.ini`).

![The same home, supermarket and office at 0, 25, 50, 75 and 100 % looted](pictures/interiors_levels.jpg)

![The same office before and after](pictures/interiors_before_after.jpg)

### Details

The walls that looked burnt wore the outside walls' colours and grime: on screen they measured 4 to 7 of 255, the furniture 14 to 51. A clean wall now measures 39 to 49.

| Buildings at | 0 % | 25 % | 50 % | 75 % | 100 % | All |
|---|---:|---:|---:|---:|---:|---:|
| Seed 4242 | 620 | 728 | 729 | 539 | 360 | 2,976 |
| Seed 710684 | 581 | 656 | 610 | 421 | 308 | 2,576 |

In a supermarket the old look ran at 34.9 FPS (GPU 27.6 ms) and a 100 % looted one runs at 30.0 FPS (GPU 31.9 ms). The new surfaces by themselves cost nothing (GPU 27.1 ms at 0 %). `-MALootedForce=4` shows every building at one level.

### Open

- Rooms are still dim: lighting is on hold.
- The mess costs about 4 ms of GPU time in a supermarket.

## S03 · Missing Props
> 2026-12-24 · #242

**152** models the rooms asked for are made (157 with the searched versions). They pass the model checks and are **not in the game yet**: next they get their materials and their places in the rooms. The fire engine, the cars for the parking decks and the shipping container exist as city models and only need placing.

**Needed**: the room is not believable without it, or a plain stand-in is in its place. **Nice**: it would add to it.

### Details

| Prop | Building: room | Missed | State |
|---|---|---|---|
| Church pew | church: nave | needed | modelled, not in game |
| Altar, wall cross, font | church: nave, narthex | needed | modelled, not in game |
| Cinema seat (row), screen, wall curtain | cinema: auditorium | needed | modelled, not in game |
| Popcorn machine, ticket booth | cinema: foyer | needed | modelled, not in game |
| Fire engine | fire station: engine bay | needed | city model exists, to be placed |
| Turnout gear rail, hose rack, hose reel | fire station: engine bay, gear room | needed | modelled, not in game |
| Car lift | garage: repair bay | needed | modelled, not in game |
| Tyre stack, tyre rack, tyre changer | garage: repair bay, parts store | needed | modelled, not in game |
| Treadmill, exercise bike, rowing machine | gym: floor | needed | modelled, not in game |
| Cable machine, barbell rack, punching bag | gym: floor | needed | modelled, not in game |
| Beer tap, bottle shelf | bar: bar room | needed | modelled, not in game |
| Pool table | bar: bar room | needed | modelled, not in game |
| Parked cars that can stand indoors | parking garage: decks | needed | city model exists, to be placed |
| Double-sided library shelf | library: stacks | needed | modelled, not in game |
| Teller window glass | bank: hall | needed | modelled, not in game |
| Wall of deposit boxes | bank: vault | needed | modelled, not in game |
| Mannequin | clothes shop: floor, stock | needed | modelled, not in game |
| Fitting cubicle | clothes shop: fitting room | needed | modelled, not in game |
| Stacked tumble dryers | laundromat: floor | needed | modelled, not in game |
| Tall pallet rack, forklift | warehouse: floor | needed | modelled, not in game |
| Lathe, machine press, drill press | factory: floor, machine shop | needed | modelled, not in game |
| Horse stall, tractor | barn: floor | needed | modelled, not in game |
| Scaffold, steel beam, rebar bundle | unfinished tower: open floors | needed | modelled, not in game |
| Luggage cart, suitcase | hotel: lobby, corridor, rooms; motel | needed | modelled, not in game |
| Water cooler | offices, police, hospital, warehouse, bank: 10 rooms | needed | modelled, not in game |
| Towel rail, towel | homes, gym, barracks, police: wet rooms | needed | modelled, not in game |
| Pan, gas range, plate stack | diner: kitchen, floor | needed | modelled, not in game |
| Kettle, toaster, coffee machine | staff rooms, homes, barracks | needed | modelled, not in game |
| Curtains, rug (made; no way to hang or lay them yet) | homes, school hall, barracks | needed | made |
| Council bench | town hall: council chamber | nice | modelled, not in game |
| Chandelier | town hall, hotel: lobby | nice | modelled, not in game |
| Flag on a pole, marble statue | town hall: hall, chamber | nice | modelled, not in game |
| Card catalogue, globe, book pile | library: hall, reading room | nice | modelled, not in game |
| Organ, candle stand, hymn books, robe rack, donation box | church | nice | modelled, not in game |
| Arcade cabinet, film posters | cinema: foyer | nice | modelled, not in game |
| Film projector, reel cans, wall speaker | cinema: projection, auditorium | nice | modelled, not in game |
| Jukebox, neon sign | bar, diner | nice | modelled, not in game |
| Dart board | bar: bar room | nice | modelled, not in game |
| Beer keg, bottle crate | bar: keg room | nice | modelled, not in game |
| Turnstile, large potted palm | office towers, gym, hotel: lobby | nice | modelled, not in game |
| Bed linen stack, towel stack, luggage rack | hotel, motel | nice | modelled, not in game |
| Ice machine, wall air conditioner | hotel, motel | nice | modelled, not in game |
| Large wall mirror, gym bag | gym; changing rooms | nice | modelled, not in game |
| Breathing apparatus, fire axe, fire pole | fire station | nice | modelled, not in game |
| Engine hoist, air compressor, oil drum | garage; factory, warehouse | nice | modelled, not in game |
| Car battery, oil can, motor oil shelf, jerry can, windscreen bucket | garage, petrol station, homes | nice | modelled, not in game |
| Propane cage | hardware shop, petrol station | nice | modelled, not in game |
| Timber rack, paint shelf, tool stand, power tools | hardware shop | nice | modelled, not in game |
| Cement mixer, cement bags, brick pallet, plastic sheet | unfinished tower | nice | modelled, not in game |
| Hard hat, hi-vis vest, wheelbarrow | unfinished tower: office, floors | nice | modelled, not in game |
| Overhead crane, robot arm, steel vat, steel bar rack | factory | nice | modelled, not in game |
| Welding set | factory: machine shop | nice | modelled, not in game |
| Strapping roll, shipping container indoors | warehouse | nice | modelled, not in game |
| Ticket barrier, wheel stop, traffic cone | parking garage | nice | modelled, not in game |
| Greeting card rack, blood pressure machine, pill bottle shelf | pharmacy | nice | modelled, not in game |
| Folded clothes table, shoe rack, handbag shelf, hat stand | clothes shop | nice | modelled, not in game |
| Reloading press, crossbow, antlers, hunting clothes, target posters | gun shop | nice | modelled, not in game |
| Coin changer, clothes pile | laundromat | nice | modelled, not in game |
| Cash tray, cash bundles, coin bags, writing desk | bank | nice | modelled, not in game |
| Saddle rack, feed trough, milk churn, pitchfork, indoor hay | barn | nice | modelled, not in game |
| Dough mixer, proofer, tray rack, flour bin, sprayer, condiments, booth bench | pizza | nice | modelled, not in game |
| Time clock | shops: staff rooms | nice | modelled, not in game |
| Bicycle, pram, parcels | homes: lobby, garage | nice | modelled, not in game |
| Lawn mower, vacuum cleaner, water heater | homes, hospital | nice | modelled, not in game |
| Doors, grilles, hatches and strip curtains of shops, cells and vaults (made; doorways take only the standard doors) | supermarket, convenience, pizza, burger, police, military, school | nice | made |
| Handrail, stair edge, floor number (made; stairs take no props yet) | stairs of shops | nice | made |

### Open

- To do again: mannequin, coin bag, plates (jagged rims), tyre stack (chunky tread).
- Too detailed for how often they stand there: hose rack, tractor, organ, shoe rack, hay bales, rebar, pill shelf, cinema screen, paint shelf, cinema seat (a full hall of them).
- Materials missing: glass (teller window, water cooler), mirror, glowing neon; everything has the six shared furniture surfaces.
- To be checked against the rooms: height for the cinema screen (`3.8` m), pallet rack (`4.0` m), fire pole (`3.0` m) and crane (`3.2` m); hanging the chandelier.
