"""Clean-room repository checks for OpenTerasKasi metadata and tools (no game data required)."""
from __future__ import annotations

import csv
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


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


if __name__ == "__main__":
    unittest.main()
