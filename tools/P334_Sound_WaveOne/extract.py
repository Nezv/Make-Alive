"""P334: pick the sampler's useful clips into assets/sounds/sampler.

The free "Free Game Sound Effects Sampler" (Fab, 300 WAV = 150 sounds x 2 takes)
holds 25 categories. This script copies only the categories and sounds a
realistic urban zombie-survival game needs: gore, zombie/monster, doors,
glass/wood/concrete destruction, footsteps, horror/ambience, explosions,
melee, weather, urban decay. 8Bit, Cards, Christmas, FantasyUI, Pickups,
SciFi, Aircraft, Dungeon traps and the gun shots (we already have 342 gun
sounds) are left out.

The pinned list below is the single source of truth: the folder copied, the
sound name, the one-line description and the full Fab pack each sound comes
from (as printed in the sampler's README.txt).

Usage (from the repo root):
  python tools/P334_Sound_WaveOne/extract.py                 # write the sampler
  python tools/P334_Sound_WaveOne/extract.py --check         # verify, write nothing
  python tools/P334_Sound_WaveOne/extract.py --list          # print the pinned list
  python tools/P334_Sound_WaveOne/extract.py --zip <path> --out <dir>

Only the standard library is used. Re-running overwrites the same files with
the same bytes; nothing else in assets/sounds is touched.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import struct
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ZIP_NAME = "freegamesoundeffectssampler_files.zip"
DEFAULT_ZIP = ROOT / "library" / "sources" / "sounds" / ZIP_NAME
DEFAULT_OUT = ROOT / "assets" / "sounds" / "sampler"
LICENCE = "Fab Standard License"
PACK = "Free Game Sound Effects Sampler"
TAKES = ("01", "02")

# category -> (full pack on Fab, {sound: description})
# Descriptions are what the clip is, in game terms, from the sampler README and
# the file name. Kept short: they end up in manifest.json.
SELECTION: dict[str, tuple[str, dict[str, str]]] = {
    "Gore": (
        "Gore Sound Effects",
        {
            "flesh_hit_light": "Light hit into flesh: soft wet smack, a bullet or blunt hit on a body.",
            "stab_deep": "Blade driven deep into flesh: wet puncture, squelch and pull-out.",
            "bone_crunch": "Bone snapping under a hit: sharp crack with a dry grind.",
            "flesh_rip": "Flesh tearing off bone: fibrous rip for a limb coming away.",
            "meat_tenderize": "Repeated heavy wet blows into a body: dense, pulpy meat impacts.",
            "slime_gore": "Wet burst of rotten tissue: soft splatter with a liquid tail.",
        },
    ),
    "Monsters": (
        "Monster Sound Effects",
        {
            "zombie_idle": "Zombie idle vocal: low guttural moan and breath, no words.",
            "orc_roar": "Deep throaty roar: a brute zombie or the horde answering.",
            "ogre_attack": "Heavy creature attack grunt: a big body swinging a blow.",
            "spider_hurt": "High chittering screech on being hurt: crawler or swarm hit.",
            "wraith_idle": "Breathy, wavering spectral vocal: an unnatural presence in an empty building.",
        },
    ),
    "Horror": (
        "Horror Sound Effects",
        {
            "jumpscare_hit": "Sudden scare sting with a hit: sharp transient and a ringing tail.",
            "monster_growl": "Low menacing growl from a large creature, close and wet.",
            "door_slam": "Heavy door slammed shut: wood boom and the frame rattling.",
            "power_out": "Power cutting out: hum drops, relay clunk, dying whine.",
            "body_drag": "A body dragged over a floor: cloth and weight scraping along.",
            "apparition": "Eerie swelling presence: airy dissonant rise for a supernatural moment.",
        },
    ),
    "Doors": (
        "Door Sound Effects",
        {
            "wood_door_open": "Old wooden door pulled open: latch click, hinge creak, wood groan.",
            "wood_door_close": "Wooden door pushed shut: hinge creak and the frame thud.",
            "key_insert": "Key pushed into a lock and turned: metal scrape and pin click.",
            "light_switch": "Wall light switch flicked: small plastic click.",
            "chest_open": "Wooden lid opened: creak and latch release; works for lockers and cupboards.",
        },
    ),
    "Destruction": (
        "Destruction Sound Effects",
        {
            "glass_bottle_break": "Glass bottle smashed: bright shatter with falling fragments.",
            "wood_crate_smash": "Wooden crate broken apart: splintering boards and debris.",
            "concrete_slab_crack": "Concrete slab cracking and breaking: heavy gritty fracture.",
            "tile_crack": "Ceramic tile cracking: short sharp snap with a gritty crumble.",
            "light_fixture_crash": "Light fixture torn down and crashing: metal and glass impact.",
            "tower_fall": "Large structure collapsing: long rumble of falling masonry and debris.",
        },
    ),
    "Footsteps": (
        "Footstep Sound Effects Vol. 2",
        {
            "glass_run": "Running over broken glass: quick crunching steps.",
            "metal_stairs_sneak": "Sneaking on metal stairs: slow careful clangs and creaks.",
            "bushes_land": "Landing in bushes or scrub: rustle and a soft thump.",
            "boots_squeak": "Boots squeaking on a smooth indoor floor: rubber scuff.",
        },
    ),
    "Weather": (
        "Weather Sound Effects",
        {
            "thunder_close": "Close thunder: sharp crack rolling into a long low rumble.",
            "lightning_strike": "Lightning strike: electric crack with an immediate blast.",
            "rain_splash": "Single rain splash: short water tick on a wet surface.",
            "wind_gust": "Wind gust: airy swell through a street or between buildings.",
            "hail_burst": "Hail hitting a surface: dense rattling ice impacts.",
        },
    ),
    "Explosions": (
        "Explosion Sound Effects",
        {
            "small_explosion": "Small explosion: sharp blast with debris, a grenade or a fuel can.",
            "distant_echo_blast": "Distant blast echoing between buildings: deep boom and long tail.",
            "shockwave": "Explosion shockwave: low pressure sweep after the blast.",
            "dirt_rain": "Debris and dirt raining down after a blast: scattered small impacts.",
        },
    ),
    "Combat": (
        "Combat Sound Effects",
        {
            "hit_spark": "Metal-on-metal spark hit: bright clink with a short ring.",
            "slash_horizontal": "Horizontal blade slash through air: fast whoosh with an edge.",
        },
    ),
    "Punches": (
        "Punch and Fight Sound Effects",
        {
            "jab": "Quick jab landing on a body: short tight impact.",
            "kick_heavy": "Heavy kick: body-weight impact with a thud.",
            "charged_punch_impact": "Charged heavy punch: big wind-up impact with a low thump.",
            "body_fall_ring": "A body falling to the ground: heavy thud and settle.",
        },
    ),
    "Swords": (
        "Sword Sound Effects",
        {
            "axe_hit_flesh": "Axe biting into flesh: heavy chop with a wet follow-through.",
            "finisher_impact": "Finishing heavy impact: crushing hit with a resonant tail.",
            "whoosh_blade": "Blade swung through air: fast airy whoosh for a machete or axe swing.",
        },
    ),
    "Electricity": (
        "Electricity Sound Effects",
        {
            "short_circuit": "Short circuit: electrical crackle and a burst of sparks.",
            "neon_tube_flicker": "Neon or fluorescent tube flickering: buzzing ticks and hum.",
            "arc_zap_small": "Small electric arc: short sharp zap.",
        },
    ),
    "Water": (
        "Water Sound Effects",
        {
            "wading_fast": "Wading quickly through shallow water: splashing steps.",
            "splash_small_object": "Small object dropped into water: compact splash.",
            "sink_drain_gurgle": "Water draining and gurgling down a pipe.",
        },
    ),
    "Cinematic": (
        "Cinematic Sound Effects",
        {
            "impact_heavy": "Heavy cinematic impact: big low hit with a boom tail.",
            "boom_distant": "Distant boom: low wide rumble far away.",
            "ticking_clock": "Clock ticking in a quiet room: steady mechanical ticks.",
        },
    ),
    "Alarms": (
        "Alarm and Siren Sound Effects",
        {
            "police_siren_phaser": "Police siren wail: distant, echoing through streets.",
            "firetruck_air_horn": "Fire truck air horn: loud low horn blast.",
        },
    ),
    "Dungeon": (
        "Dungeon Sound Effects",
        {
            "chain_drag": "Chain dragged over stone or concrete: links scraping and clinking.",
            "crypt_breath": "Slow hollow breathing: a close presence in a dark space.",
        },
    ),
    "Crafting": (
        "Crafting Sound Effects",
        {
            "anvil_hammer_strike": "Hammer striking metal: bright clang with a ring.",
            "place_metal_panel": "Metal panel set down: heavy clank and rattle, for boarding up.",
        },
    ),
}

# Sounds deliberately left out, so a later wave knows they were looked at.
SKIPPED = {
    "Guns": "342 gun sounds already in assets/sounds/weapons",
    "Footsteps/concrete_walk": "steps_wav already has 6 concrete steps",
    "Footsteps/hay_jump": "no hay in the city",
    "Destruction/...": "none skipped",
    "Monsters/skeleton_death": "fantasy bone rattle",
    "Dungeon/spike_trap, sarcophagus_lid, rune_door_unlock, bat_flutter": "fantasy set dressing",
    "Doors/pick_up_item": "UI-like pickup chime",
    "Explosions/airstrike, sand_blast": "military and desert, not the city street",
    "Combat/speed_lines, muzzle_flash": "stylised, firearms covered",
    "Punches/ring_rope_bounce, parry_deflect": "boxing ring, gamey",
    "Swords/sword_draw, spear_hit, shield_equip": "medieval weapons",
    "Weather/blizzard_gust": "snow storm, no snow in the city",
    "Crafting/hand_plane, potion_brew_bubble, spinning_wheel": "workshop and fantasy",
    "Alarms/school_bell, game_countdown_beeps, police_pullover_chirp, submarine_dive_klaxon": "not city ambience",
    "Water/fill_bottle, underwater_impact, water_spell_cast": "bottle fill, underwater and magic",
    "Cinematic/sparkle_reveal, cinematic_power_down, whoosh_airy": "UI and trailer sweeteners",
    "Electricity/tesla_coil_burst, stun_gun, arc_zap_medium": "weapon and lab",
    "8Bit, Cards, Christmas, FantasyUI, Pickups, SciFi, Aircraft": "wrong genre",
}


def wav_info(data: bytes) -> dict:
    """Minimal RIFF/WAVE reader: format, channels, rate, bits, frames, duration."""
    if data[:4] != b"RIFF" or data[8:12] != b"WAVE":
        raise ValueError("not a RIFF/WAVE file")
    pos, fmt, payload = 12, None, None
    while pos + 8 <= len(data):
        cid = data[pos : pos + 4]
        size = struct.unpack("<I", data[pos + 4 : pos + 8])[0]
        body = data[pos + 8 : pos + 8 + size]
        if cid == b"fmt ":
            tag, ch, rate, _br, _ba, bits = struct.unpack("<HHIIHH", body[:16])
            fmt = {"tag": tag, "channels": ch, "sample_rate": rate, "bits": bits}
        elif cid == b"data":
            payload = body
        pos += 8 + size + (size & 1)
    if fmt is None or payload is None:
        raise ValueError("missing fmt or data chunk")
    fmt["frames"] = len(payload) // (fmt["channels"] * max(1, fmt["bits"] // 8))
    fmt["duration_s"] = round(fmt["frames"] / fmt["sample_rate"], 3)
    return fmt


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def pinned_entries() -> list[dict]:
    """Every file the selection names, in category/sound/take order."""
    out = []
    for category, (pack, sounds) in SELECTION.items():
        for sound, description in sounds.items():
            for take in TAKES:
                name = f"{sound}_{take}"
                out.append(
                    {
                        "name": name,
                        "path": f"assets/sounds/sampler/{category}/{name}.wav",
                        "category": category,
                        "description": description,
                        "source": pack,
                        "licence": LICENCE,
                        "zip": f"wav/{category}/{name}.wav",
                        "take": int(take),
                    }
                )
    return out


def manifest_for(entries: list[dict], prefix: str = "assets/sounds/sampler") -> dict:
    counts: dict[str, int] = {}
    for e in entries:
        counts[e["category"]] = counts.get(e["category"], 0) + 1
    return {
        "pack": PACK,
        "source_zip": ZIP_NAME,
        "licence": LICENCE,
        "generated_by": "tools/P334_Sound_WaveOne/extract.py",
        "format": {"container": "WAV (RIFF)", "sample_rate": 44100, "bits": 16, "channels": 1},
        "note": (
            "Two takes per sound (_01, _02) are separate recordings, not pitched "
            "copies. Existing sounds (assets/sounds/weapons, assets/sounds/steps_wav) "
            "are 48 kHz; these are 44.1 kHz."
        ),
        "counts": {
            "sounds": len(entries) // len(TAKES),
            "files": len(entries),
            "categories": len(counts),
            "per_category": counts,
        },
        "files": [
            {
                "name": e["name"],
                "path": f"{prefix}/{e['category']}/{e['name']}.wav",
                "category": e["category"],
                "description": e["description"],
                "source": e["source"],
                "licence": e["licence"],
                "duration_s": e["duration_s"],
            }
            for e in entries
        ],
    }


def build(entries: list[dict], zf: zipfile.ZipFile) -> tuple[list[dict], list[str]]:
    """Read every pinned WAV out of the zip and measure it. Returns (entries, missing)."""
    names = set(zf.namelist())
    missing, done = [], []
    for e in entries:
        if e["zip"] not in names:
            missing.append(e["zip"])
            continue
        data = zf.read(e["zip"])
        try:
            info = wav_info(data)
        except ValueError as exc:
            missing.append(f"{e['zip']} ({exc})")
            continue
        e["bytes"] = data
        e["duration_s"] = info["duration_s"]
        e["info"] = info
        done.append(e)
    return done, missing


def out_prefix(out: Path) -> str:
    """Manifest paths are relative to the repo root, or to the target's parent outside it."""
    out = out.resolve()
    try:
        return out.relative_to(ROOT).as_posix()
    except ValueError:
        return out.name


def write_out(entries: list[dict], out: Path, zf: zipfile.ZipFile) -> None:
    for e in entries:
        target = out / e["category"] / f"{e['name']}.wav"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(e["bytes"])
    (out / "manifest.json").write_text(
        json.dumps(manifest_for(entries, out_prefix(out)), indent=1, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    (out / "LICENSE_FabSampler.txt").write_bytes(zf.read("README.txt"))


def check_out(entries: list[dict], out: Path, zf: zipfile.ZipFile) -> list[str]:
    problems = []
    prefix = out_prefix(out)
    for e in entries:
        target = out / e["category"] / f"{e['name']}.wav"
        if not target.exists():
            problems.append(f"missing {target}")
        elif target.read_bytes() != e["bytes"]:
            problems.append(f"differs from the zip: {target}")
    manifest = out / "manifest.json"
    if not manifest.exists():
        problems.append(f"missing {manifest}")
    else:
        got = json.loads(manifest.read_text(encoding="utf-8"))
        want = manifest_for(entries, prefix)
        if got.get("counts") != want["counts"]:
            problems.append(f"manifest counts {got.get('counts')} != {want['counts']}")
        if [f["path"] for f in got.get("files", [])] != [f["path"] for f in want["files"]]:
            problems.append("manifest file list differs from the pinned list")
    licence = out / "LICENSE_FabSampler.txt"
    if not licence.exists():
        problems.append(f"missing {licence}")
    elif licence.read_bytes() != zf.read("README.txt"):
        problems.append("LICENSE_FabSampler.txt is not the sampler README.txt")
    return problems


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--zip", type=Path, default=DEFAULT_ZIP, help=f"sampler zip (default {DEFAULT_ZIP})")
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT, help=f"target folder (default {DEFAULT_OUT})")
    ap.add_argument("--check", action="store_true", help="verify the folder, write nothing")
    ap.add_argument("--list", action="store_true", help="print the pinned list and stop")
    args = ap.parse_args(argv)

    entries = pinned_entries()
    if args.list:
        for e in entries:
            print(f"{e['category']:12s} {e['name']:28s} {e['source']}")
        print(f"{len(entries) // 2} sounds, {len(entries)} files, {len(SELECTION)} categories")
        return 0

    if not args.zip.exists():
        print(f"zip not found: {args.zip}", file=sys.stderr)
        print("pass --zip <path to freegamesoundeffectssampler_files.zip>", file=sys.stderr)
        return 2

    with zipfile.ZipFile(args.zip) as zf:
        entries, missing = build(entries, zf)
        if missing:
            print("missing from the zip:", file=sys.stderr)
            for m in missing:
                print(f"  {m}", file=sys.stderr)
            return 2
        if args.check:
            problems = check_out(entries, args.out, zf)
            if problems:
                print(f"{len(problems)} problem(s):", file=sys.stderr)
                for p in problems:
                    print(f"  {p}", file=sys.stderr)
                return 1
            print(f"ok: {len(entries)} files match the zip, manifest and licence in {args.out}")
            return 0
        write_out(entries, args.out, zf)

    total = sum(e["info"]["frames"] for e in entries)
    size = sum(len(e["bytes"]) for e in entries)
    print(f"wrote {len(entries)} files ({len(entries) // 2} sounds, {len(SELECTION)} categories) to {args.out}")
    print(f"{size / 1e6:.1f} MB, {total / 44100:.1f} s of audio")
    print("manifest.json and LICENSE_FabSampler.txt written next to the categories")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
