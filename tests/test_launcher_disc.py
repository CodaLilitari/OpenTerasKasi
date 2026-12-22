"""Synthetic raw sectors only. These checks do not read any commercial game."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "launcher"), str(ROOT / "tools")]
import build_headless  # noqa: E402
sys.path.insert(0, str(build_headless.toolkit() / "tools"))
import disc_setup  # noqa: E402


def sector(block: bytes) -> bytes:
    raw = bytearray(2352)
    raw[:12] = b"\x00" + b"\xff" * 10 + b"\x00"
    raw[15] = 2
    raw[18] = raw[22] = 8
    raw[24:24 + len(block)] = block
    return bytes(raw)


def make_disc(directory: Path, *, merged=False, gaps="stored", gap_size=1) -> tuple[Path, dict]:
    """Use all 17 track numbers with synthetic data, audio and distinct stored pregaps."""
    directory.mkdir(exist_ok=True)
    manifest = json.loads((ROOT / "data" / "disc-us.json").read_text(encoding="utf-8"))
    boot = b"synthetic executable" + b"X" * 2048
    manifest["boot"].update(lba=1, bytes=len(boot), sha256=hashlib.sha256(boot).hexdigest())
    data = sector(b"test only") + sector(boot[:2048]) + sector(boot[2048:])
    manifest["image"].update(sectors=3, bytes=len(data), sha256=hashlib.sha256(data).hexdigest())
    manifest["volume"]["blocks"] = 3
    def position(sectors):
        return f"{sectors // 4500:02d}:{sectors // 75 % 60:02d}:{sectors % 75:02d}"

    lines = []
    packed = bytearray()
    for num in range(1, 18):
        if num == 1 or not merged:
            filename = f"disc part {num}.bin"
            lines.append(f'FILE "{filename}" BINARY')
        lines.append(f"  TRACK {num:02d} " + ("MODE2/2352" if num == 1 else "AUDIO"))
        if num > 1:
            data = bytes([num]) * 2352 * 2
            manifest["audio"][num - 2].update(sectors=2, bytes=len(data), sha256=hashlib.sha256(data).hexdigest())
            manifest["volume"]["blocks"] += 2 + gap_size
            if gaps == "stored":
                lines.append(f"    INDEX 00 {position(len(packed) // 2352)}")
                packed += bytes([num + 30]) * 2352 * gap_size
            elif gaps == "virtual":
                lines.append(f"    PREGAP {position(gap_size)}")
        lines.append(f"    INDEX 01 {position(len(packed) // 2352)}")
        packed += data
        if not merged or num == 17:
            (directory / filename).write_bytes(packed)
            packed.clear()
    cue = directory / "test.cue"
    cue.write_text("\n".join(lines) + "\n", encoding="utf-8-sig")
    return cue, manifest


class LauncherDiscTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.dest = self.root / "dest"
        self.dest.mkdir()
        self.cue, self.manifest = make_disc(self.root / "source")
        self.messages = []

    def stage(self, source):
        return disc_setup.stage_disc(source, self.dest, self.manifest, self.messages.append)

    def test_a_cue_may_spell_the_names_in_another_case(self):
        """Windows does not care. Elsewhere a CUE that says TRACK 01.BIN next to track 01.bin has to work as well."""
        text = self.cue.read_text(encoding="utf-8-sig").replace("disc part", "Disc PART").replace(".bin", ".BIN")
        self.cue.write_text(text, encoding="utf-8")
        self.stage(self.cue)
        self.assertEqual(len(list(self.dest.glob("track*.bin"))), 17)

    def test_split_merged_and_restage_are_bit_identical(self):
        originals = {p: p.read_bytes() for p in self.cue.parent.iterdir()}
        result = self.stage(self.cue)
        self.assertEqual(result, self.dest.resolve() / "disc.cue")
        staged = {p.name: p.read_bytes() for p in self.dest.iterdir()}
        self.assertEqual(len(staged), 19)
        self.assertEqual(hashlib.sha256(staged["SLUS_005.62"]).hexdigest(), self.manifest["boot"]["sha256"])
        for num in range(1, 18):
            self.assertEqual(staged[f"track{num:02d}.bin"], originals[self.cue.parent / f"disc part {num}.bin"])
        self.assertEqual(staged["disc.cue"].count(b"INDEX 00 00:00:00"), 16)
        self.assertEqual(staged["disc.cue"].count(b"INDEX 01 00:00:01"), 16)
        for p, expected in originals.items():
            self.assertEqual(p.read_bytes(), expected)
        merged, _ = make_disc(self.root / "merged", merged=True)
        for num, source in enumerate((merged, result)):
            self.dest = self.root / str(num)
            self.dest.mkdir()
            self.stage(source)
            self.assertEqual(staged, {p.name: p.read_bytes() for p in self.dest.iterdir()})

    def test_virtual_and_absent_pregaps(self):
        for gaps in ("virtual", "none"):
            self.dest = self.root / gaps
            self.dest.mkdir()
            cue, _ = make_disc(self.root / f"cue-{gaps}", gaps=gaps)
            result = self.stage(cue)
            raw = (self.dest / "track17.bin").read_bytes()
            expected = (cue.parent / "disc part 17.bin").read_bytes()
            if gaps == "virtual":
                self.assertEqual(raw, bytes(2352) + expected)
                self.assertEqual(result.read_bytes().count(b"INDEX 00"), 16)
            else:
                self.assertEqual(raw, expected)
                self.assertTrue(any("timing" in line for line in self.messages))

    def test_raw_two_second_audio_pregaps(self):
        cue, self.manifest = make_disc(self.root / "split", gap_size=150)
        result = self.stage(cue)
        self.assertEqual(result.read_bytes().count(b"INDEX 01 00:02:00"), 16)
        self.assertFalse(any("timing" in line for line in self.messages))
        self.dest = self.root / "other"
        self.dest.mkdir()
        merged, _ = make_disc(self.root / "merged", merged=True, gap_size=150)
        self.assertEqual(self.stage(merged).read_bytes(), result.read_bytes())
        for track in range(2, 18):
            original = cue.parent / f"disc part {track}.bin"
            for folder in (self.dest, result.parent):
                self.assertEqual((folder / f"track{track:02d}.bin").read_bytes(), original.read_bytes())

    def test_missing_track_wrong_index_or_invalid_path(self):
        sheet = self.cue.read_text(encoding="utf-8-sig")
        outside = self.root / "outside.bin"
        outside.write_bytes((self.cue.parent / "disc part 2.bin").read_bytes())
        for bad in (sheet.replace("disc part 2.bin", r"..\outside.bin"),
                    sheet.replace("disc part 2.bin", str(outside)),
                    sheet.replace("disc part 2.bin", "absent.bin"),
                    sheet.replace("TRACK 02", "TRACK 05"),
                    sheet.replace("00:00:01", "00:00:75"),
                    sheet.replace("00:00:01", "00:00:02"),
                    sheet.replace("00:00:01", "00:00:00"),
                    sheet.replace("MODE2/2352", "MODE1/2048"),
                    sheet[:sheet.index('FILE "disc part 17.bin"')]):
            with self.subTest(sheet=bad[:140]), self.assertRaises(ValueError):
                self.cue.write_text(bad, encoding="utf-8")
                self.stage(self.cue)
        self.assertEqual(list(self.dest.iterdir()), [])
        with self.assertRaisesRegex(ValueError, "17 tracks"):
            self.stage(self.cue.parent / "disc part 1.bin")

    def test_corrupt_track_or_boot_is_not_published(self):
        for num in (1, 17):
            path = self.cue.parent / f"disc part {num}.bin"
            old = path.read_bytes()
            path.write_bytes(old[:-1] + b"!")
            with self.assertRaisesRegex(ValueError, f"Track {num:02d} SHA-256"):
                self.stage(self.cue)
            self.assertEqual(list(self.dest.iterdir()), [])
            path.write_bytes(old)
        self.manifest["boot"]["sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "SLUS_005.62"):
            self.stage(self.cue)
        self.assertEqual(list(self.dest.iterdir()), [])

    def test_never_overwrite_existing_files(self):
        existing = self.dest / "track01.bin"
        existing.write_bytes(b"keep")
        with self.assertRaisesRegex(ValueError, "empty"):
            self.stage(self.cue)
        self.assertEqual(existing.read_bytes(), b"keep")
