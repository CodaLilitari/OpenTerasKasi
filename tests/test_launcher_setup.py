"""Offline launcher tests with synthetic sectors and stand-ins for native processes."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

from test_launcher_disc import ROOT, make_disc

sys.path.insert(0, str(ROOT / "tools"))
import build_headless  # noqa: E402
import setup_game as setup  # noqa: E402

psxruns = build_headless.runner_tools()


class WindowsSetup(unittest.TestCase):
    """The setup of the Windows package. LinuxSetup below runs the same tests on the other one's."""
    HOST = {"WINDOWS": True, "SDL": "SDL3.dll"}
    DATA = "LOCALAPPDATA"

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.app = Path(temp.name) / "app"
        self.source, self.manifest = make_disc(Path(temp.name) / "disc")
        self.home = Path(temp.name) / "Joué local" / setup.PROJECT / "us"
        self.game = self.home / "game"
        engine = self.app / "engine"
        engine.mkdir(parents=True)
        (engine / self.HOST["SDL"]).write_bytes(b"test library")
        (engine / ("motk-native.exe" if self.HOST["SDL"].lower().endswith(".dll") else "motk-native")).write_bytes(b"native C")
        (self.app / "data").mkdir()
        (self.app / "data/disc-us.json").write_text(json.dumps(self.manifest))
        (self.app / "version.txt").write_text("1")
        self.built = []
        for patch in (
            mock.patch.dict(os.environ, {self.DATA: str(self.home.parents[1])}),
            mock.patch.multiple(setup.psxhost, **self.HOST),
            mock.patch.multiple(setup, APP=self.app, ENGINE=engine, say=mock.Mock()),
            mock.patch.object(setup, "compile_target", self.compile_fixture),
            mock.patch.object(setup, "invoke", self.run_fixture),
        ):
            patch.start()
            self.addCleanup(patch.stop)

    def compile_fixture(self, target, disc, manifest, *, output=None):
        self.built.append(target)
        self.assertEqual(disc.name, setup.DISC)
        self.assertTrue((disc.parent / setup.executable(manifest, target)).is_file())
        destination = disc.parent if output is None else output
        (destination / setup.player(target)).write_bytes(target.encode("ascii"))

    def run_fixture(self, cmd, directory, env, stage, *, expected):
        self.assertTrue(all(str(arg).isascii() for arg in cmd[1:]))
        self.assertEqual(cmd[cmd.index("--disc") + 1], setup.DISC)
        self.assertEqual(env["SDL_VIDEO_DRIVER"], "dummy")
        self.assertNotIn("--mute", cmd)
        self.assertEqual((directory / cmd[cmd.index("--input") + 1]).read_bytes(), b"")
        report = directory / cmd[cmd.index("--report") + 1]
        self.assertFalse(report.exists())
        self.assertEqual(expected, 6)
        frames = cmd[cmd.index("--frames") + 1]
        report.write_text("stop: budget used up at 80010000\n"
                          f"virtual time: 999 cycles, {frames} frames\n"
                          "CD-ROM: 2 sectors read, 1 XA audio sectors played (direct disc)\n"
                          "MDEC: 1 macroblocks decoded\nSPU: 32 samples mixed, 0 voices keyed on\n")
        (directory / cmd[cmd.index("--frame") + 1]).write_bytes(b"P6\n1 1\n255\nabc")

    def install(self):
        self.assertEqual(setup.main(["--disc", str(self.source), "--setup-only"]), 0)
        self.assertTrue((self.game / "ready.json").is_file())

    def test_fresh_cache_update_and_save_preservation(self):
        self.assertEqual(setup.main([]), 10)
        originals = {p: p.read_bytes() for p in self.source.parent.iterdir()}
        self.install()
        self.assertEqual(setup.main(["--smoke-test"]), 0)
        self.assertEqual(self.built, list(setup.TARGETS))
        for name in ("save.mcd", "save2.mcd"):
            (self.home / name).write_bytes(b"saved")
        (self.game / "extra.txt").write_text("user")
        (self.app / "version.txt").write_text("2")
        self.assertEqual(setup.main(["--setup-only"]), 0)
        self.assertEqual(self.built, list(setup.TARGETS) * 2)
        self.assertTrue(setup.cached(self.game, self.manifest, "2"))
        for name in ("save.mcd", "save2.mcd"):
            self.assertEqual((self.home / name).read_bytes(), b"saved")
        self.assertEqual([p.read_text() for p in self.home.glob("preserved-*/game/extra.txt")], ["user"])
        self.assertEqual(originals, {p: p.read_bytes() for p in originals})

    def test_corruption_and_failed_setup(self):
        self.install()
        marker = (self.game / "ready.json").read_bytes()
        for name in (setup.MEDIA[-1], setup.player(setup.TARGETS[-1]), setup.native_player(), self.HOST["SDL"]):
            path = self.game / name
            original = path.read_bytes()
            path.write_bytes(bytes([original[0] ^ 1]) + original[1:])
            self.assertFalse(setup.cached(self.game, self.manifest, "1"), name)
            path.write_bytes(original)
        with mock.patch.object(setup, "invoke", side_effect=RuntimeError("failed probe")):
            with self.assertRaisesRegex(RuntimeError, "failed probe"):
                self.install()
        self.assertEqual((self.game / "ready.json").read_bytes(), marker)
        self.assertTrue(setup.cached(self.game, self.manifest, "1"))

    def test_too_little_space_stops_an_update_before_it_starts(self):
        self.install()
        marker = (self.game / "ready.json").read_bytes()
        disc = self.manifest["image"]["bytes"] + sum(track["bytes"] for track in self.manifest["audio"])
        for free, words in ((5_000_000, "Setup needs 34 MB of space on .* but only 5 MB are free"), (disc + setup.BUILD - 1, "Setup needs")):
            with mock.patch.object(setup.shutil, "disk_usage", return_value=mock.Mock(free=free)):
                with self.assertRaisesRegex(ValueError, words):
                    self.install()
        self.assertEqual((self.game / "ready.json").read_bytes(), marker)
        self.assertEqual([p.name for p in self.home.iterdir()], ["game"])
        self.assertEqual(self.built, list(setup.TARGETS))

    def test_recover_interrupted_update_and_check_pinned_movie(self):
        self.install()
        self.game.rename(self.home / "previous")
        expected = {"cycles": 999, "xa_played": 1, "samples_mixed": 32,
                    "frame_sha256": hashlib.sha256(b"P6\n1 1\n255\nabc").hexdigest()}
        case = {"name": setup.MOVIE, "frames": 8, "target": "top00", "expected": expected}
        runs = self.app / "data/runs-us.json"
        runs.write_text(json.dumps({"cases": [case]}))
        self.assertEqual(setup.main(["--verify-reference"]), 0)
        self.assertTrue(self.game.is_dir())
        expected["xa_played"] = 2
        runs.write_text(json.dumps({"cases": [case]}))
        with self.assertRaisesRegex(RuntimeError, "xa_played"):
            setup.main(["--verify-reference"])

    def test_offline_controls_and_online_isolation(self):
        classic = setup.controls(setup.parse_args([]))
        self.assertIn("--stick-dpad", classic)
        self.assertIn("../save.mcd", classic)
        self.assertNotIn("--p2", classic)
        self.assertIn("--p2", setup.controls(setup.parse_args(["--mode", "two"])))
        mixed = setup.controls(setup.parse_args(["--mode", "mixed", "--kb-layout", "wasd", "--no-stick-dpad"]))
        self.assertEqual(mixed[mixed.index("--gamepad-port") + 1], "2")
        self.assertIn("wasd", mixed)
        self.assertNotIn("--stick-dpad", mixed)
        relay = ["--relay", "example.invalid:7847", "--room", "123", "--relay-host", "--input-delay", "3"]
        online = setup.controls(setup.parse_args(relay))
        for arg in relay:
            self.assertIn(arg, online)
        self.assertNotIn("--card", online)
        with mock.patch("sys.stderr"), self.assertRaises(SystemExit):
            setup.parse_args(["--mode", "mixed", "--host", "7845"])

    def test_movies_are_left_out_only_offline(self):
        self.install()
        with mock.patch.object(subprocess, "run", return_value=subprocess.CompletedProcess([], 0)) as run:
            for words, left_out in (([], False), (["--skip-movies"], True), (["--skip-movies", "--native"], True),
                                    (["--skip-movies", "--host", "1999"], False), (["--skip-movies", "--join", "192.0.2.1"], False),
                                    (["--skip-movies", "--relay", "example.invalid", "--room", "36"], False)):
                with self.subTest(words):
                    self.assertEqual(setup.main(words), 0)
                    self.assertEqual("movies=off" in run.call_args.args[0], left_out)

    def test_the_pinned_movie_on_native_c(self):
        self.assertEqual(setup.main(["--disc", str(self.source), "--native", "--setup-only"]), 0)
        expected = {"cycles": 999, "frame_sha256": hashlib.sha256(b"P6\n1 1\n255\nabc").hexdigest()}
        pins = self.app / "data/native-runs-us.json"
        pins.write_text(json.dumps({"cases": [{"name": setup.MOVIE, "frames": 8, "expected": expected}]}))
        self.assertEqual(setup.main(["--native", "--verify-reference"]), 0)
        self.assertEqual(self.built, [])
        expected["cycles"] = 1
        pins.write_text(json.dumps({"cases": [{"name": setup.MOVIE, "frames": 8, "expected": expected}]}))
        with self.assertRaisesRegex(RuntimeError, "cycles was 999, expected 1"):
            setup.main(["--native", "--verify-reference"])

    def test_picture_options(self):
        """Every choice has a player option of its own, and online play keeps them."""
        def chosen(*words):
            return setup.picture.player_options(setup.parse_args([*words]))
        usual = chosen()
        self.assertEqual(usual, ["--title", "OpenTerasKasi", "--renderer", "auto", "--aspect", "4:3", "--res-scale", "4",
                                 "--option", "smooth=1", "--option", "hud=new"])
        self.assertEqual(chosen("--widescreen"), [*usual[:5], "16:9-wide", *usual[6:]])
        self.assertEqual(chosen("--res-scale", "1", "--plain-3d"), [*usual[:7], "1"])
        self.assertEqual(chosen("--smooth-textures", "--fullscreen"), [*usual, "--texture-filter", "linear", "--fullscreen"])
        self.assertEqual(chosen("--display", "original"), usual[:-2])
        self.assertEqual(chosen("--display", "aurebesh"), [*usual[:-1], "hud=aurebesh"])
        self.assertEqual(chosen("--res-scale", "1", "--plain-3d", "--display", "basic"), [*usual[:7], "1", "--option", "hud=basic"])
        self.assertIn("16:9-wide", chosen("--join", "192.0.2.1", "--widescreen"))
        # The MCP adapter's graphics check shows the same, and at 1x the console's own picture.
        self.assertEqual(setup.picture_options(4, False), usual)
        self.assertEqual(setup.picture_options(8, True), chosen("--widescreen", "--res-scale", "8"))
        self.assertEqual(setup.picture_options(1, False), chosen("--res-scale", "1", "--plain-3d"))
        with mock.patch("sys.stderr"), self.assertRaises(SystemExit):
            setup.parse_args(["--res-scale", "3"])

    def jedi_knight(self, key="jkdf2"):
        """A folder with as much of the game as setup looks for."""
        folder = self.app.parent / f"Games é/{key}"
        (folder / "Resource").mkdir(parents=True, exist_ok=True)
        (folder / "Resource" / setup.roster_setup.GAMES[key].archive.upper()).write_bytes(b"")
        return folder

    def build_roster(self, *words, texture=b"new", version=setup.roster_setup.VERSION):
        """Setup with an importer that makes one fighter."""
        def run(disc, roster, games, say):
            self.assertEqual(disc, self.game / setup.DISC)
            self.games = games
            (roster / "textures").mkdir(parents=True)
            (roster / "textures/one.png").write_bytes(texture)
            (roster / "roster.tsv").write_text("# OTK-ROSTER v1")
            (roster / "manifest.json").write_text(json.dumps(dict(version=version, fighter_count=1, arenas=[{}], games={})))
        with mock.patch.object(setup.roster_setup, "build", run), mock.patch.object(setup.roster_setup, "places", return_value=[]):
            return setup.main(["--build-roster", *map(str, words)])

    def said(self):
        return setup.say.call_args.args[0]

    def test_a_roster_is_built_beside_the_game_and_again(self):
        jkdf2, mots, roster = self.jedi_knight(), self.jedi_knight("mots"), self.home / "roster"
        self.assertEqual(self.build_roster("--jkdf2", jkdf2), 10)             # there is no game to build it for
        self.install()
        built = list(self.built)
        self.assertEqual(self.build_roster("--jkdf2", jkdf2, "--mots", mots / "Resource/JKMRES.GOO"), 0)
        self.assertEqual(self.games, {"jkdf2": jkdf2, "mots": mots / "Resource"})
        self.assertEqual(self.said(), "1 fighter and 1 arena are ready.")
        self.assertEqual(sorted(p.name for p in self.home.iterdir()), ["game", "roster"])
        self.assertEqual(self.built, built)                                  # nothing of the game is compiled again
        # What was built before goes, and what the player has changed in it stays.
        self.assertEqual(self.build_roster("--jkdf2", jkdf2), 0)
        self.assertEqual(sorted(p.name for p in self.home.iterdir()), ["game", "roster"])
        (roster / "textures/one.png").write_bytes(b"his own")
        self.assertEqual(self.build_roster("--mots", mots, texture=b"newer"), 0)
        self.assertEqual((roster / "textures/one.png").read_bytes(), b"newer")
        self.assertEqual([p.read_bytes() for p in self.home.glob("preserved-*/roster/textures/one.png")], [b"his own"])
        self.assertEqual(len(list(self.home.glob("preserved-*/roster/*"))), 1)
        # A disc and a roster in one go.
        self.assertEqual(self.build_roster("--disc", self.source, "--mots", mots), 0)
        self.assertEqual(len(self.built), 2 * len(built))

    def test_shadows_alone_or_beside_jedi_knight(self):
        self.install()
        game = self.home.parent / "Shadows PC"
        folder = game / "sDaTa"
        folder.mkdir(parents=True)
        (folder / "Shadows.exe").write_bytes(b"")
        with mock.patch.object(setup.shutil, "disk_usage", return_value=mock.Mock(free=28_000_000)):
            self.assertEqual(self.build_roster("--sote", game), 0)
        self.assertEqual(self.games, {"sote": game})
        untouched = (self.home / "roster/ready.json").read_bytes()
        with self.assertRaisesRegex(ValueError, "SDATA"):
            self.build_roster("--sote", game / "wrong.iso")
        self.assertEqual((self.home / "roster/ready.json").read_bytes(), untouched)
        jk, mots = self.jedi_knight(), self.jedi_knight("mots")
        self.assertEqual(self.build_roster("--sote", folder, "--jkdf2", jk, "--mots", mots), 0)
        self.assertEqual(self.games, {"jkdf2": jk, "mots": mots, "sote": folder})
        with self.assertRaises(SystemExit):
            setup.parse_args(["--sote", str(game)])

    def test_a_roster_that_fails_leaves_the_one_there_is(self):
        self.install()
        jkdf2, roster = self.jedi_knight(), self.home / "roster"
        self.assertEqual(self.build_roster("--jkdf2", jkdf2), 0)
        with self.assertRaisesRegex(ValueError, "No JKMRES.GOO there. Choose the folder where Mysteries .*, not .*jkdf2"):
            self.build_roster("--mots", jkdf2)
        with self.assertRaisesRegex(ValueError, "Choose Jedi Knight, Mysteries of the Sith or Shadows"):
            self.build_roster()
        with mock.patch.object(setup.shutil, "disk_usage", return_value=mock.Mock(free=9_000_000)):
            with self.assertRaisesRegex(ValueError, "The fighters need 130 MB of space on .* but only 9 MB are free"):
                self.build_roster("--jkdf2", jkdf2)
        with mock.patch.object(setup, "move", side_effect=[None, OSError("no")]), self.assertRaises(OSError):
            self.build_roster("--jkdf2", jkdf2, texture=b"newer")
        self.assertEqual((roster / "textures/one.png").read_bytes(), b"new")
        self.assertEqual(sorted(p.name for p in self.home.iterdir()), ["game", "roster"])
        # Switched off between the two moves: the old one is back, and then replaced.
        roster.rename(self.home / "previous-roster")
        self.assertEqual(self.build_roster("--jkdf2", jkdf2, texture=b"newer"), 0)
        self.assertEqual((roster / "textures/one.png").read_bytes(), b"newer")
        self.assertEqual(sorted(p.name for p in self.home.iterdir()), ["game", "roster"])

    def test_what_the_page_gets_to_know(self):
        def state():
            with mock.patch.object(setup.roster_setup, "places", return_value=[self.jedi_knight()]):
                self.assertEqual(setup.main(["--roster-state"]), 0)
            return [call.args[0] for call in setup.say.call_args_list[-4:]]
        self.assertEqual(state(), [f"jkdf2={self.jedi_knight()}", "mots=", "sote=",
                                   "roster=Nothing is built yet. It takes a few minutes and up to 150 MB of space."])
        self.install()
        self.build_roster("--jkdf2", self.jedi_knight(), version=0)
        self.assertEqual(state()[3], "roster=1 fighter and 1 arena are ready. Rebuild for the latest moves and fixes.")

    def test_play_with_the_roster(self):
        self.install()
        with self.assertRaisesRegex(ValueError, "not built yet"):
            setup.main(["--roster"])
        self.build_roster("--jkdf2", self.jedi_knight())
        with mock.patch.object(subprocess, "run", return_value=subprocess.CompletedProcess([], 0)) as run:
            self.assertEqual(setup.main(["--roster"]), 0)
            self.assertEqual(run.call_args.args[0][-4:], ["--option", "roster=../roster", "--texture-pack", "../roster/textures"])
            self.assertEqual(setup.main([]), 0)
            self.assertNotIn("--texture-pack", run.call_args.args[0])
        for words in (["--roster", "--join", "192.0.2.1"], ["--jkdf2", "somewhere"]):
            with mock.patch("sys.stderr"), self.assertRaises(SystemExit):
                setup.parse_args(words)

    def test_both_engines_share_disc_and_imports(self):
        self.install()
        self.build_roster("--jkdf2", self.jedi_knight())
        regular = self.game / setup.player(setup.TARGETS[0])
        native = self.game / setup.native_player()
        self.assertEqual(native.read_bytes(), b"native C")
        self.built.clear()
        with mock.patch.object(subprocess, "run", return_value=subprocess.CompletedProcess([], 0)) as run:
            self.assertEqual(setup.main(["--native", "--roster"]), 0)
            self.assertEqual(run.call_args.args[0][0], native)
            self.assertIn("roster=../roster", run.call_args.args[0])
            self.assertEqual(run.call_args.kwargs["cwd"], self.game)
            self.assertEqual(setup.main([]), 0)
            self.assertEqual(run.call_args.args[0][0], regular)
        self.assertEqual(self.built, [])
        for flags in (["--host", "1999"], ["--join", "192.0.2.1"], ["--relay", "example.invalid", "--room", "36"]):
            with self.subTest(connection=flags[0]), mock.patch.object(subprocess, "run") as start:
                start.return_value.returncode = 0
                self.assertEqual(setup.main(["--native", *flags]), 0)
                command = start.call_args.args[0]
                self.assertEqual(command[0], native)
                self.assertIn(flags[0], command)
                self.assertNotIn("--card", command)
                self.assertNotIn("roster=../roster", command)
            with mock.patch("sys.stderr"), self.assertRaises(SystemExit):
                setup.parse_args(["--native", "--roster", *flags])

    def test_mcp_can_play_a_verified_native_only_install_without_touching_classic_or_saves(self):
        self.assertEqual(setup.main(["--disc", str(self.source), "--native", "--setup-only"]), 0)
        private = self.home / "local-agent-test"
        private.mkdir()
        native, classic = {"target": "motk-native"}, {"target": setup.TARGETS[0]}

        def launch(entry):
            return setup.agent_command(self.home, entry, "1", private)

        cmd = launch(native)
        self.assertEqual(cmd[:4], [self.game / setup.native_player(), "../game/SLUS_005.62", "--disc", "../game/disc.cue"])
        self.assertEqual(cmd[-1], "--agent")
        self.assertNotIn("--card", cmd)
        self.assertNotIn("--card2", cmd)
        with self.assertRaisesRegex(RuntimeError, "native preset"):
            launch(classic)
        with self.assertRaisesRegex(ValueError, "Unknown player"):
            launch({"target": "other"})
        with self.assertRaisesRegex(ValueError, "Fighters"):
            launch(dict(native, roster=True))
        self.assertEqual(self.build_roster("--jkdf2", self.jedi_knight()), 0)
        self.assertEqual(launch(dict(native, roster=True))[-3:], ["--option", "roster=../roster", "--agent"])
        self.assertFalse(self.built)
        self.assertEqual(setup.main(["--setup-only"]), 0)
        self.assertEqual(launch(classic)[0], self.game / setup.player(setup.TARGETS[0]))
        (self.game / setup.native_player()).write_bytes(b"changed")
        with self.assertRaisesRegex(RuntimeError, "Set up"):
            launch(native)

    def test_first_use_can_be_native_only_and_later_add_classic(self):
        with mock.patch.object(setup, "compile_target", side_effect=AssertionError("translated")):
            self.assertEqual(setup.main(["--disc", str(self.source), "--port", "--setup-only"]), 0)
            self.assertEqual(setup.main(["--port", "--smoke-test"]), 0)
        name = setup.player(setup.TARGETS[0])
        self.assertFalse((self.game / name).exists())
        self.assertEqual((self.game / setup.native_player()).read_bytes(), b"native C")
        save = self.home / "save.mcd"
        save.write_bytes(b"keep")
        marker = self.game / "ready.json"
        record = marker.read_bytes()
        for stage in ("compile_target", "check_player"):
            with mock.patch.object(setup, stage, side_effect=RuntimeError("failed")):
                with self.assertRaisesRegex(RuntimeError, "failed"):
                    setup.main(["--setup-only"])
            self.assertFalse((self.game / name).exists())
            self.assertEqual(marker.read_bytes(), record)
            self.assertEqual(save.read_bytes(), b"keep")
        self.built.clear()
        with mock.patch.object(setup, "install", side_effect=AssertionError("copied twice")):
            self.assertEqual(setup.main(["--setup-only"]), 0)
            self.assertEqual(setup.main(["--smoke-test"]), 0)
            self.assertEqual(setup.main(["--port", "--setup-only"]), 0)
        self.assertEqual(self.built, list(setup.TARGETS))
        self.assertEqual(save.read_bytes(), b"keep")
        self.assertTrue((self.game / name).is_file())
        self.assertFalse(json.loads(marker.read_text())["native_only"])

    def test_a_virus_scanner_delays_a_move(self):
        folder, place = self.home / "one", self.home / "two"
        folder.mkdir(parents=True)
        real, tries = Path.rename, []

        def rename(path, target):
            tries.append(path)
            if len(tries) < 3:
                raise PermissionError("in use")
            return real(path, target)
        with mock.patch.object(Path, "rename", rename), mock.patch.object(setup.time, "sleep"):
            setup.move(folder, place)
        self.assertTrue(place.is_dir() and not folder.exists())

    def test_live_player_uses_cue_and_both_cards(self):
        self.install()
        with mock.patch.object(subprocess, "run", return_value=subprocess.CompletedProcess([], 0)) as run:
            self.assertEqual(setup.main(["--mode", "two"]), 0)
        cmd = run.call_args.args[0]
        self.assertEqual(run.call_args.kwargs["cwd"], self.game)
        self.assertEqual(cmd[1], "SLUS_005.62")
        self.assertEqual(cmd[cmd.index("--disc") + 1], "disc.cue")
        self.assertIn("../save.mcd", cmd)
        self.assertIn("../save2.mcd", cmd)
        self.assertIn("--p2", cmd)
        self.assertNotIn("--mute", cmd)


class LinuxSetup(WindowsSetup):
    HOST = {"WINDOWS": False, "SDL": "libSDL3.so.0"}
    DATA = "XDG_DATA_HOME"

    def test_the_programs_have_no_suffix(self):
        self.install()
        self.assertTrue({setup.player(target) for target in setup.TARGETS} <= {p.name for p in self.game.iterdir()})
        self.assertFalse([p.name for p in self.game.iterdir() if p.suffix in (".exe", ".dll")])


if __name__ == "__main__":
    unittest.main()
