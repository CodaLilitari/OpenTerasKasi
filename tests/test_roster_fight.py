"""The roster's own moves, shots and sounds in a fight without the game: src/roster_moves.c, _shots.c and _sounds.c
compiled with stand-ins for the few of the game's functions that they call, and the files of a made-up fighter."""
from __future__ import annotations

import random
import struct
import subprocess
import tempfile
import unittest
from pathlib import Path

from made_up_fighter import CHAIN, ROOT, STAB, SWING, fighter
from test_roster_arms import Archives, recording, texture
from test_roster_runtime import CRT_FLAGS, MATH_LIB, SOURCES, STUBS_C, build_headless, sanitizers

from jk_roster.arms import BURNS, NO_FLASH, Pictures, Shot, write_arms
from jk_roster.moves import MoveSet
from jk_roster.sounds import Sounds

PARRY = 135

HARNESS = r"""
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "roster.h"
#include "devices.h"
#include "guest.h"
#include "roster_moves.h"
#include "roster_shots.h"
#include "roster_sounds.h"

uint8_t psx_ram[PSX_RAM_MAX_SIZE];
uint64_t psx_frames = 100;
extern int sounds_played, last_left, last_right;
extern uint32_t last_sound_frames;

enum { ENTRY = 0x80150000u, TABLE = 0x80120000u, ROWS = 0x8011F000u, BUTTONS = 0x8011F100u, COMMANDS = 0x8011E000u,
       PLAYER = 0x800802A0u, PLAYER_BYTES = 0x2A0u, RECORDS = 0x8011D000u, ACTORS = 0x8011D100u, FRAME = 0x8011D300u,
       PAD = 0x8011D400u, NODES = 0x80100000u, PLACES = 0x80108000u, SPRITES = 0x80110000u, SPRITE = 0x200u, SPRITE_MAX = 60u, PUFF_COLOR = 0xC8u };

const char *psx_game_option(const char *name) { (void)name; return NULL; }
void psx_game_option_reject(const char *name) { (void)name; }
void psx_guest_read(uint32_t a, void *out, uint32_t size) { memcpy(out, psx_ram + (a & psx_ram_mask), size); }
void psx_guest_write(uint32_t a, const void *data, uint32_t size) { memcpy(psx_ram + (a & psx_ram_mask), data, size); }
void psx_gpu_finish_list(void) {}
void psx_gpu_gp0(uint32_t word) { (void)word; }
uint16_t psx_gpu_peek_vram(uint32_t x, uint32_t y) { (void)x; (void)y; return 0; }

/* ---- the game's part ---- */
static uint32_t queued[16];
static unsigned queued_count, taken_in;

static void entry_routine(psx_cpu *c) {                 /* a fighter's own: registers the template's tables */
    uint32_t p = c->r[4];
    put_u32(p + 0x130u, 171u);
    put_u32(p + 0x134u, TABLE);
    put_u32(p + 0x138u, COMMANDS);
    put_u32(p + 0x13Cu, ROWS);
    put_u32(p + 0x140u, BUTTONS);
}
static void take_in(psx_cpu *c) { (void)c; taken_in++; }
static void queue(psx_cpu *c) { queued[queued_count++ & 15u] = c->r[5]; c->r[2] = 0; }
static void part_of(psx_cpu *c) { c->r[2] = 0x8011C000u; }
static void frame_of(psx_cpu *c) { c->r[2] = 3; }
static void new_sprite(psx_cpu *c) {
    for (uint32_t i = 0; i < SPRITE_MAX; i++) {
        uint32_t s = SPRITES + i * SPRITE;
        if (guest_u32(s + 0x1F0u)) continue;
        for (uint32_t k = 0; k < SPRITE; k += 4u) put_u32(s + k, 0);
        put_u32(s + 0x1F0u, 1);
        put_u32(s + 4u, s + 0x100u);
        c->r[2] = s;
        return;
    }
    c->r[2] = 0;
}
static void body_place(psx_cpu *c) { c->r[2] = PLACES + c->r[4] * 16u; }
static void touches(psx_cpu *c) {                       /* is the shot within its reach of the chest? */
    uint32_t shot = c->r[4], side = guest_u16(guest_u32(shot + 0x44u) + 0x78u), chest = NODES + side * 0x1000u + 8u * 0x100u + 0x34u;
    int32_t reach = (int32_t)c->r[5] + 260;
    c->r[2] = 1;
    for (unsigned i = 0; i < 3; i++) if (abs(guest_s32(shot + 0x0Cu + 4u * i) - guest_s32(chest + 4u * i)) > reach) c->r[2] = 0;
}
static unsigned asked;
static void blade_hits(psx_cpu *c) {                    /* f_80041638: is this joint near the other's chest? */
    uint32_t node = NODES + guest_u16(c->r[4] + 0x78u) * 0x1000u + c->r[5] * 0x100u;
    uint32_t chest = NODES + guest_u16(c->r[6] + 0x78u) * 0x1000u + 8u * 0x100u;
    asked++;
    c->r[2] = abs(guest_s32(node + 0x34u) - guest_s32(chest + 0x34u)) < 250;
}
psx_func psx_find_function(uint32_t a) {
    switch (a) {
    case ENTRY: return entry_routine;
    case 0x8002F8E8u: case 0x8002F9DCu: return take_in;
    case 0x800275A8u: return queue;
    case 0x8002A724u: return part_of;
    case 0x8002839Cu: return frame_of;
    case 0x800374B4u: return new_sprite;
    case 0x80047BCCu: return body_place;
    case 0x80041338u: return touches;
    case 0x80041638u: return blade_hits;
    default: return NULL;
    }
}
static void call_entry(psx_cpu *c) { psx_call(c, c->r[5], 0); }
static void nothing(psx_cpu *c) { (void)c; }

static void running(unsigned side, uint32_t move) {
    uint32_t p = PLAYER + side * PLAYER_BYTES;
    put_u32(p + 0x10Cu, RECORDS + side * 4u);
    put_u32(RECORDS + side * 4u, guest_u32(p + 0x134u) + move * 76u);
    put_u32(p + 0x16Cu, move);
}
static uint32_t press(psx_cpu *c, uint32_t buttons, const char *keys) {
    put_u32(PAD, buttons);
    psx_guest_write(PLAYER + 0x38u, keys, (uint32_t)strlen(keys) + 1u);
    c->r[4] = PAD;
    c->r[5] = PLAYER;
    motk_moves_pressed(c, nothing, 0);
    return guest_u32(PAD);
}
static int next_queued(void) { return queued_count ? (int)((queued[(queued_count - 1u) & 15u] - guest_u32(PLAYER + 0x134u)) / 76u) : -1; }

static void place(unsigned side, uint32_t joint, int32_t x, int32_t y, int32_t z) {
    uint32_t node = NODES + side * 0x1000u + (joint & 0x1Fu) * 0x100u;
    put_u32((joint & 0x2000u ? 0x8008A800u : 0x8008A200u) + side * 128u + (joint & 0x1Fu) * 4u, node);
    put_u32(node + 0x34u, (uint32_t)x);
    put_u32(node + 0x38u, (uint32_t)y);
    put_u32(node + 0x3Cu, (uint32_t)z);
}

/* The game draws a sprite and then lets it move, one after the other. How far from the ball was its glow drawn, and how
 * many of the clouds behind it have its color? */
static int watched, apart;
static unsigned burning;
static void drawn(uint32_t i, uint32_t sprite) {
    static int32_t ball;
    int32_t x = guest_s32(sprite + 8u);
    if (i == 0) ball = x;
    if (i == 1 && abs(x - ball) > apart) apart = abs(x - ball);
    if (i > 1 && guest_u32(sprite + PUFF_COLOR) == 0xFF8040u) burning++;
}

/* One of the match's frames: the clock, the move's routine and every sprite's. */
static void frame(psx_cpu *c, unsigned shooter, int now) {
    put_u32(0x800AAE04u, guest_u32(0x800AAE04u) + 512u);
    uint32_t hand = NODES + shooter * 0x1000u + 0x0Du * 0x100u + 0x8Cu;
    put_u32(hand, now ? 8u : 0u);
    if (now >= 0) {
        c->r[4] = 0;
        c->r[5] = PLAYER + shooter * PLAYER_BYTES;
        psx_call(c, motk_shots_routine(1), 0);
    }
    for (uint32_t i = 0; i < SPRITE_MAX; i++) {
        uint32_t s = SPRITES + i * SPRITE;
        if (!guest_u32(s + 0x1F0u)) continue;
        if (guest_u32(s + 0xB8u) & 1u) { put_u32(s + 0x1F0u, 0); continue; }
        if (watched) drawn(i, s);
        c->r[4] = s;
        psx_call(c, guest_u32(s + 0xACu), 0);
    }
}

static void shoot(psx_cpu *c, const char *what, unsigned move, unsigned other_runs, unsigned frames) {
    uint32_t victim = PLAYER + PLAYER_BYTES;
    for (unsigned side = 0; side < 2; side++) {
        put_u32(PLAYER + side * PLAYER_BYTES + 0xDCu, 0);
        put_u32(PLAYER + side * PLAYER_BYTES + 0x100u, 0);
        put_u32(PLAYER + side * PLAYER_BYTES + 0x110u, 0x8000u);
        put_u32(0x800AC278u + 24u * side, 4096u);
    }
    for (unsigned i = 0; i < 4; i++) put_u32(0x800AAE04u, guest_u32(0x800AAE04u) + 512u);      /* a new move */
    running(0, move);
    running(1, other_runs);
    for (unsigned i = 0; i < frames; i++) frame(c, 0, i == 3 ? 1 : i < 3 || i < frames ? 0 : -1);
    unsigned left = 0;
    for (uint32_t i = 0; i < SPRITE_MAX; i++) left += guest_u32(SPRITES + i * SPRITE + 0x1F0u);
    uint32_t hit = guest_u32(victim + 0x100u), own = guest_u32(PLAYER + 0x100u);
    printf("%s: hits=%u damage=%d own=%u owndamage=%d sprites=%u power=%u\n", what, guest_u32(victim + 0xDCu),
           hit ? (int8_t)guest_u8(hit + 5u) : 0, guest_u32(PLAYER + 0xDCu), own ? (int8_t)guest_u8(own + 5u) : 0, left,
           guest_u32(0x800AC278u));
}

int main(int argc, char **argv) {
    psx_cpu cpu;
    memset(&cpu, 0, sizeof cpu);
    cpu.r[29] = 0x801FF000u;
    char path[3][512];
    motk_moves_init();
    for (uint32_t i = 0; i < 9u; i++) put_u32(0x80019CA4u + 4u * i, 16u * i);   /* the steps of the volume */
    put_u8(0x800BEF62u, 8u);
    if (argc == 3 && (!strcmp(argv[1], "sounds") || !strcmp(argv[1], "trace"))) {
        if (!strcmp(argv[1], "trace")) motk_sounds_trace(1);
        motk_sounds_load(0, argv[2]);
        motk_sounds_load(1, argv[2]);
        put_u8(0x800BEF5Bu, 1);
        if (motk_sounds_instead(0, 2, 0, 0)) return 1;   /* a request that falls through to the template */
        for (int i = 0; i < 3; i++) {
            if (!motk_sounds_instead(0, 4, 24, 16)) break;
            printf("voice %u %d %d\n", last_sound_frames, last_left, last_right);
            /* The strike and hit reaction can ask for either pain slot on one frame. */
            if (!motk_sounds_instead(0, 4, 24, 16) || !motk_sounds_instead(0, 3, 24, 16)) return 1;
            psx_frames++;
            motk_sounds_play(0, 0);
            printf("weapon %u\n", last_sound_frames);
        }
        put_u8(0x800BEF5Bu, 0);
        if (motk_sounds_instead(1, 4, 24, 16))
            printf("opponent %u %d %d\n", last_sound_frames, last_left, last_right);
        psx_frames++;
        put_u8(0x800BEF62u, 0);
        int muted = motk_sounds_instead(1, 4, 0, 0);
        printf("muted %d played %d\n", muted, sounds_played);
        return 0;
    }
    if (argc == 5 && !strcmp(argv[1], "load")) {        /* files that may be damaged: take them or leave them */
        for (int side = 0; side < 2; side++) {
            motk_moves_load(side, argv[2]);
            motk_shots_load(side, argv[3]);
            motk_sounds_load(side, argv[4]);
            for (int32_t i = 0; i < 12; i++) motk_sounds_play((unsigned)side, i);
            cpu.r[4] = PLAYER + (uint32_t)side * PLAYER_BYTES;
            cpu.r[5] = ENTRY;
            put_u32(cpu.r[4] + 4u, (uint32_t)side);
            motk_moves_fighter(&cpu, call_entry, 0);
        }
        return 0;
    }
    snprintf(path[0], sizeof path[0], "%s/moves.bin", argv[1]);
    snprintf(path[1], sizeof path[1], "%s/arms.bin", argv[1]);
    snprintf(path[2], sizeof path[2], "%s/sounds.bin", argv[1]);
    for (uint32_t i = 0; i < 171u * 76u; i += 4u) put_u32(TABLE + i, 0xAB000000u | i);  /* what the program wrote there */
    for (unsigned side = 0; side < 2; side++) {
        uint32_t p = PLAYER + side * PLAYER_BYTES;
        motk_moves_load((int)side, path[0]);
        motk_shots_load((int)side, path[1]);
        motk_sounds_load((int)side, path[2]);
        put_u32(p + 4u, side);
        put_u16(p + 0x78u, (uint16_t)side);
        put_u32(p + 0x14u, PLAYER + (1u - side) * PLAYER_BYTES);
        cpu.r[4] = p;
        cpu.r[5] = ENTRY;
        motk_moves_fighter(&cpu, call_entry, 0);
    }
    uint32_t moves = guest_u32(PLAYER + 0x134u);
    printf("library=%#x table=%#x moves=%u taken=%u\n", guest_u32(0x800AB2D0u), moves, guest_u32(PLAYER + 0x130u), taken_in);
    printf("kept=%#x changed=%#x push=%#x routine=%#x\n", guest_u32(moves + SWING * 76u), guest_u32(moves + SWING * 76u + 4u),
           guest_u32(moves + SWING * 76u + 28u), guest_u32(moves + 120u * 76u + 0x10u));

    cpu.r[4] = PLAYER;
    motk_moves_computer(&cpu, nothing, 0);
    printf("combinations=%u at=%#x\n", guest_u32(PLAYER + 0x1D4u), guest_u32(PLAYER + 0x1D0u));

    /* Blows that follow one another. */
    put_u32(0x8007610Cu, ACTORS);
    put_u32(ACTORS + 0x34u, FRAME);
    put_u32(PLAYER + 0x110u, 0x8000u);
    put_u16(FRAME + 6u, 0);
    running(0, STAB);
    (void)press(&cpu, 0, "");
    uint32_t rest = press(&cpu, 0x20u, "B");            /* early: it waits */
    printf("string: taken=%d queued=%d", rest == 0, next_queued());
    put_u16(FRAME + 6u, 0x200u);
    (void)press(&cpu, 0, "");
    printf(" then=%d", next_queued());
    rest = press(&cpu, 0x10u, "D");                     /* the third, before the second has begun */
    running(0, SWING);
    put_u16(FRAME + 6u, 0);
    (void)press(&cpu, 0, "");
    put_u16(FRAME + 6u, 0x200u);
    (void)press(&cpu, 0, "");
    printf(" third=%d count=%u\n", next_queued(), queued_count);

    queued_count = 0;
    running(0, STAB);
    (void)press(&cpu, 0, "");
    rest = press(&cpu, 0x10u, "BVX>D");                 /* STAB, D is a string too, but the keys are a command */
    printf("command: left=%#x", rest);
    put_u32(PLAYER + 0xC8u, 4u * 512u);
    running(0, SWING);
    (void)press(&cpu, 0, "");
    printf(" quick=%#x", press(&cpu, 0x80u, "BC."));    /* BC within five frames is the game's chain */
    put_u32(PLAYER + 0xC8u, 9u * 512u);
    printf(" slow=%#x\n", press(&cpu, 0x80u, "BCT"));

    /* What the blade does. */
    int32_t sound = -9;
    running(0, PARRY);
    int back = motk_moves_parry(PLAYER, &sound);
    running(0, guest_u8(guest_u32(PLAYER + 0x13Cu) + 16u));
    int stands = motk_moves_parry(PLAYER, &sound);
    running(0, STAB);
    int busy = motk_moves_parry(PLAYER, &sound);
    put_u32(PLAYER + 0x110u, 0);
    running(0, PARRY);
    printf("parry: back=%d stands=%d busy=%d bare=%d sound=%d\n", back, stands, busy, motk_moves_parry(PLAYER, &sound), sound);

    /* A move that has a sound to begin with. */
    int before = sounds_played;
    put_u32(PLAYER + 0x110u, 0);
    running(0, SWING);
    cpu.r[4] = PLAYER;
    cpu.r[5] = PLAYER + PLAYER_BYTES;
    motk_moves_strikes(&cpu, nothing, 0);
    cpu.r[4] = PLAYER;
    cpu.r[5] = PLAYER + PLAYER_BYTES;
    motk_moves_strikes(&cpu, nothing, 0);
    printf("begins=%d\n", sounds_played - before);

    /* A blade that goes through the other between its middle and its end. */
    put_u32(PLAYER + 0x110u, 0x8000u);
    place(0, 0x11u, -1500, 800, 0);
    place(0, 0x12u, 0, 800, 0);
    place(0, 0x13u, 1500, 800, 0);
    place(1, 0x08u, 800, 800, 0);
    for (unsigned step = 0; step < 3; step++) {         /* not marked, marked, and the other is still safe */
        uint32_t tip = NODES + 0x13u * 0x100u + 0x8Cu;
        put_u32(tip, step ? 2u : 0u);
        put_u32(PLAYER + PLAYER_BYTES + 0xFCu, step == 2 ? 0xFFFFFFFFu : 0u);
        cpu.r[2] = 0;
        cpu.r[4] = PLAYER;
        cpu.r[5] = PLAYER + PLAYER_BYTES;
        asked = 0;
        motk_moves_strikes(&cpu, nothing, 0);
        printf("%s%u/%u", step ? " " : "blade=", cpu.r[2], asked);
        put_u32(tip, 0);
    }
    printf(" middle=%d\n", guest_s32(NODES + 0x12u * 0x100u + 0x34u));
    put_u32(PLAYER + PLAYER_BYTES + 0xFCu, 0);
    for (uint32_t joint = 0x11u; joint <= 0x13u; joint++) put_u32(0x8008A200u + joint * 4u, 0);

    /* Shots: the two stand 4000 apart, the shooter's hand is before him. */
    for (unsigned side = 0; side < 2; side++) {
        int32_t x = side ? 2000 : -2000, to = side ? -1 : 1;
        put_u32(PLACES + side * 16u, (uint32_t)x);
        place(side, 0x08u, x, 700, 0);
        place(side, 0x09u, x, 900, 0);
        place(side, 0x0Du, x + 400 * to, 800, 100);
        place(side, 0x10u, x + 400 * to, 800, -100);
    }
    shoot(&cpu, "bolt", 120, STAB, 40);
    shoot(&cpu, "back", 120, PARRY, 40);
    shoot(&cpu, "arc", 121, STAB, 60);
    shoot(&cpu, "mine", 122, STAB, 120);
    watched = 1;
    shoot(&cpu, "ball", 123, STAB, 40);
    watched = 0;
    printf("glow: apart=%d burning=%d\n", apart, burning > 20u);
    unsigned glanced = 0;
    for (unsigned i = 0; i < 60; i++) {
        put_u32(PLAYER + PLAYER_BYTES + 0xDCu, 0);
        running(0, 120);
        running(1, guest_u8(guest_u32(PLAYER + PLAYER_BYTES + 0x13Cu) + 16u));
        put_u32(0x800AAE04u, guest_u32(0x800AAE04u) + 4096u);
        for (unsigned f = 0; f < 40; f++) frame(&cpu, 0, f == 3 ? 1 : 0);
        glanced += guest_u32(PLAYER + PLAYER_BYTES + 0xDCu) == 0;
    }
    printf("glanced=%u of 60\n", glanced);
    return 0;
}
"""


def write_fighter(folder: Path) -> None:
    m = MoveSet(fighter("ls"), {"ls": fighter("ls")}.__getitem__)
    archives = Archives({"bolt.mat": texture(16, 16)}, {"zap.wav": recording(0.05), "hum.wav": recording(0.08)})
    sounds = Sounds(archives, "jkdf2")
    shots = {
        "bolt": Shot(speed=0x200, damage=15, joint=0x0D, origin=0, image="bolt", length=0x200, fire="zap"),
        "arc": Shot("arc", life=24, damage=4, every=6, blast_damage=12, radius=0x1400, joint=0x0D, origin=0x10, image="bolt",
                    glow=0xFF8040, glow_size=0x100, power=0x40, flags=NO_FLASH | 4),
        "ball": Shot(speed=0x100, life=40, damage=8, joint=0x10, origin=0, image="bolt", width=0x100, trail="glow", trail_size=0x100,
                     trail_life=5, glow=0xFF8040, glow_size=0x100, flags=NO_FLASH | BURNS),
        "mine": Shot("mine", 0x60, 60, 4, joint=0x0D, origin=0, gravity=0x18, radius=0x380, blast=0x1400, blast_damage=34, image="bolt",
                     burst="glow", flags=NO_FLASH),
    }
    m.shots = list(shots)
    for move, name in zip((120, 121, 123, 122), shots):
        m.fires(move, name)
    m.change(SWING, damage=33)
    m.strings += [(STAB, "B", SWING), (SWING, "D", 130), (STAB, "D", 131), (SWING, "C", CHAIN)]
    m.starts[SWING] = sounds.number("hum")
    m.parry = PARRY, sounds.number("zap")
    folder.mkdir()
    (folder / "arms.bin").write_bytes(write_arms(shots, Pictures(archives), sounds.number))
    (folder / "moves.bin").write_bytes(m.write())
    (folder / "sounds.bin").write_bytes(sounds.write())


class TestRosterFight(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cc = build_headless.find_cc()
        if not cc:
            raise unittest.SkipTest("no C11 compiler available")
        cls._tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls._tmp.cleanup)
        cls.tmp = Path(cls._tmp.name)
        for name, text in (("harness.c", HARNESS), ("stubs.c", STUBS_C)):
            (cls.tmp / name).write_text(text, encoding="utf-8")
        checks = sanitizers(cc, cls.tmp, address=True)
        cls.binary = cls.tmp / "fight"
        built = subprocess.run([
            cc, "-std=c11", "-O1", "-Wall", "-Wextra", "-Werror", *CRT_FLAGS, *checks,
            f"-DSTAB={STAB}u", f"-DSWING={SWING}u", f"-DPARRY={PARRY}u",
            "-I", str(build_headless.toolkit() / "runtime"), "-I", str(ROOT / "src"), *SOURCES,
            str(cls.tmp / "harness.c"), str(cls.tmp / "stubs.c"), "-o", str(cls.binary), *MATH_LIB], capture_output=True, text=True)
        if built.returncode:
            raise AssertionError(built.stderr)
        cls.folder = cls.tmp / "fighter"
        write_fighter(cls.folder)
        run = subprocess.run([str(cls.binary), str(cls.folder)], capture_output=True, text=True)
        if run.returncode:
            raise AssertionError(run.stdout + run.stderr)
        cls.said = run.stdout

    def says(self, *lines: str) -> None:
        for line in lines:
            self.assertIn(line, self.said)

    def play_bank(self, bank: bytes) -> str:
        path = self.tmp / "variants.bin"
        path.write_bytes(bank)
        result = subprocess.run([str(self.binary), "sounds", str(path)], text=True, capture_output=True)
        self.assertEqual(0, result.returncode, result.stderr)
        self.assertNotIn("roster-audio play", result.stderr)
        return result.stdout

    def test_trace_counts_mixer_starts_only(self) -> None:
        path = self.tmp / "trace.bin"
        path.write_bytes(self.bank())
        result = subprocess.run([str(self.binary), "trace", str(path)], text=True, capture_output=True, check=True)
        fallbacks = [row for row in result.stderr.splitlines() if row.startswith("roster-audio fallback ")]
        self.assertEqual(fallbacks, ["roster-audio fallback frame=100 side=0 slot=2"])
        events = [dict(item.split("=") for item in row.split()[2:])
                  for row in result.stderr.splitlines() if row.startswith("roster-audio play ")]
        self.assertEqual([(e["frame"], e["side"], e["slot"], e["take"]) for e in events], [
            ("100", "0", "4", "0"), ("101", "0", "128", "0"),
            ("101", "0", "4", "1"), ("102", "0", "128", "1"),
            ("102", "0", "4", "0"), ("103", "0", "128", "0"),
            ("103", "1", "4", "0"),
        ])

    @staticmethod
    def bank() -> bytearray:
        # Two voice and weapon takes plus the other hurt slot, all different lengths.
        entries = [(4, 2), (4, 1), (128, 2), (128, 1), (3, 1)]
        at = 16 + 24 * len(entries)
        data = bytearray(struct.pack("<4sIII", b"OSND", 1, at + 30, len(entries)))
        for frames, (slot, takes) in enumerate(entries, 1):
            data.extend(struct.pack("<6I", slot, 22050, frames, 128, at, takes))
            at += frames * 2
        return data + bytes(30)

    def test_voices_and_weapons_take_turns_independently(self) -> None:
        self.assertEqual(self.play_bank(self.bank()).splitlines(), [
            "voice 1 88 112", "weapon 3", "voice 2 88 112", "weapon 4",
            "voice 1 88 112", "weapon 3", "opponent 1 112 112", "muted 1 played 7",
        ])

    def test_bad_bank_cannot_mix_other_slots_or_play_its_own_directory(self) -> None:
        for field, value in ((20, 3), (20, 0xFFFFFFFF), (16, 64), (24, 5), (96, 4)):
            with self.subTest(field=field, value=value):
                bank = self.bank()
                struct.pack_into("<I", bank, 16 + field, value)
                self.assertEqual(self.play_bank(bank), "muted 0 played 0\n")

    def test_what_is_the_fighters_own_takes_the_templates_place(self) -> None:
        self.says("library=0x80200000 table=0x8020", "moves=171 taken=4")
        # A word that stays is what the game's program left there; the push starts from the file.
        self.says(f"kept={0xAB000000 | SWING * 76:#x} changed=", "push=0x30 ", "routine=0x803f0100")
        self.assertRegex(self.said, r"changed=0x[0-9a-f]*21[0-9a-f]{2} ")          # damage 33, after the animation's number
        self.says("combinations=21 at=0x8020")

    def test_blows_follow_one_another(self) -> None:
        self.says(f"string: taken=1 queued=-1 then={SWING} third=130 count=2")

    def test_a_command_goes_before_a_string(self) -> None:
        self.says("command: left=0x10 quick=0x80 slow=0")

    def test_the_blade(self) -> None:
        self.says("parry: back=2 stands=1 busy=0 bare=0 sound=1")

    def test_a_blade_strikes_along_its_whole_length(self) -> None:
        self.says("blade=0/0 1/5 0/0 middle=0")

    def test_a_sound_to_begin_with_plays_once(self) -> None:
        self.says("begins=1")

    def test_shots(self) -> None:
        self.says("bolt: hits=1 damage=15 own=0 owndamage=0 sprites=0 power=4096",
                  "back: hits=0 damage=0 own=1 owndamage=15 sprites=0",
                  "arc: hits=4 damage=12 own=0 owndamage=0 sprites=0 power=3072",
                  "mine: hits=1 damage=34 own=0")
        glanced = int(self.said.split("glanced=")[1].split()[0])
        self.assertTrue(8 <= glanced <= 34, glanced)

    def test_a_glow_stays_with_its_ball(self) -> None:
        self.says("ball: hits=1 damage=8 own=0 owndamage=0", "glow: apart=0 burning=1")

    def test_damaged_files_are_left_alone(self) -> None:
        rnd = random.Random(7)
        names = ("moves.bin", "arms.bin", "sounds.bin")
        whole = {name: (self.folder / name).read_bytes() for name in names}
        bad = self.tmp / "bad"
        bad.mkdir()
        for turn in range(90):
            for name in names:
                data = bytearray(whole[name])
                if turn % 3 == 0:                       # cut short, and it says so itself
                    data = data[:rnd.randrange(8, len(data))]
                    if len(data) >= 12:
                        struct.pack_into("<I", data, 8, len(data))
                else:
                    for _ in range(1 + turn % 4):       # the tables at the start are what can lead astray
                        struct.pack_into("<I", data, rnd.randrange(12, 400) & ~3, rnd.choice((0, 1, 0xFFFFFFFF, 0x7FFFFFFF, rnd.getrandbits(32), rnd.getrandbits(12))))
                (bad / name).write_bytes(data)
            run = subprocess.run([str(self.binary), "load", *(str(bad / name) for name in names)], capture_output=True, text=True)
            self.assertEqual(run.returncode, 0, f"turn {turn}: {run.stderr[-1500:]}")


if __name__ == "__main__":
    unittest.main()
