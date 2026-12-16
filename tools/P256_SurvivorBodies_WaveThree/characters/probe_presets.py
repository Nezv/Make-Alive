"""Reads what each shipped MetaHuman preset is (its body measurements, skin, eyes, groom) so generate.py's tables rest on
facts and not on a guess of mine. Writes tools/P256_SurvivorBodies_WaveThree/characters/presets_info.json. No window, no sign-in:
  tools/unreal.ps1 -Hero -HeroScript probe_presets.py"""
import json
import os

import unreal

HERE = os.path.dirname(os.path.abspath(__file__))
sub = unreal.get_editor_subsystem(unreal.MetaHumanCharacterEditorSubsystem)
PRE = '/MetaHumanCharacter/Optional/Presets/'
NAMES = ['Ada', 'Aera', 'Aoi', 'Asha', 'Bo', 'Bruce', 'Cameron', 'Celeste', 'Dominic', 'Etta', 'Grace', 'Isaiah', 'Jelena',
         'Jorge', 'Kelvin', 'Lani', 'Lorenzo', 'Mateo', 'Mikel', 'Omari', 'Orlando', 'Sook-ja', 'Sunita', 'Tuya', 'Trey',
         'Victor', 'Vivian', 'Walter', 'Zuri']


def props(o, names):
    out = {}
    for n in names:
        try:
            v = o.get_editor_property(n)
            out[n] = v if isinstance(v, (int, float, str, bool)) else str(v)
        except Exception as e:  # noqa: BLE001
            out[n] = 'ERR ' + str(e)[:60]
    return out


info = {}
for n in NAMES:
    p = unreal.load_asset(PRE + n)
    row = {}
    try:
        assert sub.try_add_object_to_edit(p)
        row['body'] = {str(c.name): round(c.target_measurement, 2) for c in sub.get_body_constraints(p)}
        row['body_active'] = [str(c.name) for c in sub.get_body_constraints(p) if c.is_active]
        ss = p.skin_settings
        row['skin'] = props(ss.skin, ['u', 'v', 'roughness', 'face_texture_index', 'body_texture_index'])
        row['freckles'] = props(ss.freckles, ['density', 'strength'])
        es = p.eyes_settings
        row['eye'] = props(es.eye_left.iris, ['pattern', 'primary_color_u', 'primary_color_v', 'limbal_ring_size'])
        row['sel'] = [str(sd.selection.slot_name) + ':' + str(sd.selection.selected_item.to_asset_name_string())
                      for sd in p.internal_collection.default_instance.get_slot_selection_data()]
        sub.remove_object_to_edit(p)
    except Exception as e:  # noqa: BLE001
        row['error'] = str(e)[:200]
    info[n] = row
    unreal.log('HERO probe ' + n + ' ' + json.dumps(row)[:300])
json.dump(info, open(os.path.join(HERE, 'presets_info.json'), 'w'), indent=1)
unreal.log('HERO done probe')
