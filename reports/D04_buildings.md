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
> 2026-12-25 · #258

All **152** new models are in the game and stand in the rooms of their buildings instead of the stand-ins: pews, altar and organ in the church, rows of red seats and a screen in the cinema, a fire engine in the station, cars on the parking decks, and so on through all 23 kinds. Glass, mirrors, neon tubes (unlit: no building has power) and a few colours are new, and the new cupboards, shelves, box walls and suitcases can be searched. **The installed game does not have them until it is packaged again.**

![Church, cinema, library, town hall, bank and hotel](pictures/rooms_civic.jpg)

![Bar, diner and shops](pictures/rooms_shops.jpg)

![Fire station, garage, warehouse, unfinished tower, barn, gym and parking garage](pictures/rooms_work.jpg)

![The five new containers, shut and searched](pictures/rooms_searched.jpg)

### Details

| Building | What is new in it |
|---|---|
| Church | pews, altar, wall cross, organ, font, candle stand, hymn books, donation box, robe rack, marble statue |
| Cinema | 128 seats, screen and two curtains, speakers, ticket booth, popcorn, arcade cabinets, posters, projector |
| Library | double-sided shelves, card catalogue, globe, piles of books |
| Town hall, hotel, motel | council bench, flags, chandeliers, luggage carts and racks, suitcases, linen, ice machine, air conditioners |
| Bank | teller windows, deposit box wall, cash, coin bags, writing desk |
| Bar, diner, pizza | pool table, beer tap, bottle shelf, jukebox, neon sign, darts, kegs, gas range, booth benches, dough gear |
| Shops | mannequins, fitting cubicles, shoe and bag shelves; paint, timber and tools; gun shop displays; pill shelf |
| Garage, petrol | car lift, tyre rack and stacks, tyre changer, hoist, compressor, oil shelf, drums, jerry cans, propane |
| Factory, warehouse | lathes, presses, crane, robot arm, vat, tall pallet racks, forklifts, a container |
| Gym, laundromat | treadmills, bikes, rower, cable machine, barbell rack, punching bag, mirrors; stacked dryers, coin changer |
| Fire station | fire engine, turnout gear, hoses, air tanks, axes, sliding pole |
| Barn, unfinished tower, parking | tractor, horse stalls, hay, saddles; scaffolds, mixer, bricks, steel; parked cars, wheel stops, barriers |
| Homes, offices, police, hospital | kettles, toasters, water coolers, towel rails, vacuum cleaners, bicycles, prams, parcels |

- **Repairs:** the shop dummy has no painted clothes or face, the coin bag is a flat canvas bag, the plates are round and the tyres wear the tread of the tyre rack.
- **Lighter far away:** 58 heavy models lose two thirds of their triangles from 6 m or more, and more further out.
- **The walk:** the pieces keep clear of doors and stairs, and the generator's checks pass.
- **Farms:** the modelled tractor replaces the block one, and fruit trees and crops no longer grow through farmhouses and barns.
- **Same seed, same city and buildings.** An old save still finds 82 % of the containers (19,379 of 23,525 in the building library); searched ones that moved come back full.
- **In the game:** 0 missing models.

| Heaviest rooms, frame time (card), laptop not in Performance mode | Before | Now |
|---|---:|---:|
| Cinema auditorium | 17.1 ms (14.2) | 20.5 ms (15.5) |
| Library stacks | 23.6 ms (20.4) | 25.5 ms (24.4) |

### Open

- Package the game.
- Items in an opened suitcase float above it: it needs item spots in `DefaultGame.ini` (`MALootSettings`).
- There are only five loot tables, so the oil, pill and bottle shelves give general or kitchen loot.
- Mirrors reflect little indoors, and the rooms are dim: lighting is on hold.
- Flats above a pizza shop still get the shop's ovens in their kitchens (older than these models).
- Still not made or not placeable: doors, grilles and strip curtains of shops and cells; stair handrails and floor numbers; curtains and rugs in homes; traffic cones indoors.
