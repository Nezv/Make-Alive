import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from tools import verify


class VerifyTests(unittest.TestCase):
    def test_default_launch_waits_without_stopping_editor(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(verify.subprocess, "Popen") as launch:
            args = SimpleNamespace(packaged=False, out=folder, show=False, city_seed=None,
                                   group_seed=None, world=False)
            launch.return_value.poll.return_value = 1
            launch.return_value.returncode = 1
            self.assertEqual(verify.play(args), 1)
            cmd = launch.call_args.args[0]
            for flag in ("--wait-only", "--ue", "-game", "-unattended", "-RenderOffScreen", "-CrashForUAT"):
                self.assertIn(flag, cmd)
            self.assertNotIn("-windowed", cmd)
            self.assertIn("-NoSound", cmd)
            self.assertIn(f"-UserDir={Path(folder).resolve() / 'profile'}", cmd)

    def test_combat_requires_playback_and_death_in_staged_game(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(verify.subprocess, "Popen") as launch:
            exe = Path(folder) / "MakeAlive.exe"
            exe.touch()
            launch.return_value.poll.return_value = 0
            launch.return_value.returncode = 0
            success = "MACOMBAT PASS spent=1 dead=1 shot_playing=1"
            cases = [
                (success + "\nVERIFY end: done", 0),
                (success, 1),
                (success.replace("playing=1", "playing=0") + "\nVERIFY end: done", 1),
                ("MACOMBAT FAIL spent=1 dead=0 shot_playing=1\nVERIFY end: done", 1),
                ("VERIFY end: done", 1),
                (success + "\nLogTemp: Error: test\nVERIFY end: done", 1),
            ]
            for index, (log, expected) in enumerate(cases):
                run = Path(folder) / f"run_{index}"

                def simulate(cmd, cwd):
                    for i in range(1, 7):
                        (run / f"{i}_view.png").touch()
                    (run / "game.log").write_text(log)
                    return launch.return_value

                launch.side_effect = simulate
                args = SimpleNamespace(package_exe=exe, combat=True, out=run, show=False,
                                       city_seed=2611, group_seed=7, world=False)
                with patch.object(verify, "sheet"), patch("builtins.print"):
                    self.assertEqual(verify.play(args), expected)
                cmd = launch.call_args.args[0]
                self.assertIn(str(exe.resolve()), cmd)
                self.assertIn("-MACombatProbe", cmd)
                self.assertNotIn("-NoSound", cmd)

    def test_combat_fps_skips_first_second_per_view(self):
        def view(name):
            return (f"VERIFY view {name}:\n"
                    "MAFRAME wall=1000 game=0 render=0 gpu=0\n"
                    "MAFRAME wall=10 game=6 render=8 gpu=9\n"
                    "MAFRAME wall=30 game=8 render=10 gpu=11\n"
                    "VERIFY shot saved\n")

        with patch("builtins.print") as output:
            verify.print_combat(view("street") + view("shop"))
        self.assertEqual(output.call_count, 2)
        for name in ("street", "shop"):
            output.assert_any_call(f"{name} 2 frames, 50.0 FPS, median ms game 7.0 render 9.0 GPU 10.0")

    def test_car_views_use_distinct_vehicles_and_city_axes(self):
        layout = {"buildings": [], "vehicles": [
            {"at": [i * 20, 3, 9], "dir": [0, 1], "model": model}
            for i, model in enumerate(["van", "van", "taxi", "sedan", "pickup"])]}
        views = verify.car_views(layout)
        self.assertEqual(len(views), 4)
        self.assertEqual(len({v["name"] for v in views}), 4)
        for view in views:
            self.assertEqual(view["look"][1:], [9, 3.95])
        self.assertEqual(verify.car_views({}), [])
