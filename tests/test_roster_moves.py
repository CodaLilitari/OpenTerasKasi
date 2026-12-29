"""The importer's animations and movesets, with a fighter made up for it (made_up_fighter.py): no file of any game."""
from __future__ import annotations

import math
import random
import struct
import unittest

from made_up_fighter import (CHAIN, STAB, SWING, C, Command, D, Library, fighter, library, movement)

from jk_roster import anim
from jk_roster.anim import STAY, Frame
from jk_roster.moves import AFTER_MOVE, ARMED, BUTTON_TABLES, MOVE_SIZE, START, MoveSet, Step, get_field

PARTS = ("library", "moves", "commands", "rows", "buttons", "lists", "steps", "strings")


def parts(data: bytes) -> dict[str, bytes]:
    """The parts of a moves.bin, after what it says of itself."""
    magic, version, size = struct.unpack_from("<4sII", data)
    assert (magic, version, size) == (b"OMOV", 2, len(data))
    where = [struct.unpack_from("<II", data, 36 + 8 * i) for i in range(len(PARTS))]
    return {name: data[at:at + length] for name, (at, length) in zip(PARTS, where)}


class TestAnimations(unittest.TestCase):
    def test_a_turn_packs_and_unpacks(self) -> None:
        rnd = random.Random(1)
        for reach in (1, 8, 32, 64, 256, 2048):
            for _ in range(200):
                values = tuple(rnd.randrange(-reach, reach) for _ in range(3))
                for marks, root in ((STAY, False), (10, False), (0x315, True)):
                    data = anim.pack_angles(values, marks, root)
                    self.assertEqual(anim.unpack_angles(data, 0, root), (values, marks, len(data)))

    def test_a_library_comes_back(self) -> None:
        first = library()
        second = Library.read(b"\0" * 12 + first.write(), 12)
        self.assertEqual((len(second), second.joints), (len(first), first.joints))
        for i in range(len(first)):
            before, after = first.movement(i), second.movement(i)
            self.assertEqual([f.turns for f in before], [f.turns for f in after])
            self.assertEqual([f.root for f in before], [f.root for f in after])
        second.widen(24)
        self.assertEqual(second.movement(0)[3].turns[:20], first.movement(0)[3].turns)
        self.assertEqual(second.movement(0)[3].turns[23], (0, 0, 0))
        with self.assertRaises(ValueError):
            Library.read(b"\0" * 64)

    def test_marks_stay_with_their_frames(self) -> None:
        moving = movement(20)
        anim.mark(moving, (0x0D, 0x30), 5, 8)           # there is no joint 0x30
        anim.bound_until(moving, 12)
        self.assertEqual([i for i, f in enumerate(moving) if f.marks[0x0D] != STAY], [0, 5, 9])
        self.assertEqual((moving[0].root_marks, moving[12].root_marks), (anim.ROOT_BOUND, anim.ROOT_FREE))
        cut = anim.part(moving, 4, 10)
        self.assertEqual([f.marks[0x0D] for f in cut], [0, 2, 2, 2, 2, 0, 0])
        both = anim.join(cut, moving, ease=3)
        self.assertEqual(len(both), 7 + 3 + 20)
        self.assertEqual(len(anim.resample(moving, 7)), 7)

    def test_left_for_right(self) -> None:
        moving = [Frame((5, 6, 7), [(j, 2 * j, 3 * j) for j in range(20)], [STAY] * 20)]
        there = anim.mirror([Frame(f.root, list(f.turns), list(f.marks)) for f in moving])
        self.assertEqual(there[0].root, (-5, 6, 7))
        self.assertEqual(there[0].turns[11], (14, -28, -42))
        back = anim.mirror(there)
        self.assertEqual((back[0].root, back[0].turns), (moving[0].root, moving[0].turns))

    def test_angles_and_matrices_agree(self) -> None:
        rnd = random.Random(2)
        for _ in range(200):
            angles = tuple(rnd.randrange(-2048, 2048) for _ in range(3))
            turn = anim.turn_matrix(angles)
            again = anim.turn_matrix(anim.matrix_turn(turn))
            for row, other in zip(turn, again):
                for a, b in zip(row, other):
                    self.assertAlmostEqual(a, b, delta=0.004)
        a, b = (0.3, -0.5, 0.8), (-0.1, 0.9, 0.2)
        moved = anim._apply(anim.turn_onto(a, b), a)
        length = math.sqrt(sum(c * c for c in a) / sum(c * c for c in b))
        for p, q in zip(moved, b):
            self.assertAlmostEqual(p, q * length)

    def test_a_leap_goes_up_and_comes_down(self) -> None:
        moving = [Frame((0, 0, 0), [(0, 0, 0)] * 20, [STAY] * 20) for _ in range(11)]
        up = [f.root[2] for f in anim.leap(moving, 0, 10, 1000)]
        self.assertEqual((up[0], up[5], up[10]), (0, 1000, 0))
        self.assertEqual(up, up[::-1])

    def test_a_fighter_faces_another_way(self) -> None:
        moving = [Frame((0, 1000, 50), [(0, 0, 0)] * 20, [STAY] * 20) for _ in range(3)]
        turned = anim.face(moving, 90)                  # to his left, which is +x
        self.assertEqual([f.root for f in turned], [(1000, 0, 50)] * 3)
        ahead = anim._apply(anim.turn_matrix(turned[2].turns[0]), (0.0, 0.0, 1.0))
        for value, wanted in zip(ahead, (1, 0, 0)):
            self.assertAlmostEqual(value, wanted, places=2)

    def test_a_lightsaber_turns_in_the_hand(self) -> None:
        text = "\n".join(("SECTION: HEADER", "FRAMES 2", "FPS 15.0", "SECTION: KEYFRAME NODES", "NODES 1", "NODE 0", "MESH NAME saber",
                          "ENTRIES 1", "0: 0 0x3 0.0 0.0 0.0 0.0 180.0 0.0", " 0.0 0.0 0.0 0.0 0.0 0.0", "END"))
        key = anim.parse_key(text.encode())
        for saber, blade in ((None, 1), (("saber", "k_rhand"), -1), (("saber", "k_lhand"), -1), (("other", "k_rhand"), 1)):
            frame = anim.key_movement(key, 1000.0, saber=saber)[0]
            ahead = anim._apply(anim.turn_matrix(frame.turns[anim.WEAPON]), (0.0, 0.0, 1.0))
            self.assertAlmostEqual(ahead[2], blade, places=2)

    def test_jedi_knights_key_file(self) -> None:
        text = """SECTION: HEADER
FLAGS 0x0
TYPE 0x1
FRAMES 11
FPS 20.0
JOINTS 2
SECTION: MARKERS
MARKERS 2
3.0 4
5.0 5
SECTION: KEYFRAME NODES
NODES 1
NODE 0
MESH NAME k_rthigh
ENTRIES 2
0: 0 0x3 0.0 0.0 0.0 0.0 0.0 0.0
 0.0 0.0 0.0 9.0 0.0 0.0
1: 10 0x3 0.0 0.0 0.0 90.0 0.0 0.0
 0.0 0.0 0.0 0.0 0.0 0.0
END
"""
        key = anim.parse_key(text.encode())
        self.assertEqual((key.fps, key.frames, key.markers), (20.0, 11, [(3.0, 4), (5.0, 5)]))
        self.assertEqual(key.at("k_rthigh", 5.0)[1], (45.0, 0.0, 0.0))
        self.assertIsNone(key.at("k_head", 5.0))
        frames = anim.key_movement(key, 1000.0)
        self.assertEqual(len(frames), 16)               # half a second at 30 a second
        self.assertNotEqual(frames[-1].turns, frames[0].turns)
        with self.assertRaises(ValueError):
            anim.parse_key(b"SECTION: HEADER\nFRAMES 0\n")


class TestMoveSet(unittest.TestCase):
    def setUp(self) -> None:
        self.known = {"ls": fighter("ls"), "al": fighter("al")}
        self.m = MoveSet(self.known["ls"], self.known.__getitem__)

    def test_untouched_it_is_the_templates(self) -> None:
        got = parts(self.m.write())
        base = self.known["ls"]
        self.assertEqual(len(got["moves"]), len(base.moves) * (8 + MOVE_SIZE))
        for i in (0, SWING, 170):
            kept, routine, ours = struct.unpack_from("<hHI", got["moves"], i * (8 + MOVE_SIZE))
            self.assertEqual((kept, routine, ours), (i, 0, 0))
            self.assertEqual(got["moves"][i * 84 + 8:i * 84 + 84], base.moves[i])
        self.assertEqual((got["rows"], got["buttons"], got["strings"]), (base.rows, base.buttons, b""))
        self.assertEqual(len(got["commands"]), 60 * (len(base.commands) + 1))

    def test_a_change_says_which_words_are_ours(self) -> None:
        self.m.change(SWING, damage=33, push=100)
        self.m.replace(STAB, "al:_move_100", damage=12)
        new = self.m.add("al:_move_100", shot="")
        got = parts(self.m.write())["moves"]
        self.assertEqual(struct.unpack_from("<hHI", got, SWING * 84), (SWING, 0, 1 << 1 | 1 << 7))
        self.assertEqual(struct.unpack_from("<b", got, SWING * 84 + 8 + 5), (33,))
        self.assertEqual(struct.unpack_from("<hHI", got, STAB * 84), (-1, 0, (1 << 19) - 1))
        self.assertEqual(new, 171)
        # The other fighter's animation came along once, for both.
        self.assertEqual(got[STAB * 84 + 12], got[new * 84 + 12])
        self.assertEqual(len(self.m.library), 6)

    def test_what_the_first_button_does_is_what_a_command_follows(self) -> None:
        new = self.m.add("al:_move_100")
        self.m.button("armed", "B", new)
        self.m.follow_buttons()
        self.assertEqual([c.kind for c in self.m.commands if c.keys == "BC"], [new])

    def test_commands_come_and_go_with_what_follows_them(self) -> None:
        self.assertEqual(self.m.chains(True), ["BC D C D C"])
        self.m.drop(CHAIN)
        self.assertEqual(self.m.chains(True), [])
        self.assertEqual({c.keys for c in self.m.commands}, {"VX>D"})
        self.m.command("VX>D", 130, armed=True)
        self.assertEqual([c.move for c in self.m.commands if c.keys == "VX>D"], [121, 130])
        self.m.command("><D", 131, armed=True, after=SWING)
        self.assertTrue(self.m.commands[-1].flags & START and self.m.commands[-1].flags & AFTER_MOVE)
        with self.assertRaises(ValueError):
            Command("D" * 32, 1, START).write()
        self.m.commands.append(Command("DDD", 400, START))
        with self.assertRaises(ValueError):
            self.m.write()

    def test_the_computer_keeps_the_weapon(self) -> None:
        self.m.combination(Step(121, 0x20, True))       # has a command without the weapon only
        self.m.combination(Step(120, 0x20, True), Step(SWING, 0x40, False))
        count = len(self.m.combinations)
        self.m.armed_only()
        self.assertEqual(len(self.m.combinations), count - 1)
        self.assertTrue(all(step.flags & 0x80 for steps in self.m.combinations for step in steps))

    def test_the_computer_is_never_sent_where_no_command_leads(self) -> None:
        count = len(self.m.combinations)
        self.m.combination(Step(99, 0x20, True))
        self.assertEqual(len(parts(self.m.write())["lists"]), 8 * count)
        self.m.commands = [c for c in self.m.commands if c.move != CHAIN]
        with self.assertRaises(ValueError):             # the first four have to be there
            self.m.write()

    def test_strings_sounds_and_the_parry(self) -> None:
        self.m.strings.append((STAB, "B", SWING))
        self.m.starts[SWING] = 3
        self.m.parry = 135, -1
        got = parts(self.m.write())["strings"]
        self.assertEqual([struct.unpack_from("<4H", got, 8 * i) for i in range(len(got) // 8)],
                         [(STAB, 0x20, SWING, 0), (SWING, 0, 3, 0), (135, 0x8000, 0xFFFF, 0)])

    def test_a_shot_goes_into_the_routine(self) -> None:
        self.m.shots = ["fire", "second"]
        self.m.fires(SWING, "second")
        self.assertEqual(struct.unpack_from("<hHI", parts(self.m.write())["moves"], SWING * 84)[1], 1 | 1 << 8)
        self.m.fires(SWING, "")
        entry = parts(self.m.write())["moves"][SWING * 84:]
        self.assertEqual(struct.unpack_from("<hHI", entry)[1:], (0, 1 << 4))
        self.assertEqual(get_field(entry[8:], "routine"), 0)

    def test_buttons(self) -> None:
        self.assertEqual(self.m.buttons[BUTTON_TABLES["armed"] + 4 + D], STAB)
        self.m.button("armed", ">C", 150)
        self.assertEqual(self.m.buttons[BUTTON_TABLES["armed"] + 4 + 4 * 2 + C], 150)
        self.assertTrue(all(c.flags & ARMED for c in self.m.commands if c.keys.startswith("BC")))


if __name__ == "__main__":
    unittest.main()
