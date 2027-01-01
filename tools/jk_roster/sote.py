"""The characters of Shadows of the Empire: who they are, what they carry and how each fights.

Fifteen from the PC version, for a player who has it. figures.py says where they are in its files and gives them
Jedi Knight's skeleton. They stand, aim and strike with their own animations as far as they have any; the rest comes
from the nine fighters of Teräs Käsi. Nothing here holds game data: only names, colors and numbers.
"""
from __future__ import annotations

from dataclasses import replace
from typing import Callable

from . import anim
from .arms import BURNS, HAND, IN_TURN, NO_FLASH, OTHER_HAND, Shot, light
from .fighters import gunman
from .moves import BUTTON_TABLES, get_field
from .styles import FAR, LEFT_HAND, MIDDLE, NEAR, RIGHT_HAND, SHOTS, SOUND_AWAY, SOUND_DRAW, SOUND_HIT, Style
from .types import FighterSpec

GROUP = "SOTE"
# A metre is as long in all of them: the programs show their bodies in different sizes (styles.SIZE).
_METRE = {"ho": 1.0, "hs": 1.0, "bf": 1.0, "ch": 0.87, "dv": 0.918, "al": 1.053, "ls": 1.053}

# The game picks either 3 or 4 on a hit. The corresponding hurt cues in the
# multiplayer mod and Suprosa campaign have byte-identical files on the PC CD.
# Use the PC names here so that neither mod is required. See docs/shadows.md.
def _voice(short: str, medium: str, long: str, hurt: str, win: str, other: str, effort: str) -> dict[int, list[str]]:
    return {slot: [name + ".wav"] for slot, name in enumerate((short, medium, long, hurt, hurt, win, other, effort))}


_TROOPER = _voice("v-hey", "v-you", "v-blast", "trprdie1", "v-there", "v-stop", "v-hey2")
_WAMPA = _voice("creatatk", "creatatk", "wamproar", "wamproar", "wamproar", "creatlrk", "creatlrk")
# HERO and DEATH2 are long cues. The PC shares short reactions across roles.
_DASH = _voice("trprdie2", "trprdie2", "trprdie1", "trprscrm4", "trprdie1", "trprdie2", "jump-1")
_RIDER = _voice("trprscrm4", "trprdie1", "trprdie2", "trprdie4", "trprscrm4", "trprdie2", "trprdie2")
_IG88 = _voice("dr-hyd-1", "droidup1", "ig88tlk1", "crunch2", "ig88tlk1", "ig88tlk1", "dr-hyd-1")
_GUARD = _voice("gardstik", "gardstik", "gardroar", "gardroar", "gardroar", "gardroar", "gardstik")
_DROID = _voice("droidup1", "droidup3", "droidup1", "crunch1", "droidup3", "droidup1", "dr-hyd-1")
_LOADER = _voice("droidup1", "droidup3", "droidup1", "ex-tiny1", "droidup3", "droidup1", "dr-hyd-1")
# The palace statue has no hurt recording in the mod. Keep the mechanical pair.
_PALACE = {**_DROID, 3: ["droiddn2.wav"], 4: ["droiddn4.wav"]}


def _who(id: str, name: str, figure: str, template: str, tint: tuple[int, int, int], voice: dict[int, list[str]], weapon: str = "",
         size: float = 1.0) -> FighterSpec:
    return FighterSpec(id=id, name=name, group=GROUP, source_game="sote", model_3do=figure, template=template,
                       scale_mul=round(_METRE[template] * size, 4), ambient_rgb=(24, 24, 28), alt_tint_rgb=tint, saber_rgb=None, flags=3,
                       snd_primary="", snd_game="sote", voice_clips=voice, weapon=weapon, own_body=True,
                       unarmed=not weapon and template not in ("al", "ho"))


SPECS: list[FighterSpec] = [
    _who("dash_rendar", "DASH RENDAR", "dash", "hs", (255, 215, 175), _DASH, "outrider"),
    _who("snowtrooper", "SNOWTROOPER", "snowtrooper", "bf", (200, 215, 255), _TROOPER, "sote_e11"),
    _who("stormtrooper", "STORMTROOPER", "stormtrooper", "hs", (225, 205, 170), _TROOPER, "sote_e11"),
    _who("coruscant_guard", "CORUSCANT GRD", "guard", "ch", (190, 200, 255), _TROOPER, "sote_e11"),
    _who("sote_commando", "ARMY COMMANDO", "commando", "bf", (255, 225, 180), _TROOPER, "sote_e11"),
    _who("sote_boba", "BOBA FETT", "boba", "bf", (255, 210, 180), {}, "sote_e11"),
    _who("train_guard", "TRAIN GUARD", "train_guard", "ho", (190, 210, 255), _GUARD),
    _who("ig88", "IG-88", "ig88", "ch", (255, 205, 165), _IG88, "ig88"),
    _who("assassin_droid", "ASSASSIN DROID", "assassin", "ch", (180, 200, 255), _DROID),
    _who("palace_droid", "PALACE DROID", "palace_droid", "al", (255, 215, 150), _PALACE),
    _who("wampa", "WAMPA", "wampa", "ch", (205, 220, 255), _WAMPA),
    _who("brown_wampa", "BROWN WAMPA", "brown_wampa", "ch", (225, 205, 190), _WAMPA),
    _who("gladiator_droid", "GLADIATOR", "gladiator", "ch", (190, 215, 255), _DROID),
    _who("loader_droid", "LOADER DROID", "loader", "ch", (255, 215, 160), _LOADER),
    _who("swoop_rider", "SWOOP RIDER", "rider", "al", (195, 215, 255), _RIDER),
]


# The shot speeds and damage are for the arena. Pictures and sounds come from the PC game.
_SPARKS = "sote:1026-1033+"
_FIRE = "sote:502-517+"
_LASER = Shot(speed=0x270, damage=10, joint=HAND, origin=0, image="streak:ff4d18-fff68f", length=0x390, width=0x54,
              burst=_SPARKS, glow=light(255, 68, 32), glow_size=0x90, fire="probfir3:96", hit="ex-tiny1")
_MISSILE = Shot("seek", speed=0x150, lift=0xa0, life=40, turn=92, damage=23, level=2, joint=HAND, origin=0,
                image="ball:353b46-ff994a", width=0xb0, trail="glow", trail_size=0xd0, trail_life=7, burst=_FIRE,
                burst_size=0x580, blast=0x420, blast_damage=19, fire="proton1", hit="ex-med-1", power=48, empty="noshield")
_FLAME = Shot(speed=0x150, count=5, every=2, life=9, damage=7, level=2, joint=OTHER_HAND, origin=0, flags=BURNS | NO_FLASH,
              image=_FIRE, width=0x1b0, radius=0x130, trail="glow", trail_life=6, trail_size=0x160,
              glow=light(255, 110, 36), glow_size=0xe0, burst=_SPARKS, burst_size=0x240)
_THROW = Shot("lob", speed=0xe0, lift=0xb8, gravity=0x18, life=44, damage=23, level=2, joint=OTHER_HAND, origin=0,
              flags=NO_FLASH, image="lump:558", width=0x160, radius=0x124, burst=_SPARKS, hit="crunch1|crunch2")


def _twin(s: Style, keys: str, label: str, animation: str, at: int, count: int, **timing) -> None:
    lasers = replace(_LASER, count=count, every=3, flags=IN_TURN)
    s.power(keys, label, animation, "guns", lasers, where=FAR, at=at, **timing)


def _flames(s: Style, animation: str, at: int, **timing) -> None:
    move = s.power("VX>C", "wrist flamethrower", animation, "flame", _FLAME, where=MIDDLE, at=at, joint=OTHER_HAND, **timing)
    s.sounds_as(move, "flmthrw2:105")


def _built_in(s: Style, idle: str, start_up: str, sound: str, end: float | None = None) -> None:
    """No rifle to draw. R2 shows a threat display without changing the stance or losing an attack."""
    m = s.m
    s.stand(idle, armed=False, end=end)
    m.drop(*SHOTS["ch"])
    m.rows[16:] = m.rows[:16]
    for name, to in BUTTON_TABLES.items():
        if name.startswith("armed"):
            src = BUTTON_TABLES[name[6:] or "stand"]
            m.buttons[to:to + 24] = m.buttons[src:src + 24]
    # Keep the game's draw/holster marks and routines. They drive the switch between button tables.
    for slot in (80, 118):
        s.pose(slot, start_up, keep_timing=True)
    for slot in (SOUND_DRAW["ch"], SOUND_AWAY["ch"]):
        s.sounds.instead(slot, [sound])


def _no_sonic(s: Style) -> None:
    s.m.drop("sonic_blast", "sonic_sphere", "power_punch_high", "power_punch_low", "sonic_blast_quick", "head_box_attack")


def _soldier(s: Style, slow: int = 9) -> None:
    gunman(s, "trSt", "trSh", aim=3, slow=slow, at=2)


def dash(s: Style) -> None:
    """Shoots from the hip or tracks a moving target with a seeker."""
    gunman(s, "shoo", "shoo", aim=2, slow=8, at=8)
    s.chain("hs")
    # These both leave the free hand, whether the blaster is out or not.
    seeker = replace(_MISSILE, joint=OTHER_HAND, fire="seeking", turn=115, power=32, damage=19, blast_damage=16)
    s.power("VX>C", "seeker", "actb", "seeker", seeker, where=FAR, at=12, joint=OTHER_HAND)
    pulse = Shot(speed=0x360, life=13, heavy=1, damage=32, level=2, radius=0x110, power=72, joint=OTHER_HAND, origin=0,
                 image="streak:3454ff-ccffff", length=0x690, width=0xc0, burst=_SPARKS, burst_size=0x460,
                 glow=light(56, 132, 255), glow_size=0x150, fire="disruptr", hit="ex-med1", empty="noshield")
    s.power("VZ<C", "disruptor", "actb", "disruptor", pulse, where=FAR, at=11, aim=7, joint=OTHER_HAND)


def snowtrooper(s: Style) -> None:
    """Plants the rifle at the shoulder and holds the line with a sustained volley."""
    _soldier(s, slow=11)
    s.chain("hs")
    s.shot("second", replace(s.shots["second"], count=4, every=3, damage=7, fan=24, fire="repeater:90"))
    s.tell("VX>D", "four-shot volley")


def stormtrooper(s: Style) -> None:
    """Standard rifle drill and a quick three-shot burst."""
    _soldier(s)
    s.chain("hs")


def commando(s: Style) -> None:
    """Trades the rifle burst for a heavy shot with a longer wind-up."""
    _soldier(s, slow=7)
    s.chain("bf", after="r_punch")
    s.shot("second", replace(s.shots["fire"], damage=24, heavy=1, speed=0x350, width=0x9c, fire="outgun1"))
    s.tell("VX>D", "heavy rifle shot")


def guard(s: Style) -> None:
    """Closes with the butt of the rifle after a burst."""
    _soldier(s)
    s.chain("ch")
    strike = s.m.add("hs:pistol_whip", damage=20)
    s.press(">D", strike, "rifle butt")
    s.plays(strike, 36, NEAR)


def boba(s: Style) -> None:
    """A wrist flamethrower up close and a jetpack rocket at range."""
    # At source frame 9 the raised rifle points 33 degrees across the line. Face the opponent before firing.
    gunman(s, "BSTD", "BSHT", aim=2, slow=13, at=11, start=4, turn=-33)
    s.chain("bf", after="r_punch")
    _flames(s, "BFLM", 14)
    rocket = replace(_MISSILE, joint=9, lift=0x114, turn=110, power=56)
    # The cue is a hand mark (motk_moves_mark). Only the emitter follows the top of the pack.
    s.power("VZ<C", "jetpack rocket", "BMIS", "rocket", rocket, where=FAR, at=18, end=19)


def ig88(s: Style) -> None:
    """Fires the pulse cannon from one arm and flames from the other."""
    gunman(s, "IAIM", "ISHT", aim=2, slow=8, at=9)
    s.chain("ch")
    _flames(s, "IFLM", 14, start=4)


def train_guard(s: Style) -> None:
    """Draws a fighting staff to sweep low or strike overhead."""
    s.stand("tgSt", armed=False)
    s.on("VX>D", "overhead_staff", "overhead staff")
    s.on("VZ<D", "crouch_r_staff_across", "low staff sweep")
    for move in ("overhead_staff", "crouch_r_staff_across", "r_staff_across"):
        s.sounds_as(move, "gardstik:96")


def assassin(s: Style) -> None:
    """Alternates fire from its two arms, then homes in with a missile."""
    _built_in(s, "a2St", "a2Sh", "droidup3")
    _twin(s, "VX>D", "alternating pulse cannons", "a2Sh", 7, 4, end=14)
    s.power("VZ<D", "tracking missile", "a2Sh", "rocket", _MISSILE, where=FAR, start=21, end=40, at=17)


def palace(s: Style) -> None:
    """Opens fire with both arms in quick succession."""
    _no_sonic(s)
    s.stand("a1St", armed=False)
    _twin(s, "VX>D", "twin blasters", "a1Sh", 5, 2)
    s.power("VZ<D", "charged blast", "a1Sh", "cannon", replace(_LASER, damage=22, width=0xa0, fire="spdrgun2"),
            where=FAR, aim=6, at=12)


def wampa(s: Style) -> None:
    """Sweeps with its claws and hurls ice or stone."""
    _built_in(s, "waSt", "waSh", "wamproar")
    swipe = s.blow(None, "waSh", damage=24, start=8, end=21, hit=(9, 16), joints=LEFT_HAND + RIGHT_HAND,
                   push=96, like="ch:gorilla_slap", trail=False)
    s.on("VX>D", swipe, "raking claws", armed=None)
    s.sounds_as(swipe, "creatatk")
    s.plays(swipe, 42, NEAR, False, 1)
    brown = s.spec.id == "brown_wampa"
    shot = replace(_THROW, image="lump:31", hit="crunch3", speed=0xd0, damage=26, heavy=1) if brown else _THROW
    s.power("VZ<D", "hurl stone" if brown else "hurl ice", "waSh", "throw", shot,
            where=MIDDLE, start=15, end=31, at=16, joint=OTHER_HAND)


def gladiator(s: Style) -> None:
    """Raises twin laser cannons, launches a rocket or pours flame from the left arm."""
    _built_in(s, "GDUP", "GDUP", "dr-hyd-1", end=0.5)
    _twin(s, "VX>D", "alternating lasers", "GDUP", 17, 4, pace=0.8)
    s.power("VZ<D", "rocket", "GDUP", "rocket", _MISSILE, where=FAR, at=18)
    _flames(s, "GDUP", 14, pace=0.85)


def loader(s: Style) -> None:
    """Uses a hydraulic ram up close and pitches cargo at range."""
    from .loader import configure, drive
    configure(s)
    _built_in(s, "load_idle", "load_toss", "dr-hyd-1")
    drive(s)
    ram = s.blow(None, "load_ram", damage=26, hit=(12, 20), joints=RIGHT_HAND, like="ch:gorilla_slap", push=88, trail=False)
    s.on("VX>D", ram, "hydraulic ram", armed=None)
    s.sounds_as(ram, "dr-hyd-1")
    s.plays(ram, 42, NEAR, False, 1)
    crate = replace(_THROW, joint=HAND, image="box:331", width=0x230, radius=0x1c0, damage=28, heavy=1, hit="crunch3", fire="dr-hyd-1")
    s.power("VZ<D", "throw cargo crate", "load_toss", "throw", crate, where=MIDDLE, at=21)


def rider(s: Style) -> None:
    """Off the swoop, still fond of a running start."""
    _no_sonic(s)
    # Thok is much wider. Keep the shoulder active through the end of the rider's slide.
    rush = s.m.add("th:shoulder_slam", damage=26, reach=3450, push=218, safe=16, recovery=11)
    movement = s.m.library.movement(get_field(s.m.moves[rush].entry, "sequence"))
    anim.mark(movement, (8, 14, 15), 11, 23)
    s.m.change(rush, sequence=s.m.library.add(movement))
    s.on("VX>D", rush, "swoop tackle", armed=None)
    s.plays(rush, 35, MIDDLE, kind=1)
    s.sounds_as(rush, "bikeaccel1:74")


STYLES: dict[str, Callable[[Style], None]] = {
    "dash_rendar": dash, "snowtrooper": snowtrooper, "stormtrooper": stormtrooper, "coruscant_guard": guard, "sote_commando": commando,
    "sote_boba": boba, "train_guard": train_guard, "ig88": ig88, "assassin_droid": assassin, "palace_droid": palace, "wampa": wampa,
    "brown_wampa": wampa, "gladiator_droid": gladiator, "loader_droid": loader, "swoop_rider": rider}
