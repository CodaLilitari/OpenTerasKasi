"""Putting a roster fighter's moveset together: the machinery. The thirty fighters are in fighters.py.

Each starts from one of the nine programs of Teräs Käsi and gets moves of his own: animations of Jedi Knight's and
Mysteries of the Sith's, moves of the other eight fighters, and the weapons and Force powers that he has there.
Moves are mostly changed in place: the number stays, and with it the buttons, the commands and what the computer
does with it.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

from . import anim
from .arms import HAND, Pictures, Shot, write_arms
from .moves import AFTER_MOVE, ARMED, START, Command, Fighter, MoveSet, Step, get_field
from .sabers import SABERS
from .sith import SithAssets
from .sounds import Sounds
from .tk_disc import TemplateRig, parse_bmd_bytes
from .types import FighterSpec
from .weapons import HOLDS, Weapon

UNITS = 1720.0 / 1.022              # a metre of Jedi Knight's on the skeletons (bmd.py scales the bodies to it)
BLADE, RIGHT_HAND, LEFT_HAND = (0x11, 0x12, 0x13, 0x14), (0x0C, 0x0D), (0x0F, 0x10)
RIGHT_FOOT, LEFT_FOOT = (0x02, 0x03), (0x05, 0x06)
SECOND_BLADE = (0x15, 0x16, 0x17)   # Boc's, which the game does not know (bmd.py, src/roster_moves.c)

# What a template's program does with a body, read from the running game: its size (4096 is 1) and what a
# movement's height is multiplied by.
SIZE = {"ho": 2748, "hs": 2748, "al": 2610, "ch": 3160, "ls": 2610, "bf": 2748, "dv": 2995}
STRETCH = {"ls": 1 + 800 / 4096, "ch": 1 + 800 / 4096}
# The places of a template's own sounds: a swing or shot, a hit, drawing the weapon, putting it away.
SOUND_SWING, SOUND_HIT = 8, 9
SOUND_DRAW = {"hs": 11, "ch": 11, "ls": 11, "dv": 11, "bf": 15}
SOUND_AWAY = {"hs": 10, "ch": 10, "ls": 10, "dv": 10, "bf": 14}
# The template's move for: a shot ahead, up, at an angle, crouching, and something thrown.
SHOTS = {"hs": (115, 114, 113, 121, 118), "ch": (158, 104, 103, 117, 111), "bf": (156, 155, 154, 114, 120)}

# How a computer player picks a move: by the distance.
NEAR, MIDDLE, FAR, VERY_FAR, ANY = 0x80000, 0x100000, 0x180000, 0x200000, 0


@dataclass
class Act:
    """An animation of Jedi Knight's on this skeleton, with what its markers say."""

    frames: anim.Movement
    cuts: list[tuple[int, int]]     # when a blow strikes
    now: int | None                 # when a weapon fires
    halves: list[int]               # where an animation with several blows can be taken apart
    own: bool = True                # the one that was asked for, not what the other game has instead


@dataclass
class Built:
    """What goes into the fighter's folder of the pack."""

    moves: bytes
    arms: bytes
    sounds: bytes
    list: list[tuple[str, str, bool]]                   # the keys, what they do, and whether that takes power
    about: str                      # a line on how he fights


class Style:
    """One fighter's moves, shots and sounds while they are put together."""

    def __init__(self, spec: FighterSpec, assets: SithAssets, fighters: Callable[[str], Fighter],
                 weapon: Weapon | None, model: bytes, rig: TemplateRig) -> None:
        self.spec, self.assets, self.weapon = spec, assets, weapon
        self.m = MoveSet(fighters(spec.template), fighters)
        self.body = anim.Body.of(parse_bmd_bytes(model)[4], STRETCH.get(spec.template, 1.0), base=spec.id == "loader_droid")
        self.barrel = HOLDS[spec.template][0] if weapon else None
        self.pictures = Pictures(assets)
        self.sounds = Sounds(assets, spec.snd_game)
        self.figure = assets.figure(spec.model_3do) if spec.source_game == "sote" else None
        self.shots: dict[str, Shot] = {}
        self.list: list[tuple[str, str, bool]] = []
        self.guard: anim.Movement | None = None         # his stance, one picture
        saber = SABERS.get(spec.saber)
        self.left = bool(saber and saber.left)
        node = saber.hilts[0][2] if saber else ""
        self.own_saber = (node, "k_lhand" if self.left else "k_rhand") if node else None
        if self.figure and self.figure.cloth:
            from .sith import CLOTH_JOINT
            self.m.library.widen(CLOTH_JOINT + 1)
        if saber and saber.second:
            self.m.library.widen(SECOND_BLADE[-1] + 1)
        if spec.own_body or self.left:
            self._refit(rig)
        for name, shot in (weapon.shots if weapon else {}).items():
            self.shot(name, shot)

    # -- a body of his own --------------------------------------------------------------------------
    def _refit(self, rig: TemplateRig) -> None:
        """Bring the game's animations to a body that is not the template's: short legs, or a weapon on the left."""
        stretch = STRETCH.get(self.spec.template, 1.0)
        places = {bone & 0xFFF: tuple(float(c) for c in rig.bone_pos[bone]) for bone in (0x1000 + j for j in range(7))}
        x0, x1, y0, _, z0, z1 = rig.bone_bboxes[0x1003]
        sole = [(x, float(y0), z) for x in (float(x0), float(x1)) for z in (float(z0), float(z1))]
        other = anim.Body({0: -1, 1: 0, 2: 1, 3: 2, 4: 0, 5: 4, 6: 5}, places, {3: sole, 6: sole}, stretch)  # type: ignore[arg-type]

        def fit(movement: anim.Movement) -> anim.Movement:
            if self.spec.own_body:
                self.body.fit(movement, other)
            return anim.mirror(movement) if self.left else movement

        self.m.fit = fit
        library = self.m.library
        for index in range(len(library)):
            library.exchange(index, fit(library.movement(index)))

    # -- Jedi Knight's animations -------------------------------------------------------------------
    def read(self, names: str, pace: float = 1.0, start: float = 0.0, end: float | None = None, legs: str = "") -> Act:
        """An animation on this skeleton, its feet on the ground; `a|b` takes the first that the archives have, whole if not a.

        `legs` takes the hips and legs from a move of the game's, for the bosses whose animations have none.
        """
        for choice, name in enumerate(names.split("|")):
            try:
                key = self._key(name)
                break
            except (FileNotFoundError, KeyError):
                continue
        else:
            raise KeyError(f"{self.spec.id}: no animation {names}")
        if choice:
            start, end = 0.0, None
        last = key.frames - 1 if end is None else end
        frames = self.body.ground(anim.key_movement(key, UNITS, 30.0 / pace, start, last, self.m.library.joints,
                                                    barrel=self.barrel, saber=self.own_saber))
        if self.spec.id == "loader_droid":
            from .loader import stroke
            stroke(self, frames, name, start, last)
        if legs:
            fighter, index = self.m._donor(legs)
            frames = anim.layer(frames, fighter.library.movement(get_field(fighter.moves[index], "sequence")), 0.2)

        def at(frame: float) -> int:
            return max(0, min(len(frames) - 1, round((frame - start) * 30.0 / pace / key.fps)))

        cuts, halves, opened, now = [], [], None, None
        for frame, kind in sorted(key.markers):
            if kind == 4:
                if cuts and len(halves) < len(cuts):
                    halves.append((cuts[-1][1] + at(frame)) // 2)
                opened = at(frame)
            elif kind == 5 and opened is not None:
                cuts.append((opened, max(opened + 1, at(frame))))
                opened = None
            elif kind == 14 and cuts:
                halves.append(at(frame))
            elif kind == 3 and now is None:
                now = at(frame)
        return Act(frames, cuts, now, halves, choice == 0)

    def _key(self, name: str):
        """One of his own animations, or one of Jedi Knight's."""
        if self.figure is not None and name in self.figure.animations:
            return self.figure.key(name)
        return anim.parse_key(self.assets.read_key(name, self.spec.snd_game))

    def _place(self, slot: int | str | None, name: str, movement: anim.Movement, like: str, shot: str,
               values: dict[str, int]) -> int:
        """A movement in place of a move of the template's, or behind the others."""
        if slot is None:
            return self.m.add_movement(name, movement, like, shot, **values)
        index = self.m.base.find(slot)
        move = self.m.moves[index]
        self.m.put(move, sequence=self.m.library.add(movement), **values)
        if shot:
            move.shot = shot
        return index

    def _reach(self, movement: anim.Movement, joints: tuple[int, ...], hit: tuple[int, int], push: int) -> int:
        """What the game notes as a blow's reach: the farthest that it strikes, half a body, and the way there."""
        there = [j for j in joints if j in self.body.parents]
        far = max(self.body.ahead(movement[i], j) for i in range(hit[0], hit[1] + 1) for j in there)
        return max(900, min(4200, round(far * SIZE[self.spec.template] / 4096 + 370 + push * hit[0] / 8)))

    def blow(self, slot: int | str | None, names: str, damage: int, level: int = 2, reaction: int = -1, part: int | None = None,
             pace: float = 1.0, push: int = 48, hit: tuple[int, int] | None = None, free: int | None = None, start: float = 0.0,
             end: float | None = None, joints: tuple[int, ...] = BLADE, like: str = "ls:overhead_saber", trail: bool | None = None,
             air: tuple[int, int, int] | None = None, legs: str = "", turn: float = 0.0, **values: int) -> int:
        """A blow with an animation of Jedi Knight's. The .key says when it strikes; `part` takes one blow out of several.

        level 1 low, 2 mid, 3 high, 4 from above; `air` leaves the ground from one frame to another, so high; `turn` is
        how many degrees he has to face to his left for it to go where the opponent is.
        """
        act = self.read(names, pace, start, end, legs)
        movement, cuts = act.frames, act.cuts
        if not act.own:
            hit, turn = None, 0.0
        if turn:
            anim.face(movement, turn)
        if part is not None and len(cuts) > 1:
            first = 0 if part == 0 else act.halves[part - 1]
            last = len(movement) - 1 if part >= len(cuts) - 1 else act.halves[part]
            cut = cuts[part]
            movement = anim.part(movement, first, last)
            hit = hit or (cut[0] - first, cut[1] - first)
            if last < len(act.frames) - 1 and self.guard:   # back to the stance if nothing follows
                movement = anim.join(movement, self.guard, ease=9)
        hit = hit or (cuts[0] if cuts else (len(movement) // 3, len(movement) // 2))
        if air:
            anim.leap(movement, *air)
        free = max(1, min(len(movement) - 4, hit[1] + 2 if free is None else free))
        if trail if trail is not None else joints[:len(BLADE)] == BLADE and self.weapon is None:
            ends = (0x10 if self.left else 0x0D, 0x13) + SECOND_BLADE[1:]
            anim.mark(movement, ends if SECOND_BLADE[-1] in joints else ends[:2], max(0, hit[0] - 2), hit[1] + 2, 4)
        anim.mark(movement, joints, hit[0], hit[1], 2)
        anim.bound_until(movement, free)
        # Nothing touches the victim again until the blow is through him: a long one would land twice.
        given = dict(damage=damage, level=level, reaction=reaction, startup=hit[0], recovery=len(movement) - 1 - hit[1],
                     push=push, safe=max(6, hit[1] - hit[0] + 3), speed=-1, slowing=0, reach=self._reach(movement, joints, hit, push), blend=5, routine=0,
                     cancel=max(1, len(movement) - 1 - free))
        if slot is not None:
            like = str(self.m.base.find(slot))
        return self._place(slot, names.split("|")[0], movement, like, "", {**given, **values})

    # -- the stance ---------------------------------------------------------------------------------
    def stand(self, names: str, block: str = "", armed: bool = True, longest: int = 90, legs: str = "", start: float = 0.0,
              end: float | None = None) -> None:
        """His own stance, and the game's steps, hops and crouch with his arms held that way."""
        act = self.read(names, 1.0, start, end, legs)
        frames = act.frames if len(act.frames) <= longest else anim.resample(act.frames, longest)
        if len(frames) < 12:
            frames = anim.still(frames, 0, 30)
        self.guard = anim.still(frames, 0, 1)
        rows = self.m.base.rows[16:] if armed else self.m.base.rows[:16]
        for row in range(8):
            donor = rows[row]
            movement = frames
            if row:
                steps = self.m.library.movement(get_field(self.m.moves[donor].entry, "sequence"))
                movement = anim.layer(anim.still(frames, 0, len(steps)), steps, 0.35)
            self._own_row(armed, row, donor, movement)
        if block:
            guard = self.read(block, legs=legs).frames
            for row in (8, 9):
                donor = rows[row]
                count = self.m.library.frames(get_field(self.m.moves[donor].entry, "sequence"))
                guarding = anim.resample(guard, count)
                self._own_row(armed, row, donor, guarding if legs else self.body.ground(guarding))

    def _own_row(self, armed: bool, row: int, donor: int, movement: anim.Movement) -> None:
        index = self.m.add(str(donor))
        old = self.m.library.movement(get_field(self.m.moves[donor].entry, "sequence"))
        movement[0].root_marks = old[0].root_marks          # when another move may follow is the game's
        if len(old) == len(movement):
            for frame, there in zip(movement, old):
                frame.root_marks = there.root_marks
        self.m.change(index, sequence=self.m.library.add(movement))
        self.m.rows[(16 if armed else 0) + row] = index

    def pose(self, slot: int, names: str, longest: int = 100, pace: float = 1.0, end: float | None = None,
             legs: str = "", *, keep_timing: bool = False) -> None:
        """Replace the motion. Keep a scripted move's length and event marks when its routine needs them."""
        frames = self.read(names, pace, 0.0, end, legs).frames
        old = self.m.library.movement(get_field(self.m.moves[slot].entry, "sequence"))
        count = len(old) if keep_timing else max(len(old), min(longest, len(frames)))
        if len(frames) != count:
            frames = anim.resample(frames, count)
        for frame, there in zip(frames, old):
            frame.root_marks = there.root_marks
            if count == len(old):
                frame.marks = list(there.marks)
        self.m.change(slot, sequence=self.m.library.add(frames))

    # -- keys -----------------------------------------------------------------------------------------
    def tell(self, keys: str, what: str, power: bool = False) -> None:
        """A line for the list of moves, in place of one with the same keys; `power`: it takes some from the bar."""
        if what:
            self.list = [line for line in self.list if line[0] != keys] + [(keys, what, power)]

    def on(self, keys: str, move: int | str, what: str = "", armed: bool | None = True, kind: int = 1, power: int = 0) -> None:
        """A command leads to a move; `armed` None: with the weapon and without."""
        index = self.m.base.find(move)
        for way in (True, False) if armed is None else (armed,):
            self.m.command(keys, index, armed=way, kind=kind, power=power)
        self.tell(keys, what)

    def press(self, keys: str, move: int | str, what: str = "", table: str = "armed") -> None:
        """A button, with a direction or without, leads to a move."""
        self.m.button(table, keys, move)
        self.tell("+".join((keys[:-1], keys[-1])) if len(keys) > 1 else keys, what)

    def string(self, keys: str, *moves: int | str, what: str = "", odds: int = 30, where: int = NEAR, armed: bool = True) -> None:
        """Blows that follow one another, a button each: the first is what that button does already."""
        found = [self.m.base.find(move) for move in moves]
        for i, then in enumerate(found[1:]):
            self.m.strings.append((found[i], keys[i + 1], then))
        self.tell(" ".join(keys), what)
        side = 0x80 if armed else 0
        self.m.combination(Step(found[0], odds | side | where, False), *(Step(move, 90 | side, False) for move in found[1:]))

    def plays(self, move: int | str, odds: int, where: int = ANY, armed: bool = True, kind: int | None = None,
              after: tuple[int | str, int] | None = None) -> None:
        """Let the computer use a move: `kind` as in its command, None for one that a button does."""
        side = 0x80 if armed else 0
        steps = [Step(self.m.base.find(move), min(odds, 127) | side | (kind or 0) << 8 | where, kind is not None)]
        if after:
            steps.append(Step(self.m.base.find(after[0]), min(after[1], 127) | side, True))
        self.m.combination(*steps)

    def sounds_as(self, move: int | str, name: str) -> None:
        """A recording that a move begins with, beside what the game plays for it."""
        number = self.sounds.number(name)
        if number >= 0:
            self.m.starts[self.m.base.find(move)] = number

    # -- weapons and Force powers -----------------------------------------------------------------------
    def shot(self, name: str, shot: Shot) -> str:
        self.shots[name] = shot
        self.m.shots = list(self.shots)
        return name

    def act(self, slot: int | str | None, names: str, shot: str, pace: float = 1.0, at: int | None = None, aim: int = 0,
            free: int | None = None, start: float = 0.0, end: float | None = None, joint: int | None = None,
            like: str = "hs:shoot_gun_straight", legs: str = "", turn: float = 0.0, **values: int) -> int:
        """An animation that sends something out: when its marker says so, or at frame `at`, after `aim` still ones."""
        act = self.read(names, pace, start, end, legs)
        now = at if at is not None else act.now if act.now is not None else len(act.frames) // 3
        movement = act.frames
        if turn:
            anim.face(movement, turn)
        if aim:
            movement = anim.join(anim.still(movement, 0, aim), movement)
            now += aim
        now = max(1, min(now, len(movement) - 2))
        kind = self.shots.get(shot)
        lasts = kind.life if kind is not None and kind.way == "arc" else 0
        if lasts:                                           # the hands stay out for as long as it flows
            movement = anim.part(movement, 0, now) + anim.still(movement, now, lasts - 2) + anim.part(movement, now + 1)
        anim.mark(movement, (HAND if joint is None else joint,), now, now, 8)
        free = max(1, min(len(movement) - 3, now + max(9, lasts + 2) if free is None else free))
        anim.bound_until(movement, free)
        given = dict(speed=-1, slowing=0, blend=4, push=0, cancel=len(movement) - 1 - free)
        return self._place(slot, names.split("|")[0], movement, like, shot, {**given, **values})

    def sends(self, move: int | str, shot: str, at: int, joint: int = HAND) -> None:
        """One of the game's moves sends something of ours out at frame `at`."""
        index = self.m.base.find(move)
        movement = self.m.library.movement(get_field(self.m.moves[index].entry, "sequence"))
        anim.mark(movement, (joint,), at, at, 8)
        self.m.change(index, sequence=self.m.library.add(movement))
        self.m.fires(index, shot)

    def power(self, keys: str, what: str, names: str, name: str, shot: Shot, odds: int = 35, where: int = ANY, **values) -> int:
        """A Force power: a command with the weapon and without."""
        self.shot(name, shot)
        index = self.act(None, names, name, like=values.pop("like", "ls:jedi_blade_throw01"), damage=0, reaction=-1, **values)
        self.on(keys, index, armed=None)
        self.tell(keys, what, shot.power > 0)
        for armed in (True, False):
            self.plays(index, odds, where, armed, 1)
        return index

    # -- other fighters' moves ----------------------------------------------------------------------------
    def take(self, **moves: str) -> None:
        """Moves of the template's (by name) replaced with other fighters': name="al:crescent_kick"."""
        for slot, reference in moves.items():
            self.m.replace(slot, reference)

    def swap(self, slot: int | str, reference: str, **values: int) -> int:
        return self.m.replace(slot, reference, **values)

    def chain(self, donor: str, after: int | str | None = None, armed: bool | None = None) -> None:
        """Another fighter's long chain of blows, with its commands and what the computer does with it.

        `after`: this fighter's own move that it follows, for the ones that begin with a single button. With the
        weapon in hand, without, or both (None; the computer then does it with the weapon).
        """
        m = self.m
        fighter = m._fighters(donor)
        lists = fighter.combinations[1:4]
        wanted = [c for c in fighter.commands if any(c.move == s.move and s.needs_command for steps in lists for s in steps)]
        begins = [c for c in fighter.commands if c.flags & START
                  and any(w.keys == c.keys or w.keys.startswith(c.keys + ".") for w in wanted)]
        prefix = max(begins, key=lambda c: sum(w.keys.startswith(c.keys) for w in wanted)).keys
        commands = [c for c in fighter.commands if c.keys == prefix or c.keys.startswith(prefix + ".")]
        first = m.base.find(after) if after is not None else None
        for own in {step.move for steps in m.base.combinations[1:4] for step in steps if step.needs_command}:
            m.commands = [c for c in m.commands if c.move != own]
        ways = (True, False) if armed is None else (armed,)
        for way in ways:
            m.drop_keys(prefix, way)
        number: dict[int, int] = {}

        def ours(move: int, needs_command: bool = True) -> int:
            if move not in number:
                number[move] = first if not needs_command and first is not None else m.add(f"{donor}:{move}")
            return number[move]

        for steps in lists:
            for step in steps:
                ours(step.move, step.needs_command)
        for c in commands:
            for way in ways:
                kind = c.kind
                if c.flags & AFTER_MOVE:
                    kind = first if first is not None else ours(c.kind)
                m.commands.append(Command(c.keys, ours(c.move), c.flags & ~ARMED | (ARMED if way else 0), c.timing, c.window,
                                          c.power, kind, c.odd))
        side = 0x80 if ways[0] else 0
        m.combinations[1:4] = [[Step(ours(s.move, s.needs_command), s.flags & ~0x80 | side, s.needs_command) for s in steps]
                               for steps in lists]

    # -- done -----------------------------------------------------------------------------------------------
    def built(self, voices: bool = True) -> Built:
        self.m.shots = list(self.shots)
        self.m.follow_buttons()
        if self.weapon or self.spec.saber:
            self.m.armed_only()
        arms = write_arms(self.shots, self.pictures, self.sounds.number)
        if voices:
            self.sounds.voices(self.spec)
        chains = self.m.chains(bool(self.weapon or self.spec.saber) or self.spec.template == "al")
        if chains:
            self.tell(" or ".join(f"~{keys}" for keys in chains), "the long chain; two that stand together come quickly")
        return Built(self.m.write(), arms, self.sounds.write(), self.list, "")


def build_style(spec: FighterSpec, assets: SithAssets, fighters: Callable[[str], Fighter], weapon: Weapon | None,
                model: bytes, rig: TemplateRig, voices: bool = True) -> Built | None:
    from . import fighters as jedi_knight, sote

    make = (sote if spec.source_game == "sote" else jedi_knight).STYLES.get(spec.id)
    if make is None:
        return None
    style = Style(spec, assets, fighters, weapon, model, rig)
    make(style)
    built = style.built(voices)
    built.about = (make.__doc__ or "").strip()
    return built


__all__ = ["Act", "Built", "Style", "build_style"]
