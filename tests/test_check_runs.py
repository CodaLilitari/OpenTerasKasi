"""Verify that the game still compares Red Book audio counts in addition to the WAV hash."""
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
import wave
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import check_runs  # noqa: E402


class WorkFolders(unittest.TestCase):
    def test_external_default_and_explicit_location(self):
        with tempfile.TemporaryDirectory() as root:
            checkout = Path(root).resolve() / "OpenTerasKasi"
            module = check_runs.build_headless
            with patch.object(module.platform, "system", return_value="Windows"):
                self.assertEqual(module.work_folder(checkout, None), checkout.parent / "OpenTerasKasi-work/windows")
            with patch.object(module.platform, "system", return_value="Linux"):
                self.assertEqual(module.work_folder(checkout, ""), checkout.parent / "OpenTerasKasi-work/linux")
            other = checkout.parent / "somewhere else"
            self.assertEqual(module.work_folder(checkout, str(other)), other)


class AudioCheck(unittest.TestCase):
    def test_standalone_uses_its_own_build_and_pins(self):
        args = ["--exe", "test.exe", "--disc", "test.cue", "--native", "--case", "fight-2200"]
        def inspect(path, manifest, runs, out, **kwargs):
            self.assertEqual(path.name, "native-runs-us.json")
            case, cmd = runs[0]
            self.assertEqual(case["input"], "runs/arcade-fight.txt")
            self.assertEqual(out, check_runs.build_headless.build_paths(False, True)[1] / "check-runs")
            self.assertEqual(Path(cmd[cmd.index("--input") + 1]), ROOT / case["input"])
            self.assertFalse(kwargs["update"])
            return 0

        with (patch.object(subprocess, "run", return_value=subprocess.CompletedProcess(args, 0)) as build,
              patch.object(check_runs.psxruns, "check_cases", side_effect=inspect)):
            self.assertEqual(check_runs.main(args), 0)
            self.assertIn("--native", build.call_args.args[0])

    def test_port_uses_a_separate_player_and_cannot_update_references(self):
        args = ["--exe", "test.exe", "--disc", "test.cue", "--port", "--case", "fight-2200"]
        with (patch.object(subprocess, "run", return_value=subprocess.CompletedProcess(args, 0)) as build,
              patch.object(check_runs.psxruns, "check_cases", return_value=0) as cases,
              redirect_stderr(io.StringIO())):
            self.assertEqual(check_runs.main(args), 0)
            self.assertIn("--port", build.call_args.args[0])
            _, out = check_runs.build_headless.build_paths(True)
            self.assertEqual(Path(cases.call_args.args[2][0][1][0]).parent, out)
            self.assertEqual(cases.call_args.args[3], out / "check-runs")
            with self.assertRaises(SystemExit):
                check_runs.main(args + ["--update"])
            build.assert_called_once()


    def test_cdda_sector_mismatch_fails_fight(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "data").mkdir()
            (root / "data/disc-us.json").write_bytes((ROOT / "data/disc-us.json").read_bytes())
            manifest = root / "data/runs-us.json"
            manifest.write_bytes(check_runs.MANIFEST.read_bytes())
            args = ["--exe", "test.exe", "--disc", "test.cue", "--case", "fight-2200"]

            def runner(command, **kwargs):
                if command[0] == sys.executable:
                    return subprocess.CompletedProcess(command, 0)
                self.assertIn("test.cue", command)
                report = Path(command[command.index("--report") + 1])
                report.write_text("stop: budget used up at 80010000\nvirtual time: 5000 cycles, 2200 frames\n"
                                  "CD-ROM: 1 sectors read, 0 XA audio sectors played (direct disc), "
                                  f"{sectors} CD-DA sectors played\nMDEC: 0 macroblocks decoded\n"
                                  "SPU: 1 samples mixed, 0 voices keyed on\n")
                Path(command[command.index("--frame") + 1]).write_bytes(b"P6\n1 1\n255\nabc")
                with wave.open(command[command.index("--sound") + 1], "wb") as stream:
                    stream.setparams((2, 2, 44100, 0, "NONE", ""))
                    stream.writeframes(bytes(4))
                return subprocess.CompletedProcess(command, 6, "", "")

            with (patch.object(check_runs, "ROOT", root), patch.object(check_runs, "MANIFEST", manifest),
                  patch.object(check_runs.build_headless, "WORK", root),
                  patch.object(subprocess, "run", side_effect=runner), redirect_stdout(io.StringIO()) as log):
                sectors = 1552
                self.assertEqual(check_runs.main(args + ["--update"]), 0)
                self.assertEqual(check_runs.main(args), 0)
                recorded = {case["name"]: case["expected"] for case in json.loads(manifest.read_bytes())["cases"]}
                self.assertEqual(recorded["fight-2200"]["cdda_played"], sectors)
                sectors -= 1
                self.assertEqual(check_runs.main(args), 1)
                self.assertIn("cdda_played", log.getvalue())


class Installed(unittest.TestCase):
    """--installed: the same cases, on the player that the launcher built."""

    def setUp(self):
        sys.path.insert(0, str(ROOT / "launcher"))
        import setup_game
        self.setup = setup_game
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.addCleanup(os.chdir, os.getcwd())
        self.home = Path(folder.name)
        for change in (patch.object(setup_game, "home", lambda: self.home), patch.dict(os.environ),
                       patch("sys.stdout", io.StringIO())):
            change.start()
            self.addCleanup(change.stop)

    def test_native_setup_replays_the_installed_player_without_building_classic(self):
        game = self.home / "game"
        game.mkdir()
        (game / "ready.json").write_text('{"native_only": true}')
        with self.assertRaisesRegex(SystemExit, "Classic is missing"):
            check_runs.main(["--installed"])
        with self.assertRaisesRegex(SystemExit, "Native C is missing"):
            check_runs.main(["--installed", "--native"])
        player = game / self.setup.native_player()
        player.touch()
        with patch.object(check_runs.psxruns, "check_cases", return_value=0) as check:
            self.assertEqual(check_runs.main(["--installed", "--native"]), 0)
        runs = {case["name"]: cmd for case, cmd in check.call_args.args[2]}
        recorded = json.loads(check_runs.NATIVE_MANIFEST.read_text(encoding="utf-8"))["cases"]
        self.assertEqual(list(runs), [case["name"] for case in recorded])
        self.assertTrue(all(Path(cmd[0]) == player for cmd in runs.values()))
        self.assertTrue(all("--input" in cmd for cmd in runs.values()))     # never the keyboard or a gamepad
        self.assertEqual([name for name, cmd in runs.items() if "movies=off" in cmd], ["no-movies-300"])

    def test_the_players_have_the_same_cases(self):
        """The one in C has some more."""
        both = [{case["name"]: (case["frames"], case.get("input"), case.get("card"))
                 for case in json.loads(path.read_text(encoding="utf-8"))["cases"]}
                for path in (check_runs.MANIFEST, check_runs.NATIVE_MANIFEST)]
        self.assertLessEqual(both[0].items(), both[1].items())

    def test_every_case_runs_in_the_installed_folder(self):
        (self.home / "game").mkdir()
        (self.home / "game/ready.json").write_text("{}")
        (self.home / "game" / self.setup.player(self.setup.TARGETS[0])).touch()
        with patch.object(check_runs.psxruns, "check_cases", return_value=0) as check:
            self.assertEqual(check_runs.main(["--installed"]), 0)
        manifest = json.loads(check_runs.MANIFEST.read_text(encoding="utf-8"))
        runs = check.call_args.args[2]
        self.assertEqual([case["name"] for case, _ in runs], [case["name"] for case in manifest["cases"]])
        self.assertEqual(Path.cwd().resolve(), (self.home / "game").resolve())
        self.assertEqual(os.environ["SDL_AUDIO_DRIVER"], "dummy")
        for (case, command), recorded in zip(runs, manifest["cases"]):
            with self.subTest(case["name"]):
                self.assertEqual(Path(command[0]).parent, self.home / "game")
                self.assertIn("--unthrottled", command)
                self.assertIn("--input", command)               # never the keyboard or a gamepad
                self.assertFalse(case["sound"])
                self.assertEqual(case["expected"], {k: v for k, v in recorded["expected"].items() if k != "sound_sha256"})
        self.assertFalse(check.call_args.kwargs["update"])

    def test_it_needs_an_installed_game_and_no_other_option(self):
        with self.assertRaisesRegex(SystemExit, "no installed game"):
            check_runs.main(["--installed"])
        for wrong in ([], ["--installed", "--update"], ["--installed", "--disc", "x"], ["--disc", "x"]):
            with self.subTest(wrong), redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as stop:
                check_runs.main(wrong)
            self.assertEqual(stop.exception.code, 2)
