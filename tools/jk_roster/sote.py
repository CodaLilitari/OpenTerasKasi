"""The characters of Shadows of the Empire: who they are, what they carry and how each fights.

Fourteen from the PC version, for a player who has it. figures.py says where they are in its files and gives them
Jedi Knight's skeleton. They stand, aim and strike with their own animations as far as they have any; the rest comes
from the nine fighters of Teräs Käsi. Nothing here holds game data: only names, colors and numbers.
"""
from __future__ import annotations

from dataclasses import replace
from typing import Callable

from .fighters import gunman, throws
from .styles import (BLADE, FAR, LEFT_HAND, MIDDLE, NEAR, RIGHT_HAND, SHOTS, SOUND_AWAY, SOUND_DRAW, SOUND_HIT, SOUND_SWING,
                     VERY_FAR, Style)
from .types import FighterSpec

GROUP = "SOTE"
# A metre is as long in all of them: the programs show their bodies in different sizes (styles.SIZE).
_METRE = {"hs": 1.0, "bf": 1.0, "ch": 0.87, "dv": 0.918, "al": 1.053, "ls": 1.053}

_TROOPER = {0: ["v-hey.wav"], 1: ["v-you.wav"], 2: ["v-blast.wav"], 3: ["trprdie2.wav"], 4: ["trprdie4.wav"], 5: ["v-there.wav"],
            6: ["v-stop.wav"], 7: ["v-hey2.wav"]}
_WAMPA = {0: ["creatatk.wav"], 1: ["creatatk.wav"], 2: ["wamproar.wav"], 3: ["creatdie.wav"], 4: ["creatdie.wav"], 5: ["wamproar.wav"],
          6: ["creatlrk.wav"], 7: ["creatlrk.wav"]}
_DASH = {0: ["jump-1.wav"], 1: ["hero.wav"], 2: ["hero.wav"], 3: ["hero.wav"], 4: ["death2.wav"], 7: ["jump-1.wav"]}
_IG88 = {2: ["ig88tlk1.wav"], 5: ["ig88tlk1.wav"], 6: ["ig88tlk1.wav"]}
_GUARD = {0: ["gardstik.wav"], 1: ["gardstik.wav"], 2: ["gardroar.wav"], 3: ["garddeth.wav"], 4: ["garddeth.wav"], 5: ["gardroar.wav"],
          6: ["gardroar.wav"], 7: ["gardstik.wav"]}
_DROID = {0: ["droidup1.wav"], 1: ["droidup3.wav"], 2: ["droidup1.wav"], 3: ["droiddn2.wav"], 4: ["droiddn4.wav"], 5: ["droidup3.wav"],
          6: ["droidup1.wav"], 7: ["dr-hyd-1.wav"]}


def _who(id: str, name: str, figure: str, template: str, tint: tuple[int, int, int], voice: dict[int, list[str]], weapon: str = "",
         size: float = 1.0) -> FighterSpec:
    return FighterSpec(id=id, name=name, group=GROUP, source_game="sote", model_3do=figure, template=template,
                       scale_mul=round(_METRE[template] * size, 4), ambient_rgb=(24, 24, 28), alt_tint_rgb=tint, saber_rgb=None, flags=3,
                       snd_primary="", snd_game="sote", voice_clips=voice, weapon=weapon, own_body=True,
                       unarmed=not weapon and template != "al")


SPECS: list[FighterSpec] = [
    _who("dash_rendar", "DASH RENDAR", "dash", "hs", (255, 215, 175), _DASH, "outrider"),
    _who("snowtrooper", "SNOWTROOPER", "snowtrooper", "bf", (200, 215, 255), _TROOPER, "sote_e11"),
    _who("stormtrooper", "STORMTROOPER", "stormtrooper", "hs", (225, 205, 170), _TROOPER, "sote_e11"),
    _who("coruscant_guard", "CORUSCANT GRD", "guard", "ch", (190, 200, 255), _TROOPER, "sote_e11"),
    _who("sote_commando", "ARMY COMMANDO", "commando", "bf", (255, 225, 180), _TROOPER, "sote_e11"),
    _who("sote_boba", "BOBA FETT", "boba", "bf", (255, 210, 180), {}, "sote_e11"),
    _who("train_guard", "TRAIN GUARD", "train_guard", "ch", (190, 210, 255), _GUARD),
    _who("ig88", "IG-88", "ig88", "ch", (255, 205, 165), _IG88, "ig88"),
    _who("assassin_droid", "ASSASSIN DROID", "assassin", "ch", (180, 200, 255), _DROID),
    _who("palace_droid", "PALACE DROID", "palace_droid", "al", (255, 215, 150), _DROID),
    _who("wampa", "WAMPA", "wampa", "ch", (205, 220, 255), _WAMPA),
    _who("brown_wampa", "BROWN WAMPA", "brown_wampa", "ch", (225, 205, 190), _WAMPA),
    _who("gladiator_droid", "GLADIATOR", "gladiator", "ch", (190, 215, 255), _DROID),
    _who("loader_droid", "LOADER DROID", "loader", "ch", (255, 215, 160), _DROID),
]


# ---- what they share -------------------------------------------------------------------------------
def soldier(s: Style, slow: int = 9) -> int:
    """The Empire's infantry: the rifle at the shoulder."""
    shot = gunman(s, "trSt", "trSh", aim=3, slow=slow, at=2)
    return shot


def beast(s: Style) -> None:
    """No weapon and none wanted: what draws one roars instead."""
    s.stand("waSt", armed=False)


# ---- who does what ---------------------------------------------------------------------------------
def dash(s: Style) -> None:
    """Shoots from the hip."""
    gunman(s, "shoo", "shoo", aim=2, slow=8, at=8)
    s.chain("hs")


def snowtrooper(s: Style) -> None:
    """The rifle at the shoulder."""
    soldier(s)
    s.chain("hs")


def stormtrooper(s: Style) -> None:
    """The rifle at the shoulder."""
    soldier(s)
    s.chain("hs")


def guard(s: Style) -> None:
    """The rifle at the shoulder."""
    soldier(s)
    s.chain("ch")


def boba(s: Style) -> None:
    """The bounty hunter."""
    gunman(s, "BSTD", "BSHT", aim=2, slow=8, at=9)
    s.chain("bf", after="r_punch")


def ig88(s: Style) -> None:
    """Never misses."""
    gunman(s, "IAIM", "ISHT", aim=2, slow=8, at=9)
    s.chain("ch")


def train_guard(s: Style) -> None:
    s.stand("tgOu", armed=False)


def assassin(s: Style) -> None:
    s.stand("a2Sh", armed=False, end=1)


def palace(s: Style) -> None:
    s.stand("a1St", armed=False)


def wampa(s: Style) -> None:
    beast(s)


def gladiator(s: Style) -> None:
    s.stand("GDUP", armed=False, end=0.5)


def loader(s: Style) -> None:
    pass


STYLES: dict[str, Callable[[Style], None]] = {
    "dash_rendar": dash, "snowtrooper": snowtrooper, "stormtrooper": stormtrooper, "coruscant_guard": guard, "sote_commando": snowtrooper,
    "sote_boba": boba, "train_guard": train_guard, "ig88": ig88, "assassin_droid": assassin, "palace_droid": palace, "wampa": wampa,
    "brown_wampa": wampa, "gladiator_droid": gladiator, "loader_droid": loader}
