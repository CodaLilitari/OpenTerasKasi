"""Movesets: the game's move, command, button and computer tables read from the player's disc, changed and written.

Every fighter's program registers its tables in the player's record (SLUS_005.62, f_8002A36C and the entry
routine it calls). A roster fighter starts from one of the nine programs and gets tables of his own: moves can
be exchanged for other fighters', new ones put behind them, commands added and dropped. The result goes into the
pack as moves.bin, which src/roster_moves.c puts in place when a match is loaded.

  move, 76 bytes      +4 sequence, +5 damage, +8 push level, +0xA reach, +0x10 routine, +0x16 the victim's
                      reaction, +0x18 recovery, +0x19 start-up, +0x1A level (1 low, 2 mid, 3 high, 4 overhead),
                      +0x1B blend, +0x26 slowing, +0x28 how many frames before the end another may follow, +0x2C the
                      developers' name
  command, 60 bytes   s16 length, s16 move, u32 flags, +0xC the keys, +0x2C/+0x2E the time between the last two
                      presses in frames, +0x34 power gained, +0x38 the kind handed to the routine, or the move
                      that has to be running. The list is sorted by length, then as strcmp does; the game exits
                      if it is not
  buttons, 24 bytes   what a single button does: s32 kind of table, then a row for each direction held (none, up,
                      forward, down, back) with a byte for each of D, B, A, C
  combination         what the computer plays: a list of moves with odds, distance and power

Keys: A left kick, B right kick, C left punch, D right punch, > towards the opponent, < away, V down, X down and
towards, Z down and away, + together with, . when the part before has begun.
"""
from __future__ import annotations

from dataclasses import dataclass, field
import re
import struct
from typing import Callable, Iterable

from .anim import LIBRARY_OFFSET, STAY, Frame, Library, Movement, movement_pose, turn_matrix

PLR_BASE = 0x8011C800
MOVE_SIZE, COMMAND_SIZE, STEP_SIZE = 76, 60, 12
SHARED_MOVES = 79                   # 0..78 mean the same in every fighter and keep their numbers

# Command flags.
START, FOLLOW, POWERED = 0x00010000, 0x00020000, 0x00040000
LAST, ARMED, FRESH = 0x00080000, 0x00100000, 0x00200000
AFTER_MOVE = 0x01000000
_CHAIN = re.compile(r"(?:>>[A-D]|>?[A-D]\+?[A-D])(?:\.*[A-D]){4,}\.*")


@dataclass(frozen=True)
class Tables:
    """Where a fighter's program keeps its tables, as loaded for player 1."""

    moves: int
    count: int
    commands: int
    rows: int                       # the stance's moves, 16 unarmed and 16 armed
    buttons: int
    combinations: int
    combination_count: int
    draw: tuple[int, ...]           # the moves that draw the weapon and put it away
    shots: tuple[int, ...] = ()     # the moves that fire it


TABLES: dict[str, Tables] = {
    "hs": Tables(0x80152518, 171, 0x801557DC, 0x801575C4, 0x801576FC, 0x80157474, 28, (104, 131), (113, 114, 115, 121)),
    "al": Tables(0x80152850, 161, 0x8015581C, 0x80156998, 0x80156A7C, 0x80156890, 22, ()),
    "ch": Tables(0x80153080, 163, 0x801560E4, 0x80156D80, 0x80156E2C, 0x80156C6C, 23, (80, 118), (103, 104, 117, 158)),
    "th": Tables(0x801528DC, 145, 0x801553E8, 0x8015609C, 0x8015619C, 0x80155FC4, 18, ()),
    "ho": Tables(0x8015288C, 176, 0x80155CCC, 0x801571B4, 0x801572B4, 0x801570AC, 22, (137, 138)),
    "ls": Tables(0x80153044, 171, 0x80156308, 0x80157208, 0x80157340, 0x8015710C, 21, (124, 125)),
    "bf": Tables(0x80153A18, 171, 0x80156CDC, 0x80157CCC, 0x80157CEC, 0x80157BF4, 18, (81, 130), (114, 154, 155, 156)),
    "le": Tables(0x801537E4, 178, 0x80156CBC, 0x80157DCC, 0x80157EB0, 0x80157CC4, 22, (135, 136)),
    "dv": Tables(0x80153320, 161, 0x801562EC, 0x80156E38, 0x80156EE4, 0x80156D90, 14, (118, 119)),
}

# The button tables behind Tables.buttons, 24 bytes each.
BUTTON_TABLES = {"stand": 0x00, "crouch": 0x18, "jump": 0x30, "armed": 0x48, "armed crouch": 0x60, "armed jump": 0x78,
                 "behind": 0x90, "crouch behind": 0xA8, "armed behind": 0xC0, "armed crouch behind": 0xD8,
                 "run": 0xF0, "armed run": 0x108}
BUTTONS_SIZE = 0x120
_ROWS = {"": 0, "^": 1, ">": 2, "V": 3, "<": 4}
_COLUMNS = {"D": 0, "B": 1, "A": 2, "C": 3}

MOVE_FIELDS = {
    "flags": (0x00, "I"), "sequence": (0x04, "B"), "damage": (0x05, "b"), "push_level": (0x08, "h"), "reach": (0x0A, "h"),
    "speed": (0x0C, "h"), "safe": (0x0E, "h"), "routine": (0x10, "I"), "priority": (0x14, "B"), "reaction": (0x16, "h"),
    "recovery": (0x18, "B"), "startup": (0x19, "B"), "level": (0x1A, "B"), "blend": (0x1B, "B"), "push": (0x1C, "h"),
    "slowing": (0x26, "h"), "cancel": (0x28, "B"), "other": (0x2A, "h"),
}


def get_field(entry: bytes, name: str) -> int:
    at, kind = MOVE_FIELDS[name]
    return struct.unpack_from("<" + kind, entry, at)[0]


def move_name(entry: bytes) -> str:
    return entry[0x2C:0x4C].split(b"\0")[0].decode("latin-1").strip()


@dataclass
class Command:
    keys: str
    move: int
    flags: int
    timing: tuple[int, int] = (0, 0)
    window: int = 0                 # +0x30, with POWERED
    power: int = 3
    kind: int = 0
    odd: int = 0                    # +8, always 0 so far

    @classmethod
    def read(cls, data: bytes, at: int) -> "Command | None":
        length, move, flags, odd = struct.unpack_from("<hhII", data, at)
        if length == -1:
            return None
        keys = data[at + 0x0C:at + 0x2C].split(b"\0")[0].decode("latin-1")
        low, high, window, power, kind = struct.unpack_from("<hhiii", data, at + 0x2C)
        return cls(keys, move, flags, (low, high), window, power, kind, odd)

    def write(self) -> bytes:
        keys = self.keys.encode("latin-1")
        if not 0 < len(keys) < 32:
            raise ValueError(f"command {self.keys!r} does not fit the game's input buffer")
        return struct.pack("<hhII32shhiii", len(keys), self.move, self.flags, self.odd, keys, *self.timing, self.window,
                           self.power, self.kind)


@dataclass
class Step:
    """One move of a combination that the computer plays."""

    move: int
    flags: int
    needs_command: bool = True


class Fighter:
    """What one of the game's nine fighters can do, as his file has it."""

    def __init__(self, stem: str, plr: bytes) -> None:
        self.stem = stem
        self.plr = plr
        self.tables = TABLES[stem]
        at = self._at(self.tables.moves)
        self.moves = [bytes(plr[at + MOVE_SIZE * i:at + MOVE_SIZE * (i + 1)]) for i in range(self.tables.count)]
        self.commands: list[Command] = []
        at = self._at(self.tables.commands)
        while (command := Command.read(plr, at)) is not None:
            self.commands.append(command)
            at += COMMAND_SIZE
        at = self._at(self.tables.rows)
        self.rows = bytes(plr[at:at + 32])
        at = self._at(self.tables.buttons)
        self.buttons = bytes(plr[at:at + BUTTONS_SIZE])
        self.combinations: list[list[Step]] = []
        for i in range(self.tables.combination_count):
            steps_at, count, _always = struct.unpack_from("<IiI", plr, self._at(self.tables.combinations) + 12 * i)
            steps = [struct.unpack_from("<iIhh", plr, self._at(steps_at) + STEP_SIZE * k) for k in range(count)]
            self.combinations.append([Step(move, flags, index != -1) for move, flags, _length, index in steps])
        self._library: Library | None = None
        self._by_name = {}
        for i, entry in enumerate(self.moves):
            self._by_name.setdefault(move_name(entry).lstrip("_"), i)

    @staticmethod
    def _at(address: int) -> int:
        return address - PLR_BASE

    @property
    def library(self) -> Library:
        if self._library is None:
            self._library = Library.read(self.plr, LIBRARY_OFFSET)
        return self._library

    def fresh_library(self) -> Library:
        return Library.read(self.plr, LIBRARY_OFFSET)

    def find(self, name: str | int) -> int:
        if isinstance(name, int):
            return name
        try:
            return self._by_name[name.lstrip("_")]
        except KeyError:
            raise KeyError(f"{self.stem} has no move called {name!r}") from None


@dataclass
class _Move:
    entry: bytearray
    kept: int                       # the template's move whose live entry stays, -1 for one of our own
    changed: set[int] = field(default_factory=set)      # words that differ from it all the same
    shot: str = ""                  # what it sends out, one of the fighter's shots (arms.py)


SHOOT = 1                           # the routine of our own that does it, src/roster_shots.c


class MoveSet:
    """The tables of one roster fighter, starting from the template's."""

    def __init__(self, base: Fighter, fighters: Callable[[str], Fighter]) -> None:
        self.base = base
        self._fighters = fighters
        self.library = base.fresh_library()
        self.moves = [_Move(bytearray(entry), i) for i, entry in enumerate(base.moves)]
        self.commands = [Command(**vars(command)) for command in base.commands]
        self.rows = bytearray(base.rows)
        self.buttons = bytearray(base.buttons)
        self.combinations = [[Step(s.move, s.flags, s.needs_command) for s in steps] for steps in base.combinations]
        self.nears: tuple[int, int] | None = None       # how close the computer comes and how far it stays
        self.shots: list[str] = []                      # in the order of arms.bin
        self.strings: list[tuple[int, str, int]] = []   # after this move, this button, that move
        self.starts: dict[int, int] = {}                # the number of a sound that a move begins with
        self.parry: tuple[int, int] | None = None       # the move that sends shots back, and the sound of it
        self._taken: dict[tuple[str, int, float], int] = {}
        self.fit: Callable[[Movement], Movement] = lambda movement: movement     # to a body of another build

    # -- movements ------------------------------------------------------------------------------
    def _donor(self, reference: str) -> tuple[Fighter, int]:
        """`al:slide` or `al:109`; without a fighter, one of the template's own."""
        stem, _, name = reference.rpartition(":")
        fighter = self._fighters(stem) if stem else self.base
        return fighter, fighter.find(int(name) if name.isdigit() else name)

    def _take_sequence(self, fighter: Fighter, sequence: int, height: float) -> int:
        """Bring another fighter's animation over; his hips' height is brought to ours."""
        if fighter is self.base:
            return sequence
        key = (fighter.stem, sequence, height)
        if key not in self._taken:
            movement = fighter.library.movement(sequence)
            if abs(height - 1.0) > 0.005:
                for frame in movement:
                    frame.root = tuple(round(c * height) for c in frame.root)  # type: ignore[assignment]
            self._taken[key] = self.library.add(self.fit(movement))
        return self._taken[key]

    def _entry_from(self, reference: str, height: float) -> bytearray:
        fighter, index = self._donor(reference)
        entry = bytearray(fighter.moves[index])
        if fighter is not self.base:
            flags = get_field(entry, "flags")
            if flags & 2:
                raise ValueError(f"{reference}: plays on the opponent's side of a throw")
            struct.pack_into("<I", entry, 0, flags & ~1)            # no other move of the donor's
            struct.pack_into("<I", entry, 0x10, 0)                  # nor his program's code
        entry[4] = self._take_sequence(fighter, entry[4], height)
        return entry

    # -- changing moves -------------------------------------------------------------------------
    def put(self, move: _Move, **values: int) -> None:
        for name, value in values.items():
            at, kind = MOVE_FIELDS[name]
            struct.pack_into("<" + kind, move.entry, at, value)
            move.changed.add(at // 4)

    def change(self, index: int, **values: int) -> None:
        self.put(self.moves[index], **values)

    def fires(self, index: int | str, shot: str) -> None:
        """Let a move send out a shot of ours in place of what its routine did; "" for nothing."""
        move = self.moves[self.base.find(index)]
        move.shot = shot
        if not shot:
            self.put(move, routine=0)

    def replace(self, index: int | str, reference: str, height: float = 1.0, **values: int) -> int:
        """Give a move of the template another fighter's; its number, commands and buttons stay."""
        at = self.base.find(index)
        fighter, donor = self._donor(reference)
        if fighter is self.base:
            entry, kept = bytearray(self.moves[donor].entry), donor
            changed = set(self.moves[donor].changed)
        else:
            entry, kept, changed = self._entry_from(reference, height), -1, set()
        self.moves[at] = _Move(entry, kept, changed)
        self.put(self.moves[at], **values)
        return at

    def add(self, reference: str, height: float = 1.0, shot: str = "", **values: int) -> int:
        """Put a move behind the others."""
        if len(self.moves) >= 255:
            raise ValueError("a button table can name 255 moves at most")
        fighter, donor = self._donor(reference)
        if fighter is self.base:
            move = _Move(bytearray(self.moves[donor].entry), donor, shot=shot)
        else:
            move = _Move(self._entry_from(reference, height), -1, shot=shot)
        self.moves.append(move)
        self.put(move, **values)
        return len(self.moves) - 1

    def add_movement(self, name: str, movement: Movement, like: str, shot: str = "", **values: int) -> int:
        """A new movement with the manners of a move there is."""
        fighter, donor = self._donor(like)
        entry = bytearray(fighter.moves[donor])
        struct.pack_into("<I", entry, 0, get_field(entry, "flags") & ~3)
        struct.pack_into("<I", entry, 0x10, 0)
        entry[4] = self.library.add(movement)
        entry[0x2C:0x4C] = name.encode("ascii")[:31].ljust(32, b"\0")
        if len(self.moves) >= 255:
            raise ValueError("a button table can name 255 moves at most")
        self.moves.append(_Move(entry, -1, shot=shot))
        self.put(self.moves[-1], **values)
        return len(self.moves) - 1

    # -- commands and buttons -------------------------------------------------------------------
    def drop(self, *moves: int | str) -> None:
        """Take all commands away that lead to these moves, and what follows them."""
        gone = {self.base.find(move) for move in moves}
        starts = {(c.keys, c.flags & ARMED) for c in self.commands if c.move in gone}

        def follows(command: Command) -> bool:
            return any(command.keys.startswith(keys + ".") and command.flags & ARMED == armed and command.flags & FOLLOW
                       for keys, armed in starts)

        self.commands = [c for c in self.commands if c.move not in gone and not follows(c)]

    def drop_keys(self, keys: str, armed: bool | None = None) -> None:
        """Take a command and its continuations away."""
        self.commands = [c for c in self.commands
                         if not ((c.keys == keys or c.keys.startswith(keys + ".")) and
                                 (armed is None or bool(c.flags & ARMED) == armed))]

    def command(self, keys: str, move: int, armed: bool = False, last: bool = True, timing: tuple[int, int] | None = None,
                kind: int = 0, power: int = 3, after: int | None = None) -> None:
        """A way to do a move. Keys with a dot carry on from the part before it."""
        follow = "." in keys
        flags = (FOLLOW if follow else START | FRESH) | (LAST if last else 0) | (ARMED if armed else 0)
        if after is not None:
            flags |= AFTER_MOVE
            kind = after
        if timing is None:
            timing = (0, 0) if follow or "+" in keys or keys[-2:-1] in "ABCD" else (0, 8)
        if any(c.keys == keys and c.flags & ARMED == flags & ARMED for c in self.commands):
            self.drop_keys(keys, armed)
        self.commands.append(Command(keys, move, flags, timing, 0, power, kind))

    def follow_buttons(self) -> None:
        """A command such as `BC` counts while B's blow begins: whatever B does by now, with the weapon or without."""
        for command in self.commands:
            if command.flags & AFTER_MOVE and command.keys[0] in _COLUMNS:
                command.kind = self.buttons[BUTTON_TABLES["armed" if command.flags & ARMED else "stand"] + 4 + _COLUMNS[command.keys[0]]]

    def chains(self, armed: bool) -> list[str]:
        """The keys of the long chains to their ends, a space for each pause: `BC D CB D B C B`."""
        found = [c.keys for c in self.commands if bool(c.flags & ARMED) == armed and _CHAIN.fullmatch(c.keys)]
        return sorted({" ".join(part for part in keys.split(".") if part) for keys in found
                       if not any(other != keys and other.startswith(keys) for other in found)})

    def button(self, table: str, keys: str, move: int | str) -> None:
        """What a single button does: keys are a direction and a button, `>D`, or the button alone."""
        at = BUTTON_TABLES[table] + 4 + 4 * _ROWS[keys[:-1]] + _COLUMNS[keys[-1]]
        self.buttons[at] = self.base.find(move)

    def stance(self, armed: bool, row: int, move: int | str) -> None:
        self.rows[(16 if armed else 0) + row] = self.base.find(move)

    # -- the computer ---------------------------------------------------------------------------
    def combination(self, *steps: Step) -> None:
        self.combinations.append(list(steps))

    def armed_only(self) -> None:
        """Leave the computer only what it can do with the weapon in hand.

        It draws the weapon when it picks a combination for that, and puts it away again for one without.
        """
        armed = {c.move for c in self.commands if c.flags & ARMED}
        out: list[list[Step]] = []
        for i, steps in enumerate(self.combinations):
            kept: list[Step] = []
            for step in steps:
                if step.flags & 0x80 or not step.needs_command or step.move in armed:
                    step = Step(step.move, step.flags | 0x80, step.needs_command)
                    if i or step not in kept:
                        kept.append(step)
                elif i:
                    kept = []
                    break
            if kept or i < 4:
                if kept or not steps:
                    out.append(kept)
                else:
                    raise ValueError(f"{self.base.stem}: the computer's chain {i} cannot be done with the weapon")
        self.combinations = out

    def _checked_combinations(self) -> list[list[Step]]:
        """The game exits if the computer is to play a move that no command leads to."""
        ways = {(c.move, c.kind) for c in self.commands if not c.flags & AFTER_MOVE}
        ways |= {(c.move, -1) for c in self.commands if c.flags & AFTER_MOVE}

        def playable(step: Step) -> bool:
            return not step.needs_command or (step.move, -1) in ways or (step.move, step.flags >> 8 & 0xFF) in ways

        out: list[list[Step]] = []
        for i, steps in enumerate(self.combinations):
            if i == 0:                                              # single moves, any of them can go
                steps = [step for step in steps if playable(step)]
            elif not all(playable(step) for step in steps):
                if i < 4:                                           # the long chain and its two endings
                    raise ValueError(f"{self.base.stem}: the computer's chain {i} has lost its commands")
                continue
            out.append(steps)
        return out

    # -- writing --------------------------------------------------------------------------------
    def write(self) -> bytes:
        commands = sorted(self.commands, key=lambda c: (len(c.keys), c.keys.encode("latin-1")))
        for command in commands:
            if command.move != -1 and not 0 <= command.move < len(self.moves):
                raise ValueError(f"command {command.keys} leads to move {command.move}, which there is not")
        combinations = self._checked_combinations()

        parts: list[bytes] = []
        header = [len(self.moves), len(commands), len(combinations), sum(map(len, combinations))]
        moves = bytearray()
        for move in self.moves:
            mask = (1 << 19) - 1 if move.kept < 0 else sum(1 << word for word in move.changed)
            routine = SHOOT | self.shots.index(move.shot) << 8 if move.shot else 0
            moves += struct.pack("<hHI", move.kept, routine, mask) + move.entry
        parts.append(self.library.write())
        parts.append(bytes(moves))
        parts.append(b"".join(c.write() for c in commands) + struct.pack("<hh", -1, -1) + b"\0" * (COMMAND_SIZE - 4))
        parts.append(bytes(self.rows))
        parts.append(bytes(self.buttons))
        lists, steps, at = bytearray(), bytearray(), 0
        for combination in combinations:
            lists += struct.pack("<II", at, len(combination))
            for step in combination:
                steps += struct.pack("<iIhh", step.move, step.flags, 0, 0 if step.needs_command else -1)
            at += len(combination)
        parts.append(bytes(lists))
        parts.append(bytes(steps))
        pads = {"D": 0x10, "B": 0x20, "A": 0x40, "C": 0x80}
        parts.append(b"".join(struct.pack("<4H", first, pads[button], then, 0) for first, button, then in self.strings)
                     + b"".join(struct.pack("<4H", move, 0, sound, 0) for move, sound in sorted(self.starts.items()))
                     + (struct.pack("<2Hh2x", self.parry[0], 0x8000, self.parry[1]) if self.parry else b""))
        near, far = self.nears or (0, 0)
        size = 12 + 4 * 4 + 8 + 8 * len(parts)
        out = bytearray()
        table = bytearray()
        for part in parts:
            out += b"\0" * (-(size + len(out)) & 3)
            table += struct.pack("<II", size + len(out), len(part))
            out += part
        head = struct.pack("<4sII4I2I", b"OMOV", 2, size + len(out), *header, near, far) + bytes(table)
        assert len(head) == size
        return head + bytes(out)


# ---- measuring -----------------------------------------------------------------------------------
def joint_places(movement: Movement, bones: dict[int, tuple[int, int, int]], frame: int) -> dict[int, tuple[float, float, float]]:
    """Where the joints are in one frame; `bones` has each joint's place on its parent, 0 the pelvis's own."""
    from .anim import TK_PARENT, _apply

    pose = movement_pose(movement[frame], 1.0)
    out: dict[int, tuple[float, float, float]] = {}
    for joint, parent in TK_PARENT.items():
        if parent < 0:
            out[joint] = tuple(bones[0][i] + pose.pelvis[i] for i in range(3))  # type: ignore[assignment]
        else:
            moved = _apply(pose.world[parent], bones[joint])  # type: ignore[arg-type]
            out[joint] = tuple(out[parent][i] + moved[i] for i in range(3))  # type: ignore[assignment]
    return out


__all__ = ["Command", "Fighter", "MoveSet", "Step", "TABLES", "Frame", "STAY", "turn_matrix", "joint_places"]


def moves_named(fighter: Fighter, names: Iterable[str]) -> list[int]:
    return [fighter.find(name) for name in names]
