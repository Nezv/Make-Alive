"""Flash QA: city / world-roll / barricade edge checks.

Run:  python -m unittest discover -s tools/tests -p "test_flash_*.py" -v

The worlds come from the game's own generator (C++, commandlet MACityWorldDump), rolled once per process: about a
minute, with the editor compiled; those tests are skipped without it.
"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
from exe_paths import unreal_dir  # noqa: E402
sys.path.insert(0, str(ROOT / "tools/P242_City_WaveFour/buildings"))

EDITOR = unreal_dir() / "Engine/Binaries/Win64/UnrealEditor-Cmd.exe"
_WORLDS: dict[int, dict] = {}


def world(seed: int) -> dict:
    if not _WORLDS:
        if not EDITOR.exists():
            raise unittest.SkipTest(f"no Unreal at {EDITOR}")
        with tempfile.TemporaryDirectory() as out:
            done = subprocess.run(
                [sys.executable, str(ROOT / "tools/night/turn.py"), "--ue", "--", str(EDITOR),
                 str(ROOT / "unreal/MakeAlive.uproject"), "-run=MACityWorldDump", "-seeds=1-3",
                 f"-out={Path(out).as_posix()}", "-unattended", "-nullrhi", "-nosplash", "-NoSound"],
                capture_output=True, text=True, errors="replace")
            for n in (1, 2, 3):
                path = Path(out) / f"world_{n}.json"
                if not path.exists():
                    raise AssertionError(f"the generator wrote no world {n} (exit {done.returncode})")
                _WORLDS[n] = json.loads(path.read_text(encoding="utf-8-sig"))
    return _WORLDS[seed]


class FlashCityContracts(unittest.TestCase):
    def test_settlements_are_pairwise_disjoint_seed_3(self):
        """FLASH-10: spacing tests use nominal radii; irregular footprints of a town and its suburb overlap.

        Seed 3: Valiastead (river_town) shares cells with Gariaton (suburb), and Asheshaw
        (industrial_town) shares a cell with Gariaton.
        """
        w = world(3)
        cols = w["map"]["cols"]
        owner, overlaps = {}, []
        for s in w["settlements"]:
            for c in s["cells"]:
                if c in owner:
                    overlaps.append((owner[c], s["name"], c % cols, c // cols))
                else:
                    owner[c] = s["name"]
        self.assertEqual(overlaps[:6], [], f"{len(overlaps)} shared settlement cells, e.g. {overlaps[:6]}")

    def test_farm_fields_do_not_cover_roads_seed_1(self):
        """FLASH-09: irregular plots must leave road cells free."""
        w = world(1)
        self.assertTrue(w["farms"])
        road_cells = {}
        for rd in w["roads"]:
            for c in rd["cells"]:
                road_cells[c] = rd["id"]
        farm_cells = {}
        for f in w["farms"]:
            self.assertTrue(f["cells"])
            for c in f["cells"]:
                farm_cells[c] = f["id"]
        hits = sorted(set(farm_cells) & set(road_cells))
        self.assertEqual(
            hits[:6], [],
            f"{len(hits)} farm cells overlap road cells, e.g. {[(farm_cells[c], road_cells[c]) for c in hits[:4]]}",
        )
        # FLASH-09 (bridge half): no POI, bridges included, on a farm cell.
        on_farm = [p["name"] for p in w["pois"] if p["cell"] in farm_cells]
        self.assertEqual(on_farm, [], f"POIs on farm cells: {on_farm[:4]}")

    def test_poi_labels_are_unique_seed_2(self):
        """FLASH-11: label_for appends ' II' by counting only the exact base name, so a 3rd POI reuses 'Name II'.

        Seed 2: poi09 and poi10 are both named 'Brenilton Gas Station II'. Affected seeds include 2, 3, 5,
        6, 10, 12 and 15.
        """
        w = world(2)
        seen, dups = {}, []
        for p in w["pois"]:
            if p["name"] in seen:
                dups.append((p["name"], seen[p["name"]], p["id"]))
            else:
                seen[p["name"]] = p["id"]
        self.assertEqual(dups, [])

    def test_build_street_places_the_city_barricades(self):
        """FLASH-08: wire barricade placement before navigation."""
        paths = [
            ROOT / "tools/unreal/build_street.py",
            ROOT / "tools/unreal.ps1",
            ROOT / "tools/P245_Lighting_WaveOne/S089/place.py",
        ]
        blob = "\n".join(p.read_text(encoding="utf-8", errors="replace") for p in paths if p.exists())
        self.assertIn("place_barricades", blob, "the -Build / -Night pipeline never invokes place_barricades.py")

    def test_barkhead_barricade_data_is_consistent(self):
        """Existing city.json barricades: deterministic, walk-connected, keep-outs hold."""
        import barricades as B  # noqa: E402

        js_path = ROOT / "models/city/city.json"
        if not js_path.exists():
            self.skipTest("models/city/city.json is not built in this checkout")
        js = json.loads(js_path.read_text(encoding="utf-8"))
        self.assertIn("barricades", js)
        bar = js["barricades"]
        self.assertEqual(B.validate_barricades(js, bar), [])
        self.assertTrue(B.walk_connected(js["surfaces"]["roads"], bar))
        counts = bar["counts"]
        self.assertEqual(sum(counts["clusters_by_kind"].values()), len(bar["clusters"]))
        self.assertEqual(sum(counts["items_by_kind"].values()), len(bar["items"]))


if __name__ == "__main__":
    unittest.main(verbosity=2)
