"""Expand the M4 line catalogue into a bigger take-1 pool (S131 Stage 1.5b).

Reads m4_lines.json, adds VARIANTS below (two extra phrasings per voiced situation,
same category/situation/delivery as the base line), writes m4_pool.json in the same
schema so generate_voice_banks.py can render/generate it unchanged:

    python tools\\P197_Voices_WaveOne\\voices\\build_pool.py
    <qwen venv python> tools\\P197_Voices_WaveOne\\voices\\generate_voice_banks.py lines --lines tools\\P197_Voices_WaveOne\\voices\\m4_pool.json --out work\\gated\\S131\\m4_pool --takes 1
"""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent

VARIANTS = {
    "greet_first": ["Yeah? Talk to me.", "Hey there. What's up?"],
    "greet_again": ["Still here. Still listening.", "I'm here. Go on."],
    "talk_continue": ["Go ahead. I'm listening.", "All right, spit it out."],
    "follow_accept": ["Right behind you.", "Coming with you."],
    "hold_accept": ["I'll hold here.", "Not moving. Holler if you need me."],
    "move_again": ["Finally. Let's go.", "On the move again."],
    "ack_on_it": ["Handled.", "Doing it now."],
    "ack_got_it": ["Copy that.", "Heard. Moving."],
    "order_refusal": ["Absolutely not.", "That's a terrible idea, and I'm not doing it."],
    "order_quiet_close": ["Quiet now. Stay close.", "Shh. Close. No talking."],
    "cover_me": ["Watch my back for a second.", "Cover me. Quick."],
    "spot_zombie": ["Zombie up ahead. Low and slow.", "One ahead. Careful."],
    "spot_more_left": ["More on the left. Weapons ready.", "Left side. They're coming."],
    "ambush_behind": ["Behind you! Look out!", "Watch out! Behind!"],
    "attack_on_me": ["Get it off! Get it off!", "Help me! It's on me!"],
    "kill_confirmed": ["Down. Next.", "That's one. Keep moving."],
    "horde_fall_back": ["Fall back! Now!", "Too many! Back up!"],
    "reloading": ["Reloading. Hang on.", "Mag's empty. Reloading."],
    "out_of_ammo": ["I'm out! Throw me ammo!", "No ammo! I'm dry!"],
    "dry_click": ["Great. Just great.", "Click. Of course."],
    "shove_off": ["Get off me!", "Back! Back off!"],
    "hit_reaction": ["Argh! I'm hit!", "Ugh! Damn it, I'm hit!"],
    "hurt_bleeding": ["Bleeding bad. Help me out.", "I'm losing blood. Hurry."],
    "hurt_minor": ["Just a scratch. Keep going.", "I'm fine. Walk it off."],
    "need_bandage": ["Bandage. Now, please.", "I need a bandage on this."],
    "applying_bandage": ["Wrapping it tight. Give me a sec.", "Bandaging up. Don't rush me."],
    "healed_thanks": ["Better. Thanks.", "Owe you one. Thanks."],
    "bite_worry": ["It bit me. You know what that means.", "Bitten. Don't let me turn."],
    "tired_running_fumes": ["Running low. Need a breather.", "I'm wiped. Slow down a touch."],
    "whisper_corner": ["Shh. Right around the corner.", "Careful. Just past that wall."],
    "whisper_freeze": ["Don't move. Not a sound.", "Freeze. Right there."],
    "whisper_heard_that": ["Quiet. Something's out there.", "Hear that? Stay still."],
    "quiet_after_shots": ["That noise'll bring more. Quiet.", "No more shots. Quiet."],
    "loot_ammo": ["Ammo. Good haul.", "Found ammo. Nice."],
    "loot_med": ["Meds. That'll do.", "Bandages. Good find."],
    "loot_food": ["Food. Finally, something useful.", "Cans. Food. Good enough."],
    "loot_empty": ["Nothing. Waste of time.", "Empty again. Figures."],
    "searching": ["Hold on, let me check.", "Checking this. One sec."],
    "locked_door": ["Locked tight.", "Won't budge. Locked."],
    "key_found": ["Got a key. Fingers crossed.", "Key found. Let's try it."],
    "heading_safehouse": ["Back to the safehouse. Stick with me.", "Homeward. Stay close."],
    "upstairs": ["Stairs up. Watch your step.", "Going up. Quiet feet."],
    "roof_clear": ["Roof clear. Breathe.", "Top's clear. For now."],
    "dark_flashlight": ["Dark as hell. Flashlight.", "Can't see. Light on, eyes up."],
    "lost_stop_guessing": ["We're lost. Quit guessing.", "Stop. Think. We're lost."],
    "door_open_go": ["Door's open. Move.", "Through here. Go."],
    "thanks_generic": ["Thank you.", "Appreciate that."],
    "sorry_my_fault": ["Sorry about that.", "My bad. Sorry."],
    "reassure_breathe": ["Easy. We're still in this.", "Breathe slow. I've got you."],
    "check_hurt": ["Are you hurt? Answer me.", "Tell me you're okay."],
    "idle_joke_hungry": ["If I die tonight, it'd better be fed.", "Starving and hunted. Great combo."],
    "night_watch": ["First watch is mine. Sleep.", "I'll keep watch. Rest."],
    "scared_controlled": ["This feels wrong. Stay sharp.", "I hate this. Keep moving anyway."],
    "chased_run": ["Run! Don't look back!", "They're on us! Run!"],
    "cornered_scream": ["Ahhh! Let go of me!", "Aah! Get off! Get off!"],
    "help_scream": ["Help me! Please!", "Somebody help! Ahh!"],
    "if_i_go_down": ["If I drop, don't stop.", "Leave me if you have to. Keep going."],
    "yell_incoming": ["Incoming! Heads up!", "Here they come! Brace!"],
}


def main() -> int:
    data = json.loads((HERE / "m4_lines.json").read_text(encoding="utf-8"))
    by_id = {ln["id"]: ln for ln in data["lines"]}
    missing = [key for key in VARIANTS if key not in by_id]
    if missing:
        raise SystemExit(f"variant ids not in m4_lines.json: {missing}")
    pool_lines = []
    for ln in data["lines"]:
        for i, text in enumerate(VARIANTS.get(ln["id"], []), start=2):
            pool_lines.append({
                "id": f"{ln['id']}_v{i}", "category": ln["category"],
                "situation": f"{ln['situation']} (variant {i - 1})",
                "text": text, "delivery": ln["delivery"], "kind": ln["kind"], "takes": 1,
            })
    pool = {"version": 1, "character": data["character"], "personality": data.get("personality", []),
            "production_note": data.get("production_note", ""), "lines": pool_lines}
    out = HERE / "m4_pool.json"
    out.write_text(json.dumps(pool, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"[voices] pool: {len(pool_lines)} variant lines -> {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
