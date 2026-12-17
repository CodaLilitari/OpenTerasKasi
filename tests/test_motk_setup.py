"""Clean-room repository checks for OpenTerasKasi metadata, screenshots, and GUI tools (no game data required)."""
from __future__ import annotations

import csv
import json
import socketserver
import sys
import tempfile
import threading
import unittest
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import gui  # noqa: E402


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
        self.assertEqual(set(runs["disable_devices"]), {"sio0", "cdrom", "gpu", "mdec", "spu", "dma"})
        self.assertGreaterEqual(len(runs["cases"]), 4)
        for case in runs["cases"]:
            self.assertIn("expected", case)
            self.assertEqual(len(case["expected"]["frame_sha256"]), 64)

    def test_screenshots_documented(self) -> None:
        shot_dir = ROOT / "docs" / "screenshots"
        readme = (shot_dir / "README.md").read_text(encoding="utf-8")
        for name in ("fmv-lucasarts.png", "title-screen.png", "character-select.png", "arcade-fight-bespin.png"):
            self.assertTrue((shot_dir / name).exists(), f"missing screenshot {name}")
            self.assertIn(name, readme)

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


if __name__ == "__main__":
    unittest.main()
