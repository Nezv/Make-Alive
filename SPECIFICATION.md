# Make Alive · Specification

What Nez has specified, by topic, in plain words (from `SPECS.md`, up to 12-14). **Now** says where each topic stands.

## City build

- The whole city is generated from a seed: buildings, streets, cars and vegetation. Nez rolls the dice many times, and the generator is weighted from the cities he likes.
- The world is a large open map that loads around the player, not just a city. It includes outskirts, mountains, forests, cabins in the woods, farms, beaches, rivers and the ocean. There are no railings at the water: in the water, a survivor swims or drowns.
- Trees, grass and bushes are generated with the city and move in the wind.
- Buildings have walkable stairs and doors, and corridors and doors are 12% wider than at first. Fire escapes sit on the sides of buildings, never over doors or facing the street. Shops have no name boards.
- Interiors are on hold until buildings define their rooms. After that, every room gets furniture of its type: a kitchen gets kitchen furniture, a bedroom gets bedroom furniture.
- Storage furniture comes in pairs. It starts closed and full, and once searched it shows open and empty, like in 7 Days to Die.
- Models come first in grey; textures come at the end. Furniture already has its first textures.
- **Now:** the city is Barkhead, a full city draft with its buildings and stairs. The fully generated city isn't built yet.

## Zombies

- Hordes exist but stay small, about 20 zombies for now.
- Noise drives them: the more the player shoots, the angrier they get and the more come. Anger cools when the player stops; zombies search for a while, then settle.
- Zombies hear sounds; that is their main sense.
- Bodies can be dismembered, with blood and gore. Zombies can lose limbs and spawn already wounded, with bone showing in places. Clothes tear with the body.
- Zombies will share the survivors' body model. For now there is one nearly naked zombie model, until animations and behaviour are ready.
- **Now:** the code for hearing, anger, district populations, gore and the zombie pool is built. The zombies' brain still needs one asset you build by hand in the editor.

## Guns

- Ammunition is scarce, and there are set loot places for it.
- Silencers and melee weapons are the quiet options.
- Some guns have metal parts that must catch some light.
- Third-person view, as in State of Decay 2. The right mouse button switches between the default view with the gun put away and the zoomed aim. The gun's details must match the reference.
- The game starts at night, with the lamps on, and the guns can fire.
- Melee poses only for the new-game screen. The gun and bare-hand poses wait for a later wave. Poses look fierce and natural and face the front. The hockey stick was replaced by a katana.
- **Now:** nine guns are built: P19, AK-47, AS Val, Dragunov, P90, SPAS-12, T-5000, Type 95 and USAS-12. They have suppressors, and melee weapons exist too.

## Characters

- Survivors are normal people, not soldiers. Whoever dies is gone for good, and if the whole group dies, the game is lost.
- A new game shows three survivors in 3D with their stats, and one die at the bottom centre rolls all three. Each roll changes height, build, skin tone, dirt, eye colour, hair and clothes within a range, all looking like real people. There are no face sliders.
- TAB opens a menu to switch between survivors; scroll the mouse wheel and release to switch.
- The survivors you don't control run on AI all the time: they follow, keep their distance, and help kill zombies if their stats allow. Strangers live in AI-only groups around the city.
- Right-clicking a survivor starts a conversation. They say hi, and you can keep talking or tell them "follow me".
- Each survivor has a mind: a background, a psychological profile and how they break under stress. It's revealed as the group spends time together. No balance tuning yet.
- The faces are MetaHuman, with Astra's hair and Astra's bodies.
- Clothes look like real clothes and fit any body. They're cheap to run and tear anywhere. Colours stay neutral: blacks, greys, off-whites and browns, never green, blue or red. Shirts go under a jacket, and a survivor without a jacket wears a polo. The long coat is a heavy white wool overcoat, not a lab coat.
- Clothes refit to any body through the Mutable setups, adjusted to the new bodies. NeDO is the cloth simulation route. Nez remodels the clothes, and Astra refits them.
- **Now:** the dice screen rolls the new bodies, hair and skin tones. Survivors wear only underwear until the clothes are refit. The AI for companions and strangers, the conversation dial and the personas are built but untested in the game.

## Ambience

- Weather and times of day: winter, rain, sun, dew, sunrise and sunshine. For now the game starts with rain on.
- Night interiors are mostly black, with a few pools of light that fall off fast, light through the windows and grimy surfaces. You prefer full black with some rays of light getting in.
- The flashlight is on F, with a 38-degree beam, and comes in three colours to match the guns' style.
- No lamp follows the player. Light comes from the world: street lamps through windows, a room's own lamps and the flashlight.
- Some room lamps flicker as if failing, but not all of them.
- The lighting is fixed: lamps inside 2700K, street lamps 2700K, both a stop darker. The player has no brightness control.
- Settings let the player choose the smoothing, the render scale and the richer lighting. The FPS counter sits in the top left and can be switched off.
- There's a dev space in Options for setting time, rain, fog and sun, to judge looks in good light.
- The target is 60 FPS on your laptop, ideally 60-80. Clean edges and effects come before resolution and triangle counts.
- **Now:** night lighting, rain, ground water, the flashlight and the options are built. The dev space is built but untested in the game.

## Cars

- Cars can be looted and driven.
- **Now:** ten vehicle models are built: sedan, taxi, SUV, van, pickup, bus, police car, ambulance, fire engine and military truck. Loot spots are coded: a glovebox on every car, plus a trunk or cargo area. Their loot tables are still to be made in the editor, and driving isn't built yet.

## Survivor audio

- Survivors have dialogue, voice lines, quests, interactions, groups and conflicts.
- Each survivor has a voice that fits their persona. There are 20 voice personas now; you plan 30-40.
- Names come from a dictionary of French, English, Japanese and Chinese names, all romanized (Japanese and Chinese family name first). No Brazilian names.
- **Now:** the voice auditions are recorded for the 20 personas. The conversation shows subtitles only, with no voices in the game yet. Footstep sounds aren't in the game either.
