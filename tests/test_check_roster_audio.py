"""Exercise the roster audit with tiny artificial banks and no retail data."""
import struct
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import check_roster_audio as audit  # noqa: E402


def sounds(*rows):
    cursor = 16 + 24 * len(rows)
    table = b"".join(struct.pack("<6I", slot, 22050, 2, 100, cursor + i * 4, takes)
                     for i, (slot, takes) in enumerate(rows))
    return struct.pack("<4s3I", b"OSND", 1, cursor + 4 * len(rows), len(rows)) + table + b"\x01\0\0\0" * len(rows)


class AudioAudit(unittest.TestCase):
    def test_standalone_inputs_keep_the_practice_and_attack_frames(self):
        with tempfile.TemporaryDirectory() as scratch:
            for fighter in ("jerec", "bossk"):
                _, command = audit.inputs(fighter, Path("pack"))
                original = Path(command[command.index("--input") + 1])
                target = audit.native_input.without_logos(original, Path(scratch))
                keys = target.read_text().splitlines()
                self.assertEqual(keys[:2], ["650 START 10", "730 DOWN 6"])
                self.assertEqual(keys[-1], original.read_text().splitlines()[-1])
                self.assertIn("1860 R2 6", keys)
            with self.assertRaises(ValueError):
                audit.native_input.without_logos(target, Path(scratch))

    def test_variants_have_one_consecutive_countdown_per_slot(self):
        self.assertEqual({3: [(22050, 2)] * 2, 7: [(22050, 2)]},
                         audit.bank(sounds((3, 2), (3, 1), (7, 1))))
        for bank in (sounds((3, 1), (7, 1), (3, 1)), sounds((3, 2)),
                     sounds((3, 2), (7, 1)), sounds((3, 1))[:-4] + bytes(4)):
            with self.assertRaises(ValueError):
                audit.bank(bank)

    def test_owsf_checks_bytes_and_alignment(self):
        header = struct.pack("<4s4I", b"OWSF", 1, 1, 1, 32)
        item = struct.pack("<5I", 4, 0, 32, 128, 11025)
        self.assertEqual(({4}, 32), audit.overlay(header + item + bytes(32), 32))
        with self.assertRaises(ValueError):
            audit.overlay(header + item + bytes(32), 16)
        with self.assertRaises(ValueError):
            audit.overlay(header + struct.pack("<5I", 4, 1, 16, 128, 11025) + bytes(32), 32)

    def test_pack_checks_both_projectile_and_move_sounds(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            root = base / "fighters" / "pilot"
            root.mkdir(parents=True)
            (base / "roster.tsv").write_text("\t".join(audit.HEADER) + "\npilot\tPilot\tjk\tdv\t0\t0\t0\n")
            arms = bytearray(200)
            struct.pack_into("<4s3I", arms, 0, b"OARM", 1, len(arms), 1)
            struct.pack_into("<2I", arms, 28, 44, len(arms))
            struct.pack_into("<4i", arms, 44 + 132, 1, -1, -1, 3)
            (root / "arms.bin").write_bytes(arms)
            moves = bytearray(116)
            struct.pack_into("<4s2I", moves, 0, b"OMOV", 2, len(moves))
            struct.pack_into("<2I", moves, 92, 100, 16)
            struct.pack_into("<8H", moves, 100, 5, 0x8000, 5, 0, 2, 0, 7, 0)
            (root / "moves.bin").write_bytes(moves)
            (root / "sounds.bin").write_bytes(sounds((129, 1), (133, 1)))
            with self.assertRaisesRegex(ValueError, "pilot: missing sound slots.*131, 135"):
                audit.audit(base)
            (root / "sounds.bin").write_bytes(sounds((129, 1), (131, 1), (133, 1), (135, 1)))
            (root / "voice.bin").write_bytes(b"stale overlay from an earlier import")
            result = audit.audit(base)["pilot"]
            self.assertEqual((4, 0), (result["effects"], result["overlay_bytes"]))

    def test_trace_requires_playback_and_matches_rate_count_and_take(self):
        slots = {1: [(22050, 2), (11025, 3)]}
        row = ("roster-audio play frame=10 side=0 slot=1 take=1 rate=11025 "
               "samples=3 left=0 right=1 loop=0 handle=2")
        self.assertEqual(10, audit.trace(row, slots)[0]["frame"])
        dummy = row.replace("side=0", "side=1")
        self.assertEqual(1, audit.trace(row + "\n" + dummy, slots, side=1)[0]["side"])
        with self.assertRaises(ValueError):
            audit.trace(row, slots, side=1)
        for wrong in ("side=0", "rate=11025", "samples=3", "take=1", "handle=2", "right=1"):
            with self.assertRaises(ValueError):
                audit.trace(row.replace(wrong, wrong.split("=")[0] + "=" + ("1" if wrong == "side=0" else "0")), slots)

    def test_small_packs_do_not_require_a_missing_opponent(self):
        for installed, opponent in (({"bossk": {}}, "dv"), ({"bossk": {}, "boc": {}}, "boc"),
                                    ({"bossk": {}, "kyle_katarn": {}}, "kyle_katarn")):
            _, command = audit.inputs("bossk", Path("pack"), installed)
            self.assertIn(f"roster_fight=bossk,{opponent}", command)


if __name__ == "__main__":
    unittest.main()
