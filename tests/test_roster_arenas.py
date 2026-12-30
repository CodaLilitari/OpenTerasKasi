"""The roster's arenas: the tools that build them, the designs with stand-ins for the games' files, and
src/roster_arenas.c without the game."""
from __future__ import annotations

from dataclasses import replace
import math
import random
import struct
import subprocess
import tempfile
import unittest
from pathlib import Path

import extra_packages  # noqa: F401  (or skip)
import numpy as np

from made_up_fighter import ROOT
from test_roster_arms import Archives, recording, texture
from test_roster_runtime import CRT_FLAGS, STUBS_C, build_headless

from jk_roster import arenas
from jk_roster.arena import (ACROSS, BACKDROP_BYTES, FLAME, HEADER_BYTES, LOOKS_BYTES, MIST, MODEL_BYTES, MOVES_BYTES, SCENERY, UP, Looks,
                             Skin, Sky, Stage, arena_file, backdrop, page_hash, write_textures)
from jk_roster.sounds import Sounds
from jk_roster.texpack import compute_vram_tex_hash_4bpp

LOOKS = bytes(range(LOOKS_BYTES))
PILLAR = b"""SECTION: HEADER
3DO 2.1
SECTION: MODELRESOURCE
MATERIALS 1
0: pillar.mat
SECTION: GEOMETRYDEF
RADIUS 0.2
INSERT OFFSET 0.0 0.0 0.0
GEOSETS 1
GEOSET 0
MESHES 1
MESH 0
NAME pillar
RADIUS 0.2
GEOMETRYMODE 4
LIGHTINGMODE 3
TEXTUREMODE 1
VERTICES 8
0: -0.05 -0.05 0.0 0.0
1: 0.05 -0.05 0.0 0.0
2: 0.05 0.05 0.0 0.0
3: -0.05 0.05 0.0 0.0
4: -0.05 -0.05 0.3 0.0
5: 0.05 -0.05 0.3 0.0
6: 0.05 0.05 0.3 0.0
7: -0.05 0.05 0.3 0.0
TEXTURE VERTICES 4
0: 0.0 0.0
1: 64.0 0.0
2: 64.0 64.0
3: 0.0 64.0
FACES 4
0: 0 0x0 4 3 1 0.0 4 0,3 1,2 5,1 4,0
1: 0 0x0 4 3 1 0.0 4 1,3 2,2 6,1 5,0
2: 0 0x0 4 3 1 0.0 4 2,3 3,2 7,1 6,0
3: 0 0x0 4 3 1 0.0 4 3,3 0,2 4,1 7,0
SECTION: HIERARCHYDEF
HIERARCHY NODES 1
0: 0x0 0x01 0 -1 -1 -1 0 0.0 0.0 0.0 0.0 0.0 0.0 0.0 0.0 0.0 pillar
"""


class AnyArchives(Archives):
    """Has a texture, a model and a recording for every name."""

    def read_mat(self, name: str, prefer: str = "") -> bytes:
        return texture(128, 128)

    def read_3do(self, name: str, prefer: str = "") -> bytes:
        return PILLAR

    def read_wav(self, name: str, prefer: str = "") -> bytes | None:
        return recording(0.1)

    def palette(self, name: str) -> bytes:
        return self.cmp_rgb


def plain(name: str = "plain", cell: tuple[int, int] = (64, 64), color: tuple[int, int, int] = (200, 120, 40)) -> Skin:
    return Skin(name, cell, made=lambda: np.full((64, 64, 4), (*color, 255), np.uint8))


def area(at: np.ndarray) -> float:
    return float(np.linalg.norm(np.cross(at - at[0], np.roll(at, -1, axis=0) - at[0]).sum(0))) / 2


class TestShapes(unittest.TestCase):
    def test_tiles_cover_a_polygon_once(self) -> None:
        corners = [(7 * math.cos(a), 0.0, -7 * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 9)[:-1]]
        for cut in (1, 2):
            s = Stage(None, {"a": plain()})
            s.tiles("a", corners, 3.0, cut=cut)
            self.assertAlmostEqual(sum(area(f.at) for f in s.faces), area(np.array(corners)), places=6)
            for f in s.faces:
                self.assertTrue((f.uv >= 0).all() and (f.uv <= 1).all())
                self.assertLessEqual(np.ptp(f.at[:, 0]), 3.0 / cut + 1e-9)
                self.assertGreater(f.normals[0][1], 0.99)

    def test_a_four_begins_with_a_triangle_that_can_be_seen(self) -> None:
        """If its first three corners make nothing on the screen, the console leaves out all of it."""
        for d in ((0.001, 1.0, 0.0), (0.4, 0.4, 0.0), (0.0, 0.02, 0.0), (0.0, 1.0, 0.0)):
            s = Stage(None, {"a": plain()})
            s.quad("a", (0, 0, 0), (1, 0, 0), (1, 1, 0), d)
            whole = area(np.array([(0, 0, 0), (1, 0, 0), (1, 1, 0), d], float))
            self.assertGreater(sum(area(f.at) for f in s.faces), 0.97 * whole)
            for f in s.faces:
                self.assertGreater(area(f.at[[0, 1, 3]] if len(f.at) == 4 else f.at), 0.008 * whole)

    def test_only_what_the_ring_sees(self) -> None:
        s = Stage(None, {"a": plain()})
        s.box("a", (-1, 0, -24), (1, 6, -22))
        self.assertEqual(len(s.faces), 3)                       # its back is left out
        self.assertTrue(all(f.normals[0][2] > -0.01 for f in s.faces))
        s = Stage(AnyArchives(), {"a": plain()})
        s.prop("any.3do", "a", (0, 0, -22), whole=True)
        self.assertEqual(len(s.faces), 4)
        self.assertAlmostEqual(max(f.at[:, 1].max() for f in s.faces), 3.0, places=5)      # a tenth of a unit is a metre

    def test_the_foot_of_a_cliff_follows_the_ground(self) -> None:
        s = Stage(None, {"a": plain()})
        arenas._cliff(s, "a", [(0, 30, 9), (20, 33, 7), (40, 36, 8)], lambda angle, r: (r - 30) / 3 - angle / 40, 4.0)
        feet = {round(math.hypot(x, z)): min(p[1] for f in s.faces for p in f.at if abs(math.hypot(p[0] - x, p[2] - z)) < 1e-6)
                for x, _, z in (arenas._at(30, 0), arenas._at(33, 20), arenas._at(36, 40))}
        self.assertEqual({r: round(y, 6) for r, y in feet.items()}, {30: 0.0, 33: 0.5, 36: 1.0})


class TestPages(unittest.TestCase):
    def stage(self) -> Stage:
        sizes = ((128, 128), (64, 128), (128, 32), (64, 64), (32, 16), (128, 128), (16, 64))
        s = Stage(None, {f"s{i}": plain(f"s{i}", size, (30 * i + 20, 90, 200 - 20 * i)) for i, size in enumerate(sizes)})
        for i in range(len(sizes)):
            s.quad(f"s{i}", (0, 0, -20 - i), (2, 0, -20 - i), (2, 2, -20 - i), (0, 2, -20 - i))
        s.light(lambda p, n, skin: 1.0 + p[1] / 4)
        return s

    def test_every_texture_has_a_place_of_its_own(self) -> None:
        s = self.stage()
        taken = np.zeros((2, 256, 256), int)
        for skin, (page, x, y) in s._place().items():
            w, h = s.skins[skin].cell
            taken[page, y:y + h, x:x + w] += 1
        self.assertEqual(taken.max(), 1)
        self.assertEqual(taken.sum(), sum(k.cell[0] * k.cell[1] for k in s.skins.values()))

    def test_pictures_are_named_as_the_player_looks_for_them(self) -> None:
        built = self.stage().build("made_up")
        self.assertEqual(built.counts["faces"], 7)
        for page, clut, picture in built.pictures:
            self.assertEqual(page_hash(built.pages[page], built.cluts[clut]), compute_vram_tex_hash_4bpp(built.pages[page], built.cluts[clut]))
            self.assertEqual(picture.shape, (1024, 1024, 4))
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(write_textures(built, Path(tmp)), 7)
            self.assertEqual(len(list(Path(tmp).glob("*_made_up_c0?_256x256.png"))), 7)

    def test_too_much_is_turned_down(self) -> None:
        s = Stage(None, {f"s{i}": plain(f"s{i}", (128, 128)) for i in range(9)})
        for i in range(9):
            s.quad(f"s{i}", (0, 0, -20), (2, 0, -20), (2, 2, -20), (0, 2, -20))
        with self.assertRaisesRegex(ValueError, "no room"):
            s.build("full")
        s = Stage(None, {"a": plain()})
        s.sheet("a", (-20, 0, 0), (20, 0, 0), (20, 0, -40), (-20, 0, -40), 40, 40)
        with self.assertRaisesRegex(ValueError, "fit|safe"):
            s.build("much")


class TestSky(unittest.TestCase):
    def test_twice_around_and_nothing_left_out(self) -> None:
        y, x = np.mgrid[0:256, 0:256]
        wave = 128 + 100 * np.sin(x / 256 * 2 * math.pi)        # goes on at its sides
        sky = backdrop(Sky("made up"), np.dstack([wave, 255 - wave, 128 + 0 * y, 255 + 0 * y]).astype(np.uint8))
        self.assertEqual(len(sky.data), BACKDROP_BYTES)
        self.assertEqual(struct.unpack_from("<4I", sky.data), (0xC, 0x210, 0x10214, 1))
        self.assertEqual(sky.data[0x214:0x10214], sky.page)
        self.assertEqual(struct.unpack_from("<HBB", sky.data, 0x10214), (1, 64, 16))
        tiles = np.frombuffer(sky.data, "<u2", 1024, 0x10218).reshape(16, 64)
        self.assertTrue(16 <= tiles.min() and tiles.max() <= 255)      # 0 to 15 are where nothing would be drawn
        self.assertTrue((tiles[:, :32] == tiles[:, 32:]).all())
        page = np.frombuffer(sky.page, np.uint8).reshape(256, 256)
        colors = np.array([(c & 31, c >> 5 & 31, c >> 10 & 31) for c in struct.unpack_from("<256H", sky.data, 0x10)])
        around = np.hstack([page[t // 16 * 16:t // 16 * 16 + 16, t % 16 * 16:t % 16 * 16 + 16] for t in tiles[4]])
        red = colors[around][..., 0].mean(0)
        smooth = np.convolve(np.concatenate([red[-8:], red, red[:8]]), np.ones(16) / 16, "same")[8:-8]
        self.assertLess(np.abs(np.diff(smooth, append=smooth[0])).max(), 1.0)      # no step anywhere, also not where it closes
        self.assertGreater(np.ptp(smooth), 20)
        self.assertNotIn(0, struct.unpack_from("<256H", sky.data, 0x10))           # the console does not draw this color


class TestDesigns(unittest.TestCase):
    """All six, without a texel of the games."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.stages: dict[str, Stage] = {}
        cls.built = {}
        real = Stage.build

        def build(stage: Stage, name: str, sky: bool = False):
            cls.stages[name] = stage
            return real(stage, name, sky=sky)

        Stage.build = build
        try:
            for name in arenas.ARENAS:
                cls.built[name] = arenas.build(AnyArchives(), name)
        finally:
            Stage.build = real

    def test_which_game_they_need(self) -> None:
        self.assertEqual(arenas.available(True, True), ["valley", "temple", "oasis", "battleground", "tower", "school"])
        self.assertEqual(arenas.available(False, True), ["temple"])
        self.assertEqual(arenas.available(True, False), ["valley", "oasis", "battleground", "tower", "school"])

    def test_files(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            for name, design in arenas.ARENAS.items():
                arenas.write_arena(AnyArchives(), name, self.built[name], LOOKS, Path(tmp))
                data = (Path(tmp) / f"{name}.bin").read_bytes()
                self.assertEqual(len(data), HEADER_BYTES + BACKDROP_BYTES + MODEL_BYTES + MOVES_BYTES)
                self.assertEqual(struct.unpack_from("<4sIII", data), (b"OARN", 1, len(data), design.place))
                self.assertEqual(struct.unpack_from("<4H", data, 0x18), (len(design.rounds), len(design.others), design.every, len(design.fires)))
                self.assertEqual(data[0x20:0x40].rstrip(b"\0").decode(), design.title)
                self.assertRegex(design.title, r"^[A-Z ]{4,24}$")
                self.assertEqual(bool(struct.unpack_from("<I", data, 0x40 + LOOKS_BYTES - 4)[0] & 0x40), design.sky is not None)
                self.assertEqual((Path(tmp) / f"{name}.snd").read_bytes()[:4], b"OSND")

    def test_scenery_is_drawn_first_and_in_its_order(self) -> None:
        """The game draws what comes last in the model first, among all that shares a step with it."""
        for name, stage in self.stages.items():
            places, scenery = stage._place(), arenas.ARENAS[name].scenery
            self.assertLessEqual(set(scenery), set(places), name)
            numbers = {skin: i for i, skin in enumerate(places)}
            skins = {i: skin for skin, i in numbers.items()}
            parts = [(skins[node.clut], [bool(g.flags & SCENERY) for g in node.groups]) for node in stage._parts(places, numbers)]
            for skin, marks in parts:
                self.assertEqual(set(marks), {skin in scenery}, f"{name} {skin}")
            order = [skin for skin, _ in parts]
            first = next(i for i, skin in enumerate(order) if skin in scenery)
            self.assertFalse(set(order[:first]) & set(scenery), name)
            self.assertEqual(list(dict.fromkeys(reversed(order[first:]))), list(scenery), name)

    def test_the_last_digits_of_a_sine_decide_nothing(self) -> None:
        """They are not the same on Windows and on Linux. The arenas have to be."""
        rnd = np.random.default_rng(6)
        for name, stage in self.stages.items():
            places, exact = stage._place(), stage.faces
            numbers = {skin: i for i, skin in enumerate(places)}
            parts = stage._parts(places, numbers)
            stage.faces = [replace(face, at=face.at + rnd.uniform(-1e-12, 1e-12, face.at.shape)) for face in exact]
            try:
                self.assertTrue(stage._parts(places, numbers) == parts, name)
            finally:
                stage.faces = exact

    def test_a_ledge_of_the_games_is_no_step(self) -> None:
        """At one side of Bespin's and the Death Star's ring the game has a ledge of its own height."""
        for design in arenas.ARENAS.values():
            self.assertEqual(design.ring[2], {0: -512, 7: -640}.get(design.place, design.ring[2]), design.title)

    def test_one_stands_on_something_everywhere(self) -> None:
        rnd = np.random.default_rng(5)
        for name, stage in self.stages.items():
            size, round_one, _ = arenas.ARENAS[name].ring
            limit = size / ACROSS - 0.02
            for x, z in rnd.uniform(-limit, limit, (300, 2)):
                if round_one and math.hypot(x, z) > limit * math.cos(math.pi / 8):
                    continue
                self.assertTrue(any(self.over(face.at, x, z) for face in stage.faces if abs(face.at[:, 1]).max() < 0.05), f"{name} {x:.1f} {z:.1f}")

    @staticmethod
    def over(at: np.ndarray, x: float, z: float) -> bool:
        """Whether a face that looks up covers this place."""
        a, b = at, np.roll(at, -1, axis=0)
        return bool(((b[:, 0] - a[:, 0]) * (z - a[:, 2]) - (b[:, 2] - a[:, 2]) * (x - a[:, 0]) <= 1e-9).all())

    def test_no_piece_near_the_camera_is_too_large(self) -> None:
        """More than 1,023 dots across, and the console leaves it out."""
        for name, stage in self.stages.items():
            for face in stage.faces:
                if face.normals[0][1] > 0.9 and np.hypot(face.at[:, 0], face.at[:, 2]).max() < 16.0 and stage.skins[face.skin].over == 0:
                    longest = max(float(np.linalg.norm(p - q)) for p, q in zip(face.at, np.roll(face.at, -1, axis=0)))
                    self.assertLess(longest, 4.4, f"{name} {face.skin}")


HARNESS = r"""
#include <stdio.h>
#include <string.h>

#include "devices.h"
#include "guest.h"
#include "roster_arenas.h"

enum { ARENA = 0x800AC299u, MODE = 0x800AC298u, CHOICE = 0x800BEF60u, TABLE = 0x8008E330u, RINGS = 0x8008ADF0u, LOUDNESS = 0x80019CA4u };

uint8_t psx_ram[PSX_RAM_MAX_SIZE];
uint64_t psx_frames;
extern int sounds_played, sounds_looped, sounds_stopped;
static int flames, glows, mists, originals;
static uint8_t seen;
static int32_t place[3];

void psx_guest_read(uint32_t a, void *out, uint32_t size) { memcpy(out, psx_ram + (a & psx_ram_mask), size); }
void psx_guest_write(uint32_t a, const void *data, uint32_t size) { memcpy(psx_ram + (a & psx_ram_mask), data, size); }

static void effect(psx_cpu *c) {
    if (c->r[4] == 0x80082FE8u) flames++; else if (c->r[4] == 0x800833A0u) mists++; else glows++;
    for (uint32_t i = 0; i < 3; i++) place[i] = guest_s32(c->r[6] + 4u * i);
}
static void routine(psx_cpu *c) { (void)c; originals++; seen = guest_u8(ARENA); }
static uint32_t drawn[66];
static void draw(psx_cpu *c) { (void)c; psx_guest_read(0x1F800108u, drawn, sizeof drawn); }
/* Corners from 0 to 2,600 units away: which of them does the game's routine see farther away than they are? */
static void faces(psx_cpu *c, const char *what, uint32_t flags) {
    uint32_t far = 0, same = 0, back = 0, step = 2u;
    psx_guest_write(0x1F80031Cu, &step, sizeof step);
    for (uint32_t i = 0; i < 66u; i++) put_u32(0x108u + 4u * i, 40u * i);
    c->r[7] = flags;
    motk_arenas_faces(c, draw);
    for (uint32_t i = 0; i < 66u; i++) {
        far += drawn[i] == 40u * i + 0x8000u;
        same += drawn[i] == 40u * i;
        back += guest_u32(0x108u + 4u * i) == 40u * i;
    }
    printf("faces %s: far=%u same=%u back=%u\n", what, far, same, back);
}
psx_func psx_find_function(uint32_t a) { return a == 0x80039B20u ? effect : NULL; }

static void buttons(int step) {                         /* what the game makes of L2 and R2, if its option allows it */
    motk_arenas_before_buttons();
    if (guest_u8(CHOICE)) put_u8(ARENA, (uint8_t)((guest_u8(ARENA) + 9 + step) % 9));
    motk_arenas_after_buttons();
}
static const char *shown(void) {
    static char name[33];
    motk_arenas_before_text();
    psx_guest_read(TABLE + 408u * guest_u8(ARENA), name, 32);
    motk_arenas_after_text();
    return name;
}
static uint32_t sum(uint32_t from, uint32_t size) {
    uint32_t h = 2166136261u;
    for (uint32_t i = 0; i < size; i++) h = (h ^ guest_u8(from + i)) * 16777619u;
    return h;
}
/* The character select asks for the file, and then the match is loaded. */
static void load(psx_cpu *c, uint32_t number, const char *test, int demo) {
    c->r[4] = number;
    c->r[4] = motk_arenas_ask_for_file(c->r[4], 1, test);
    c->r[6] = guest_u8(ARENA);
    if (!demo) c->r[6] = motk_arenas_match_begins(c->r[6], 1, test);
    motk_arenas_loaded(demo);
    motk_arenas_match_loaded();
}
/* The arcade's next opponent: the loading begins with a number in a2, and asks for the file itself. */
static int load_next(psx_cpu *c, uint32_t number, int of_the_roster) {
    put_u8(ARENA, (uint8_t)number);
    c->r[6] = number;
    c->r[6] = motk_arenas_match_begins(c->r[6], of_the_roster, "");
    uint32_t entry = c->r[6];
    c->r[4] = guest_u8(ARENA);
    c->r[4] = motk_arenas_ask_for_file(c->r[4], of_the_roster, "");
    motk_arenas_loaded(0);
    motk_arenas_match_loaded();
    uint8_t looks = guest_u8(TABLE + 408u * entry + 0x110u);
    int ours = looks != entry + 1u;
    if (c->r[4] != entry || guest_u8(ARENA) != entry || (!ours && entry != number)) printf("WRONG %u %u %u\n", c->r[4], entry, number);
    return ours;
}

int main(int argc, char **argv) {
    static psx_cpu cpu;
    if (argc < 2) return 2;
    cpu.r[29] = 0x801FF000u;
    for (uint32_t i = 0; i < 9; i++) {
        char name[32] = {0};
        snprintf(name, sizeof name, "GAME%u", i);
        psx_guest_write(TABLE + 408u * i, name, sizeof name);
        for (uint32_t k = 0x110; k < 0x198; k++) put_u8(TABLE + 408u * i + k, (uint8_t)(i + 1));
        for (uint32_t k = 0; k < 8; k++) put_u8(RINGS + 8u * i + k, (uint8_t)(0x10 + i));
    }
    for (uint32_t i = 0; i < 9; i++) put_u32(LOUDNESS + 4u * i, 0x80);
    uint32_t table = sum(TABLE, 9 * 408), rings = sum(RINGS, 72);
    motk_arenas_load(argv[1]);

    put_u8(MODE, 1);
    put_u8(ARENA, 4);
    motk_arenas_select_begins(1);
    buttons(0);
    for (int i = 0; i < 40 && strcmp(shown(), "GAME8"); i++) buttons(1);
    printf("forward:");
    for (int i = 0; i < 6; i++) { buttons(1); printf(" %s", shown()); }
    printf("\nback:");
    for (int i = 0; i < 6; i++) { buttons(-1); printf(" %s", shown()); }
    motk_arenas_select_ends();
    printf("\nchoice=%u table=%d\n", guest_u8(CHOICE), sum(TABLE, 9 * 408) == table && sum(RINGS, 72) == rings);
    put_u8(MODE, 0);                                    /* the arcade's, where nobody can choose */
    motk_arenas_select_begins(0);
    uint8_t had = guest_u8(ARENA);
    buttons(1);
    printf("arcade=%d\n", guest_u8(ARENA) == had && !guest_u8(CHOICE));
    motk_arenas_select_ends();

    put_u8(MODE, 1);
    load(&cpu, 2, "one", 0);
    printf("one: place=%u looks=%u ring=%d backdrop=%u model=%u moves=%u loops=%d\n", guest_u8(ARENA), guest_u8(TABLE + 408u * guest_u8(ARENA) + 0x110),
           guest_s16(RINGS + 8u * guest_u8(ARENA)), guest_u32(0x800E8000u), guest_u32(0x800F9000u), guest_u32(0x8010F800u), sounds_looped);
    faces(&cpu, "scenery", 0x8D00u);
    faces(&cpu, "others", 0x0D00u);
    for (int i = 0; i < 600; i++) motk_arenas_frame(&cpu, routine, 0);
    printf("frames: flames=%d glows=%d mists=%d originals=%d seen=%u still=%u loops=%d others=%d\n", flames, glows, mists, originals, seen,
           guest_u8(ARENA), sounds_looped, sounds_played - sounds_looped);
    printf("place=%d,%d,%d\n", place[0], place[1], place[2]);
    motk_arenas_quiet();
    printf("quiet=%d\n", sounds_stopped);

    load(&cpu, 5, "two", 0);
    printf("two: place=%u first=%u\n", guest_u8(ARENA), guest_u8(TABLE + 408u * 3u + 0x110));
    load(&cpu, 5, "one", 1);                            /* the demo of the title screen has none of ours */
    printf("demo: table=%d\n", sum(TABLE, 9 * 408) == table);
    load(&cpu, 3, "3", 0);
    faces(&cpu, "game", 0x8D00u);
    motk_arenas_frame(&cpu, routine, 0);
    printf("game: table=%d seen=%u\n", sum(TABLE, 9 * 408) == table && sum(RINGS, 72) == rings, seen);

    put_u8(MODE, 0);
    int ours = 0, theirs = 0;
    for (uint32_t i = 0; i < 200; i++) ours += load_next(&cpu, i % 9, 1);
    for (uint32_t i = 0; i < 50; i++) theirs += load_next(&cpu, i % 9, 0);
    printf("ladder: ours=%d theirs=%d\n", ours, theirs);
    return 0;
}
"""


class TestRuntime(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cc = build_headless.find_cc()
        if not cc:
            raise unittest.SkipTest("no C11 compiler available")
        cls._tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls._tmp.cleanup)
        cls.tmp = Path(cls._tmp.name)
        for name, text in (("harness.c", HARNESS), ("stubs.c", STUBS_C), ("probe.c", "int main(void){return 0;}\n")):
            (cls.tmp / name).write_text(text, encoding="utf-8")
        checks = ["-fsanitize=address,undefined", "-fno-sanitize-recover=all"]
        if subprocess.run([cc, *checks, str(cls.tmp / "probe.c"), "-o", str(cls.tmp / "probe")], capture_output=True).returncode or \
                subprocess.run([str(cls.tmp / "probe")], capture_output=True).returncode:
            checks = []
        cls.binary = cls.tmp / "arenas"
        built = subprocess.run([
            cc, "-std=c11", "-O1", "-Wall", "-Wextra", "-Werror", *CRT_FLAGS, *checks, "-I", str(build_headless.toolkit() / "runtime"), "-I", str(ROOT / "src"),
            str(ROOT / "src" / "roster_arenas.c"), str(ROOT / "src" / "roster_sounds.c"), str(cls.tmp / "harness.c"), str(cls.tmp / "stubs.c"),
            "-o", str(cls.binary), *([] if CRT_FLAGS else ["-lm"])], capture_output=True, text=True)
        if built.returncode:
            raise AssertionError(built.stderr)
        cls.pack = cls.tmp / "pack"
        (cls.pack / "arenas").mkdir(parents=True)
        stage = Stage(None, {"a": plain(), "b": plain("b", (32, 32), (20, 40, 200))})
        stage.tiles("a", [(-12, 0, 12), (12, 0, 12), (12, 0, -12), (-12, 0, -12)], 3.0)
        stage.quad("b", (-3, 0, -22), (3, 0, -22), (3, 5, -22), (-3, 5, -22))
        stage.light(lambda p, n, skin: 1.2 - 0.03 * abs(p[0]))
        cls.arena = stage.build("one")
        sounds = Sounds(Archives(wavs={"wind.wav": recording(0.5), "drip.wav": recording(0.1)}), "jkdf2")
        cls.assertEqual(cls(), (sounds.number("wind", whole=True), sounds.number("drip")), (0, 1))
        sky = backdrop(Sky("made up"), np.full((256, 256, 4), 128, np.uint8))
        for name, place, below in (("one", 3, b""), ("two", 6, sky.data)):
            looks = Looks(bytearray(LOOKS)).own_light((1, 2, 3), backdrop=bool(below))
            (cls.pack / "arenas" / f"{name}.bin").write_bytes(arena_file(
                cls.arena, name.upper(), place, (8448, 0, -640), looks, below, fires=((FLAME, (10.0, 2.0, -20.0)), (MIST, (0.0, 1.0, 0.0))),
                rounds=1, others=1, every=100))
            (cls.pack / "arenas" / f"{name}.snd").write_bytes(sounds.write())
        (cls.pack / "arenas.tsv").write_text("# id, title\none\tONE\ntwo\tTWO\n../evil\tEVIL\nnone\tNONE\n", encoding="utf-8")
        cls.said, cls.erred = cls.run_it(cls.pack)

    @classmethod
    def run_it(cls, pack: Path) -> tuple[str, str]:
        run = subprocess.run([str(cls.binary), str(pack)], capture_output=True, text=True)
        if run.returncode:
            raise AssertionError(run.stdout + run.stderr)
        return run.stdout, run.stderr

    def says(self, *lines: str) -> None:
        for line in lines:
            self.assertIn(line, self.said)

    def test_through_all_of_them_and_around(self) -> None:
        self.says("forward: ONE TWO GAME0 GAME1 GAME2 GAME3\n", "back: GAME2 GAME1 GAME0 TWO ONE GAME8\n", "choice=0 table=1", "arcade=1")

    def test_an_arena_takes_a_place(self) -> None:
        model = struct.unpack("<I", self.arena.model[:4])[0]
        moves = struct.unpack("<I", self.arena.moves[:4])[0]
        self.says(f"one: place=3 looks={LOOKS[0]} ring=8448 backdrop=0 model={model} moves={moves} loops=0", "two: place=6 first=4")

    def test_scenery_goes_into_the_last_step(self) -> None:
        """Three corners are too near to be drawn and stay where they are, or the game would draw what is behind the camera."""
        self.says("faces scenery: far=63 same=3 back=66", "faces others: far=0 same=66 back=66", "faces game: far=0 same=66 back=66")

    def test_the_games_are_as_they_were(self) -> None:
        self.says("demo: table=1", "game: table=1 seen=3")

    def test_up_the_ladder(self) -> None:
        """What the game has in a register when it loads the next match has to be the arena whose file it gets."""
        self.assertNotIn("WRONG", self.said)
        ours, theirs = (int(part.split("=")[1]) for part in self.said.split("ladder: ")[1].split()[:2])
        self.assertTrue(70 <= ours <= 130, ours)
        self.assertEqual(theirs, 0)                             # without one of the roster it is the game as it was

    def test_fires_and_sounds(self) -> None:
        self.says("originals=600 seen=9 still=3 loops=1", "quiet=1", f"frames: flames=100 glows={600 // 34} mists=")
        others = int(self.said.split("others=")[1].split()[0])
        self.assertTrue(1 <= others <= 14, others)
        x, y, z = (int(v) for v in self.said.split("\nplace=")[1].split()[0].split(","))
        self.assertTrue(abs(x) <= 32 or abs(x - 10 * ACROSS) <= 32, x)
        self.assertTrue(abs(y - UP) < 40 or abs(y - UP / 2) < 40, y)               # heights are halved in the world

    def test_what_is_no_arena_is_left_out(self) -> None:
        self.assertIn("arenas/none.bin is not an arena", self.erred)
        self.assertNotIn("EVIL", self.said + self.erred)

    def test_damaged_files_are_left_alone(self) -> None:
        rnd = random.Random(3)
        whole = {p.name: p.read_bytes() for p in (self.pack / "arenas").iterdir()}
        bad = self.tmp / "bad"
        (bad / "arenas").mkdir(parents=True)
        (bad / "arenas.tsv").write_bytes((self.pack / "arenas.tsv").read_bytes())
        tree = HEADER_BYTES + BACKDROP_BYTES + 12 + 4 + 32 * 32 + 4 + 2 * 0x8000
        for turn in range(60):
            for name, data in whole.items():
                data = bytearray(data)
                if turn % 6 == 0:
                    data = data[:rnd.randrange(len(data))]
                else:
                    for _ in range(1 + turn % 4):
                        at = rnd.choice((rnd.randrange(12, HEADER_BYTES), rnd.randrange(tree, tree + 6000))) if name.endswith(".bin") else rnd.randrange(12, 60)
                        struct.pack_into("<I", data, at & ~3, rnd.choice((0, 1, 0xFFFFFFFF, 0x7FFFFFFF, rnd.getrandbits(32), rnd.getrandbits(12))))
                (bad / "arenas" / name).write_bytes(data)
            self.run_it(bad)


if __name__ == "__main__":
    unittest.main()
