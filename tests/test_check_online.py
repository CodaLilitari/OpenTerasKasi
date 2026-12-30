"""Check that the game-specific launcher passes both transports to the toolkit."""
import io
import sys
import threading
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import check_online  # noqa: E402
import gui  # noqa: E402


class OnlineLauncherTest(unittest.TestCase):
    def test_source_gui_builds_and_checks_selected_engine(self):
        cfg = dict(gui.default_config(), roster_dir="private-pack")
        for use_port in (False, True):
            cfg["use_port"] = use_port
            for action in ("build_play", "play", "verify_runs", "verify_disc"):
                command = gui.build_action_command(action, cfg, Path("disc.cue"), Path("game.exe"))
                self.assertEqual("--native" in command, use_port and action != "verify_disc")
                self.assertEqual("--roster" in command, action == "play")

    def test_native_online_uses_the_title_start_and_preserves_player_two(self):
        def match(binary, exe, disc, stack, p1, p2, *rest, **kwargs):
            self.assertEqual(binary.parent, check_online.build_headless.build_paths(False, True)[1])
            self.assertEqual(p1.read_text().splitlines()[0], "650 START 10")
            self.assertEqual(p2.name, "online-p2.txt")
            raise RuntimeError("arguments checked")

        with (patch.object(Path, "exists", return_value=True),
              patch.object(check_online, "run_match", side_effect=match) as run,
              patch("sys.stderr", new_callable=io.StringIO) as err):
            rc = check_online.main(["--exe", "exe", "--disc", "disc", "--native"])
        run.assert_called_once()
        self.assertEqual(rc, 1)
        self.assertIn("arguments checked", err.getvalue())

    def test_failed_relay_fails_the_command(self):
        result = {
            "frames": 1780, "delay": 4, "lag": "25:5", "elapsed_s": 0.1,
            "host_rtt_ms": 40, "guest_rtt_ms": 40, "frame_sha256": "0" * 64,
            "fingerprints_matched": 59, "fingerprints_expected": 59, "checks_verified": 59,
        }
        with (patch.object(Path, "exists", return_value=True),
              patch.object(check_online, "run_match", side_effect=[result, RuntimeError("no relay")]) as run,
              patch("sys.stdout", new_callable=io.StringIO) as out,
              patch("sys.stderr", new_callable=io.StringIO) as err):
            rc = check_online.main(["--exe", "exe", "--disc", "disc"])
        self.assertEqual(rc, 1)
        self.assertEqual([(c.args[6], c.args[9]) for c in run.call_args_list],
                         [(1780, "direct"), (1780, "relay")])
        self.assertIn("fingerprints=59/59", out.getvalue())
        self.assertNotIn("PASS relay", out.getvalue())
        self.assertIn("no relay", err.getvalue())

    def test_relay_keeps_serving_after_socket_errors(self):
        lobby = check_online.lobby_server
        server = lobby.LobbyRelayServer("127.0.0.1", 0)
        self.addCleanup(server.close)
        peer = ("127.0.0.1", 10000)
        request = (lobby.pack_list_request(lobby.DEFAULT_GAME_ID), peer)
        sock = Mock()
        sock.recvfrom.side_effect = [ConnectionResetError(10054, "peer closed"), request,
                                     OSError(10040, "datagram over the buffer size"),
                                     (request[0], ("127.0.0.1", 0)), request, BlockingIOError()]
        sock.sendto.side_effect = [ConnectionRefusedError(), OSError(22, "port 0"), 8]
        with patch.object(server, "sock", sock), patch.object(lobby.select, "select", return_value=([sock], [], [])):
            for _ in range(5):
                server.poll_once(0)
                if sock.sendto.call_count == 3:
                    break
        self.assertEqual(sock.sendto.call_count, 3)
        self.assertEqual(sock.sendto.call_args.args[1], peer)

    def test_failed_local_relay_is_no_longer_advertised_as_running(self):
        manager = gui.LocalLobbyManager()
        server = Mock()
        server.poll_once.side_effect = OSError("socket closed")
        manager._server = server
        with self.assertRaises(OSError):
            manager._loop(server, threading.Event())
        self.assertFalse(manager.status()["running"])
        server.close.assert_called_once()
