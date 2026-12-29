"""How the roster's fighters fight.

Each starts from one of the nine programs of Teräs Käsi and gets a moveset of his own: moves of the other eight,
animations of Jedi Knight's, and the weapons and Force powers that he has in the two games. Who carries what
follows the computer's characters there (the `weapon=` of their templates, the bosses' scripts) and MotS's
multiplayer personalities.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

from . import anim
from .arms import AGAIN, BOTH_HANDS, HAND, NO_FLASH, OTHER_HAND, Pictures, Shot, doubled, light, write_arms
from .moves import Fighter, MoveSet, Step
from .sith import SithAssets
from .sounds import Sounds
from .types import FighterSpec
from .weapons import Weapon

UNITS = 1720.0 / 1.022              # a metre of Jedi Knight's on the skeletons (bmd.py scales the bodies to it)
WEAPON_JOINTS, HAND_JOINTS, FOOT_JOINTS = (0x11, 0x12, 0x13, 0x14), (0x0C, 0x0D), (0x02, 0x03)


@dataclass
class Built:
    """What goes into the fighter's folder of the pack."""

    moves: bytes
    arms: bytes
    sounds: bytes
    list: list[tuple[str, str]]     # the keys and what they do, for the players


class Style:
    """One fighter's moves, shots and sounds while they are put together."""

    def __init__(self, spec: FighterSpec, assets: SithAssets, fighters: Callable[[str], Fighter],
                 weapon: Weapon | None) -> None:
        self.spec, self.assets = spec, assets
        self.m = MoveSet(fighters(spec.template), fighters)
        self.pictures = Pictures(assets)
        self.sounds = Sounds(assets, spec.snd_game)
        self.shots: dict[str, Shot] = {}
        self.list: list[tuple[str, str]] = []
        self.weapon = weapon
        for name, shot in (weapon.shots if weapon else {}).items():
            self.shot(name, shot)

    def shot(self, name: str, shot: Shot) -> str:
        self.shots[name] = shot
        self.m.shots = list(self.shots)
        return name

    # -- Jedi Knight's animations -------------------------------------------------------------------
    def key(self, name: str, start: float = 0.0, end: float | None = None, legs: str = "", lean: float = 0.0) -> anim.Movement:
        """A .key on this skeleton; `legs` takes the hips and legs from a move of the game's."""
        movement = anim.key_movement(anim.parse_key(self.assets.read_key(name, self.spec.snd_game)), UNITS, start=start, end=end,
                                     joints=self.m.library.joints)
        if legs:
            fighter, index = self.m._donor(legs)
            movement = anim.layer(movement, fighter.library.movement(fighter.moves[index][4]), lean)
        return movement

    def strike(self, name: str, movement: anim.Movement, hit: tuple[int, int], free: int, like: str,
               joints: tuple[int, ...] = WEAPON_JOINTS, trail: bool = False, **values: int) -> int:
        """A blow with an animation of our own: `hit` its first and last frame, `free` when another move may follow."""
        if trail:
            anim.mark(movement, (0x0D, 0x13), max(0, hit[0] - 2), hit[1] + 2, 4)
        anim.mark(movement, joints, hit[0], hit[1], 2)
        anim.bound_until(movement, free)
        return self.m.add_movement(name, movement, like, startup=hit[0], recovery=len(movement) - hit[1], **values)

    def tell(self, keys: str, what: str) -> None:
        self.list.append((keys, what))

    def built(self) -> Built:
        self.m.shots = list(self.shots)
        arms = write_arms(self.shots, self.pictures, self.sounds.number)
        for slot, names in self.spec.voice_clips.items():
            self.sounds.instead(slot, names)
        return Built(self.m.write(), arms, self.sounds.write(), self.list)


# ---- the fighters --------------------------------------------------------------------------------
def rifleman(s: Style) -> None:
    """A long gun in Chewbacca's hands: the triggers in the place of his bowcaster."""
    m = s.m
    m.fires("chew_shoot_rifle_straight", "fire")
    m.fires("chew_shoot_rifle_45", "fire")
    m.fires("shoot_rifle_90", "fire")
    m.fires("chew_crouch_shoot_rifle_straigh", "fire")


def bossk(s: Style) -> None:
    rifleman(s)


STYLES: dict[str, Callable[[Style], None]] = {"bossk": bossk}


def build_style(spec: FighterSpec, assets: SithAssets, fighters: Callable[[str], Fighter],
                weapon: Weapon | None) -> Built | None:
    make = STYLES.get(spec.id)
    if make is None:
        return None
    style = Style(spec, assets, fighters, weapon)
    make(style)
    return style.built()
