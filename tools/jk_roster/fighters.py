"""How each of the roster fights. styles.py has the tools; this says who does what.

Who carries what, and which powers a Jedi has, follows the games: the computer's characters and their puppets
(*.pup), the bosses' scripts, and MotS's multiplayer personalities. Their own animations come first; what they do
not have there comes from the nine fighters of Teräs Käsi, mixed so that no two share a set.
"""
from __future__ import annotations

from dataclasses import replace
from typing import Callable

from .arms import BOTH_HANDS, BURNS, HAND, NO_FLASH, OTHER_HAND, PULLS, Shot, light
from .styles import (BLADE, FAR, LEFT_HAND, MIDDLE, NEAR, RIGHT_HAND, SECOND_BLADE, SHOTS, SOUND_AWAY, SOUND_DRAW,
                     SOUND_HIT, SOUND_SWING, VERY_FAR, Style)
from .weapons import CHARGE, FLASH, THERMAL

BLUE, PALE, WHITE, RED, FIRE = (light(80, 110, 255), light(150, 190, 255), light(230, 240, 255), light(255, 40, 30),
                                light(255, 130, 40))

# ---- the Force -----------------------------------------------------------------------------------------------
# It comes from the hand without the lightsaber, which Jedi Knight's animations stretch out: the left, but for Pic.
LIGHTNING = Shot("arc", life=24, damage=4, level=2, push=4, radius=0x1100, every=6, blast_damage=12, blast_reaction=49, power=0x58,
                 joint=HAND, origin=OTHER_HAND, image="spark:ligt3", width=0x48, burst="glow", burst_size=0x240, glow=BLUE,
                 glow_size=0x160, fire="forcelitning02/forcelightnin01", hit="forcelitning03/forcelitning02", empty="forcesee01",
                 flags=BOTH_HANDS | NO_FLASH)
DESTRUCTION = Shot(speed=0x1C0, life=48, damage=8, level=2, push=12, heavy=1, blast=0x700, blast_damage=34, power=0x60, joint=OTHER_HAND,
                   origin=0, image="forcedstruct+", width=0x200, trail="glow", trail_size=0x340, trail_life=9, burst="destruct8+",
                   burst_size=0x980, glow=FIRE, glow_size=0x340, fire="forcedestruct01", hit="forcedestruct02",
                   empty="forcesee01", flags=NO_FLASH | BURNS)
THROW_UP = Shot("blast", 0x500, 2, 0, level=2, push=14, heavy=1, blast=0xA00, blast_damage=8, blast_reaction=49, power=0x28, joint=OTHER_HAND,
                origin=0, glow=PALE, glow_size=0x500, fire="fpush/forcethrow01", empty="forcesee01", flags=NO_FLASH)
PULL = Shot("blast", 0x600, 2, 0, level=2, push=10, heavy=1, blast=0xD00, blast_damage=6, blast_reaction=50, power=0x28, joint=OTHER_HAND,
            origin=0, glow=PALE, glow_size=0x380, fire="forcepull01", empty="forcesee01", flags=NO_FLASH | PULLS)
BLINDING = Shot("blast", 0x500, 2, 0, level=2, push=1, blast=0xC00, blast_damage=4, blast_reaction=58, power=0x40, joint=OTHER_HAND, origin=0,
                glow=WHITE, glow_size=0x900, fire="forceblind01", empty="forcesee01", flags=NO_FLASH)
SIGHT = Shot("arc", life=40, damage=4, level=2, push=1, radius=0x1400, every=9, blast_damage=14, blast_reaction=43, power=0x80,
             joint=HAND, origin=OTHER_HAND, burst="glow", burst_size=0x540, glow=RED, fire="forcedsight01", hit="forcedsight02",
             empty="forcesee01", flags=NO_FLASH)
ROCKS = Shot("straight", speed=0x220, life=40, damage=9, level=2, push=8, count=3, every=5, fan=0x50, power=0x38, joint=OTHER_HAND, origin=0,
             image="turn:rok_2/turn:rok_1", width=0xA0, burst="glow", burst_size=0x180, glow=light(150, 130, 110),
             fire="forcethrow01", hit="expl_07", empty="forcesee01", flags=NO_FLASH)
QUAKE = Shot("blast", 0, 2, 0, level=1, push=3, heavy=1, blast=0xC00, blast_damage=16, blast_reaction=51, power=0x20, joint=HAND, origin=0,
             burst="glow", burst_size=0x700, glow=light(150, 120, 80), glow_size=0x600, fire="expl_06", empty="landbasic01", flags=NO_FLASH)
STATIC = Shot("arc", life=12, damage=4, level=2, push=3, radius=0x800, every=5, blast_damage=8, blast_reaction=57, joint=HAND,
              origin=OTHER_HAND, image="spark:ligt3", width=0x34, burst="glow", burst_size=0x180, glow=BLUE, glow_size=0x100,
              fire="forcelitning03/forcelitning02", flags=BOTH_HANDS | NO_FLASH)

SWINGS = ["ltsaberswing01", "ltsaberswing02", "ltsaberswing03", "ltsaberswing04"]


def duelist(s: Style, stance: str, block: str = "", legs: str = "", power: bool = True) -> None:
    """What all who carry a lightsaber share: the stance, the blade's sounds, and room for powers of their own."""
    s.stand(stance, block, legs=legs)
    s.sounds.instead(SOUND_SWING, SWINGS, turns=True)
    s.sounds.instead(SOUND_HIT, ["ltsaberbodyhit01", "ltsaberhit01", "ltsaberhit02"], turns=True)
    s.sounds.instead(SOUND_DRAW[s.spec.template], ["ltsaberon01"])
    s.sounds.instead(SOUND_AWAY[s.spec.template], ["ltsaberoff01"])
    if power:                                               # Luke's and Vader's own go
        s.m.drop("darth_force_choke_start")
        if s.spec.template == "ls":
            s.m.drop("jedi_blade_throw01")
    s.m.parry = s.m.base.find("reverse_projectile"), s.sounds.number("ltsaberhit03|ltsaberhit05|ltsaberhit07")
    s.tell("D+C", "a short wave of the Force, which sends shots back", True)


def kyle(s: Style) -> None:
    """Dark Forces II: quick cuts in a row, the powers of the light side, and a thermal detonator from his mercenary days."""
    duelist(s, "kystand1")
    down = s.blow("overhead_saber", "kysabrf1", 22, 2, pace=0.72, push=72)
    across = s.blow("r_saber_jab", "kysabrf2", 20, 2, pace=0.72, push=96)
    last = s.blow(None, "kysnap3", 26, 2, 46, pace=1.15, push=96)
    right = s.blow("darth_r_saber", "kysabrr1", 19, 3, pace=0.9)
    left = s.blow("darth_l_saber", "kysabrl1", 19, 3, pace=0.9)
    s.blow("darth_saber_uppercut", "kysabrb1", 26, 2, 46, pace=0.85, push=60)
    spin = s.blow("figure_8_swing", "kycharge", 20, 2, part=0, pace=1.1, push=110)
    s.string("DDD", down, across, last, what="three cuts, the last throws up")
    s.string("CB", left, right, what="left and right")
    s.press("<D", spin, "wide cut")
    s.press("D", s.blow("r_punch", "kypnchr0", 15, 3, joints=RIGHT_HAND, pace=0.9, like="r_punch"), table="stand")
    s.press("C", s.blow("l_punch", "kypnchl0", 13, 3, joints=LEFT_HAND, pace=1.0, like="l_punch"), table="stand")
    s.take(r_kick_to_head="hs:r_front_kick", l_front_high_kick="hs:r_knee", slide="hs:slide")
    s.power("VX>D", "Force push", "kyrepel0", "push", THROW_UP, 40, MIDDLE)
    s.power("VZ<D", "Force pull", "kyfpull0", "pull", PULL, 40, FAR, at=12)
    s.power("<ZVX>D", "Force blinding", "kyltblt0", "blind", BLINDING, 25, MIDDLE, at=10)
    s.power("><D", "thermal detonator", "kyrthro1", "thermal", THERMAL, 30, FAR, at=8)


def trainer_kyle(s: Style) -> None:
    """Mysteries of the Sith, years later: fewer and wider cuts, a kick between them, and the thrown saber."""
    duelist(s, "kkstn2|kystand1", power=False)
    s.m.drop("darth_force_choke_start")
    one = s.blow("overhead_saber", "kysnap1", 24, 2, pace=1.05, push=64)
    two = s.blow("r_saber_jab", "kystab2|kysabrf2", 20, 2, 38, pace=0.85, push=130, hit=(6, 14))
    s.blow("darth_r_saber", "kysnap2", 22, 3, pace=1.1)
    s.blow("darth_l_saber", "kysabrl1", 19, 3, pace=0.8)
    s.blow("darth_saber_uppercut", "kysabrb2", 26, 2, 46, pace=0.85)
    s.blow("r_saber_spin_hi_clothesline", "kysnap3", 30, 2, 41, pace=1.0, push=140)
    s.string("DD", one, two, what="cut and thrust")
    s.take(r_kick_to_head="le:r_spin_kick", r_front_low_kick="le:l_front_low_kick", l_front_high_kick="al:r_kick_to_mid")
    s.chain("dv", after="darth_r_saber", armed=True)
    s.power("VX>D", "Force push", "kyrepel0", "push", THROW_UP, 40, MIDDLE)
    s.power("VZ<D", "Force pull", "kyfpull0", "pull", PULL, 40, FAR, at=12)
    s.sounds_as("jedi_blade_throw01", "saberthrow")
    s.tell("<ZVX>D", "throws the saber")


def dark_kyle(s: Style) -> None:
    """What waits in the temple: the high guard of his duel with Mara, the thrown saber, lightning and deadly sight."""
    duelist(s, "kkyel2|kystand1", power=False)
    s.m.drop("darth_force_choke_start")
    one = s.blow("overhead_saber", "kkftk1|kysabrf1", 28, 2, start=7, hit=(7, 15), pace=1.1, push=110)
    left = s.blow("darth_l_saber", "kycharge", 21, 3, part=0, pace=1.15)
    right = s.blow("darth_r_saber", "kycharge", 23, 3, 41, part=1, pace=1.15)
    thrust = s.blow("r_saber_jab", "kystab2|kysabrf2", 22, 2, 38, pace=1.0, push=170, hit=(4, 12))
    s.blow("darth_saber_uppercut", "kysnap3", 28, 2, 46, pace=1.1, push=80)
    s.string("CB", left, right, what="cut and backhand")
    s.string("DD", one, thrust, what="chop and thrust")
    s.take(r_kick_to_head="dv:r_spin_kick_high", l_front_high_kick="ch:chew_l_front_high_kick", r_punch="dv:r_spin_backhand",
           slide="th:slide")
    s.power("VX>D", "lightning", "kyltblt0", "lightning", LIGHTNING, 40, MIDDLE, at=6, pace=0.75)
    s.power("VZ<D", "deadly sight", "kygrip0", "sight", SIGHT, 25, FAR, end=26, at=8)
    s.sounds_as("jedi_blade_throw01", "saberthrow")
    s.tell("<ZVX>D", "throws the saber")


def yun(s: Style) -> None:
    """The youngest of the seven: fast double cuts, his flip out of the jump, and blinding light."""
    duelist(s, "yustand", "yublok_a")
    one, two = s.blow("overhead_saber", "yuattak1", 19, 2, part=0, pace=1.3), s.blow(None, "yuattak1", 21, 3, part=1, pace=1.3, push=90)
    s.string("DD", one, two, what="double cut")
    wide = s.blow("r_saber_jab", "yuattak2", 24, 2, 38, pace=1.35, push=110)
    s.blow("darth_r_saber", "yuattak2", 20, 3, pace=1.7, push=40)
    s.blow("darth_l_saber", "yuattak1", 18, 3, part=1, pace=1.5)
    flip = s.blow("forward_flip", "yuflip", 34, 4, 49, pace=1.5, push=150, air=(6, 34, 1500))
    s.press(">D", wide)
    s.on("VX>C", flip, "flips over and strikes from above", power=3, kind=0)
    s.sounds_as(flip, "forcejump01")
    s.plays(flip, 25, MIDDLE, True, 0)
    s.blow("darth_saber_uppercut", "yuattak2", 26, 2, 46, pace=1.05, push=80)
    s.take(r_kick_to_head="al:r_kick_to_head", l_front_high_kick="al:flip_kick", r_front_low_kick="al:shin_kicks01")
    s.power("VX>D", "Force blinding", "yublind", "blind", BLINDING, 40, MIDDLE, at=14, pace=1.2)
    s.power("VZ<D", "Force pull", "kyfpull0", "pull", PULL, 30, FAR, at=12)
    s.pose(75, "yuwin")


def sariss(s: Style) -> None:
    """Cold and exact: thrusts, a leap with the blade down, pull, and the deadly sight of the dark side."""
    duelist(s, "sastand|kystand1", "sablock|jeblock")
    cut = s.blow("overhead_saber", "saatt1|kysabrf1", 23, 2, pace=1.3, push=60)
    s.blow("darth_r_saber", "saatt2|kysabrr1", 18, 3, part=0, pace=1.3)
    s.blow("darth_l_saber", "saatt2|kysabrl1", 20, 3, part=1, pace=1.3)
    s.blow("r_saber_2_l_saber", "saatt2|kysabrl1", 15, 2, part=1, pace=1.4)      # where the long chain begins
    s.string("BC", "darth_r_saber", "darth_l_saber", what="double cut")
    s.blow("r_saber_jab", "kystab2", 19, 2, 38, pace=0.9, push=140, hit=(5, 13))
    leap = s.blow("r_saber_spin_hi_clothesline", "saspattk|kysnap3", 32, 4, 49, pace=1.2, push=160, air=(4, 24, 900))
    s.string("DD", cut, "r_saber_jab", what="cut and thrust")
    s.on("VX>C", leap, "leaps with the blade down", power=3, kind=0)
    s.sounds_as(leap, "forcejump01")
    s.plays(leap, 25, MIDDLE, True, 0)
    s.take(r_kick_to_head="le:r_kick_to_head", l_front_high_kick="le:crouch_l_kick_uppercut", r_front_low_kick="le:l_front_low_kick",
           figure_8_swing="ls:light_saber_sweep")
    s.power("VX>D", "Force pull", "sapull|kyfpull0", "pull", PULL, 40, FAR)
    s.power("<ZVX>D", "deadly sight", "sasight|kygrip0", "sight", SIGHT, 25, FAR, end=26)


def jerec(s: Style) -> None:
    """Blind, unhurried, and the strongest in the Force: slash and shred, grip, lightning, destruction."""
    duelist(s, "jestand", "jeblock", power=False)
    slash = s.blow("overhead_saber", "jeslash|kysabrf1", 31, 2, pace=1.25, push=80)
    one, two = (s.blow("darth_r_saber", "jeshred|kysabrr1", 26, 3, part=0, pace=1.35),
                s.blow("darth_l_saber", "jeshred|kysabrl1", 30, 3, 41, part=1, pace=1.35))
    s.string("DB", slash, one, what="slash and shred")
    s.string("BD", one, two, what="both halves of the shred")
    s.sounds_as("darth_force_choke_start", "forcegrip01")
    s.tell("VX>D", "Force grip", True)
    s.power("VX>C", "lightning", "jebolt|kyltblt0", "lightning", LIGHTNING, 45, MIDDLE, at=9)
    s.power("VZ<D", "Force destruction", "jeforce|kydestr0", "destruction", DESTRUCTION, 35, FAR, at=14)


def dark_rahn(s: Style) -> None:
    """What the Valley would make of Rahn: the blade before his face, few and heavy cuts, rocks out of the ground, the grip."""
    duelist(s, "kkcom2|kystand1", power=False)
    chop = s.blow("overhead_saber", "kkcom3|kysabrf1", 30, 2, start=10, hit=(11, 18), pace=1.0, push=90, turn=36)
    s.blow("darth_r_saber", "kysnap2", 25, 3, 41, pace=1.05)
    s.swap("darth_l_saber", "ls:l_low_spin_saber_180")
    s.string("DC", chop, "darth_l_saber", what="chop, then around")
    s.take(r_spin_kick_high="ho:r_spin_kick", l_front_high_kick="ho:l_front_kick", r_front_low_kick="ho:spin_low_kicks",
           pistol_whip="ls:luke_precision2_cutting02", r_high_spin_saber="ls:r_saber_spin_hi_clothesline")
    s.chain("ls", after="darth_r_saber", armed=True)
    s.sounds_as("darth_force_choke_start", "forcegrip01")
    s.tell("VX>D", "Force grip", True)
    s.power("VX>C", "throws rocks", "kydestr0", "rocks", ROCKS, 45, FAR, pace=0.8)
    s.power("VZ<D", "Force pull", "kyfpull0", "pull", PULL, 35, FAR, at=12)


BOTH_BLADES = BLADE + SECOND_BLADE


def boc(s: Style) -> None:
    """Two purple blades, and mad: he crouches, chops and cuts with both, leaps, and throws the Force about."""
    duelist(s, "bostand", "boblock")
    s.sounds.instead(SOUND_SWING, ["ltsaberswingdbl01", *SWINGS[:2]], turns=True)
    one = s.blow("overhead_saber", "bochop", 21, 2, part=0, pace=1.25, joints=BOTH_BLADES)
    two = s.blow(None, "bochop", 24, 2, 38, part=1, pace=1.25, joints=BOTH_BLADES, push=100)
    three = s.blow("darth_r_saber", "bocut", 19, 3, part=0, pace=1.25, joints=BOTH_BLADES)
    four = s.blow("darth_l_saber", "bocut", 22, 3, 41, part=1, pace=1.25, joints=BOTH_BLADES)
    s.blow("r_saber_jab", "bochop", 23, 2, 38, part=1, pace=1.5, joints=BOTH_BLADES, push=140)
    s.blow("r_saber_2_l_saber", "bocut", 17, 2, part=1, pace=1.5, joints=BOTH_BLADES)
    s.string("DD", one, two, what="double chop")
    s.string("BC", three, four, what="double cut")
    leap = s.blow("r_saber_spin_hi_clothesline", "boleap", 34, 4, 49, pace=1.2, hit=(17, 27), push=170, air=(6, 27, 1300),
                  joints=BOTH_BLADES, trail=True)
    s.on("VX>C", leap, "leaps with both blades", power=3, kind=0)
    s.sounds_as(leap, "forcejump01")
    s.plays(leap, 30, MIDDLE, True, 0)
    s.take(r_kick_to_head="th:r_kick_to_mid", l_front_high_kick="bf:spin_low_kicks", r_front_low_kick="al:shin_kicks02",
           figure_8_swing="dv:darth_3hit")
    s.power("VX>D", "lightning", "bobolt", "lightning", LIGHTNING, 45, MIDDLE, at=12, pace=1.1)
    s.power("VZ<D", "throws you away", "bothrow", "push", THROW_UP, 40, MIDDLE, at=18, pace=1.2)
    s.pose(75, "bowin", end=60)


def gorc(s: Style) -> None:
    """The largest and the slowest, with a blade as long as a man: every blow knocks through, and the ground shakes."""
    duelist(s, "gostand", "goblock", power=False)
    s.sounds.instead(SOUND_SWING, ["ltsaberswing07", "ltsaberswing08"], turns=True)
    arm = (*BLADE, 0x0C, 0x0D)                          # who is close enough for the blade to pass behind him gets the arm
    s.blow("overhead_saber", "gobonk", 40, 4, 56, pace=1.25, push=80, joints=arm, blend=6)
    one = s.blow("darth_r_saber", "goslice", 30, 2, part=0, pace=1.2, joints=arm)
    two = s.blow("darth_l_saber", "goslice", 34, 3, 41, part=1, pace=1.2, push=90, joints=arm)
    s.string("BC", one, two, what="both ways")
    s.blow("pistol_whip", "goslice", 32, 3, 38, part=1, pace=1.35, push=120, joints=arm)
    s.take(r_spin_kick_high="ch:chew_r_kick_to_head", l_front_high_kick="ch:l_front_kick", r_front_low_kick="ch:r_front_low_kick",
           r_front_kick="ch:walking_knee", r_punch="ch:chew_r_push", l_punch="ch:chew_l_push", r_spin_backhand="ch:r_hammer_punch",
           r_high_spin_saber="ls:r_saber_spin_lo_clothesline",
           slide="ch:shoulder_slam", l_hammer_punch="ch:l_hammer_punch", r_knee="th:thok_head_rush")
    s.pose(153, "gogrip", end=20, longest=24)           # the grip keeps the game's program and has his arm
    s.sounds_as("darth_force_choke_start", "forcegrip01")
    s.tell("VX>D", "Force grip", True)
    s.shot("quake", QUAKE)
    stamp = s.act(None, "goland", "quake", at=6, joint=HAND, like="th:thok_butt_drop_shockwave", damage=0, level=1)
    s.on("VVVA", stamp, "shakes the ground", armed=None, kind=0)
    for armed in (True, False):
        s.plays(stamp, 30, NEAR, armed, 0)
    s.pose(75, "gowin")


def pic(s: Style) -> None:
    """Small, fast and left-handed: he is under most blows, and over you before they end."""
    duelist(s, "pistand", "piblock")
    s.sounds.instead(SOUND_SWING, ["ltsaberswing03", "ltsaberswing05"], turns=True)
    one = s.blow("overhead_saber", "pisaber", 16, 2, pace=1.2, push=110)
    two = s.blow("darth_r_saber", "pislice", 17, 3, pace=1.25, push=120, hit=(4, 14), air=(1, 16, 500))
    three = s.blow("darth_l_saber", "piswipe", 17, 2, pace=1.25, push=120, hit=(4, 16), air=(1, 18, 700))
    stab = s.blow("r_saber_jab", "pistab", 20, 2, 38, pace=1.25, push=300)
    s.string("DB", one, two, what="cut and spin")
    s.string("BC", two, three, what="spins twice")
    s.string("DD", one, stab, what="cut and stab")
    leap = s.blow("forward_flip", "pislice", 26, 4, 49, pace=0.9, push=230, hit=(8, 20), air=(1, 22, 1900))
    s.on("VX>C", leap, "jumps over and strikes from above", power=3, kind=0)
    s.sounds_as(leap, "forcejump01")
    s.plays(leap, 40, MIDDLE, True, 0)
    s.take(r_front_low_kick="al:spin_low_kicks", slide="le:dive_roll", r_saber_spin_hi_clothesline="ls:light_saber_sweep")
    s.swap("l_front_high_kick", "al:spin_double_kick", push=300)        # his legs are short, so he comes nearer
    s.swap("r_kick_to_head", "al:flip_kick_cartwheel02", push=260, damage=22)
    s.power("VX>D", "Force pull", "pijump", "pull", replace(PULL, joint=HAND), 40, FAR, at=3, pace=0.4)
    s.power("VZ<D", "Force push", "pijump", "push", replace(THROW_UP, joint=HAND), 30, NEAR, at=3, pace=0.4)
    s.m.nears = (1100, 2600)


def maw(s: Style) -> None:
    """Has no legs since Rahn: he floats, spins, comes in from across the arena, and throws rocks."""
    duelist(s, "mastand", "mablock1", power=False, legs="darth_idle")
    s.sounds.instead(SOUND_SWING, ["ltsaberswing08", "ltsaberswing06"], turns=True)
    one = s.blow("overhead_saber", "macut", 27, 2, part=0, pace=1.5, legs="overhead_saber")
    two = s.blow(None, "macut", 30, 2, 41, part=1, pace=1.5, legs="overhead_saber", push=90)
    three = s.blow("darth_r_saber", "maspin", 24, 3, part=0, pace=1.35, push=90, hit=(10, 23), free=18, legs="darth_r_saber")
    four = s.blow("darth_l_saber", "maspin", 26, 3, 41, part=1, pace=1.35, legs="darth_l_saber")
    s.string("DD", one, two, what="two chops")
    s.string("BC", three, four, what="spins with the blade out")
    charge = s.blow("deep_thrust_lunge", "macharge", 32, 2, 49, pace=2.2, push=330, hit=(5, 28), legs="deep_thrust_lunge")
    s.on("VX>C", charge, "flies at you", power=3, kind=0)
    s.sounds_as(charge, "forcespeed01")
    s.plays(charge, 40, FAR, True, 0)
    # Whatever the template does with its feet, he does with his hands.
    s.take(r_spin_kick_high="dv:r_spin_backhand", l_front_high_kick="ch:chew_l_push", r_front_low_kick="hs:r_uppercut",
           r_front_kick="ch:arden_r_swing_across", r_knee="hs:r_gutpunch", slide="dv:shoulder_slam", darth_r_kick_stomp_ground="dv:l_hammer_punch",
           crouch_l_spin_kick_to_knee="dv:crouch_l_punch", crouch_r_kick_to_knee="dv:crouch_r_punch",
           jump_hi_l_kick03="dv:jump_hi_r_punch03", jump_lo_l_kick03="dv:jump_lo_r_punch03", jump_up_r_kick_male="dv:jump_up_r_punch")
    s.pose(153, "magrip", end=20, longest=24, legs="darth_idle")
    s.sounds_as("darth_force_choke_start", "forcegrip01")
    s.tell("VX>D", "Force grip", True)
    s.power("VZ<D", "throws rocks", "mathrow", "rocks", ROCKS, 45, FAR, at=22, legs="darth_idle")
    s.pose(75, "mawin", legs="darth_idle")


# ---- the ones with guns ------------------------------------------------------------------------------------
def gunman(s: Style, stand: str, fire: str, aim: int = 5, slow: int = 9, smack: str = "", hit: tuple[int, int] | None = None,
           damage: int = 24, reaction: int = -1, joints: tuple[int, ...] = BLADE, pace: float = 1.0, legs: str = "",
           keep: bool = False, at: int | None = None, start: float = 0, turn: float = 0) -> int:
    """A gun in hand: triangle fires it, the quarter circle is its second trigger, forward and triangle hits with it."""
    t = s.spec.template
    straight, up, slant, low, _ = SHOTS[t]
    s.stand(stand, legs=legs)
    weapon = s.weapon
    assert weapon is not None
    s.sounds.instead(SOUND_SWING, ["swingfist01", "swingfist02"], turns=True)
    s.sounds.instead(SOUND_HIT, ["punch01", "punch02", "punch03"], turns=True)
    s.sounds.instead(SOUND_DRAW[t], [weapon.draw])
    s.sounds.instead(SOUND_AWAY[t], [weapon.away])
    shot = s.act(None, fire, "fire", at=at, aim=aim, free=aim + slow, legs=legs, start=start, turn=turn)
    s.act(straight, fire, "second", at=at, aim=aim + 4, free=aim + 4 + slow + 4, legs=legs, start=start, turn=turn)
    for index in (up, slant, low):
        s.m.fires(index, "fire")
    s.press("D", shot, weapon.name)
    s.press("D", low, table="armed crouch")
    s.press("D", low, table="armed crouch behind")
    s.tell("VX>D", weapon.second, bool(weapon.shots["second"].power))
    s.tell("VVD", "fires upwards")
    s.plays(shot, 45, FAR)
    s.plays(shot, 25, MIDDLE)
    if smack:
        strike = s.blow(None, smack, damage, 2, reaction, hit=hit, pace=pace, joints=joints, trail=False, push=80, like="hs:pistol_whip")
        s.press(">D", strike, "hits with the gun")
        s.plays(strike, 40, NEAR)
    if t == "hs" and not keep:                              # Han's fanning of the trigger
        s.m.drop("draw_extreme", "shoot_gun_45_multi01", "draw_extreme_multi01")
    elif t == "hs":
        for index in ("draw_extreme", "shoot_gun_45_multi01", "shoot_gun_45_multi02", "draw_extreme_multi01", "draw_extreme_multi02"):
            s.m.fires(index, "fire")
    if t == "hs":
        s.m.fires("han_1branch04", "fire")
    if t == "bf":                                           # Fett's jet pack, wrist gun and line stay his
        s.m.drop("jet_jump_kick", "rocket_pack_shot", "wrist_shooter", "flying_torpedo01", "tether_line01_fallout01")
        s.swap("jet_jump_kick", "hs:r_knee")
    return shot


def throws(s: Style, what: str, name: str, shot: Shot, odds: int = 30, where: int = FAR, keys: str = "<>D") -> None:
    """Something for the free hand: a detonator, a flash bomb, a charge on the ground."""
    toss = SHOTS[s.spec.template][4] if s.spec.template in SHOTS else None
    s.shot(name, shot)
    if toss is None:
        index = s.act(None, "kyrthro1", name, at=8)
    else:
        index = toss
        s.m.drop(toss)
        s.m.fires(toss, name)
    s.on(keys, index, what, armed=None)
    for armed in (True, False):
        s.plays(index, odds, where, armed, 1)


def jan(s: Style) -> None:
    """A Rebel agent: two hands on the Bryar, flips and kicks, and a flash bomb to get away."""
    gunman(s, "kystand2", "kyfire", aim=4, smack="kysabrb1", damage=20, pace=0.9, reaction=38)
    s.take(ax_kick="le:flip_kick", r_front_kick="le:handspring_kick", r_knee="al:gazelle_kick", r_spin_kick="le:r_spin_kick",
           r_gutpunch="al:crescent_kick", shoulder_slam="le:dive_roll", r_spin_kick_high="le:r_kick_to_head",
           jump_l_uppercut="al:flip_kick")
    one, two = s.m.add("le:aerial_cartwheel_kick01"), s.m.add("le:aerial_cartwheel_kick02")
    s.on("><A", one, "cartwheel", armed=None, kind=0)
    for armed in (True, False):
        s.m.command("><A.", two, armed)
    s.plays(one, 25, MIDDLE, True, 0, after=(two, 100))
    s.chain("al")
    throws(s, "flash bomb", "flash", FLASH, 25, MIDDLE)


def greedo(s: Style) -> None:
    """Fires first: one arm out, the quickest draw of all, and low tricks when that was not enough."""
    gunman(s, "grstnd", "grfire", aim=2, slow=8, smack="tksmack|kysabrb1", damage=22, hit=(8, 15), joints=RIGHT_HAND + BLADE[:1],
           keep=True)
    s.take(l_front_low_kick="al:shin_kicks01", r_spin_kick="ho:spin_low_kicks", r_gutpunch="bf:r_gutpunch",
           ax_kick="bf:spin_double_kick", two_fist_uppercut="ho:crouch_r_uppercut", r_spin_backhand="dv:r_spin_backhand")
    s.chain("bf", after="r_punch")
    s.tell("VX>VX>D, then D D D", "empties the gun")
    throws(s, "thermal detonator", "thermal", THERMAL, 30)


def officer(s: Style) -> None:
    """By the book: aims with both hands, strikes with the pistol's grip, and has the ground mined."""
    gunman(s, "iostand", "iofire", aim=6, smack="iosmack|icsmack|kysabrb1", damage=24, reaction=45, joints=RIGHT_HAND)
    s.take(r_gutpunch="al:power_punch_low", r_spin_kick="dv:r_front_kick", ax_kick="dv:r_knee", r_uppercut="ch:chew_r_uppercut",
           r_spin_kick_high="ch:r_kick_to_mid", jump_l_uppercut="dv:l_hammer_punch", two_fist_uppercut="ch:chew_l_push")
    s.chain("hs")
    throws(s, "sequencer charge", "charge", CHARGE, 30, FAR)


def admiral(s: Style) -> None:
    """Slow and heavy-handed: hammer blows, a stiff knee, and two shots where others fire one."""
    gunman(s, "iostand", "iofire", aim=9, slow=12, smack="iosmack|icsmack|kysabrb1", damage=30, reaction=45, joints=RIGHT_HAND, pace=0.85)
    s.shot("fire", replace(s.weapon.shots["fire"], damage=9, count=2, every=6))
    s.shot("second", replace(s.weapon.shots["fire"], damage=9, count=4, every=5, fan=30, power=0x30, poor="fire"))
    s.tell("D", "Officer's pistol, two shots each time")
    s.tell("VX>D", "four shots in a row", True)
    s.take(r_gutpunch="al:r_hammer_punch", r_uppercut="dv:l_hammer_punch", r_knee="ch:walking_knee", r_spin_kick="ch:chew_l_front_high_kick",
           two_fist_uppercut="ch:two_fist_down_swing", ax_kick="ch:chew_head_box", l_gutpunch="ch:r_hammer_punch",
           r_spin_kick_high="dv:r_front_kick")
    s.chain("ch")
    throws(s, "flash bomb", "flash", FLASH, 25, MIDDLE)


def tie_pilot(s: Style) -> None:
    """Never still: rolls, dives and flips, and fires on the way down."""
    gunman(s, "ststand", "stfire", aim=3, slow=7, smack="s5punch|tksmack|kysabrb1", damage=20, hit=(9, 15), joints=RIGHT_HAND)
    s.take(shoulder_slam="ho:dive_roll", ax_kick="al:flip_kick", r_knee="le:gazelle_kick", r_spin_kick="le:r_spin_kick",
           r_gutpunch="th:thok_head_rush", jump_l_uppercut="bf:jump_spin_uppercut_l", r_front_kick="al:flip_kick_cartwheel02",
           r_spin_backhand="bf:r_spin_backhand")
    s.chain("le", after="r_spin_kick_high")
    throws(s, "thermal detonator", "thermal", THERMAL, 20)


def atat_pilot(s: Style) -> None:
    """Drives into everything: shoulder, head and boots, and charges laid in the way."""
    gunman(s, "tkstandg", "tkfireg", aim=7, slow=10, smack="icsmack|kysabrb2", damage=26, reaction=38, joints=RIGHT_HAND + BLADE[:1])
    s.take(r_gutpunch="th:thok_head_rush", r_uppercut="ch:chew_r_uppercut", r_spin_kick="ch:r_kick_to_mid", ax_kick="ch:walking_knee",
           l_gutpunch="ch:l_hammer_punch", r_spin_kick_high="ch:chew_r_kick_to_head", shoulder_slam="ch:shoulder_slam",
           two_fist_uppercut="ch:two_fist_uppercut", r_spin_backhand="ch:r_spin_backhand")
    s.chain("th", after="r_spin_kick_high")
    throws(s, "sequencer charge", "charge", CHARGE, 35, MIDDLE)


def veamon(s: Style) -> None:
    """Spins: kicks and backhands that go all the way around, a Bryar in between."""
    gunman(s, "p2stnd|grstnd", "p2fire|grfire", aim=4, smack="kysabrr1", damage=22, pace=0.85, reaction=36)
    s.take(r_gutpunch="ho:hoar_3spin", r_spin_kick="ho:r_spin_kick", ax_kick="bf:spin_double_kick", r_knee="ho:r_kick_to_head",
           r_spin_kick_high="bf:r_spin_kick_high", r_front_kick="ho:spin_low_kicks", l_gutpunch="bf:l_gutpunch",
           two_fist_uppercut="ho:r_spin_backhand")
    s.chain("ho", after="r_spin_kick_high")
    throws(s, "flash bomb", "flash", FLASH, 25, MIDDLE)


def rebel_officer(s: Style) -> None:
    """A boxer: straight punches, uppercuts, and the Bryar over the top."""
    gunman(s, "kystand2", "kyfire", aim=4, slow=8, smack="kypnchr0", damage=20, reaction=45, joints=RIGHT_HAND, pace=0.8)
    s.take(r_uppercut="bf:r_uppercut", r_gutpunch="al:r_gutpunch", l_gutpunch="bf:l_gutpunch", r_spin_backhand="al:r_spin_backhand",
           ax_kick="bf:r_front_kick", r_spin_kick="al:r_kick_to_mid", two_fist_uppercut="al:two_fist_uppercut",
           r_spin_kick_high="al:r_kick_to_head")
    s.chain("hs")
    throws(s, "thermal detonator", "thermal", THERMAL, 30)


def kaerobani(s: Style) -> None:
    """The pirate king: shows off with one arm out, long bursts, and a wide heel."""
    gunman(s, "grstnd", "grfire", aim=5, slow=10, smack="kysabrb2", damage=24, pace=0.8, reaction=41, keep=True)
    s.take(ax_kick="le:crescent_kick", r_spin_kick="al:r_kick_to_mid", r_gutpunch="ch:arden_r_swing_across", r_uppercut="ho:crouch_r_uppercut",
           r_knee="al:ax_kick_special02", r_spin_kick_high="dv:r_spin_kick_high", l_gutpunch="al:arden_l_swing_across")
    s.chain("dv", after="r_spin_kick_high")
    s.tell("VX>VX>D, then D D D", "empties the gun")
    throws(s, "thermal detonator", "thermal", THERMAL, 30)


def pirate_two(s: Style) -> None:
    """Dirty: flash bombs, shins, and the butt of the gun."""
    gunman(s, "p2stnd|grstnd", "p2fire|grfire", aim=4, smack="tkstrike|icsmack|kysabrb1", damage=24, hit=(11, 18), reaction=28)
    s.take(l_front_low_kick="th:r_front_low_kick", r_gutpunch="bf:r_gutpunch", r_spin_kick="al:spin_low_kicks", r_knee="hs:slide",
           r_front_kick="th:thok_l_front_kick", ax_kick="ho:spin_low_kicks",
           r_spin_backhand="ch:r_spin_backhand", r_spin_kick_high="le:r_kick_to_head")
    s.chain("al")
    throws(s, "flash bomb", "flash", FLASH, 35, MIDDLE)


def bossk(s: Style) -> None:
    """The concussion rifle from the hip, and claws for whoever gets past it."""
    gunman(s, "bsstand", "bsfire", aim=9, slow=14, smack="bsclub", damage=33, hit=(8, 12), reaction=56, pace=1.1)
    s.take(chew_r_lower_punches="al:arden_r_swing_across", chew_l_lower_punches="al:arden_l_swing_across", l_hammer_punch="al:head_box_attack",
           r_hammer_punch="ho:r_spin_backhand", r_front_low_kick="ho:l_front_kick", gorilla_slap="th:thok_head_rush")
    s.tell("without the rifle: D, C", "claws")
    s.chain("ch")
    throws(s, "thermal detonator", "thermal", THERMAL, 20)


def krugon(s: Style) -> None:
    """A bowcaster and a temper: bolts that burst, clubbing, and his arms around you."""
    gunman(s, "s2stand|icstand", "s2fire|icfire", aim=7, slow=11, smack="s2club|icsmack", damage=34, reaction=39, pace=1.1)
    s.take(chew_r_kick_to_head="dv:r_front_kick", r_hammer_punch="al:r_hammer_punch", chew_l_front_high_kick="hs:l_front_high_kick")
    s.chain("ch")
    throws(s, "thermal detonator", "thermal", THERMAL, 25)


def one_eye(s: Style) -> None:
    """Freezes first and hits after: the carbonite gun, then a hammer."""
    gunman(s, "tkstandg", "tkfireg", aim=6, slow=10, smack="tksmackg|kysabrb1", damage=28, reaction=46, hit=(10, 18))
    s.take(chew_r_lower_punches="th:thok_r_swing_across", chew_l_lower_punches="th:thok_l_swing_across", r_hammer_punch="dv:l_hammer_punch",
           r_kick_to_mid="th:thok_l_front_kick", chew_r_kick_to_head="ho:r_kick_to_head", arden_r_swing_across="th:thok_head_rush")
    s.chain("th", after="chew_r_kick_to_head")
    throws(s, "sequencer charge", "charge", CHARGE, 25, FAR)


def santiago(s: Style) -> None:
    """Keeps the repeater going, and boxes when it is empty."""
    gunman(s, "icstand", "icfire", aim=5, slow=16, smack="icsmack|kysabrb2", damage=26, reaction=38)
    s.take(chew_r_lower_punches="hs:r_punch", chew_l_lower_punches="hs:l_punch", r_hammer_punch="hs:r_uppercut", chew_r_uppercut="bf:r_uppercut",
           l_hammer_punch="hs:l_gutpunch", chew_r_kick_to_head="hs:r_spin_kick", chew_l_front_high_kick="hs:l_front_high_kick",
           two_fist_uppercut="hs:two_fist_uppercut", arden_r_swing_across="hs:r_gutpunch")
    s.chain("hs")
    throws(s, "flash bomb", "flash", FLASH, 25, MIDDLE)


def pirate_one(s: Style) -> None:
    """A rail detonator: its charges stick, tick and go off."""
    gunman(s, "tkstandg", "tkfireg", aim=8, slow=14, smack="tkstrike|tksmackg|kysabrb1", damage=30, hit=(11, 18), reaction=28)
    s.take(chew_r_lower_punches="bf:r_gutpunch", chew_l_lower_punches="bf:l_gutpunch", chew_r_uppercut="ho:crouch_r_uppercut",
           r_kick_to_mid="bf:r_front_kick", chew_r_kick_to_head="bf:r_spin_kick", chew_l_front_high_kick="al:shin_kicks01",
           arden_r_swing_across="th:shoulder_slam")
    s.chain("bf", after="chew_r_lower_punches")
    throws(s, "sequencer charge", "charge", CHARGE, 30, MIDDLE)


def commando(s: Style) -> None:
    """The heaviest of the Empire's infantry: long bursts, and the repeater's stock."""
    gunman(s, "icstand", "icfire", aim=5, slow=15, smack="icsmack|kysabrb2", damage=26, reaction=41, joints=BLADE)
    s.take(r_uppercut="ch:chew_r_uppercut", r_gutpunch="ch:arden_r_swing_across", r_spin_kick="ch:r_kick_to_mid", r_knee="ch:r_knee",
           r_spin_kick_high="hs:r_spin_kick_high", l_gutpunch="ch:l_hammer_punch")
    s.chain("bf", after="r_punch")
    throws(s, "thermal detonator", "thermal", THERMAL, 30)


def rugar(s: Style) -> None:
    """Lets the rails do the hunting: seekers, mines, and kicks to keep you where they land."""
    gunman(s, "kystand2", "kyfirebg", at=1, aim=6, slow=14, smack="kysabrl1", damage=24, reaction=34, pace=0.9)
    s.take(r_uppercut="al:gazelle_kick", r_gutpunch="le:double_roundhouse01", r_spin_kick="hs:ax_kick", r_spin_kick_high="al:crescent_kick",
           r_front_kick="al:r_kick_double_side01", l_gutpunch="ho:hoar_3spin")
    s.chain("ho", after="r_spin_kick_high")
    throws(s, "sequencer charge", "charge", CHARGE, 35, MIDDLE)
    s.m.nears = (1900, 3300)


def scout(s: Style) -> None:
    """The sniper: keeps his distance, looks through the scope, and mines the way to him."""
    gunman(s, "kystand2", "kyfire", aim=7, slow=10, smack="tksmackg|kysabrb1", damage=22, reaction=39, hit=(10, 18))
    s.take(r_uppercut="al:ax_kick_special02", r_gutpunch="le:handspring_kick", shoulder_slam="ho:dive_roll", r_spin_kick="hs:r_front_kick",
           r_spin_kick_high="le:r_spin_kick", l_gutpunch="le:gazelle_kick")
    s.chain("le", after="r_spin_kick_high")
    s.plays(156, 70, VERY_FAR, True, 1)
    throws(s, "sequencer charge", "charge", CHARGE, 35, MIDDLE)
    s.m.nears = (2600, 3900)


def weequay(s: Style) -> None:
    """Jabba's guard: swings the rifle like the force pike that he would rather have."""
    gunman(s, "tkstandg", "tkfireg", aim=6, smack="tksmackg|kysabrb1", damage=27, reaction=46, hit=(10, 18))
    right, left = s.m.add("ho:r_staff_across"), s.m.add("ho:l_staff_across")
    over, low = s.m.add("ho:overhead_staff"), s.m.add("ho:r_staff_downswing01")
    s.press("B", right, "swings the rifle")
    s.press("C", left, "swings it back")
    s.press("<D", over, "brings it down from above")
    s.string("BC", right, left, what="there and back")
    s.string("CB", left, right)
    s.swap("r_gutpunch", "ho:leia_staff_thrust")
    s.on(">>C", low, "low sweep", kind=0, power=3)
    for move in (right, left, over):
        s.plays(move, 30, NEAR)
    s.take(r_spin_kick="ho:r_front_kick", r_front_kick="ho:staff_l_front_kick", r_uppercut="ho:l_front_kick")
    s.chain("th", after=right, armed=True)
    throws(s, "thermal detonator", "thermal", THERMAL, 25)


def rebel_soldier(s: Style) -> None:
    """The line: bursts from the shoulder, and quick feet."""
    gunman(s, "kystand2", "kyfire", aim=4, slow=8, smack="kysabrf2", damage=21, pace=0.85)
    s.take(r_uppercut="hs:r_knee", r_gutpunch="hs:r_front_kick", r_spin_kick="hs:r_spin_kick", r_spin_kick_high="hs:l_front_high_kick",
           l_gutpunch="hs:l_gutpunch", r_front_kick="hs:ax_kick")
    s.chain("hs")
    throws(s, "thermal detonator", "thermal", THERMAL, 35)


def abron(s: Style) -> None:
    """A smuggler with nothing to lose: dives, elbows, and light in your eyes."""
    gunman(s, "abstand|tkstandg", "abfire|tkfireg", aim=5, slow=9, smack="tksmackg|kysabrb1", damage=24, hit=(10, 18), reaction=38)
    s.take(r_uppercut="th:thok_head_rush", r_gutpunch="ch:chew_l_push", shoulder_slam="al:dive_roll", r_spin_kick="ho:r_spin_kick",
           r_spin_kick_high="ho:r_kick_to_head", l_gutpunch="hs:l_gutpunch", r_front_kick="ho:spin_low_kicks")
    s.chain("al")
    throws(s, "flash bomb", "flash", FLASH, 35, MIDDLE)


def rebel_commander(s: Style) -> None:
    """Rails for walkers, used on people: charges that stick, and boots to win the time."""
    gunman(s, "kystand2", "kyfirebg", at=1, aim=8, slow=14, smack="icsmack|kysabrb2", damage=26, reaction=41)
    s.take(r_uppercut="hs:two_fist_uppercut", r_gutpunch="ch:r_hammer_punch", r_spin_kick="al:r_kick_to_mid", r_spin_kick_high="hs:r_spin_kick",
           r_front_kick="th:thok_l_front_kick", l_gutpunch="hs:l_gutpunch")
    s.chain("bf", after="r_punch")
    throws(s, "thermal detonator", "thermal", THERMAL, 25)
    s.m.nears = (1700, 3000)


def threepio(s: Style) -> None:
    """Does not want to be here: pushes, trips, falls on people, and gives them a shock without meaning to."""
    s.stand("c3stand", armed=False, longest=90)
    s.sounds.instead(SOUND_HIT, ["punch02", "punch01"], turns=True)
    s.m.drop("sonic_blast", "sonic_sphere", "power_punch_high", "power_punch_low", "sonic_blast_quick", "head_box_attack")
    s.take(l_punch="ch:chew_l_push", r_punch="ch:chew_r_push", r_kick_to_head="ch:r_kick_to_mid", l_front_high_kick="ch:l_front_kick",
           handspring_kick="ch:walking_knee", jump_drop_kick="th:shoulder_slam", r_kick_to_mid="ch:r_front_low_kick",
           arden_r_swing_across="ch:chew_r_lower_punches", arden_l_swing_across="ch:chew_l_lower_punches", r_spin_backhand="ch:gorilla_slap")
    s.chain("ch", armed=True)
    drop = s.m.add("th:thok_butt_drop_shockwave", damage=0)
    s.sends(drop, s.shot("thud", replace(QUAKE, power=0, blast=0xA00, blast_damage=18)), at=33)
    s.on("VVVA", drop, "sits down hard", kind=0)
    s.plays(drop, 20, NEAR, True, 0)
    s.shot("static", STATIC)
    shock = s.act(None, "kyltblt0", "static", at=6)
    s.on("VX>D", shock, "static shock")
    s.plays(shock, 40, MIDDLE, True, 1)


STYLES: dict[str, Callable[[Style], None]] = {
    "kyle_katarn": kyle, "trainer_kyle": trainer_kyle, "dark_kyle": dark_kyle, "yun": yun, "sariss": sariss, "jerec": jerec,
    "dark_rahn": dark_rahn, "boc": boc, "gorc": gorc, "pic": pic, "maw": maw, "jan_ors": jan, "greedo": greedo, "imp_officer": officer, "admiral": admiral, "tie_pilot": tie_pilot,
    "atat_pilot": atat_pilot, "veamon": veamon, "rebel_officer": rebel_officer, "kaerobani": kaerobani, "pirate_raider_2": pirate_two,
    "bossk": bossk, "krugon": krugon, "one_eye": one_eye, "santiago": santiago, "pirate_raider_1": pirate_one,
    "imp_commando": commando, "rugar": rugar, "scout_trooper": scout, "weequay": weequay, "rebel_soldier": rebel_soldier,
    "abron_mar": abron, "rebel_commander": rebel_commander, "c3po": threepio}
