"""A fighter's file made up from nothing, laid out as the game's are, for the tests of the roster's importer."""
from __future__ import annotations

import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

from jk_roster.anim import LIBRARY_OFFSET, STAY, Frame, Library, _Entry, encode_movement  # noqa: E402
from jk_roster.moves import (AFTER_MOVE, ARMED, BUTTON_TABLES, BUTTONS_SIZE, FOLLOW, FRESH, LAST, MOVE_SIZE, PLR_BASE,  # noqa: E402
                             START, TABLES, Command, Fighter)

JOINTS, MOVES, SEQUENCES = 20, 171, 5
D, B, CROSS, C = 0, 1, 2, 3                             # the columns of the button tables
SWING, STAB, CHAIN, DRAW = 88, 107, 142, 124            # moves of the made-up fighter


def movement(frames: int, joints: int = JOINTS, turn: int = 40) -> list[Frame]:
    return [Frame((i, 2 * i, -i), [((i * turn + j) % 2000, -j * i, j) for j in range(joints)], [STAY] * joints)
            for i in range(frames)]


def library(joints: int = JOINTS) -> Library:
    return Library(joints, [_Entry(encode_movement(movement(8 + i, joints), joints), 8 + i) for i in range(SEQUENCES)])


def commands() -> list[Command]:
    return [
        Command("BC", CHAIN, START | FRESH | LAST | ARMED | AFTER_MOVE, (0, 5), kind=SWING),
        Command("VX>D", 120, START | FRESH | LAST | ARMED),
        Command("VX>D", 121, START | FRESH | LAST),
        Command("BC.", CHAIN + 1, FOLLOW | ARMED),
        Command("BC..D.C.D.C", CHAIN + 2, FOLLOW | ARMED | LAST),
    ]


def plr(stem: str = "ls") -> bytes:
    """The file as it would lie on the disc."""
    t = TABLES[stem]
    out = bytearray(0x48000)

    def put(address: int, data: bytes) -> None:
        out[address - PLR_BASE:address - PLR_BASE + len(data)] = data

    for i in range(t.count):
        entry = bytearray(MOVE_SIZE)
        struct.pack_into("<IBb", entry, 0, 0x10000000, i % SEQUENCES, 10 if i > 78 else 0)
        struct.pack_into("<hhhhI", entry, 8, -1, 1500, -1, 6, 0)
        struct.pack_into("<h", entry, 0x1C, 48)
        entry[0x2C:0x4C] = f"_move_{i}".encode().ljust(32, b"\0")
        put(t.moves + MOVE_SIZE * i, bytes(entry))
    put(t.commands, b"".join(c.write() for c in commands()) + struct.pack("<h", -1))
    put(t.rows, bytes([*range(16), *range(160, 176)])[:32])
    buttons = bytearray(BUTTONS_SIZE)
    for table, first in (("stand", 100), ("armed", 104)):
        for column in range(4):
            buttons[BUTTON_TABLES[table] + 4 + column] = first + column
    buttons[BUTTON_TABLES["armed"] + 4 + B] = SWING
    buttons[BUTTON_TABLES["armed"] + 4 + D] = STAB
    put(t.buttons, bytes(buttons))
    lists, steps, steps_at = bytearray(), bytearray(), PLR_BASE + 0x1000    # where the game has the program
    for i in range(t.combination_count):
        # The first list is for single blows; then come three ways through the long chain.
        one = [(SWING, 0x32 | 0x80, 0, -1), (100, 0x32, 0, -1)] if i == 0 else [(SWING, 0x32 | 0x80, 0, -1), (CHAIN, 0x5A | 0x80, 0, 0)]
        lists += struct.pack("<IiI", steps_at + len(steps), len(one), 100)
        for step in one:
            steps += struct.pack("<iIhh", *step)
    put(t.combinations, bytes(lists))
    put(steps_at, bytes(steps))
    put(PLR_BASE + LIBRARY_OFFSET, library().write())
    return bytes(out)


def fighter(stem: str = "ls") -> Fighter:
    return Fighter(stem, plr(stem))
