"""The roster combines 34 Jedi Knight and Mysteries of the Sith fighters with 15 from Shadows of the Empire.

The multiplayer characters of both games, without those that Star Wars: Masters of Teras Kasi has itself (Luke
Skywalker, Darth Vader, Mara Jade / Dark Mara, Boba Fett / Jodo Kast, Stormtrooper, Tusken Raider / Hoar) and
without the team colors: 19 from JKDF2 and 11 more from MotS. Then Boc, Gorc, Pic and Maw, whom JKDF2 has in its
campaign only.

All seven Dark Jedi have the bodies of the campaign. The player skins of Jerec, Sariss and Yun are plainer: no
robes, and Sariss has a ponytail there in place of her bun.

Zero copyrighted game bytes live here — only identifiers, moveset/color metadata,
and relative member paths inside the user's own PC games.
"""
from __future__ import annotations

from dataclasses import replace

from .sote import SPECS as SOTE_SPECS
from .types import FighterSpec, VoiceTake

# Roster entry flag bits matching OTK-ROSTER v1 (`src/roster.c`).
FLAG_HAS_MODEL2 = 0x01
FLAG_HAS_VOICE = 0x02
FLAG_IS_JEDI_SABER = 0x04

# Neutral ambient tint matching retail human fighters.
_AMBIENT_DEFAULT = (24, 24, 28)
_AMBIENT_DARK = (26, 20, 26)
_AMBIENT_WARM = (28, 24, 20)
_AMBIENT_COOL = (20, 24, 30)

# Teras Kasi WSF vocal slot indices 0..7:
#   0: FX_SHORT_ATTACK   1: FX_MED_ATTACK    2: FX_LONG_ATTACK
#   3: FX_PAIN_1         4: FX_PAIN_2        5: FX_VICTORY_1
#   6: FX_VICTORY_2      7: FX_EXERTION
# Each slot lists [primary_wav, fallback_wav] so MotS-only users fall back cleanly
# to verified JKMSNDLO.GOO clips when JKDF2 Res1hi.gob is absent.

_VOICE_KYLE_JK: dict[int, list[str]] = {
    0: ["sound/kyljpd.wav", "voice/kk60090.wav"],
    1: ["sound/kylgtsa.wav", "voice/kk60005.wav"],
    2: ["sound/kyljpa.wav", "voice/kk60094.wav"],
    3: ["sound/kylgtsb.wav", "voice/kk60003.wav"],
    4: ["sound/kylgtsc.wav", "voice/kk60004.wav"],
    5: ["voice/i00ky19z.wav", "voice/kk60009.wav"],
    6: ["voice/i00ky86z.wav", "voice/kk60097.wav"],
    7: ["sound/kylgtla.wav", "voice/kk60095.wav"],
}

_VOICE_DARK_KYLE: dict[int, list[str]] = {
    0: ["sound/kyljpa.wav", "voice/kk60090.wav"],
    1: ["sound/kylgtsa.wav", "voice/kk60005.wav"],
    2: ["voice/i00ky28z.wav", "voice/kk60094.wav"],
    3: ["sound/kylgtlb.wav", "voice/kk60003.wav"],
    4: ["sound/kylgtlc.wav", "voice/kk60004.wav"],
    5: ["voice/i00ky28z.wav", "voice/kk60008.wav"],
    6: ["voice/i00ic21z.wav", "voice/kk60097.wav"],
    7: ["sound/kyljpd.wav", "voice/kk60095.wav"],
}

_VOICE_TRAINER_KYLE: dict[int, list[str]] = {
    0: ["sound/kyljpd.wav", "voice/kk60090.wav"],
    1: ["sound/kylgtsa.wav", "voice/kk60005.wav"],
    2: ["sound/kylgtla.wav", "voice/kk60094.wav"],
    3: ["sound/kylgtsb.wav", "voice/kk60003.wav"],
    4: ["sound/kylgtsc.wav", "voice/kk60004.wav"],
    5: ["voice/i00ky01z.wav", "voice/kk60009.wav"],
    6: ["voice/i00o209z.wav", "voice/kk60098.wav"],
    7: ["sound/kyljpa.wav", "voice/kk60095.wav"],
}

_VOICE_DARK_RAHN: dict[int, list[str]] = {
    0: ["sound/kylgtsa.wav", "voice/kk60090.wav"],
    1: ["sound/kyljpa.wav", "voice/kk60005.wav"],
    2: ["voice/i00bo03z.wav", "voice/kk60093.wav"],
    3: ["sound/kylgtlb.wav", "voice/kk60003.wav"],
    4: ["sound/kylgtlc.wav", "voice/kk60004.wav"],
    5: ["voice/i00bo03z.wav", "voice/kk60008.wav"],
    6: ["voice/i00je03z.wav", "voice/kk60097.wav"],
    7: ["sound/kyljpd.wav", "voice/kk60095.wav"],
}

_VOICE_SARISS: dict[int, list[str]] = {
    0: ["sound/i00sa05z.wav", "voice/mj61003.wav"],
    1: ["sound/i00sa07z.wav", "voice/mj61092.wav"],
    2: ["sound/i00sa08z.wav", "voice/mj61089.wav"],
    3: ["sound/i00sa01z.wav", "voice/mj61005.wav"],
    4: ["sound/i00sa02z.wav", "voice/mj61086.wav"],
    5: ["sound/i00sa06z.wav", "voice/mj61085.wav"],
    6: ["sound/i00sa11z.wav", "voice/mj61084.wav"],
    7: ["sound/i00sa09z.wav", "voice/mj61091.wav"],
}

_VOICE_YUN: dict[int, list[str]] = {
    0: ["sound/i00yu10z.wav", "voice/kk60090.wav"],
    1: ["sound/i00yu12z.wav", "voice/kk60005.wav"],
    2: ["voice/i00yu03z.wav", "voice/kk60094.wav"],
    3: ["sound/i00yu05z.wav", "voice/kk60003.wav"],
    4: ["sound/i00yu06z.wav", "voice/kk60004.wav"],
    5: ["sound/i00yu11z.wav", "voice/kk60009.wav"],
    6: ["sound/i00yu09z.wav", "voice/kk60097.wav"],
    7: ["sound/i00yu13z.wav", "voice/kk60095.wav"],
}

_VOICE_BOC: dict[int, list[str]] = {
    0: ["voice/i00bo01z.wav", "sound/ltsaberswing01.wav"],
    1: ["voice/i00bo072.wav", "voice/i00bo01z.wav"],
    2: ["voice/i00bo02z.wav", "voice/i00bo01z.wav"],
    3: ["voice/i00bo07z.wav", "voice/i00bo073.wav"],
    4: ["voice/i00bo073.wav", "voice/i00bo07z.wav"],
    5: ["voice/i00bo04z.wav", "voice/i00bo03z.wav"],
    6: ["voice/i00bo03z.wav", "voice/i00bo06z.wav"],
    7: ["voice/i00bo01z.wav", "sound/ltsaberswing01.wav"],
}
_VOICE_GORC: dict[int, list[str]] = {
    0: ["sound/gorctalk02.wav", "sound/gorcgethit01.wav"],
    1: ["sound/gorctalk02.wav", "sound/gorcgethit02.wav"],
    2: ["sound/gorctalk01.wav", "sound/gorctalk02.wav"],
    3: ["sound/gorcgethit01.wav", "sound/gorcgethit02.wav"],
    4: ["sound/gorcgethit02.wav", "sound/gorcgethit01.wav"],
    5: ["sound/gorctalk01.wav", "sound/gorctalk02.wav"],
    6: ["sound/gorcdie02.wav", "sound/gorctalk01.wav"],
    7: ["sound/gorctalk02.wav", "sound/gorcgethit01.wav"],
}
_VOICE_PIC: dict[int, list[str]] = {
    0: ["sound/i00pi01z.wav", "sound/i00pi11z.wav"],
    1: ["sound/i00pi04z.wav", "sound/i00pi01z.wav"],
    2: ["sound/i00pi12z.wav", "sound/i00pi09z.wav"],
    3: ["sound/i00pi03z.wav", "sound/i00pi10z.wav"],
    4: ["sound/i00pi10z.wav", "sound/i00pi03z.wav"],
    5: ["sound/i00pi05z.wav", "sound/i00pi06z.wav"],
    6: ["sound/i00pi06z.wav", "sound/i00pi05z.wav"],
    7: ["sound/i00pi11z.wav", "sound/i00pi01z.wav"],
}
_VOICE_MAW: dict[int, list[str]] = {
    0: ["sound/mawcrd.wav", "sound/mawcra.wav"],
    1: ["sound/mawcrc.wav", "sound/mawcrd.wav"],
    2: ["sound/mawylb.wav", "sound/mawcrc.wav"],
    3: ["sound/mawcrb.wav", "sound/mawcrf.wav"],
    4: ["sound/mawcrf.wav", "sound/mawcra.wav"],
    5: ["sound/mawlfg.wav", "sound/mawlff.wav"],
    6: ["voice/i00ma01z.wav", "sound/mawlff.wav"],
    7: ["sound/mawcra.wav", "sound/mawcrd.wav"],
}
# The multiplayer set fills five slots with Kyle. The campaign has no
# separate short attacks, but je.snd's death has distinct breaths and
# growls. Use only the nonverbal cues, never the entire 13-second take.
# Keep the multiplayer choices below for installs without the recording.
_JEREC_BREATHS = "voice/i00je04z.wav"
_JEREC_TAKES = {
    0: (VoiceTake(_JEREC_BREATHS, 5000, 5810), VoiceTake(_JEREC_BREATHS, 2770, 3700)),
    1: (VoiceTake(_JEREC_BREATHS, 930, 1880), VoiceTake(_JEREC_BREATHS, 5000, 5810)),
    3: (VoiceTake(_JEREC_BREATHS, 6610, 7810),),
    4: (VoiceTake("voice/i00je03z.wav", 0, 1310), VoiceTake(_JEREC_BREATHS, 2770, 3990)),
    7: (VoiceTake(_JEREC_BREATHS, 930, 1880), VoiceTake(_JEREC_BREATHS, 5000, 5810)),
}
_VOICE_JEREC: dict[int, list[str]] = {
    0: ["sound/kyljpd.wav", "voice/kk60090.wav"],
    1: ["sound/kylgtsa.wav", "voice/kk60005.wav"],
    2: ["voice/i00je02z.wav", "voice/kk60093.wav"],
    3: ["sound/kylgtsb.wav", "voice/kk60003.wav"],
    4: ["sound/kylgtlc.wav", "voice/kk60004.wav"],
    5: ["voice/i00je01z.wav", "voice/kk60008.wav"],
    6: ["voice/i00je03z.wav", "voice/kk60097.wav"],
    7: ["sound/kylgtlb.wav", "voice/kk60095.wav"],
}

_VOICE_JAN_ORS: dict[int, list[str]] = {
    0: ["sound/i00sa09z.wav", "voice/mj61003.wav"],
    1: ["sound/i00sa08z.wav", "voice/mj61092.wav"],
    2: ["sound/i00sa07z.wav", "voice/mj61087.wav"],
    3: ["sound/i00sa03z.wav", "voice/mj61005.wav"],
    4: ["sound/i00sa04z.wav", "voice/mj61091.wav"],
    5: ["sound/i00sa06z.wav", "voice/mj61085.wav"],
    6: ["sound/i00sa11z.wav", "voice/mj61084.wav"],
    7: ["sound/i00sa05z.wav", "voice/mj61086.wav"],
}

_VOICE_BOSSK: dict[int, list[str]] = {
    0: ["sound/bossk-1.wav", "sound/bs50063.wav"],
    1: ["sound/bossk-1.wav", "sound/bs50056.wav"],
    2: ["sound/bossk-1.wav", "sound/bs50064.wav"],
    3: ["sound/bossk-3.wav", "sound/bs50059.wav"],
    4: ["sound/bossk-3.wav", "sound/bs50060.wav"],
    5: ["sound/bossk-1.wav", "sound/bs50063.wav"],
    6: ["sound/bosskdie.wav", "sound/bs50061.wav"],
    7: ["sound/bossk-3.wav", "sound/bs50062.wav"],
}

_VOICE_C3PO: dict[int, list[str]] = {
    0: ["sound/ptcldroidtalk01.wav"],
    1: ["sound/ptcldroidtalk01.wav"],
    2: ["sound/ptcldroidtalk01.wav"],
    3: ["sound/ptcldroidgethit01.wav"],
    4: ["sound/ptcldroidgethit01.wav"],
    5: ["sound/ptcldroidtalk01.wav"],
    6: ["sound/ptcldroiddie01.wav"],
    7: ["sound/ptcldroidgethit01.wav"],
}

_VOICE_GREEDO: dict[int, list[str]] = {
    0: ["sound/i00gr02z.wav", "sound/gr50030.wav"],
    1: ["sound/i00gr03z.wav", "sound/gr50032.wav"],
    2: ["sound/i00gr08z.wav", "sound/gr50020.wav"],
    3: ["sound/i00gr04z.wav", "sound/gr50021.wav"],
    4: ["sound/i00gr05z.wav", "sound/gr50022.wav"],
    5: ["sound/i00gr01t.wav", "sound/gr50018.wav"],
    6: ["sound/i00gr12z.wav", "sound/gr50023.wav"],
    7: ["sound/i00gr06z.wav", "sound/gr50034.wav"],
}

_VOICE_IMP_COMMANDO: dict[int, list[str]] = {
    0: ["voice/i00ic13z.wav", "voice/ic50112.wav"],
    1: ["voice/i00ic10z.wav", "voice/ic50102.wav"],
    2: ["voice/i00ic04z.wav", "voice/ic50115.wav"],
    3: ["voice/i00ic17z.wav", "voice/ic50116.wav"],
    4: ["voice/i00ic18z.wav", "voice/ic50117.wav"],
    5: ["voice/i00ic03z.wav", "voice/ic50103.wav"],
    6: ["voice/i00ic19z.wav", "voice/ic50118.wav"],
    7: ["voice/i00ic02z.wav", "voice/ic50119.wav"],
}

_VOICE_IMP_OFFICER: dict[int, list[str]] = {
    0: ["voice/i00o201z.wav", "voice/io60138.wav"],
    1: ["voice/i00o205z.wav", "voice/io60137.wav"],
    2: ["voice/i00o204z.wav", "voice/io50124.wav"],
    3: ["voice/i00o317z.wav", "voice/ic50116.wav"],
    4: ["voice/i00o318z.wav", "voice/ic50117.wav"],
    5: ["voice/i00o204z.wav", "voice/io60142.wav"],
    6: ["voice/i00o209z.wav", "voice/io50128.wav"],
    7: ["voice/i00o319z.wav", "voice/ic50119.wav"],
}

_VOICE_ADMIRAL: dict[int, list[str]] = {
    0: ["voice/i00o101z.wav", "voice/io60138.wav"],
    1: ["voice/i00o105z.wav", "voice/io50124.wav"],
    2: ["voice/i00o104z.wav", "voice/io60137.wav"],
    3: ["voice/i00ic17z.wav", "voice/ic50116.wav"],
    4: ["voice/i00ic18z.wav", "voice/ic50117.wav"],
    5: ["voice/i00o104z.wav", "voice/io60142.wav"],
    6: ["voice/i00o109z.wav", "voice/io50128.wav"],
    7: ["voice/i00o101z.wav", "voice/ic50118.wav"],
}

_VOICE_MP1: dict[int, list[str]] = {
    0: ["sound/kylgtsa.wav", "voice/kk60090.wav"],
    1: ["sound/kyljpd.wav", "voice/kk60005.wav"],
    2: ["voice/i00ic04z.wav", "voice/kk60094.wav"],
    3: ["sound/kylgtsb.wav", "voice/kk60003.wav"],
    4: ["sound/kylgtlc.wav", "voice/kk60004.wav"],
    5: ["voice/i00ic01z.wav", "voice/kk60009.wav"],
    6: ["voice/i00ic19z.wav", "voice/kk60097.wav"],
    7: ["sound/kylgtla.wav", "voice/kk60095.wav"],
}

_VOICE_MP2: dict[int, list[str]] = {
    0: ["sound/kyljpa.wav", "voice/kk60090.wav"],
    1: ["sound/kylgtsa.wav", "voice/kk60005.wav"],
    2: ["voice/i00ic02z.wav", "voice/kk60094.wav"],
    3: ["sound/kylgtsb.wav", "voice/kk60003.wav"],
    4: ["sound/kylgtlc.wav", "voice/kk60004.wav"],
    5: ["voice/i00ic03z.wav", "voice/kk60008.wav"],
    6: ["voice/i00ic21z.wav", "voice/kk60098.wav"],
    7: ["sound/kylgtlb.wav", "voice/kk60095.wav"],
}

_VOICE_MP4: dict[int, list[str]] = {
    0: ["sound/kyljpd.wav", "voice/kk60090.wav"],
    1: ["sound/kylgtsa.wav", "voice/kk60005.wav"],
    2: ["voice/i00o105z.wav", "voice/kk60094.wav"],
    3: ["sound/kylgtlb.wav", "voice/kk60003.wav"],
    4: ["sound/kylgtsc.wav", "voice/kk60004.wav"],
    5: ["voice/i00ic04z.wav", "voice/kk60009.wav"],
    6: ["voice/i00o109z.wav", "voice/kk60097.wav"],
    7: ["sound/kylgtlc.wav", "voice/kk60095.wav"],
}

_VOICE_WEEQUAY: dict[int, list[str]] = {
    0: ["sound/wq50095.wav"],
    1: ["sound/wq50079.wav"],
    2: ["sound/wq50076.wav"],
    3: ["sound/wq50079.wav"],
    4: ["sound/wq50095.wav"],
    5: ["sound/wq50076.wav"],
    6: ["sound/wq50080.wav"],
    7: ["sound/wq50084.wav"],
}

_VOICE_PIRATE_1: dict[int, list[str]] = {
    0: ["voice/pr64135.wav"],
    1: ["voice/pr64136.wav"],
    2: ["voice/pr64130.wav"],
    3: ["voice/st50173.wav"],
    4: ["voice/st50174.wav"],
    5: ["voice/pr64132.wav"],
    6: ["voice/st50175.wav"],
    7: ["voice/pr64135.wav"],
}

_VOICE_PIRATE_2: dict[int, list[str]] = {
    0: ["voice/pr64136.wav"],
    1: ["voice/pr64135.wav"],
    2: ["voice/pr64131.wav"],
    3: ["voice/st50174.wav"],
    4: ["voice/st50173.wav"],
    5: ["voice/pr64131.wav"],
    6: ["voice/st50176.wav"],
    7: ["voice/pr64130.wav"],
}

_VOICE_ABRON: dict[int, list[str]] = {
    0: ["voice/kk60090.wav"],
    1: ["voice/pr64136.wav"],
    2: ["voice/pr64130.wav"],
    3: ["voice/kk60003.wav"],
    4: ["voice/kk60004.wav"],
    5: ["voice/pr64132.wav"],
    6: ["voice/kk60097.wav"],
    7: ["voice/kk60005.wav"],
}

_VOICE_KAEROBANI: dict[int, list[str]] = {
    0: ["voice/kk60005.wav"],
    1: ["voice/kk60090.wav"],
    2: ["voice/pr64131.wav"],
    3: ["voice/kk60003.wav"],
    4: ["voice/kk60004.wav"],
    5: ["voice/pr64131.wav"],
    6: ["voice/kk60098.wav"],
    7: ["voice/kk60095.wav"],
}

_VOICE_SCOUT: dict[int, list[str]] = {
    0: ["voice/st50168.wav"],
    1: ["voice/st50159.wav"],
    2: ["voice/st50165.wav"],
    3: ["voice/st50173.wav"],
    4: ["voice/st50174.wav"],
    5: ["voice/st50156.wav"],
    6: ["voice/st50175.wav"],
    7: ["voice/st50177.wav"],
}

_VOICE_TIE_PILOT: dict[int, list[str]] = {
    0: ["voice/st50168.wav"],
    1: ["voice/st50165.wav"],
    2: ["voice/st50148.wav"],
    3: ["voice/st50174.wav"],
    4: ["voice/st50173.wav"],
    5: ["voice/st50158.wav"],
    6: ["voice/st50176.wav"],
    7: ["voice/st50177.wav"],
}

_VOICE_ATAT_PILOT: dict[int, list[str]] = {
    0: ["voice/st50168.wav"],
    1: ["voice/st50157.wav"],
    2: ["voice/st60123.wav"],
    3: ["voice/st50173.wav"],
    4: ["voice/st50174.wav"],
    5: ["voice/st60132.wav"],
    6: ["voice/st50175.wav"],
    7: ["voice/st50178.wav"],
}

_VOICE_REBEL_1: dict[int, list[str]] = {
    0: ["voice/kk60090.wav"],
    1: ["voice/rc61123.wav"],
    2: ["voice/rc61121.wav"],
    3: ["voice/rc61124.wav"],
    4: ["voice/rc61125.wav"],
    5: ["voice/rc61121.wav"],
    6: ["voice/rc61126.wav"],
    7: ["voice/kk60005.wav"],
}

_VOICE_REBEL_2: dict[int, list[str]] = {
    0: ["voice/kk60090.wav"],
    1: ["voice/rc61123.wav"],
    2: ["voice/rc61122.wav"],
    3: ["voice/rc61124.wav"],
    4: ["voice/rc61125.wav"],
    5: ["voice/rc61122.wav"],
    6: ["voice/rc61138.wav"],
    7: ["voice/kk60003.wav"],
}

_VOICE_REBEL_3: dict[int, list[str]] = {
    0: ["voice/kk60090.wav"],
    1: ["voice/rc61123.wav"],
    2: ["voice/rc61121.wav"],
    3: ["voice/rc61125.wav"],
    4: ["voice/rc61124.wav"],
    5: ["voice/rc61121.wav"],
    6: ["voice/rc61139.wav"],
    7: ["voice/kk60004.wav"],
}


ROSTER_SPECS: list[FighterSpec] = [
    # -----------------------------------------------------------------------
    # JKDF2: 19 whose models are in both JKDF2's Res2.gob and MotS's JKMRES.GOO, and four Dark Jedi of its campaign
    # -----------------------------------------------------------------------
    FighterSpec(
        id="kyle_katarn",
        name="KYLE KATARN",
        group="JKDF2",
        source_game="jkdf2",
        model_3do="ky.3do",
        template="ls",
        scale_mul=1.0,
        ambient_rgb=_AMBIENT_DEFAULT,
        alt_tint_rgb=(195, 220, 255),
        saber_rgb=(255, 224, 40),
        flags=FLAG_HAS_MODEL2 | FLAG_HAS_VOICE | FLAG_IS_JEDI_SABER,
        snd_primary="ky.snd",
        snd_game="jkdf2",
        voice_clips=_VOICE_KYLE_JK,
        saber="kyle",
    ),
    FighterSpec(
        id="jerec",
        name="JEREC",
        group="JKDF2",
        source_game="jkdf2",
        model_3do="je.3do",
        template="dv",
        scale_mul=1.0,
        ambient_rgb=_AMBIENT_DARK,
        alt_tint_rgb=(220, 175, 255),
        saber_rgb=(255, 24, 24),
        flags=FLAG_HAS_MODEL2 | FLAG_HAS_VOICE | FLAG_IS_JEDI_SABER,
        snd_primary="kyJerec.snd",
        snd_game="jkdf2",
        voice_clips=_VOICE_JEREC,
        voice_takes=_JEREC_TAKES,
        saber="jerec",
        palette="20val",
        own_body=True,
        skin="kyA19.3do",
    ),
    FighterSpec(
        id="sariss",
        name="SARISS",
        group="JKDF2",
        source_game="jkdf2",
        model_3do="sa.3do",
        template="ls",
        scale_mul=1.0,
        ambient_rgb=_AMBIENT_COOL,
        alt_tint_rgb=(255, 195, 220),
        saber_rgb=(72, 152, 255),
        flags=FLAG_HAS_MODEL2 | FLAG_HAS_VOICE | FLAG_IS_JEDI_SABER,
        snd_primary="kyfemale.snd",
        snd_game="jkdf2",
        voice_clips=_VOICE_SARISS,
        saber="sariss",
        palette="17sarris",
        own_body=True,
        skin="kyA9.3do",
    ),
    FighterSpec(
        id="yun",
        name="YUN",
        group="JKDF2",
        source_game="jkdf2",
        model_3do="yu.3do",
        template="ls",
        scale_mul=0.9,
        ambient_rgb=_AMBIENT_WARM,
        alt_tint_rgb=(185, 240, 225),
        saber_rgb=(255, 208, 32),
        flags=FLAG_HAS_MODEL2 | FLAG_HAS_VOICE | FLAG_IS_JEDI_SABER,
        snd_primary="kyYun.snd",
        snd_game="jkdf2",
        voice_clips=_VOICE_YUN,
        saber="yun",
        palette="01narsh",
        own_body=True,
        skin="kyA18.3do",
    ),
    FighterSpec(
        id="boc",
        name="BOC",
        group="JKDF2",
        source_game="jkdf2",
        model_3do="bo.3do",
        template="ls",
        scale_mul=1.0,
        ambient_rgb=_AMBIENT_DARK,
        alt_tint_rgb=(255, 210, 170),
        saber_rgb=(220, 90, 255),
        flags=FLAG_HAS_MODEL2 | FLAG_HAS_VOICE | FLAG_IS_JEDI_SABER,
        snd_primary="bo.snd",
        snd_game="jkdf2",
        voice_clips=_VOICE_BOC,
        saber="boc",
        palette="20val",
        own_body=True,
    ),
    FighterSpec(
        id="gorc",
        name="GORC",
        group="JKDF2",
        source_game="jkdf2",
        model_3do="go.3do",
        template="dv",
        scale_mul=1.0,
        ambient_rgb=_AMBIENT_DARK,
        alt_tint_rgb=(190, 220, 255),
        saber_rgb=(255, 110, 0),
        flags=FLAG_HAS_MODEL2 | FLAG_HAS_VOICE | FLAG_IS_JEDI_SABER,
        snd_primary="go.snd",
        snd_game="jkdf2",
        voice_clips=_VOICE_GORC,
        saber="gorc",
        palette="11pic",
        own_body=True,
    ),
    FighterSpec(
        id="pic",
        name="PIC",
        group="JKDF2",
        source_game="jkdf2",
        model_3do="pi.3do",
        template="ls",
        scale_mul=1.0,
        ambient_rgb=_AMBIENT_WARM,
        alt_tint_rgb=(200, 255, 200),
        saber_rgb=(255, 110, 0),
        flags=FLAG_HAS_MODEL2 | FLAG_HAS_VOICE | FLAG_IS_JEDI_SABER,
        snd_primary="pi.snd",
        snd_game="jkdf2",
        voice_clips=_VOICE_PIC,
        saber="pic",
        palette="11pic",
        own_body=True,
    ),
    FighterSpec(
        id="maw",
        name="MAW",
        group="JKDF2",
        source_game="jkdf2",
        model_3do="ma.3do",
        template="dv",
        scale_mul=1.0,
        ambient_rgb=_AMBIENT_DARK,
        alt_tint_rgb=(210, 190, 255),
        saber_rgb=(255, 30, 0),
        flags=FLAG_HAS_MODEL2 | FLAG_HAS_VOICE | FLAG_IS_JEDI_SABER,
        snd_primary="ma.snd",
        snd_game="jkdf2",
        voice_clips=_VOICE_MAW,
        saber="maw",
        palette="15maw",
        own_body=True,
    ),
    FighterSpec(
        id="jan_ors",
        name="JAN ORS",
        group="JKDF2",
        source_game="jkdf2",
        model_3do="kyA10.3do",
        template="hs",
        scale_mul=1.0,
        ambient_rgb=_AMBIENT_DEFAULT,
        alt_tint_rgb=(255, 210, 180),
        saber_rgb=None,
        flags=FLAG_HAS_MODEL2 | FLAG_HAS_VOICE,
        snd_primary="kyfemale.snd",
        snd_game="jkdf2",
        voice_clips=_VOICE_JAN_ORS,
        weapon="bryar",
    ),
    FighterSpec(
        id="bossk",
        name="BOSSK",
        group="JKDF2",
        source_game="jkdf2",
        model_3do="kyI14.3do",
        template="ch",
        scale_mul=1.07,
        ambient_rgb=_AMBIENT_WARM,
        alt_tint_rgb=(190, 235, 190),
        saber_rgb=None,
        flags=FLAG_HAS_MODEL2 | FLAG_HAS_VOICE,
        snd_primary="kybossk.snd",
        snd_game="jkdf2",
        voice_clips=_VOICE_BOSSK,
        weapon="concussion",
    ),
    FighterSpec(
        id="greedo",
        name="GREEDO",
        group="JKDF2",
        source_game="jkdf2",
        model_3do="kyA17.3do",
        template="hs",
        scale_mul=1.0,
        ambient_rgb=_AMBIENT_DEFAULT,
        alt_tint_rgb=(255, 205, 175),
        saber_rgb=None,
        flags=FLAG_HAS_MODEL2 | FLAG_HAS_VOICE,
        snd_primary="kygreedo.snd",
        snd_game="jkdf2",
        voice_clips=_VOICE_GREEDO,
        weapon="blastech",
    ),
    FighterSpec(
        id="c3po",
        name="C-3PO",
        group="JKDF2",
        source_game="jkdf2",
        model_3do="kyA16.3do",
        template="al",
        scale_mul=1.0,
        ambient_rgb=_AMBIENT_WARM,
        alt_tint_rgb=(195, 215, 240),  # Silver/TC-14 Costume 2!
        saber_rgb=None,
        flags=FLAG_HAS_MODEL2 | FLAG_HAS_VOICE,
        snd_primary="ky3po.snd",
        snd_game="jkdf2",
        voice_clips=_VOICE_C3PO,
    ),
    FighterSpec(
        id="dark_kyle",
        name="DARK KYLE",
        group="JKDF2",
        source_game="jkdf2",
        model_3do="kyE6.3do",
        template="ls",
        scale_mul=1.0,
        ambient_rgb=_AMBIENT_DARK,
        alt_tint_rgb=(255, 185, 185),
        saber_rgb=(255, 80, 16),
        flags=FLAG_HAS_MODEL2 | FLAG_HAS_VOICE | FLAG_IS_JEDI_SABER,
        snd_primary="kyMP2.snd",
        snd_game="jkdf2",
        voice_clips=_VOICE_DARK_KYLE,
        saber="dark_kyle",
    ),
    FighterSpec(
        id="dark_rahn",
        name="DARK RAHN",
        group="JKDF2",
        source_game="jkdf2",
        model_3do="kyJ1.3do",
        template="dv",
        scale_mul=1.0,
        ambient_rgb=_AMBIENT_DARK,
        alt_tint_rgb=(205, 190, 255),
        saber_rgb=(176, 64, 255),
        flags=FLAG_HAS_MODEL2 | FLAG_HAS_VOICE | FLAG_IS_JEDI_SABER,
        snd_primary="kyJerec.snd",
        snd_game="jkdf2",
        voice_clips=_VOICE_DARK_RAHN,
        saber="rahn",
    ),
    FighterSpec(
        id="trainer_kyle",
        name="TRAINER KYLE",
        group="JKDF2",
        source_game="jkdf2",
        model_3do="kyD0.3do",
        template="ls",
        scale_mul=1.0,
        ambient_rgb=_AMBIENT_DEFAULT,
        alt_tint_rgb=(185, 230, 255),
        saber_rgb=(40, 255, 64),
        flags=FLAG_HAS_MODEL2 | FLAG_HAS_VOICE | FLAG_IS_JEDI_SABER,
        snd_primary="kyMP3.snd",
        snd_game="jkdf2",
        voice_clips=_VOICE_TRAINER_KYLE,
        saber="trainer",
    ),
    FighterSpec(
        id="imp_commando",
        name="IMP COMMANDO",
        group="JKDF2",
        source_game="jkdf2",
        model_3do="kyA11.3do",
        template="bf",
        scale_mul=1.0,
        ambient_rgb=_AMBIENT_COOL,
        alt_tint_rgb=(235, 195, 195),
        saber_rgb=None,
        flags=FLAG_HAS_MODEL2 | FLAG_HAS_VOICE,
        snd_primary="kyMP1.snd",
        snd_game="jkdf2",
        voice_clips=_VOICE_IMP_COMMANDO,
        weapon="repeater",
    ),
    FighterSpec(
        id="imp_officer",
        name="IMP OFFICER",
        group="JKDF2",
        source_game="jkdf2",
        model_3do="kyA12.3do",
        template="hs",
        scale_mul=1.0,
        ambient_rgb=_AMBIENT_COOL,
        alt_tint_rgb=(220, 225, 245),
        saber_rgb=None,
        flags=FLAG_HAS_MODEL2 | FLAG_HAS_VOICE,
        snd_primary="kyMP3.snd",
        snd_game="jkdf2",
        voice_clips=_VOICE_IMP_OFFICER,
        weapon="officer",
    ),
    FighterSpec(
        id="admiral",
        name="ADMIRAL",
        group="JKDF2",
        source_game="jkdf2",
        model_3do="kyG7.3do",
        template="hs",
        scale_mul=1.0,
        ambient_rgb=_AMBIENT_COOL,
        alt_tint_rgb=(245, 225, 195),
        saber_rgb=None,
        flags=FLAG_HAS_MODEL2 | FLAG_HAS_VOICE,
        snd_primary="kyMP3.snd",
        snd_game="jkdf2",
        voice_clips=_VOICE_ADMIRAL,
        weapon="officer",
    ),
    FighterSpec(
        id="krugon",
        name="KRUGON",
        group="JKDF2",
        source_game="jkdf2",
        model_3do="kyB3.3do",
        template="ch",
        scale_mul=1.0,
        ambient_rgb=_AMBIENT_COOL,
        alt_tint_rgb=(255, 200, 185),
        saber_rgb=None,
        flags=FLAG_HAS_MODEL2 | FLAG_HAS_VOICE,
        snd_primary="kyMP4.snd",
        snd_game="jkdf2",
        voice_clips=_VOICE_MP4,
        weapon="bowcaster",
    ),
    FighterSpec(
        id="one_eye",
        name="ONE-EYE",
        group="JKDF2",
        source_game="jkdf2",
        model_3do="kyC5.3do",
        template="ch",
        scale_mul=1.0,
        ambient_rgb=_AMBIENT_WARM,
        alt_tint_rgb=(190, 225, 255),
        saber_rgb=None,
        flags=FLAG_HAS_MODEL2 | FLAG_HAS_VOICE,
        snd_primary="kyMP1.snd",
        snd_game="jkdf2",
        voice_clips=_VOICE_MP1,
        weapon="carbonite",
    ),
    FighterSpec(
        id="veamon",
        name="VEAMON",
        group="JKDF2",
        source_game="jkdf2",
        model_3do="kyF2.3do",
        template="hs",
        scale_mul=1.0,
        ambient_rgb=_AMBIENT_COOL,
        alt_tint_rgb=(235, 210, 255),
        saber_rgb=None,
        flags=FLAG_HAS_MODEL2 | FLAG_HAS_VOICE,
        snd_primary="kyMP1.snd",
        snd_game="jkdf2",
        voice_clips=_VOICE_MP1,
        weapon="bryar",
    ),
    FighterSpec(
        id="santiago",
        name="SANTIAGO",
        group="JKDF2",
        source_game="jkdf2",
        model_3do="kyK7.3do",
        template="ch",
        scale_mul=1.0,
        ambient_rgb=_AMBIENT_WARM,
        alt_tint_rgb=(195, 235, 210),
        saber_rgb=None,
        flags=FLAG_HAS_MODEL2 | FLAG_HAS_VOICE,
        snd_primary="kyMP2.snd",
        snd_game="jkdf2",
        voice_clips=_VOICE_MP2,
        weapon="repeater",
    ),
    FighterSpec(
        id="rugar",
        name="RUGAR",
        group="JKDF2",
        source_game="jkdf2",
        model_3do="kyL8.3do",
        template="bf",
        scale_mul=1.0,
        ambient_rgb=_AMBIENT_WARM,
        alt_tint_rgb=(205, 220, 255),
        saber_rgb=None,
        flags=FLAG_HAS_MODEL2 | FLAG_HAS_VOICE,
        snd_primary="kyMP4.snd",
        snd_game="jkdf2",
        voice_clips=_VOICE_MP4,
        weapon="seeker",
    ),
    # -----------------------------------------------------------------------
    # MotS-Exclusive (11 fighters — in MotS JKMRES.GOO / JKMSNDLO.GOO)
    # -----------------------------------------------------------------------
    FighterSpec(
        id="scout_trooper",
        name="SCOUT TROOPER",
        group="MOTS",
        source_game="mots",
        model_3do="kyst.3do",
        template="bf",
        scale_mul=1.0,
        ambient_rgb=_AMBIENT_DEFAULT,
        alt_tint_rgb=(215, 235, 200),
        saber_rgb=None,
        flags=FLAG_HAS_MODEL2 | FLAG_HAS_VOICE,
        snd_primary="kyst.snd",
        snd_game="mots",
        voice_clips=_VOICE_SCOUT,
        weapon="scope",
    ),
    FighterSpec(
        id="tie_pilot",
        name="TIE PILOT",
        group="MOTS",
        source_game="mots",
        model_3do="kytp.3do",
        template="hs",
        scale_mul=1.0,
        ambient_rgb=_AMBIENT_COOL,
        alt_tint_rgb=(240, 195, 195),
        saber_rgb=None,
        flags=FLAG_HAS_MODEL2 | FLAG_HAS_VOICE,
        snd_primary="kyst.snd",
        snd_game="mots",
        voice_clips=_VOICE_TIE_PILOT,
        weapon="officer",
    ),
    FighterSpec(
        id="atat_pilot",
        name="AT-AT PILOT",
        group="MOTS",
        source_game="mots",
        model_3do="kyap.3do",
        template="hs",
        scale_mul=1.0,
        ambient_rgb=_AMBIENT_COOL,
        alt_tint_rgb=(205, 225, 245),
        saber_rgb=None,
        flags=FLAG_HAS_MODEL2 | FLAG_HAS_VOICE,
        snd_primary="kyst.snd",
        snd_game="mots",
        voice_clips=_VOICE_ATAT_PILOT,
        weapon="officer",
    ),
    FighterSpec(
        id="weequay",
        name="WEEQUAY",
        group="MOTS",
        source_game="mots",
        model_3do="kywq.3do",
        template="bf",
        scale_mul=1.0,
        ambient_rgb=_AMBIENT_WARM,
        alt_tint_rgb=(205, 230, 255),
        saber_rgb=None,
        flags=FLAG_HAS_MODEL2 | FLAG_HAS_VOICE,
        snd_primary="wqstr.snd",
        snd_game="mots",
        voice_clips=_VOICE_WEEQUAY,
        weapon="trooper",
    ),
    FighterSpec(
        id="rebel_soldier",
        name="REBEL SOLDIER",
        group="MOTS",
        source_game="mots",
        model_3do="kyrc.3do",
        template="bf",
        scale_mul=1.0,
        ambient_rgb=_AMBIENT_DEFAULT,
        alt_tint_rgb=(240, 220, 190),
        saber_rgb=None,
        flags=FLAG_HAS_MODEL2 | FLAG_HAS_VOICE,
        snd_primary="rc.snd",
        snd_game="mots",
        voice_clips=_VOICE_REBEL_1,
        weapon="trooper",
    ),
    FighterSpec(
        id="rebel_officer",
        name="REBEL OFFICER",
        group="MOTS",
        source_game="mots",
        model_3do="kyro.3do",
        template="hs",
        scale_mul=1.0,
        ambient_rgb=_AMBIENT_DEFAULT,
        alt_tint_rgb=(205, 235, 240),
        saber_rgb=None,
        flags=FLAG_HAS_MODEL2 | FLAG_HAS_VOICE,
        snd_primary="rc.snd",
        snd_game="mots",
        voice_clips=_VOICE_REBEL_2,
        weapon="bryar",
    ),
    FighterSpec(
        id="rebel_commander",
        name="REBEL COMDR",
        group="MOTS",
        source_game="mots",
        model_3do="kyrm.3do",
        template="bf",
        scale_mul=1.0,
        ambient_rgb=_AMBIENT_DEFAULT,
        alt_tint_rgb=(245, 210, 210),
        saber_rgb=None,
        flags=FLAG_HAS_MODEL2 | FLAG_HAS_VOICE,
        snd_primary="rc.snd",
        snd_game="mots",
        voice_clips=_VOICE_REBEL_3,
        weapon="rail",
    ),
    FighterSpec(
        id="kaerobani",
        name="KAEROBANI",
        group="MOTS",
        source_game="mots",
        model_3do="KYkb.3do",
        template="hs",
        scale_mul=1.0,
        ambient_rgb=_AMBIENT_WARM,
        alt_tint_rgb=(200, 225, 255),
        saber_rgb=None,
        flags=FLAG_HAS_MODEL2 | FLAG_HAS_VOICE,
        snd_primary="ky.snd",
        snd_game="mots",
        voice_clips=_VOICE_KAEROBANI,
        weapon="blastech",
    ),
    FighterSpec(
        id="abron_mar",
        name="ABRON MAR",
        group="MOTS",
        source_game="mots",
        model_3do="kyab.3do",
        template="bf",
        scale_mul=1.0,
        ambient_rgb=_AMBIENT_WARM,
        alt_tint_rgb=(215, 240, 210),
        saber_rgb=None,
        flags=FLAG_HAS_MODEL2 | FLAG_HAS_VOICE,
        snd_primary="ky.snd",
        snd_game="mots",
        voice_clips=_VOICE_ABRON,
        weapon="trooper",
    ),
    FighterSpec(
        id="pirate_raider_1",
        name="PIRATE RAIDER",
        group="MOTS",
        source_game="mots",
        model_3do="kyPR.3do",
        template="ch",
        scale_mul=1.0,
        ambient_rgb=_AMBIENT_WARM,
        alt_tint_rgb=(195, 215, 250),
        saber_rgb=None,
        flags=FLAG_HAS_MODEL2 | FLAG_HAS_VOICE,
        snd_primary="pr.snd",
        snd_game="mots",
        voice_clips=_VOICE_PIRATE_1,
        weapon="rail",
    ),
    FighterSpec(
        id="pirate_raider_2",
        name="PIRATE RAIDER2",
        group="MOTS",
        source_game="mots",
        model_3do="kyp2.3do",
        template="hs",
        scale_mul=1.0,
        ambient_rgb=_AMBIENT_WARM,
        alt_tint_rgb=(235, 200, 245),
        saber_rgb=None,
        flags=FLAG_HAS_MODEL2 | FLAG_HAS_VOICE,
        snd_primary="prstr.snd",
        snd_game="mots",
        voice_clips=_VOICE_PIRATE_2,
        weapon="blastech",
    ),
]


def select_roster(
    has_jkdf2: bool,
    has_mots: bool,
    slugs: list[str] | None = None,
    has_sote: bool = False,
) -> list[FighterSpec]:
    """Return the available roster specs for the supplied game install(s).

    - Both JKDF2 & MotS -> all 34 fighters (22 kHz JKDF2 voices for its own, MotS for the others)
    - MotS only         -> 30 fighters: JKMRES.GOO has the skins of JKDF2's multiplayer, but not the four bosses
                           who only fight in its campaign
    - JKDF2 only        -> 23 JKDF2 fighters
    - Shadows adds its 15 to any of those groups and works on its own.
    """
    if has_mots:
        available = [spec if has_jkdf2 or not spec.own_body else
                     replace(spec, model_3do=spec.skin, palette="", scale_mul=1.0, own_body=False)
                     for spec in ROSTER_SPECS if has_jkdf2 or not spec.own_body or spec.skin]
    elif has_jkdf2:
        available = [spec for spec in ROSTER_SPECS if spec.source_game == "jkdf2"]
    else:
        available = []
    if has_sote:
        available += SOTE_SPECS

    if slugs is None:
        return available

    wanted = [s.strip().lower() for s in slugs if s.strip()]
    by_id = {spec.id: spec for spec in available}
    all_ids = {spec.id for spec in ROSTER_SPECS}
    sote_ids = {spec.id for spec in SOTE_SPECS}
    selected: list[FighterSpec] = []
    for slug in wanted:
        if slug in by_id:
            selected.append(by_id[slug])
        elif slug in all_ids:
            game = "Mysteries of the Sith (--mots)" if not has_mots else "Jedi Knight: Dark Forces II (--jkdf2)"
            raise ValueError(f"Fighter {slug!r} requires {game}")
        elif slug in sote_ids:
            raise ValueError(f"Fighter {slug!r} requires Shadows of the Empire (--sote)")
        else:
            raise ValueError(f"Unknown fighter slug: {slug!r}")
    return selected
