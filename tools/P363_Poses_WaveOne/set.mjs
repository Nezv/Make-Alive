// The poses, each from one photo: what the picture cannot say by itself (the weapon, where the hands close on it, the feet, the mood) and why
// somebody stands like that. `drop`: tried and left out, with the reason. Every photo: work/gated/P363/refs/SOURCES.md.
const px = id => ({ by: 'Pexels', licence: 'Pexels licence (free use)', url: `https://www.pexels.com/photo/${id}/` })
export const SOURCES = new Proxy({
  '00_hero_axe': { by: 'Gilbran Imami', licence: 'artwork the project already had, kept as a reference only', url: '' },
  '13_pexels_14934136': { by: 'Oncy Oni, Pexels', licence: 'Pexels licence (free use)', url: 'https://www.pexels.com/photo/14934136/' },
  '14_pexels_29898851': { by: 'Dr Photographer, Pexels', licence: 'Pexels licence (free use)', url: 'https://www.pexels.com/photo/29898851/' },
  '15_chucky_commons': { by: 'Miguel Discart, Wikimedia Commons', licence: 'CC BY-SA 2.0', url: 'https://commons.wikimedia.org/wiki/File:Female_Chucky_Cosplay_at_Comiccon_Brussels_2023_-_2.jpg' },
  '17_subway_worker_commons': { by: 'Grendelkhan, Wikimedia Commons', licence: 'CC BY-SA 4.0', url: 'https://commons.wikimedia.org/wiki/File:Worker_with_sledgehammer_on_the_NYC_Subway.jpg' },
  '18_ref3_front_hands_on_handle': { by: 'Julio Hernandez, Pexels', licence: 'Pexels licence (free use)', url: 'https://www.pexels.com/photo/10584938/' },
}, { get: (t, k) => t[k] ?? (/(\d+)$/.test(String(k)) ? px(String(k).match(/(\d+)$/)[1]) : undefined) })
const flat = { l: 'flat', r: 'flat' }
export const SET = {
  // fire axe
  axe_across_hips: { photo: '00_hero_axe', title: 'Axe across the hips', mood: ['guarding', 'threatening'], why: 'Blocking the way, ready to lift it', setup: { weapon: 'fire_axe', hold: { main: 'r', at: 0.12, off: 0.62 } } },
  axe_low_two_hands: { photo: 'pexels_26932812', title: 'Axe held low', mood: ['tired', 'watchful'], why: 'Stopped work to look at who is coming', setup: { stance: 'photo', weapon: 'fire_axe', hold: { main: 'r', at: 0.12, off: 0.6 } } },
  axe_on_shoulder: { photo: '14_pexels_29898851', title: 'Axe on the shoulder', mood: ['calm'], why: 'Walking home with it', setup: { weapon: 'fire_axe', hold: { main: 'r', at: 0.16, rest: 'shoulder' } } },
  axe_at_side: { photo: 'pexels_15581089', title: 'Axe at the side', mood: ['calm', 'leading'], why: 'Talks to the others, the axe carried by its neck', setup: { weapon: 'fire_axe', hold: { main: 'r', at: 0.66 }, pins: { tip: [-0.36, -0.3, 0.66] } } },
  axe_upright: { photo: 'pexels_30788263', title: 'Axe upright', mood: ['guarding'], why: 'On watch at a door', setup: { stance: 'right', weapon: 'fire_axe', hold: { main: 'r', at: 0.35 }, pins: { tip: [-0.36, -0.4, 1.62] } } },
  // machete
  machete_out: { photo: '13_pexels_14934136', title: 'Machete held out', mood: ['guarding', 'watchful'], why: 'Something moved in the trees', setup: { weapon: 'machete', hold: { main: 'r', at: 0.07 } } },
  machete_prowl: { photo: 'pexels_10547072', title: 'Machete, low and wide', mood: ['threatening'], why: 'Closing in', setup: { weapon: 'machete', hold: { main: 'r', at: 0.07 } } },
  // bat
  bat_across: { photo: 'pexels_30789664', title: 'Bat across the body', mood: ['threatening'], why: 'Asks what you want, the bat in plain sight', setup: { stance: 'right', weapon: 'bat', hold: { main: 'r', at: 0.1 } } },
  bat_perched: { photo: 'pexels_10628931', title: 'Bat, sitting high', mood: ['calm', 'watchful'], why: 'Keeps watch from the roof of a car', stance: 'sitting', setup: { support: 'seat', weapon: 'bat', hold: { main: 'r', at: 0.05, flip: true, line: [[0.42, 0.32], [0.33, 0.74]] }, pins: { tip: [-0.17, -0.6, 0.06] } } },
  bat_stroll: { photo: 'pexels_5733967', title: 'Bat trailing', mood: ['threatening', 'calm'], why: 'In no hurry', setup: { weapon: 'bat', hold: { main: 'r', at: 0.08, line: [[0.38, 0.6], [0.25, 0.8]] } } },
  bat_both_hands: { photo: 'pexels_8973535', title: 'Bat in both hands', mood: ['guarding'], why: 'Would rather not, but will', setup: { stance: 'left', weapon: 'bat', hold: { main: 'r', at: 0.12, off: 0.6 } } },
  bat_shoulder: { photo: 'pexels_5184719', title: 'Bat on the shoulder', mood: ['watchful'], why: 'Waiting for the turn', setup: { stance: 'left', weapon: 'bat', hold: { main: 'r', at: 0.1, rest: 'shoulder' } } },
  bat_wall: { drop: 'leans on a wall with the raised arm; there is no wall', photo: 'pexels_7498279', title: 'Bat, against a wall', mood: ['calm'], why: 'Waiting for the others', stance: 'leaning', setup: { support: 'wall', weapon: 'bat', hold: { main: 'l', at: 0.1 } } },
  bat_pointed: { drop: 'the arm points at the lens: the reach cannot be read, and the body twisted to make it', photo: 'pexels_10628927', title: 'Bat pointed', mood: ['threatening'], why: 'You. Stop there', setup: { stance: 'left', weapon: 'bat', hold: { main: 'r', at: 0.09 }, pins: { wrist_r: [-0.16, -0.42, 1.24], tip: [-0.1, -1.12, 1.02] } } },
  // katana
  katana_bare: { photo: 'pexels_13725613', title: 'Katana drawn across', mood: ['threatening'], why: 'Shows the blade', setup: { stance: 'left', weapon: 'katana', hold: { main: 'r', at: 0.1, flip: true, line: [[0.13, 0.28], [0.85, 0.88]] }, pins: { tip: [0.3, -0.42, 0.8] } } },
  katana_upright: { photo: 'pexels_9938936', title: 'Katana by the shoulder', mood: ['watchful'], why: 'Listens', setup: { stance: 'right', weapon: 'katana', hold: { main: 'r', at: 0.1, line: [[0.58, 0.88], [0.15, 0.08]] } } },
  katana_planted: { photo: 'pexels_31595367', title: 'Katana, point down', mood: ['calm', 'leading'], why: 'Has decided', blind: [13, 14, 15, 16, 17, 18, 19, 20, 21, 22], blindHands: ['l', 'r'], setup: { stance: 'left', weapon: 'katana', hold: { main: 'r', at: 0.16, off: 0.05, flip: true, offFlip: true, rest: 'ground' } } },
  // shovel
  shovel_planted: { photo: 'pexels_14110521', title: 'Shovel planted', mood: ['calm', 'tired'], why: 'Rests an arm on it', stance: 'leaning', setup: { weapon: 'shovel', hold: { main: 'r', at: 0.08, flip: true, rest: 'ground' } } },
  shovel_lean: { photo: '18_ref3_front_hands_on_handle', title: 'Both hands on the shovel', mood: ['tired'], why: 'The digging is done', stance: 'leaning', setup: { stance: 'left', weapon: 'shovel', hold: { main: 'r', at: 0.05, off: 0.16, flip: true, offFlip: true, rest: 'ground' } } },
  shovel_chest: { photo: 'pexels_14371703', title: 'Shovel over the shoulder', mood: ['watchful'], why: 'On the way to work', blind: [14, 16, 18, 20, 22], setup: { stance: 'right', weapon: 'shovel', hold: { main: 'l', at: 0.2, rest: 'shoulder', line: [[0.45, 0.72], [0.72, 0.25]] } } },
  // sledgehammer
  sledge_seat: { photo: '17_subway_worker_commons', title: 'Sledgehammer, sitting', mood: ['tired'], why: 'End of a long shift', stance: 'sitting', setup: { support: 'seat', weapon: 'sledgehammer', hold: { main: 'r', at: 0.05, off: 0.15, flip: true, offFlip: true, rest: 'ground' } } },
  sledge_kneel: { photo: 'pexels_7708614', title: 'Sledgehammer, on one knee', mood: ['tired', 'leading'], why: 'Catches a breath, the head down', stance: 'crouched', setup: { support: 'seat', feet: { l: 'flat', r: 'free' }, weapon: 'sledgehammer', hold: { main: 'r', at: 0.12, off: 0.04, flip: true, offFlip: true, rest: 'ground' } } },
  // crowbar, tire iron, pipe
  crowbar_ready: { photo: 'pexels_8486978', title: 'Crowbar in both hands', mood: ['watchful'], why: 'About to open something', setup: { stance: 'left', weapon: 'crowbar', hold: { main: 'r', at: 0.1, off: 0.5 } } },
  crowbar_low: { drop: 'the photo shows only legs and one hand', photo: 'pexels_7006694', title: 'Crowbar hanging', mood: ['calm', 'tired'], why: 'Between two jobs', setup: { weapon: 'crowbar', hold: { main: 'r', at: 0.12 } } },
  tireiron_hip: { photo: 'pexels_4078808', title: 'Tire iron, hand on the hip', mood: ['leading', 'threatening'], why: 'Any questions?', setup: { stance: 'left', contact: { l: 'hip' }, weapon: 'tire_iron', hold: { main: 'r', at: 0.08, line: [[0.24, 0.5], [0.2, 0.08]] } } },
  pipe_ready: { photo: 'pexels_8486923', title: 'Pipe held out', mood: ['watchful', 'guarding'], why: 'Keeps a distance with it', setup: { stance: 'left', weapon: 'pipe', hold: { main: 'l', at: 0.1, line: [[0.42, 0.98], [0.17, 0.68]] } } },
  pipe_shoulder: { photo: 'pexels_29373176', title: 'Pipe on the shoulder', mood: ['threatening', 'watchful'], why: 'Has been waiting for somebody', setup: { weapon: 'pipe', hold: { main: 'r', at: 0.1, rest: 'shoulder' } } },
  crowbar_road: { photo: 'pexels_11434887', title: 'Crowbar hanging', mood: ['calm', 'threatening'], why: 'Between two doors', setup: { stance: 'left', weapon: 'crowbar', hold: { main: 'r', at: 0.1 }, pins: { tip: [-0.36, -0.42, 0.42] } } },
  // knife
  knife_low: { photo: 'pexels_28933330', title: 'Knife low', mood: ['threatening'], why: 'Says nothing', setup: { stance: 'left', weapon: 'knife', hold: { main: 'r', at: 0.06 } } },
  knife_grin: { photo: '15_chucky_commons', title: 'Knife up, hand on the hip', mood: ['threatening'], why: 'Enjoys it', setup: { contact: { l: 'hip' }, weapon: 'knife', hold: { main: 'r', at: 0.06, flip: true } } },
  knife_glow: { photo: 'pexels_28302222', title: 'Knife across the chest', mood: ['threatening'], why: 'Wants you to see it', setup: { stance: 'right', weapon: 'knife', hold: { main: 'l', at: 0.06, line: [[0.38, 0.75], [0.66, 0.56]] } } },
  // guns
  rifle_patrol: { drop: 'the rifle goes through a jacket: she holds it closer than our bodies can', photo: 'pexels_30687129', title: 'Rifle, muzzle down', mood: ['watchful', 'guarding'], why: 'Checks the far side', setup: { stance: 'step', weapon: 'ak47', hold: { main: 'r', line: [[0.27, 0.38], [0.9, 0.83]] } } },
  rifle_low_ready: { photo: 'pexels_5697190', title: 'Rifle, low ready', mood: ['guarding'], why: 'Holds the gate', setup: { weapon: 'ak47', hold: { main: 'r' } } },
  rifle_chest: { photo: 'pexels_10843042', title: 'Rifle across the chest', mood: ['guarding', 'watchful'], why: 'On patrol', setup: { stance: 'right', weapon: 'ak47', hold: { main: 'r' } } },
  shotgun_low: { photo: 'pexels_9849185', title: 'Shotgun at the hips', mood: ['threatening'], why: 'Last warning', setup: { stance: 'wide', weapon: 'spas12', hold: { main: 'r' } } },
  rifle_up: { photo: 'pexels_4964929', title: 'Rifle muzzle up', mood: ['calm', 'watchful'], why: 'Waits for the word', setup: { stance: 'left', weapon: 'ak47', hold: { main: 'r' } } },
  gun_hip: { photo: 'pexels_14847922', title: 'Gun up, hand on the hip', mood: ['leading'], why: 'In charge', setup: { stance: 'right', contact: { l: 'hip' }, weapon: 'p19', hold: { main: 'r', line: [[0.33, 0.45], [0.1, 0.05]] } } },
  marksman_kneel: { photo: 'pexels_7096746', title: 'Rifle, on one knee', mood: ['guarding'], why: 'Covers the others', stance: 'crouched', blind: [26, 28, 30, 32], setup: { support: 'seat', feet: { l: 'flat', r: 'free' }, weapon: 'dragunov', hold: { main: 'r' }, tweak: { nod: 0 }, pins: { knee_r: [-0.2, 0.0, 0.06], ankle_r: [-0.2, 0.4, 0.09] } } },
  // bare hands
  arms_crossed: { photo: 'pexels_20853755', title: 'Arms crossed', mood: ['guarding', 'leading'], why: 'Not convinced', setup: { stance: 'right', contact: { l: 'arm', r: 'arm' } } },
  arms_crossed_easy: { drop: 'the hidden hands were read wrong, and there is a better pair of crossed arms', photo: 'pexels_6311583', title: 'Arms crossed, easy', mood: ['calm'], why: 'Listens to the plan', setup: { stance: 'left', contact: { l: 'arm', r: 'arm' } } },
  hands_on_hips: { drop: 'both sides the same: a catalogue, not a person', photo: 'pexels_10042883', title: 'Hands on the hips', mood: ['leading', 'watchful'], why: 'Looks over the road ahead', setup: { stance: 'left', contact: { l: 'hip', r: 'hip' } } },
  spent: { photo: 'pexels_4803728', title: 'Out of breath', mood: ['tired'], why: 'Has just run', setup: { contact: { l: 'hip', r: 'hip' }, tweak: { nod: 22, lean: 16, side: 5 } } },
  squat_wait: { photo: 'pexels_4089883', title: 'Squatting', mood: ['tired', 'watchful'], why: 'A headache and a long wait', stance: 'crouched', setup: { support: 'seat', feet: { l: 'flat', r: 'toe' } } },
  wall_pockets: { drop: 'the same pose as pockets, and there is no wall', photo: 'pexels_11000197', title: 'Hands in the pockets, leaning', mood: ['calm'], why: 'Knows something you do not', stance: 'leaning', setup: { stance: 'left', support: 'wall', contact: { l: 'pocket', r: 'pocket' } } },
  open_stance: { drop: 'arms hanging, feet even: in the game it looks like a doll', photo: 'pexels_11434887', title: 'Standing in the road', mood: ['calm', 'leading'], why: 'Nothing left to prove', setup: {} },
  seat_forward: { photo: 'pexels_8483372', title: 'Sitting, leaning in', mood: ['watchful'], why: 'Hears every word', stance: 'sitting', setup: { support: 'seat' } },
  stairs_down: { photo: 'pexels_12922478', title: 'Sitting, head down', mood: ['tired', 'wounded'], why: 'Lost somebody today', stance: 'sitting', setup: { support: 'seat' } },
  point_at_you: { photo: 'pexels_6774165', title: 'Pointing', mood: ['leading', 'threatening'], why: 'You, with me', setup: { stance: 'left', hands: { r: 'point' }, pins: { wrist_r: [-0.13, -0.5, 1.36] } } },
  fists_up: { photo: 'pexels_14762169', title: 'Fists up', mood: ['threatening'], why: 'No weapon needed', setup: { stance: 'step', hands: { l: 'fist', r: 'fist' } } },
  held_arm: { photo: 'pexels_10768225', title: 'Holding the arm', mood: ['wounded', 'watchful'], why: 'The arm hurts and nobody may know', setup: {} },
  jacket_step: { drop: 'spreads a jacket nobody wears; nothing in the hands', photo: 'pexels_5412379', title: 'Caught turning', mood: ['watchful'], why: 'Heard a name', setup: {} },
  coat_hand: { photo: 'pexels_6207215', title: 'A hand at the coat', mood: ['calm'], why: 'Waits for somebody who is late', setup: {} },
  wounded_belly: { photo: 'pexels_7164257', title: 'Hand on the wound', mood: ['wounded'], why: 'Hit in the belly, still on both feet', setup: { contact: { l: 'belly' }, tweak: { lean: 16, side: -7, nod: 6 } } },
  chin_down: { photo: 'pexels_35248147', title: 'Hand at the chest', mood: ['wounded', 'tired'], why: 'Still feels the blow', setup: { stance: 'left', tweak: { nod: 20, tilt: 5 } } },
  rail_lean: { drop: 'reads as two loose fists at the hips without the wall', photo: 'pexels_11738710', title: 'Looks back', mood: ['calm', 'watchful'], why: 'Five minutes of peace, one eye on the road', setup: { support: 'wall' } },
  boots_apart: { photo: 'pexels_12640257', title: 'Boots apart', mood: ['leading'], why: 'This is my road', setup: {} },
  perched_wait: { drop: 'the legs were not found behind the arms', photo: 'pexels_1363738', title: 'Perched', mood: ['watchful', 'calm'], why: 'Sees far from up here', stance: 'crouched', setup: { support: 'seat' } },
  one_hand_hip: { photo: 'pexels_4398908', title: 'Hands taped, chin up', mood: ['leading', 'threatening'], why: 'Would do it again', setup: { stance: 'left', contact: { l: 'hip', r: 'hip' } } },
  pockets: { photo: 'pexels_5648408', title: 'Hands in the pockets', mood: ['calm', 'leading'], why: 'Used to people doing what they say', setup: { stance: 'left', contact: { l: 'pocket', r: 'pocket' } } },
  chair_back: { drop: 'needs the chair it leans on', photo: 'pexels_7260455', title: 'Sitting, arms on the back of a chair', mood: ['threatening', 'watchful'], why: 'Has all day for an answer', stance: 'sitting', setup: { support: 'seat' } },
}
