"""Verify that the game still compares Red Book audio counts in addition to the WAV hash."""
import io
import json
import subprocess
import sys
import tempfile
import unittest
import wave
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import check_runs  # noqa: E402


class AudioCheck(unittest.TestCase):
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
                  patch.object(subprocess, "run", side_effect=runner), redirect_stdout(io.StringIO()) as log):
                sectors = 1552
                self.assertEqual(check_runs.main(args + ["--update"]), 0)
                self.assertEqual(check_runs.main(args), 0)
                recorded = {case["name"]: case["expected"] for case in json.loads(manifest.read_bytes())["cases"]}
                self.assertEqual(recorded["fight-2200"]["cdda_played"], sectors)
                sectors -= 1
                self.assertEqual(check_runs.main(args), 1)
                self.assertIn("cdda_played", log.getvalue())
