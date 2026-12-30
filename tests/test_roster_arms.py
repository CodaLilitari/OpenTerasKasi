"""Shots, their pictures, the sounds and the list of moves, with textures and recordings made up here."""
from __future__ import annotations

import io
import struct
import unittest
import wave
from dataclasses import replace
from types import SimpleNamespace

import extra_packages  # noqa: F401  (or skip)
import numpy as np

import made_up_fighter  # it also puts the importer on the path

from jk_roster import anim
from jk_roster.arms import _ORDER, PAGE, SHEET, WAYS, Pictures, Shot, bolt_picture, glow_picture, spark_picture, write_arms
from jk_roster.fighters import STYLES
from jk_roster.manifest import ROSTER_SPECS, select_roster
from jk_roster.movelist import as_page, as_text, spelled
from jk_roster.sabers import KYLE_GRIP, KYLE_LENGTH, SABERS, load_saber
from jk_roster.sounds import OWN, Sounds
from jk_roster.types import VoiceTake
from jk_roster.styles import Built, Style
from jk_roster.tk_disc import ParsedBmdNode, _merge_bbox
from jk_roster.weapons import CHARGE, FLASH, THERMAL, WEAPONS


def texture(width: int, height: int, cels: int = 1) -> bytes:
    """A .mat with 8 bit pictures, each filled with its number."""
    out = struct.pack("<4siIii", b"MAT ", 0x32, 2, cels, cels) + struct.pack("<14I", 0, 8, *[0] * 12)
    out += struct.pack("<10i", 8, 10, *[0] * 8) * cels
    for i in range(cels):
        out += struct.pack("<6i", width, height, 0, 0, 0, 1) + bytes([i + 1]) * (width * height)
    return out


def recording(seconds: float, rate: int = 11025, loud: float = 0.2) -> bytes:
    t = np.arange(round(seconds * rate)) / rate
    out = io.BytesIO()
    with wave.open(out, "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(rate)
        f.writeframes((np.cos(2 * np.pi * 440 * t) * loud * 32767).astype("<i2").tobytes())
    return out.getvalue()


class Archives:
    """What the importer asks the games' archives for."""

    cmp_rgb = bytes((i, 255 - i, 128)[c] for i in range(256) for c in range(3))

    def __init__(self, mats: dict[str, bytes] | None = None, wavs: dict[str, bytes] | None = None) -> None:
        self.mats, self.wavs = mats or {}, wavs or {}

    def read_mat(self, name: str, prefer: str = "") -> bytes:
        return self.mats[name]

    def read_wav(self, name: str, prefer: str = "") -> bytes | None:
        return self.wavs.get(name)


class TestPictures(unittest.TestCase):
    def test_light_is_bright_in_the_middle_and_gone_at_the_edge(self) -> None:
        glow = glow_picture(64)
        self.assertGreater(glow[32, 32, 0], 230)
        self.assertEqual(int(glow[0].max(axis=0)[0]), 0)
        bolt = bolt_picture((255, 80, 20), (200, 30, 10))
        self.assertGreater(int(bolt[8, 40, 0]), int(bolt[0, 40, 0]))
        frames = spark_picture(np.random.default_rng(1).integers(0, 255, (32, 32, 4), np.uint8), (70, 100, 255))
        self.assertEqual(len(frames), 4)
        for frame in frames:
            self.assertGreater(int(frame[8, :, 2].min()), 150)
            self.assertLess(int(frame[0].max(axis=0)[:3].max()), 12)

    def test_pictures_are_packed_side_by_side(self) -> None:
        names = {f"m{i}.mat": texture(48 + 8 * (i % 3), 40, 4) for i in range(8)}
        pictures = Pictures(Archives(names))
        for i in range(8):
            self.assertEqual(pictures.get(f"m{i}+" if i % 2 else f"m{i}"), i + 1)
        self.assertEqual(pictures.get("m3+"), 4)                    # there already
        self.assertEqual(pictures.get("no/m2"), 9)                  # another name, so another place
        self.assertEqual(pictures.get(""), -1)
        with self.assertRaises(KeyError):
            pictures.get("no")
        taken = np.zeros((4, PAGE, PAGE), bool)
        for page, first, count, _, _, _ in pictures.images:
            for x, y, w, h in pictures.frames[first:first + count]:
                self.assertFalse(taken[page, y:y + h, x:x + w].any())
                self.assertLessEqual(max(x + w, y + h), PAGE)
                taken[page, y:y + h, x:x + w] = True
        with self.assertRaises(ValueError):
            for i in range(300):
                pictures._add(f"x{i}", [np.zeros((128, 128, 4), np.uint8)], 1, 0)

    def test_arms_file(self) -> None:
        pictures = Pictures(Archives({"boom.mat": texture(32, 32, 3)}))
        shots = {"fire": Shot(image="boom", fire="bang", poor="", damage=7),
                 "second": Shot("lob", burst="boom+", power=0x30, poor="fire", flags=4)}
        data = write_arms(shots, pictures, {"bang": 2, "": -1}.__getitem__)
        magic, version, size, count, images, frames, rows, *at = struct.unpack_from("<4s10I", data)
        self.assertEqual((magic, version, size, count), (b"OARM", 1, len(data), 2))
        self.assertEqual((images, frames), (3, 1 + 3 + 3))
        self.assertEqual(at[3] + rows * SHEET * 2, size)
        first, second = (dict(zip(_ORDER, struct.unpack_from(f"<{len(_ORDER)}i", data, at[0] + 4 * len(_ORDER) * i))) for i in range(2))
        self.assertEqual((first["damage"], first["fire"], first["hit"], first["poor"], first["image"]), (7, 2, -1, 0, 1))
        self.assertEqual((second["way"], second["poor"], second["flags"], second["image"]), (WAYS["lob"], 1, 4, -1))

    def test_every_weapon_has_what_its_shots_name(self) -> None:
        for weapon in WEAPONS.values():
            self.assertEqual(set(weapon.shots), {"fire", "second"}, weapon.id)
            self.assertTrue(weapon.second and weapon.name, weapon.id)
            self.assertIn(weapon.instead, ("", *WEAPONS), weapon.id)
        for shot in [s for w in WEAPONS.values() for s in w.shots.values()] + [THERMAL, FLASH, CHARGE]:
            self.assertIn(shot.way, WAYS)
            self.assertIn(shot.poor, ("", "fire"))
            self.assertTrue(0 <= shot.power <= 256 and 1 <= shot.count <= 16 and shot.life > 0)
            self.assertTrue(-128 <= shot.damage <= 127 and -128 <= shot.blast_damage <= 127)


class TestSounds(unittest.TestCase):
    def setUp(self) -> None:
        self.sounds = Sounds(Archives(wavs={f"{n}.wav": recording(0.1 * (i + 1)) for i, n in enumerate("abcd")}), "jkdf2")

    def test_short_voice_takes_and_missing_or_short_alternates(self) -> None:
        spec = replace(ROSTER_SPECS[0], voice_clips={0: ["a.wav"], 1: ["b.wav"], 2: ["absent.wav"]},
                       voice_takes={0: (VoiceTake("d.wav", 20, 195), VoiceTake("d.wav", 210, 370)),
                                    1: (VoiceTake("unknown.wav", 5, 70), VoiceTake("a.wav", 10, 370))})
        self.sounds.voices(spec)
        self.assertEqual([(row[0], row[4]) for row in self.sounds.table], [(0, 2), (0, 1), (1, 1)])
        first, second, fallback = [np.frombuffer(row[2], "<i2") for row in self.sounds.table]
        self.assertGreater(len(first), len(second))
        self.assertLess(len(first), 11025 * 0.18)
        self.assertEqual(len(fallback), 2205)
        for cue in (first, second):
            self.assertEqual((cue[0], cue[-1]), (0, 0))
            self.assertGreater(np.abs(cue).max(), 25000)

    def test_numbers(self) -> None:
        self.assertEqual([self.sounds.number(n) for n in ("a", "none", "b|c", "none/d", "a", "")], [0, -1, 1, 2, 0, -1])

    def test_file(self) -> None:
        self.assertTrue(self.sounds.instead(8, ["a", "none", "b"], turns=True))
        self.assertFalse(self.sounds.instead(9, ["none"]))
        self.assertTrue(self.sounds.instead(8, ["c", "d"]))         # takes the place of the first two
        self.sounds.number("d:90")
        data = self.sounds.write()
        magic, version, size, count = struct.unpack_from("<4s3I", data)
        self.assertEqual((magic, version, size, count), (b"OSND", 1, len(data), 2))
        rows = [struct.unpack_from("<6I", data, 16 + 24 * i) for i in range(count)]
        self.assertEqual([(r[0], r[1], r[3], r[5]) for r in rows], [(8, 11025, 128, 1), (OWN, 11025, 90, 1)])
        self.assertEqual(rows[1][4] + rows[1][2] * 2, size)
        samples = np.frombuffer(data, "<i2", rows[0][2], rows[0][4])
        self.assertAlmostEqual(int(np.abs(samples).max()) / 32767, 0.89, places=2)


def legs(hips: int, thigh: int, shin: int, sole: int) -> ParsedBmdNode:
    """A model that has nothing but hips and legs."""
    foot = [(x, y, z) for x in (-90, 110) for y in (-sole, 80) for z in (-120, 360)]

    def node(number: int, place: tuple[int, int, int], verts: list, *children: ParsedBmdNode) -> ParsedBmdNode:
        return ParsedBmdNode(0x1000 + number, place, 0, 0, 0, 0, verts, [], [], list(children))

    return node(0, (0, hips, 0), [], *(
        node(first, (side, 0, 0), [], node(first + 1, (0, -thigh, 30), [], node(first + 2, (0, -shin, -100), foot)))
        for first, side in ((1, -140), (4, 140))))


class TestBodies(unittest.TestCase):
    def test_a_boss_stands_as_high_as_the_one_he_is_built_on(self) -> None:
        his, games = legs(1055, 400, 435, 220), legs(1720, 730, 720, 270)
        rig = SimpleNamespace(bone_pos={}, bone_bboxes={0x1003: _merge_bbox(None, games.children[0].children[0].children[0].verts)})

        def note(node: ParsedBmdNode) -> None:
            rig.bone_pos[node.id] = node.pos
            for child in node.children:
                note(child)

        note(games)
        style = object.__new__(Style)
        style.spec, style.left = SimpleNamespace(template="dv", own_body=True), False
        style.body, style.m = anim.Body.of(his), SimpleNamespace(library=made_up_fighter.library(), fit=None)
        game = anim.Body.of(games)
        before = [[game.lowest(frame) + frame.root[2] for frame in style.m.library.movement(i)] for i in range(3)]
        style._refit(rig)
        for i, heights in enumerate(before):
            for frame, height in zip(style.m.library.movement(i), heights):
                self.assertAlmostEqual(style.body.lowest(frame) + frame.root[2], height * 1055 / 1720, delta=8)


class TestMoveList(unittest.TestCase):
    def test_keys_are_spelled_as_signs(self) -> None:
        for keys, signs in (("VX>D", "↓ ↘ → △"), (">+D", "→+△"), ("D+C", "△+□"), ("D D D", "△ △ △"),
                            ("without the rifle: D, C", "without the rifle: △, □"), ("~BC D CB or ~>D+C D", "○□ △ □○ or →△+□ △")):
            self.assertEqual(spelled(keys), signs)

    def test_both_forms(self) -> None:
        kyle = next(s for s in ROSTER_SPECS if s.id == "kyle_katarn")
        bossk = next(s for s in ROSTER_SPECS if s.id == "bossk")
        entries = [(kyle, Built(b"", b"", b"", [("VX>D", "Force push", True)], "Quick cuts."), ""),
                   (bossk, Built(b"", b"", b"", [("D", "Concussion rifle", False)], "Claws."), "concussion")]
        text, page = as_text(entries), as_page(entries)
        for words in ("KYLE KATARN", "lightsaber, green", "↓ ↘ → △", "Force push ⚡", "Luke Skywalker"):
            self.assertIn(words, text)
        self.assertIn("## Bossk", page)
        self.assertIn("| △ | Concussion rifle |", page)

    def test_the_page_in_the_docs_has_everyone(self) -> None:
        page = (made_up_fighter.ROOT / "docs" / "roster-moves.md").read_text(encoding="utf-8")
        for spec in ROSTER_SPECS:
            self.assertIn(f"## {spec.name.lower()}", page.lower())


HILT = """SECTION: HEADER
3DO 2.1
SECTION: MODELRESOURCE
MATERIALS 1
0: hilt.mat
SECTION: GEOMETRYDEF
RADIUS 0.2
INSERT OFFSET 0.0 0.0 0.0
GEOSETS 1
GEOSET 0
MESHES 1
MESH 0
NAME hilt
RADIUS 0.2
GEOMETRYMODE 4
LIGHTINGMODE 3
TEXTUREMODE 1
VERTICES 4
0: -0.002 -0.02 0.0 0.0
1: 0.002 -0.02 0.0 0.0
2: 0.002 0.01 0.0 0.0
3: -0.002 0.01 0.0 0.0
TEXTURE VERTICES 4
0: 0.0 0.0
1: 16.0 0.0
2: 16.0 16.0
3: 0.0 16.0
FACES 1
0: 0 0x0 4 3 1 0.0 4 0,0 1,1 2,2 3,3
SECTION: HIERARCHYDEF
HIERARCHY NODES 2
0: 0x0 0x01 0 -1 1 -1 1 0.0 0.0 0.0 0.0 0.0 0.0 0.0 0.0 0.0 hand
1: 0x0 0x01 0 0 -1 -1 0 0.001 0.004 -0.003 0.0 0.0 0.0 0.0 0.0 0.0 {node}
"""


class HiltArchives(Archives):
    """A hilt of 0.03 units that hangs in a hand, 0.001 to the right of its joint, 0.004 before and 0.003 below it."""

    def __init__(self, node: str) -> None:
        super().__init__({"hilt.mat": texture(16, 16)})
        self.node = node

    def read_mat(self, name: str, prefer: str = "") -> bytes:
        return self.mats["hilt.mat"]

    def read_3do(self, name: str, prefer: str = "") -> bytes:
        return HILT.replace("{node}", self.node).encode()

    def palette(self, name: str) -> bytes:
        return self.cmp_rgb


class TestHilts(unittest.TestCase):
    def test_a_hilt_hangs_in_the_hand_as_in_jedi_knight(self) -> None:
        """The arm of the game's models is stretched out to the side. There the hand's down is ahead and its ahead is down."""
        saber = load_saber(HiltArchives("s_saber"), "sariss")
        assert saber is not None
        ahead = [z for _, _, z in saber.hilt.verts]
        self.assertAlmostEqual(max(ahead) - min(ahead), 0.3, places=4)              # as long as in the file, along the blade
        self.assertAlmostEqual(max(ahead), 0.1, places=4)                          # and the blade begins where the node is
        self.assertAlmostEqual(sum(v * v for v in saber.grip) ** 0.5, 0.0509902 * 1.0, places=4)
        other = load_saber(HiltArchives("saber"), "pic")
        assert other is not None and other.saber.left
        self.assertAlmostEqual(sum(v * v for v in other.grip) ** 0.5, 0.0509902, places=4)

    def test_kyles_has_its_size_and_place(self) -> None:
        saber = load_saber(HiltArchives("any"), "kyle")
        assert saber is not None
        ahead = [z for _, _, z in saber.hilt.verts]
        self.assertAlmostEqual(max(ahead), 0.0, places=6)
        self.assertAlmostEqual(max(ahead) - min(ahead), KYLE_LENGTH, places=6)
        self.assertGreater(sum(v * v for v in saber.grip), 0.0)
        self.assertEqual(KYLE_GRIP[0], -0.020)


class TestRoster(unittest.TestCase):
    def test_everyone_has_a_set_of_his_own(self) -> None:
        self.assertEqual({s.id for s in ROSTER_SPECS}, set(STYLES))
        self.assertEqual(len(set(STYLES.values())), len(STYLES))
        for name, make in STYLES.items():
            self.assertTrue((make.__doc__ or "").strip(), name)

    def test_what_they_carry_is_there(self) -> None:
        for spec in ROSTER_SPECS:
            self.assertIn(spec.weapon, ("", *WEAPONS), spec.id)
            self.assertIn(spec.saber, ("", *SABERS), spec.id)
            self.assertFalse(spec.weapon and spec.saber, spec.id)

    def test_the_bosses_need_jedi_knight(self) -> None:
        bosses, players = {"boc", "gorc", "pic", "maw"}, {"jerec", "sariss", "yun"}
        self.assertEqual({s.id for s in ROSTER_SPECS if s.own_body}, bosses | players)
        self.assertEqual({s.id for s in ROSTER_SPECS if s.skin}, players)
        with_mots = {s.id: s for s in select_roster(False, True)}
        self.assertFalse(bosses & set(with_mots))
        for spec in ROSTER_SPECS:                       # without the campaign's bodies three of them wear their player skins
            if spec.id in players:
                self.assertEqual((with_mots[spec.id].model_3do, with_mots[spec.id].own_body, with_mots[spec.id].palette), (spec.skin, False, ""))
        with self.assertRaisesRegex(ValueError, "--jkdf2"):
            select_roster(False, True, ["boc"])


if __name__ == "__main__":
    unittest.main()
