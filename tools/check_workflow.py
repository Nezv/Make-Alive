"""Tests of the chore scripts (S036): run_checks.py, wrapup.py, item.py, pics.py. Seconds, no Godot, no Blender.

    python tools/check_workflow.py        (also part of tools\\check.ps1 -Quick)

Everything happens in temporary folders; the project's own files are only read."""
import contextlib
import io
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import item  # noqa: E402
import pics  # noqa: E402
import run_checks  # noqa: E402
import wrapup  # noqa: E402

PROGRESS = """# T

## 1 · Area

### [~] 1.1 · Thing
> id: S001 | size: S
- [ ] 1.1.1 · first
- [ ] 1.1.2 · second

### [ ] 1.2 · Other
> id: S002 | size: S
- [ ] 1.2.1 · third
"""
VERIFY = """# Verify

## Checks

## Thing (S001)

- [ ] **s001-a** · A (S001) — look
  - see: a.png

## Other (S002)

- [ ] **s002-a** · B (S002) — look
  - see: b.png
"""


class Temp(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp(prefix="ma_workflow_"))
        self.addCleanup(shutil.rmtree, self.dir, ignore_errors=True)

    def quiet(self, fn, *args, **kw):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = fn(*args, **kw)
        return code, out.getvalue()


class RunChecks(Temp):
    def test_pass_is_one_line(self):
        text = "ok   a\n" * 50 + "RESULT PASS (combat)\n"
        passed, out = run_checks.summarize("combat", text, 0, 12)
        self.assertTrue(passed)
        self.assertEqual(out, ["PASS combat  50 ok  12 s"])

    def test_failure_shows_fail_and_script_error_lines_only(self):
        text = "ok   a\nFAIL the thing broke\nSCRIPT ERROR: boom\n   at: x.gd:3\nok   b\nRESULT FAIL (1)\n"
        passed, out = run_checks.summarize("combat", text, 1)
        self.assertFalse(passed)
        self.assertIn("  FAIL the thing broke", out)
        self.assertIn("     at: x.gd:3", out)
        self.assertNotIn("  ok   a", out)

    def test_no_result_line_is_a_failure_with_the_tail(self):
        passed, out = run_checks.summarize("walk", "something\ncrashed\n", 0)
        self.assertFalse(passed)
        self.assertIn("  crashed", out)

    def test_utf16_log(self):
        self.assertIn("RESULT PASS", run_checks.decode("RESULT PASS\r\n".encode("utf-16")))

    def test_run_keeps_the_log_and_last_reads_it(self):
        cmd = [sys.executable, "-c", "print('ok   x'); print('RESULT PASS')"]
        passed, _ = run_checks.run("menu", self.dir, cmd)
        self.assertTrue(passed)
        self.assertTrue(run_checks.last("menu", self.dir)[0])
        self.assertEqual(run_checks.last("menu", self.dir, "ok")[1], ["ok   x"])

    def test_command_uses_the_turn_script_from_a_worktree(self):
        root = self.dir / ".worktrees" / "w"
        root.mkdir(parents=True)
        self.assertIn("-Filter", run_checks.command("combat", root))
        (self.dir / ".worktrees" / "test-turn.ps1").write_text("")
        cmd = run_checks.command("combat", root)
        self.assertTrue(any(c.endswith("test-turn.ps1") for c in cmd))
        self.assertEqual(cmd[-3:], ["combat", "-Dir", str(root)])


class Wrapup(Temp):
    def setUp(self):
        super().setUp()
        self.git("init", "-q", "-b", "work")
        self.git("config", "user.name", "t")
        self.git("config", "user.email", "t@localhost")
        self.git("config", "core.autocrlf", "false")
        (self.dir / "a.gd").write_bytes(b"one\ntwo\n")
        (self.dir / "p.png.import").write_bytes(b"as committed\n")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "start")

    def git(self, *args):
        return subprocess.run(["git", "-C", str(self.dir), *args], check=True, capture_output=True).stdout

    def test_restores_imports_leaves_strays_and_commits(self):
        (self.dir / "a.gd").write_bytes(b"one\nthree\n")
        (self.dir / "p.png.import").write_bytes(b"rewritten by a run\n")
        (self.dir / "stray.png.import").write_bytes(b"x\n")
        code, out = self.quiet(wrapup.main, ["-m", "change a"], root=self.dir)
        self.assertEqual(code, 0, out)
        self.assertEqual((self.dir / "p.png.import").read_bytes(), b"as committed\n")
        self.assertEqual(self.git("show", "--name-only", "--format=", "HEAD").split(), [b"a.gd"])
        self.assertTrue((self.dir / "stray.png.import").exists())

    def test_no_commit_on_main_without_saying_so(self):
        self.git("branch", "-m", "main")
        (self.dir / "a.gd").write_bytes(b"changed\n")
        code, out = self.quiet(wrapup.main, ["-m", "x"], root=self.dir)
        self.assertEqual(code, 1)
        self.assertIn("not committed", out)

    def test_stray_import_with_its_asset_is_kept(self):
        entries = [("??", "n.png"), ("??", "n.png.import"), ("??", "o.png.import")]
        self.assertEqual(wrapup.stray_imports(entries), ["o.png.import"])


class Item(Temp):
    def setUp(self):
        super().setUp()
        for name, text in (("PROGRESS.md", PROGRESS), ("VERIFY.md", VERIFY)):
            (self.dir / name).write_bytes(text.replace("\n", "\r\n").encode("utf-8"))
        (self.dir / "FIXES.md").write_bytes(b"# F\n\n## [~] F001 \xc2\xb7 Fix\n> fixes: S001\n- Wrong: x\n")

    def only_crlf(self, name):
        data = (self.dir / name).read_bytes()
        self.assertEqual(data.count(b"\n"), data.count(b"\r\n"))
        return data.decode("utf-8")

    def test_show_is_the_item_and_its_checks_only(self):
        out = "\n".join(item.show(self.dir, "S001"))
        self.assertIn("1.1.2 · second", out)
        self.assertNotIn("third", out)
        self.assertIn("s001-a", out)
        self.assertNotIn("s002-a", out)
        self.assertIn("Wrong: x", "\n".join(item.show(self.dir, "F001")))

    def test_tick_and_state_keep_line_ends(self):
        item.tick(self.dir, ["1.1.1"])
        item.state(self.dir, "S001", "done")
        text = self.only_crlf("PROGRESS.md")
        self.assertIn("- [x] 1.1.1 · first", text)
        self.assertIn("- [ ] 1.1.2 · second", text)
        self.assertIn("### [x] 1.1 · Thing", text)
        with self.assertRaises(SystemExit):
            item.tick(self.dir, ["9.9.9"])

    def test_check_goes_into_its_section_or_a_new_one(self):
        item.add_check(self.dir, "S001", "s001-b", "C", "judge", see="c.png", section="Thing")
        item.add_check(self.dir, "S002", "s002-b", "D", "judge", make="run it")
        text = self.only_crlf("VERIFY.md")
        self.assertLess(text.index("s001-b"), text.index("## Other (S002)"))
        self.assertIn("## D (S002)", text)
        with self.assertRaises(SystemExit):
            item.add_check(self.dir, "S001", "s001-b", "C", "again", see="c.png")
        with self.assertRaises(SystemExit):
            item.add_check(self.dir, "S001", "s001-c", "C", "no path")


class Pics(Temp):
    def picture(self, name, colour, size=(400, 200)):
        path = str(self.dir / name)
        pics.Image.new("RGB", size, colour).save(path)
        return path

    def test_sheet_stays_inside_the_width(self):
        paths = [self.picture("%d.png" % i, (i * 40, 0, 0), (1920, 1080)) for i in range(5)]
        out = str(self.dir / "sheet.png")
        pics.sheet(out, pics.expand([str(self.dir / "[0-4].png")]), width=900)
        with pics.Image.open(out) as im:
            self.assertLessEqual(im.width, 900)
            self.assertGreater(im.height, 200)
        self.assertEqual(len(paths), 5)

    def test_crop_diff_and_stats(self):
        a = self.picture("a.png", (0, 0, 0))
        im = pics.load(a)
        im.paste((255, 255, 255), (10, 20, 50, 70))
        b = str(self.dir / "b.png")
        im.save(b)
        self.assertIn("inside x=10 y=20 w=40 h=50", pics.diff(a, b, str(self.dir / "d.png")))
        self.assertIn("changed 0.00%", pics.diff(a, a))
        self.assertIn("80x100", pics.crop_to(b, str(self.dir / "c.png"), "10,20,40,50", 2))
        self.assertIn("near-black 100.0%", pics.stats(a))


if __name__ == "__main__":
    unittest.main(verbosity=1)
