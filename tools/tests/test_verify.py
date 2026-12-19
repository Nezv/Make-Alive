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
            self.assertIn(f"-UserDir={Path(folder).resolve() / 'profile'}", cmd)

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
