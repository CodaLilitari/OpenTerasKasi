"""Clean-room repository checks for OpenTerasKasi metadata, screenshots, and GUI tools (no game data required)."""
from __future__ import annotations

import csv
import io
import json
import socket
import socketserver
import struct
import sys
import tempfile
import threading
import unittest
import urllib.request
import zipfile
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import build_play  # noqa: E402
import check_online  # noqa: E402
import gui  # noqa: E402
import lobby_server  # noqa: E402


class SetupMetadataTest(unittest.TestCase):
    def test_disc_json(self) -> None:
        disc = json.loads((ROOT / "data" / "disc-us.json").read_text(encoding="utf-8"))
        self.assertEqual(disc["serial"], "SLUS-00562")
        self.assertEqual(disc["image"]["tracks"], 17)
        self.assertEqual(disc["image"]["audio_tracks"], 16)
        self.assertEqual(len(disc["audio"]), 16)
        self.assertEqual(disc["boot"]["path"], "/SLUS_005.62")
        self.assertEqual(len(disc["boot"]["sha256"]), 64)
        self.assertEqual(disc["archive"]["path"], "/FILE.WFF")
        self.assertEqual(len(disc["archive"]["sha256"]), 64)

    def test_tables_and_config(self) -> None:
        with (ROOT / "data" / "disc-files-us.tsv").open(encoding="utf-8") as handle:
            files = list(csv.DictReader(handle, delimiter="\t"))
        self.assertEqual({f["path"] for f in files}, {"/FILE.WFF", "/MOVIE.STR", "/SLUS_005.62", "/SYSTEM.CNF"})
        with (ROOT / "data" / "library-boundary-us.tsv").open(encoding="utf-8") as handle:
            boundary = list(csv.DictReader(handle, delimiter="\t"))
        self.assertGreater(len(boundary), 100)
        cfg = json.loads((ROOT / "config" / "slus_00562.json").read_text(encoding="utf-8"))
        self.assertGreaterEqual(len(cfg["roots"]), 24)
        self.assertGreaterEqual(len(cfg["overrides"]), 60)
        self.assertEqual(len(cfg["overlay_roots"]), 18)
        with (ROOT / "data" / "overlays-us.tsv").open(encoding="utf-8") as handle:
            overlays = list(csv.DictReader(handle, delimiter="\t"))
        self.assertEqual(len(overlays), 18)
        runs = json.loads((ROOT / "data" / "runs-us.json").read_text(encoding="utf-8"))
        self.assertEqual(set(runs["disable_devices"]), {"sio0", "cdrom", "gpu", "mdec", "spu", "dma", "irq", "timers"})
        self.assertGreaterEqual(len(runs["cases"]), 4)
        for case in runs["cases"]:
            self.assertIn("expected", case)
            self.assertEqual(len(case["expected"]["frame_sha256"]), 64)

    def test_screenshots_documented(self) -> None:
        shot_dir = ROOT / "docs" / "screenshots"
        readme = (shot_dir / "README.md").read_text(encoding="utf-8")
        for name in (
            "fmv-lucasarts.png", "title-screen.png", "character-select.png",
            "arcade-fight-bespin.png", "online-versus.png",
        ):
            self.assertTrue((shot_dir / name).exists(), f"missing screenshot {name}")
            self.assertIn(name, readme)

    def test_gui_local_controllers_and_netplay(self) -> None:
        cfg = gui.default_config()
        def command():
            return gui.build_action_command("play", cfg, Path("test.bin"), Path("game.exe"))

        self.assertNotIn("--p2", command())
        self.assertIn("Right Ctrl", gui.WEB_HTML)
        self.assertIn("--native", command())
        cfg.update(use_port=False, roster_dir="local-pack")
        self.assertNotIn("--native", command())
        self.assertIn("--roster", command())
        cfg["use_port"] = True
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(gui, "CONFIG_FILE", Path(tmp) / "config.json"):
            self.assertTrue(gui.load_config()["use_port"])                  # what it begins with
            gui.save_config({"online_mode": "offline"})
            self.assertEqual(gui.load_config()["online_mode"], "offline")
            self.assertFalse(gui.load_config()["use_port"])                 # and what came before there was a choice
            for mode in ("local_2p", "local_pad2"):
                cfg["online_mode"] = mode
                gui.save_config(cfg)
                self.assertEqual(gui.load_config()["online_mode"], mode)
                self.assertIn(f'value="{mode}"', gui.WEB_HTML)
                cmd = command()
                self.assertIn("--p2", cmd)
                if mode == "local_pad2":
                    self.assertEqual(cmd[cmd.index("--gamepad-port") + 1], "2")
                else:
                    self.assertNotIn("--gamepad-port", cmd)
                self.assertFalse(gui.build_online_flags(cfg))

        for mode, flag in (("host_direct", "--host"), ("join_direct", "--join"),
                           ("host_relay", "--relay"), ("join_relay", "--relay")):
            cfg["online_mode"] = mode
            cmd = command()
            self.assertIn(flag, cmd)
            self.assertIn("--native", cmd)
            self.assertNotIn("--roster", cmd)
            self.assertNotIn("--p2", cmd)
            self.assertNotIn("--gamepad-port", cmd)

    def test_build_play_forwards_controller_settings(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "data").mkdir()
            (root / "data" / "disc-us.json").write_bytes((ROOT / "data" / "disc-us.json").read_bytes())
            (root / "runtime").mkdir()
            (root / "runtime" / "test.h").touch()
            exe = root / "test.exe"
            exe.touch()
            run = mock.Mock(return_value=0)
            with (mock.patch.object(build_play, "ROOT", root),
                  mock.patch.object(build_play.headless, "toolkit", return_value=root),
                  mock.patch.object(build_play.headless, "overlays", return_value=[]),
                  mock.patch.object(build_play.headless, "compile_one", return_value=None),
                  mock.patch.object(build_play.headless, "runner_tools", return_value=mock.Mock(run_guest=run)),
                  mock.patch.object(build_play, "find_sdl", return_value=([], [], None)),
                  mock.patch.object(build_play.subprocess, "run"),
                  mock.patch.object(build_play.sys, "stdout", new=io.StringIO())):
                def command(*flags):
                    args = ["--run", "--force", "--exe", str(exe), "--cc", "cc", "--jobs", "1", *flags]
                    self.assertEqual(build_play.main(args), 0)
                    return run.call_args.args[0]

                solo = command()
                self.assertIn("--stick-dpad", solo)
                self.assertEqual(solo[solo.index("--kb-layout") + 1], "classic")
                self.assertNotIn("--p2", solo)
                pair = command("--p2", "--gamepad-port", "2", "--kb-layout", "wasd")
                self.assertIn("--p2", pair)
                self.assertEqual(pair[pair.index("--gamepad-port") + 1], "2")
                self.assertEqual(pair[pair.index("--kb-layout") + 1], "wasd")
                online = command("--join", "localhost", "--p2")
                self.assertNotIn("--p2", online)
                self.assertIn("--stick-dpad", online)
                scripts = command("--input", "one.txt", "--input2", "two.txt", "--no-stick-dpad")
                self.assertNotIn("--stick-dpad", scripts)
                self.assertEqual(scripts[scripts.index("--input2") + 1], "two.txt")
                self.assertEqual(scripts[scripts.index("--input") + 1], "one.txt")
                self.assertIn("hud=new", solo)
                self.assertIn("hud=new", online)
                self.assertIn("hud=aurebesh", command("--display", "aurebesh"))
                for plain in (("--display", "original"), ("--res-scale", "1")):
                    self.assertNotIn("hud=", " ".join(command(*plain)))
                self.assertIn("hud=basic", command("--res-scale", "1", "--display", "basic"))

    def test_gui_disc_resolution_isolated_backups(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            dest = root / "disc"
            archive = root / "game.zip"
            with zipfile.ZipFile(archive, "w") as zf:
                zf.writestr("first.cue", 'FILE "disc.bin" BINARY\n')
                zf.writestr("disc.bin", b"first")
            first = gui.safe_unpack_zip(archive, dest, lambda _: None)
            self.assertEqual(first.name, "first.cue")
            with zipfile.ZipFile(archive, "w") as zf:
                zf.writestr("disc.bin", b"second")
            second = gui.safe_unpack_zip(archive, dest, lambda _: None)
            self.assertEqual(second.read_bytes(), b"second")
            self.assertEqual(first.with_name("disc.bin").read_bytes(), b"first")
            self.assertEqual(gui.safe_unpack_zip(archive, dest, lambda _: None), second)
            with zipfile.ZipFile(archive, "w") as zf:
                zf.writestr("notes.txt", b"no disc")
            with self.assertRaisesRegex(ValueError, "No .cue"):
                gui.safe_unpack_zip(archive, dest, lambda _: None)
            with zipfile.ZipFile(archive, "w") as zf:
                zf.writestr("disc.CUE", 'FILE "disc.bin" BINARY\n')
            cue = gui.safe_unpack_zip(archive, dest, lambda _: None)
            self.assertFalse(cue.with_name("disc.bin").exists())

    def test_gui_rejects_same_length_corrupt_overlays(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            overlays = work / "overlays"
            overlays.mkdir()
            with (ROOT / "data" / "overlays-us.tsv").open(encoding="utf-8") as handle:
                for row in csv.DictReader(handle, delimiter="\t"):
                    (overlays / f"{row['name']}.bin").write_bytes(bytes(int(row["bytes"])))
            with mock.patch.object(gui.headless, "find_cc", return_value=None), \
                    mock.patch.object(gui, "detect_sdl3", return_value=(False, "offline")):
                self.assertFalse(gui.inspect_status({"work_dir": tmp})["overlays_ok"])

    def test_gui_reports_toolkit_and_startup_failures(self) -> None:
        tasks = gui.TaskManager()
        with tempfile.TemporaryDirectory() as tmp:
            disc = Path(tmp) / "disc.bin"
            disc.touch()
            cfg = dict(gui.default_config(), work_dir=tmp, disc_path=str(disc))
            with mock.patch.object(gui.headless, "toolkit", side_effect=SystemExit("toolkit missing")):
                tasks._worker("extract", cfg)
            state = tasks.snapshot()
            self.assertEqual(state["last_rc"], 1)
            self.assertIn("toolkit missing", "\n".join(state["lines"]))
            with mock.patch.object(gui, "save_config", side_effect=PermissionError("read-only")):
                ok, message = tasks.start("extract", cfg)
            self.assertFalse(ok)
            self.assertIn("read-only", message)
            self.assertFalse(tasks.snapshot()["running"])

    def test_gui_cancel_during_extract_skips_launch(self) -> None:
        tasks = gui.TaskManager()
        with tempfile.TemporaryDirectory() as tmp:
            disc = Path(tmp) / "disc.bin"
            disc.touch()
            cfg = dict(gui.default_config(), work_dir=tmp, disc_path=str(disc))

            def cancel_extract(*args):
                tasks.cancel()
                return disc, Path(tmp) / "SLUS_005.62"

            with mock.patch.object(gui, "extract_assets", side_effect=cancel_extract), \
                    mock.patch.object(tasks, "_run_subprocess") as run, \
                    mock.patch.object(tasks, "_start_announcer") as announce:
                tasks._worker("play", cfg)
            run.assert_not_called()
            announce.assert_not_called()
            self.assertEqual(tasks.snapshot()["last_rc"], 130)

    def test_gui_log_cursor_survives_history_limit(self) -> None:
        tasks = gui.TaskManager()
        for i in range(2500):
            tasks.log(str(i))
        cursor = tasks.snapshot()["total"]
        tasks.log("final status")
        self.assertEqual(tasks.snapshot(cursor)["lines"], ["final status"])

    def test_gui_work_dir_guard_and_disc_resolution(self) -> None:
        with self.assertRaises(ValueError):
            gui.validate_work_dir(ROOT / "extracted")
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            self.assertEqual(gui.validate_work_dir(t), t.resolve())
            (t / "game (Track 01).bin").write_bytes(b"")
            (t / "game.cue").write_text('FILE "game (Track 01).bin" BINARY\n', encoding="utf-8")
            self.assertEqual(gui.find_disc_in_dir(t).name, "game.cue")
            # Zip-slip guard
            bad_zip = t / "bad.zip"
            with zipfile.ZipFile(bad_zip, "w") as zf:
                zf.writestr("../escape.bin", b"nope")
            with self.assertRaises(ValueError):
                gui.safe_unpack_zip(bad_zip, t / "out", lambda _: None)
            # Clean zip unpack
            good_zip = t / "good.zip"
            with zipfile.ZipFile(good_zip, "w") as zf:
                zf.writestr("motk/disc.cue", 'FILE "disc.bin" BINARY\n')
                zf.writestr("motk/disc.bin", b"\x00" * 16)
            found = gui.safe_unpack_zip(good_zip, t / "out2", lambda _: None)
            self.assertEqual(found.name, "disc.cue")

    def test_gui_commands_and_web_api(self) -> None:
        cfg = gui.default_config()
        cmd = gui.build_action_command("play", cfg, Path("/tmp/game.cue"), Path("/tmp/SLUS_005.62"))
        self.assertIn("--disable-device", cmd)
        self.assertIn(gui.ALL_DEVICES, cmd)
        self.assertIn("--run", cmd)
        tasks = gui.TaskManager()
        httpd = socketserver.ThreadingTCPServer(("127.0.0.1", 0), gui.make_web_handler(tasks))
        port = httpd.server_address[1]
        th = threading.Thread(target=httpd.serve_forever, daemon=True)
        th.start()
        try:
            html = urllib.request.urlopen(f"http://127.0.0.1:{port}/").read().decode("utf-8")
            self.assertIn("OpenTerasKasi", html)
            browse = json.loads(urllib.request.urlopen(f"http://127.0.0.1:{port}/api/browse?mode=dir").read())
            self.assertIn("cwd", browse)
            logs = json.loads(urllib.request.urlopen(f"http://127.0.0.1:{port}/api/logs?since=0").read())
            self.assertFalse(logs["running"])
        finally:
            httpd.shutdown()
            httpd.server_close()

    def test_online_flags_lobby_server_and_relay(self) -> None:
        self.assertTrue((ROOT / "runs" / "online-p1.txt").exists())
        self.assertTrue((ROOT / "runs" / "online-p2.txt").exists())
        cfg = gui.default_config()
        self.assertEqual(gui.build_online_flags(cfg), [])
        cfg["online_mode"] = "host_direct"
        cfg["net_port"] = 7850
        cfg["input_delay"] = 3
        self.assertEqual(gui.build_online_flags(cfg), ["--host", "7850", "--input-delay", "3"])
        cfg["online_mode"] = "join_direct"
        cfg["net_host"] = "10.0.0.5:7850"
        self.assertEqual(gui.build_online_flags(cfg), ["--join", "10.0.0.5:7850"])
        cfg["online_mode"] = "host_relay"
        cfg["relay_server"] = "127.0.0.1:7847"
        cfg["room_code"] = 4321
        self.assertEqual(
            gui.build_online_flags(cfg),
            ["--relay", "127.0.0.1:7847", "--room", "4321", "--relay-host", "--input-delay", "3"],
        )
        cfg["online_mode"] = "join_relay"
        self.assertEqual(gui.build_online_flags(cfg), ["--relay", "127.0.0.1:7847", "--room", "4321"])

        srv = lobby_server.LobbyRelayServer("127.0.0.1", 0)
        stop = threading.Event()
        th = threading.Thread(target=lambda: [srv.poll_once(0.02) for _ in iter(lambda: stop.is_set(), True)], daemon=True)
        th.start()
        try:
            addr = ("127.0.0.1", srv.port)
            h_sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            g_sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            h_sock.settimeout(1.0)
            g_sock.settimeout(1.0)
            try:
                h_sock.sendto(lobby_server.pack_announce(1999, "Bespin Online", 7845, 1, 3, 1, 0, "SLUS-00562"), addr)
                h_sock.sendto(lobby_server.pack_announce(2000, "Other Game", 7845, 1, 3, 1, 0, "SLUS-00809"), addr)
                rooms = lobby_server.query_lobby_server(f"127.0.0.1:{srv.port}", game_id="SLUS-00562")
                self.assertEqual(len(rooms), 1)
                self.assertEqual(rooms[0]["room_name"], "Bespin Online")
                self.assertTrue(rooms[0]["relay_mode"])
                # Verify PXRL + PXNP packet forwarding
                h_sock.sendto(struct.pack("<4sIB3x", b"PXRL", 1999, 0), addr)
                g_sock.sendto(struct.pack("<4sIB3x", b"PXRL", 1999, 1), addr)
                h_sock.sendto(b"PXNPtestpayload", addr)
                got, _ = g_sock.recvfrom(64)
                self.assertEqual(got, b"PXNPtestpayload")
                h_sock.sendto(lobby_server.pack_remove(1999), addr)
                rooms_after = lobby_server.query_lobby_server(f"127.0.0.1:{srv.port}", game_id="SLUS-00562")
                self.assertEqual(rooms_after, [])
            finally:
                h_sock.close()
                g_sock.close()
        finally:
            stop.set()
            th.join(timeout=2)
            srv.close()

        parsed = check_online.parse_net_report(
            "netplay: slot P1 (host, relay room 1999), delay 4 frames, rtt 63 ms, frames 1780, stalls 0, checks 59, desync none\n"
        )
        self.assertEqual(parsed["frames"], 1780)
        self.assertEqual(parsed["checks"], 59)
        self.assertEqual(parsed["desync"], "none")


if __name__ == "__main__":
    unittest.main()
