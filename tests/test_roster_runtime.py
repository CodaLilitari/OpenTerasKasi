"""Clean-room unit tests for the OpenTerasKasi optional roster runtime (src/roster*.c).

Exercises:
  - config/slus_00562.json wrapper symbol completeness & packaging invariants
  - Real C11 compilation of src/roster*.c with -Wall -Wextra (no generated recomp headers!)
  - OTK-ROSTER v1 roster.tsv parser, pagination math, TIM validation, size bounds,
    and OWSF v1 partial vocal overlay compaction using strictly synthetic data.
  - moves.bin, arms.bin and sounds.bin of a made-up fighter: what reaches the game's memory, blows that follow one
    another, the lightsaber's parry, and files that are damaged
"""
from __future__ import annotations

import io
import json
import re
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import build_headless  # noqa: E402
import build_play  # noqa: E402
import gui  # noqa: E402
import package_windows  # noqa: E402


def make_tim(bpp: int, clut_w: int, pix_w_hw: int, pix_h: int, fill_clut: int = 0x8421) -> bytes:
    """Build a valid PlayStation TIM matching OTK-ROSTER v1 binary layout."""
    flags = 0x08 | (bpp & 3)
    clut_bnum = 12 + clut_w * 2
    pix_bnum = 12 + pix_w_hw * pix_h * 2
    out = bytearray()
    out += struct.pack("<II", 0x00000010, flags)
    out += struct.pack("<IHHHH", clut_bnum, 0, 0, clut_w, 1)
    out += struct.pack("<H", fill_clut) * clut_w
    out += struct.pack("<IHHHH", pix_bnum, 0, 0, pix_w_hw, pix_h)
    out += bytes(pix_w_hw * pix_h * 2)
    return bytes(out)


def make_valid_fighter_dir(pack_dir: Path, slug: str, *, with_optionals: bool = False) -> Path:
    fdir = pack_dir / "fighters" / slug
    fdir.mkdir(parents=True, exist_ok=True)
    # Minimal valid 4bpp BMD stub (depth=0, num_blocks=2, 32*16*2=1024 B CLUTs + header).
    bmd = struct.pack("<III", 0, 2, 12 + 1024) + bytes(1024 + 64)
    (fdir / "model.bmd").write_bytes(bmd)
    (fdir / "shadow.bmd").write_bytes(struct.pack("<III", 0, 0, 12) + bytes(64))
    (fdir / "strip.tim").write_bytes(make_tim(1, 256, 16, 32))
    (fdir / "portrait.tim").write_bytes(make_tim(1, 256, 40, 128))
    (fdir / "holo.tim").write_bytes(make_tim(0, 16, 10, 100) * 10)
    if with_optionals:
        (fdir / "model2.bmd").write_bytes(bmd)
        (fdir / "strip2.tim").write_bytes(make_tim(1, 256, 16, 32, fill_clut=0x9000))
        (fdir / "portrait2.tim").write_bytes(make_tim(1, 256, 40, 128, fill_clut=0x9000))
        # Minimal valid OWSF v1 partial vocal overlay replacing slot 0 (rate=0x0400 tests Hz fixup).
        adpcm = bytes([0] * 32)
        owsf = struct.pack("<IIIII", 0x4653574F, 1, 1, 1, len(adpcm))
        owsf += struct.pack("<IIIII", 0, 0, len(adpcm), 128, 0x0400)
        owsf += adpcm
        (fdir / "voice.bin").write_bytes(owsf)
    return fdir


def write_roster_tsv(pack_dir: Path, rows: list[tuple[str, str, str, str, str, str, str]]) -> Path:
    lines = [
        "# OTK-ROSTER v1",
        "id\tname\tgroup\ttemplate\tambient_rgb\tsaber_rgb\tflags",
        *("\t".join(r) for r in rows),
    ]
    tsv = pack_dir / "roster.tsv"
    tsv.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return tsv


# Match the product builds when clang uses the Windows CRT.
CRT_FLAGS = ["-D_CRT_SECURE_NO_WARNINGS"] if sys.platform == "win32" else []
MATH_LIB = [] if sys.platform == "win32" else ["-lm"]
SOURCES = [str(ROOT / "src" / name) for name in ("roster.c", "roster_arenas.c", "roster_moves.c", "roster_shots.c", "roster_sounds.c")]

def sanitizers(cc: str, folder: Path, *, address: bool = False) -> list[str]:
    # An empty main can link even when the runtime for instrumented
    # operations cannot. The volatile multiply actually needs a check.
    probe, binary = folder / "probe.c", folder / "probe"
    probe.write_text("volatile int x = 1; int main(void) { x *= x; return x != 1; }\n")
    options = [["-fsanitize=undefined", "-fno-sanitize-recover=all"]]
    if address:
        options.insert(0, ["-fsanitize=address,undefined", "-fno-sanitize-recover=all"])
    if sys.platform == "win32":
        options.append(["-fsanitize=undefined", "-fsanitize-undefined-trap-on-error"])
    for flags in options:
        result = subprocess.run([cc, "-std=c11", *flags, str(probe), "-o", str(binary)],
                                capture_output=True, timeout=60)
        if not result.returncode and not subprocess.run([str(binary)], capture_output=True, timeout=15).returncode:
            return flags
    return []


# What src/roster*.c need of the toolkit besides what each harness has of its own.
STUBS_C = r"""
#include <string.h>
#include "roster.h"
#include "devices.h"

uint32_t psx_ram_mask = PSX_RAM_SIZE - 1u;
void psx_memory_set_ram_4mb(int enabled) { psx_ram_mask = enabled ? PSX_RAM_MAX_SIZE - 1u : PSX_RAM_SIZE - 1u; }
void psx_gpu_set_vram_2mb(int enabled) { (void)enabled; }

static struct { uint32_t address; psx_native native; } natives[64];
static unsigned native_count;
void psx_register_native(uint32_t address, psx_native native) {
    for (unsigned i = 0; i < native_count; i++) if (natives[i].address == address) { natives[i].native = native; return; }
    natives[native_count].address = address;
    natives[native_count++].native = native;
}
void psx_call(psx_cpu *c, uint32_t target, uint32_t pc) {
    for (unsigned i = 0; i < native_count; i++) if (natives[i].address == target) { natives[i].native(c, target, pc); return; }
    psx_func f = psx_find_function(target);
    if (f) f(c);
}
int sounds_played, sounds_looped, sounds_stopped;
uint32_t last_sound_frames;
int last_left, last_right;
int psx_sound_play(const int16_t *samples, uint32_t frames, unsigned channels, uint32_t rate, int left, int right, int loop) {
    int32_t sum = 0;
    for (uint32_t i = 0; i < frames * channels; i++) sum += samples[i];     /* all of them have to be there */
    (void)rate;
    last_left = left;
    last_right = right;
    sounds_looped += loop != 0;
    last_sound_frames = frames;
    return ++sounds_played + (sum == 0x7FFFFFFF);
}
void psx_sound_silence(void) {}
void psx_sound_solo(int enabled) { (void)enabled; }
void motk_hud_fight(int begins, uint32_t left, uint32_t right) { (void)begins; (void)left; (void)right; }
void psx_sound_volume(int sound, int left, int right) { (void)sound; (void)left; (void)right; }
void psx_sound_stop(int sound) { sounds_stopped += sound != 0; }
int psx_sound_playing(int sound) { return sound != 0; }
"""

HARNESS_C = r"""
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>

#include "roster.h"
#include "devices.h"

/* Minimal standalone runtime stubs so src/roster.c runs directly in unit tests. */
uint8_t psx_ram[PSX_RAM_MAX_SIZE];
uint64_t psx_frames = 100;

static const char *g_opt_roster = NULL;
static int g_rejected = 0;

const char *psx_game_option(const char *name) {
    if (strcmp(name, "roster") == 0) return g_opt_roster;
    return NULL;
}
void psx_game_option_reject(const char *name) {
    (void)name;
    g_rejected = 1;
}
static int g_init_slots_calls = 0;
static void stub_init_slots(psx_cpu *c) { (void)c; g_init_slots_calls++; }

psx_func psx_find_function(uint32_t address) {
    if (address == 0x80055C58u) return stub_init_slots;
    return NULL;
}
void psx_guest_read(uint32_t address, void *out, uint32_t size) {
    memcpy(out, psx_ram + (address & psx_ram_mask), size);
}
void psx_guest_write(uint32_t address, const void *data, uint32_t size) {
    memcpy(psx_ram + (address & psx_ram_mask), data, size);
}
void psx_gpu_finish_list(void) {}
void psx_gpu_gp0(uint32_t word) { (void)word; }
uint16_t psx_gpu_peek_vram(uint32_t x, uint32_t y) { (void)x; (void)y; return 0; }

int main(int argc, char **argv) {
    (void)argc;
    psx_cpu cpu;
    memset(&cpu, 0, sizeof cpu);
    memset(psx_ram, 0, sizeof psx_ram);

    if (argc > 2 && strcmp(argv[2], "--none") != 0) g_opt_roster = argv[2];
    motk_roster_init(&cpu);
    printf("active=%d rejected=%d\n", motk_roster_active(), g_rejected);
    return 0;
}
"""

HARNESS_VOICE_C = r"""
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>

#include "roster.h"
#include "devices.h"

uint8_t psx_ram[PSX_RAM_MAX_SIZE];
uint64_t psx_frames = 100;

static const char *g_opt_roster = NULL;
static int g_rejected = 0;

const char *psx_game_option(const char *name) { return strcmp(name, "roster") == 0 ? g_opt_roster : NULL; }
void psx_game_option_reject(const char *name) { (void)name; g_rejected = 1; }
static int g_init_slots_calls = 0;
static void stub_init_slots(psx_cpu *c) { (void)c; g_init_slots_calls++; }

psx_func psx_find_function(uint32_t address) {
    if (address == 0x80055C58u) return stub_init_slots;
    return NULL;
}
void psx_guest_read(uint32_t address, void *out, uint32_t size) { memcpy(out, psx_ram + (address & psx_ram_mask), size); }
void psx_guest_write(uint32_t address, const void *data, uint32_t size) { memcpy(psx_ram + (address & psx_ram_mask), data, size); }
static uint16_t g_vram_row480[512];
static uint16_t g_vram_row511[512];
static int g_gp0_state = 0;
static uint16_t g_up_x = 0, g_up_y = 0, g_up_w = 0, g_up_h = 0;
static uint32_t g_up_idx = 0, g_up_total = 0;

void psx_gpu_finish_list(void) {}
void psx_gpu_gp0(uint32_t word) {
    if (g_gp0_state == 0) {
        if (word == 0xA0000000u) g_gp0_state = 1;
    } else if (g_gp0_state == 1) {
        g_up_x = (uint16_t)(word & 0xFFFFu);
        g_up_y = (uint16_t)(word >> 16);
        g_gp0_state = 2;
    } else if (g_gp0_state == 2) {
        g_up_w = (uint16_t)(word & 0xFFFFu);
        g_up_h = (uint16_t)(word >> 16);
        g_up_idx = 0;
        g_up_total = (uint32_t)g_up_w * (uint32_t)g_up_h;
        g_gp0_state = g_up_total ? 3 : 0;
    } else if (g_gp0_state == 3) {
        uint16_t p0 = (uint16_t)(word & 0xFFFFu);
        uint16_t p1 = (uint16_t)(word >> 16);
        if (g_up_y == 511u && g_up_x + g_up_idx < 512u) g_vram_row511[g_up_x + g_up_idx] = p0;
        g_up_idx++;
        if (g_up_idx < g_up_total) {
            if (g_up_y == 511u && g_up_x + g_up_idx < 512u) g_vram_row511[g_up_x + g_up_idx] = p1;
            g_up_idx++;
        }
        if (g_up_idx >= g_up_total) g_gp0_state = 0;
    }
}
uint16_t psx_gpu_peek_vram(uint32_t x, uint32_t y) {
    if (y == 480u && x < 512u) return g_vram_row480[x];
    if (y == 511u && x < 512u) return g_vram_row511[x];
    return 0;
}

static void put32(uint32_t addr, uint32_t v) { memcpy(psx_ram + (addr & (PSX_RAM_SIZE - 4u)), &v, 4); }
static uint32_t get32(uint32_t addr) { uint32_t v = 0; memcpy(&v, psx_ram + (addr & (PSX_RAM_SIZE - 4u)), 4); return v; }
static void put16(uint32_t addr, uint16_t v) { memcpy(psx_ram + (addr & (PSX_RAM_SIZE - 2u)), &v, 2); }
static uint16_t get16(uint32_t addr) { uint16_t v = 0; memcpy(&v, psx_ram + (addr & (PSX_RAM_SIZE - 2u)), 2); return v; }

static void noop(psx_cpu *c) { (void)c; }

static void char_select_body(psx_cpu *c) {
    /* Press DOWN to go from Page 0 -> Page 1, then confirm P1 slot 0. */
    put32(0x800AB8B4u, 0x0001u); /* P1 active */
    put32(0x800AB8B0u, 0x0000u); /* unlocked */
    put32(0x800AB788u, 0u);      /* slot 0 */
    put16(0x800AB880u, 0x4000u); /* PAD_DOWN */
    motk_roster_char_input(c, noop, 0);
    c->r[4] = 0u; /* P1 confirm */
    motk_roster_confirm_pick(c, noop, 0);
}

static uint16_t g_q_after_team_rand = 0, g_q_after_page0_hover = 0;
static int g_init_slots_after_p0_cancel = 0, g_init_slots_after_p0_back = 0;

static void team_qa_body(psx_cpu *c) {
    put32(0x800AB8B4u, 0x0041u);
    put32(0x800AB8B0u, 0x0000u);
    put32(0x800AB788u, 4u); /* RANDOM */
    put16(0x800AB880u, 0x4000u); /* DOWN -> Page 1 */
    motk_roster_char_input(c, noop, 0);
    put16(0x800AB880u, 0x0000u);
    motk_roster_char_input(c, noop, 0);
    psx_ram[0x800AC270u & (PSX_RAM_SIZE - 1u)] = 0u;
    c->r[4] = 0u;
    motk_roster_confirm_pick(c, noop, 0);
    psx_ram[0x800AC270u & (PSX_RAM_SIZE - 1u)] = 1u; /* retail increments 0 -> 1 */
    /* Queue P1 portrait (slot 0) and hologram (slot 2) to exercise vram_upload_tim under UBSan. */
    put16(0x8008F8D8u + 0u, 14u); put16(0x8008F8D8u + 2u, 0u); put16(0x8008F8D8u + 4u, 510u);
    put16(0x8008F8D8u + 6u, 512u); put16(0x8008F8D8u + 8u, 0u);
    put16(0x8008F8D8u + 20u, 0u); put16(0x8008F8D8u + 22u, 224u); put16(0x8008F8D8u + 24u, 511u);
    put16(0x8008F8D8u + 26u, 768u); put16(0x8008F8D8u + 28u, 0u);
    motk_roster_vram_queue(c, noop, 0);
    g_q_after_team_rand = get16(0x8008F8D8u + 0u);

    /* Return to Page 0 (UP) and hover retail slot 0 -> must NOT hijack retail portrait! */
    put16(0x800AB880u, 0x1000u); /* PAD_UP -> Page 0 */
    motk_roster_char_input(c, noop, 0);
    put32(0x800AB788u, 0u);
    put16(0x8008F8D8u + 0u, 0u);
    motk_roster_vram_queue(c, noop, 0);
    g_q_after_page0_hover = get16(0x8008F8D8u + 0u);

    /* Regression 3A: cancel_pick & back_out on Page 0 MUST invoke FN_INIT_SLOTS! */
    g_init_slots_calls = 0;
    c->r[4] = 0u;
    motk_roster_cancel_pick(c, noop, 0);
    g_init_slots_after_p0_cancel = g_init_slots_calls;

    g_init_slots_calls = 0;
    c->r[4] = 0u;
    motk_roster_back_out(c, noop, 0);
    g_init_slots_after_p0_back = g_init_slots_calls;
}

static void match_load_body(psx_cpu *c) {
    /* Trigger P1 bank=2 upload_wsf at 0x8011C800 with Luke template code 5. */
    c->r[4] = 2u;
    c->r[5] = 0x8011C800u;
    c->r[6] = 5u;
    c->r[7] = 0x19C00u;
    motk_roster_upload_wsf(c, noop, 0);
}

int main(int argc, char **argv) {
    (void)argc;
    psx_cpu cpu;
    memset(&cpu, 0, sizeof cpu);
    memset(psx_ram, 0, sizeof psx_ram);
    g_opt_roster = argv[1];
    motk_roster_init(&cpu);
    if (!motk_roster_active() || g_rejected) return 2;

    /* Retail Luke WSF table at 0x8008BE64 (2 entries: slot 0=64B, slot 1=48B marker 0x5A). */
    uint32_t tbl = 0x8008BE64u;
    put32(0x8008D254u + 5u * 8u, tbl);
    put32(0x8008D254u + 5u * 8u + 4u, 2u);
    put32(tbl + 0u, 0u);   put32(tbl + 4u, 64u); put32(tbl + 8u, 128u); put32(tbl + 12u, 11025u);
    put32(tbl + 16u, 64u); put32(tbl + 20u, 48u); put32(tbl + 24u, 128u); put32(tbl + 28u, 11025u);
    memset(psx_ram + (0x8011C800u & (PSX_RAM_SIZE - 1u)) + 64u, 0x5Au, 48u);

    /* Run char select + match load. */
    cpu.r[4] = 1u;
    motk_roster_char_select(&cpu, char_select_body, 0);
    cpu.r[4] = 5u; cpu.r[5] = 0u; cpu.r[6] = 0u;
    motk_roster_load_match(&cpu, match_load_body, 0);

    /* Verify P1 template code, SPU table pointer, compacted slot 1 offset/marker, and Hz fixup! */
    uint8_t p1_code = psx_ram[0x800AC268u & (PSX_RAM_SIZE - 1u)];
    uint32_t spu_tbl = get32(0x8008D4B0u);
    uint32_t s0_off = get32(0x800D1200u + 0u), s0_sz = get32(0x800D1200u + 4u), s0_rate = get32(0x800D1200u + 12u);
    uint32_t s1_off = get32(0x800D1200u + 16u), s1_sz = get32(0x800D1200u + 20u);
    uint8_t marker = psx_ram[(0x8011C800u + s1_off) & (PSX_RAM_SIZE - 1u)];
    uint32_t bmd_blocks = get32(0x8011C800u + 0x1A000u + 4u);
    char p1_name[32];
    memcpy(p1_name, psx_ram + (0x800D1000u & (PSX_RAM_SIZE - 1u)), 32);
    p1_name[31] = '\0';

    /* Exercise motk_roster_saber_trail on P1 (custom Kyle #FFE028) vs P2 (retail Luke). */
    /* Seed retail Luke blue CLUT at VRAM (160, 480) -> clut_hw = (480<<6)|(160>>4) = 0x780A. */
    uint16_t retail_clut = (480u << 6) | (160u >> 4);
    g_vram_row480[160 + 0]  = 0xFFFFu; /* white core (31,31,31,stp=1) */
    g_vram_row480[160 + 7]  = (uint16_t)(0x8000u | 0u | (24u << 5) | (31u << 10)); /* vivid cyan-blue */
    g_vram_row480[160 + 15] = 0x0000u; /* transparent */

    uint32_t p1_obj = 0x800C8000u, p1_quad = 0x800C8200u;
    put32(p1_obj + 4u, p1_quad);
    put32(p1_obj + 180u, 0x80157AACu); /* Slot A overlay */
    put16(p1_quad + 18u, retail_clut);
    put16(p1_quad + 58u, retail_clut);
    cpu.r[4] = p1_obj;
    motk_roster_saber_trail(&cpu, noop, 0);

    uint32_t p2_obj = 0x800C8400u, p2_quad = 0x800C8600u;
    put32(p2_obj + 4u, p2_quad);
    put32(p2_obj + 180u, 0x801AE2ACu); /* Slot B overlay (retail opponent) */
    put16(p2_quad + 18u, retail_clut);
    put16(p2_quad + 58u, retail_clut);
    cpu.r[4] = p2_obj;
    motk_roster_saber_trail(&cpu, noop, 0);

    printf("p1_code=%u spu_tbl=%#x s0=%u:%u:%u s1=%u:%u marker=%#x bmd_blocks=%u name=%s "
           "saber_p1=%#x:%#x saber_p2=%#x pal0=%#x pal7=%#x pal15=%#x\n",
           p1_code, spu_tbl, s0_off, s0_sz, s0_rate, s1_off, s1_sz, marker, bmd_blocks, p1_name,
           get16(p1_quad + 18u), get16(p1_quad + 58u), get16(p2_quad + 18u),
           g_vram_row511[224 + 0], g_vram_row511[224 + 7], g_vram_row511[224 + 15]);

    /* Regression 1 (UBSan alignment): exercise vram_upload_tim on portrait/portrait2/holo +
     * Regression 3A/3B (Team Mode RANDOM tslot-1 portrait upload, Page-0 hover guard, Page-0 cancel/back sync). */
    cpu.r[4] = 0x0041u;
    motk_roster_char_select(&cpu, team_qa_body, 0);

    /* Regression 2A & 2B: Rematch flags & 0x0400u clears ONLY re-selecting sides, and
     * motk_roster_load_match rejects stale team_custom on mismatched template_code! */
    psx_ram[0x800AC270u & (PSX_RAM_SIZE - 1u)] = 0u;
    psx_ram[0x800AC288u & (PSX_RAM_SIZE - 1u)] = 0u;
    cpu.r[4] = 1u;
    motk_roster_char_select(&cpu, char_select_body, 0); /* P1 picked Kyle (ls=5) */

    /* 1P Continue where P2 re-selects (0x0406: bit 1 set, bit 0 clear): P1 Kyle MUST survive! */
    cpu.r[4] = 0x0406u;
    motk_roster_char_select(&cpu, noop, 0);
    put32(0x800D1000u, 0x21212121u);
    cpu.r[4] = 5u; cpu.r[5] = 0u; cpu.r[6] = 0u;
    motk_roster_load_match(&cpu, noop, 0);
    int p1_kept_on_0406 = (memcmp(psx_ram + (0x800D1000u & (PSX_RAM_SIZE - 1u)), "KYLE KATARN", 11) == 0);

    /* Mismatched template_code in load_match (e.g. Arcade ladder Chewbacca=2 vs stale Kyle=5):
     * MUST NOT arm Kyle or overwrite scratch name! */
    put32(0x800D1000u, 0x21212121u);
    cpu.r[4] = 2u; cpu.r[5] = 0u; cpu.r[6] = 0u;
    motk_roster_load_match(&cpu, noop, 0);
    int mismatch_rejected = (get32(0x800D1000u) == 0x21212121u);

    /* 2P VS rematch (0x0403: both bits 0 & 1 set): P1 Kyle MUST be cleared! */
    cpu.r[4] = 1u;
    motk_roster_char_select(&cpu, char_select_body, 0);
    cpu.r[4] = 0x0403u;
    motk_roster_char_select(&cpu, noop, 0);
    put32(0x800D1000u, 0x21212121u);
    cpu.r[4] = 5u; cpu.r[5] = 0u; cpu.r[6] = 0u;
    motk_roster_load_match(&cpu, noop, 0);
    int p1_cleared_on_0403 = (get32(0x800D1000u) == 0x21212121u);

    printf("team_rand_q=%#x page0_q=%#x p0_cancel_sync=%d p0_back_sync=%d "
           "rematch_0406=%d mismatch_rej=%d rematch_0403=%d\n",
           g_q_after_team_rand, g_q_after_page0_hover,
           g_init_slots_after_p0_cancel, g_init_slots_after_p0_back,
           p1_kept_on_0406, mismatch_rejected, p1_cleared_on_0403);
    return 0;
}
"""


class TestRosterRuntime(unittest.TestCase):
    def test_config_wrappers_match_roster_header_and_source(self):
        cfg = json.loads((ROOT / "config" / "slus_00562.json").read_text(encoding="utf-8"))
        wrappers = cfg["wrappers"]
        roster_syms = sorted(v for v in wrappers.values() if v.startswith("motk_roster_"))
        self.assertEqual(len(roster_syms), 19)

        hdr = (ROOT / "src" / "roster.h").read_text(encoding="utf-8")
        src = (ROOT / "src" / "roster.c").read_text(encoding="utf-8")
        for sym in roster_syms:
            self.assertRegex(hdr, rf"\bvoid\s+{re.escape(sym)}\s*\(", f"missing {sym} in src/roster.h")
            self.assertRegex(src, rf"\bvoid\s+{re.escape(sym)}\s*\(", f"missing {sym} in src/roster.c")

        # Must NOT depend on generated recomp_funcs.h so offline release precompilation stays valid.
        self.assertNotIn("recomp_funcs.h", src)
        self.assertIn("roster.c", package_windows.sources()["slus_00562"])

    def test_picture_py_untouched_by_roster_flag(self):
        pic_py = (ROOT / "tools" / "picture.py").read_text(encoding="utf-8")
        self.assertNotIn("roster", pic_py)

    def test_gui_and_docs_roster_wiring(self):
        cfg = gui.default_config()
        self.assertEqual(cfg["roster_dir"], "")
        cmd_off = gui.build_action_command("play", cfg, Path("game.cue"), Path("SLUS_005.62"))
        self.assertNotIn("--roster", cmd_off)
        cfg["roster_dir"] = "/tmp/my-roster"
        cmd_on = gui.build_action_command("play", cfg, Path("game.cue"), Path("SLUS_005.62"))
        self.assertEqual(cmd_on[cmd_on.index("--roster") + 1], "/tmp/my-roster")
        # Online modes MUST omit --roster so psyq-recomp's online option guard never aborts launch.
        for omode in ("host_direct", "join_direct", "host_relay", "join_relay"):
            cfg["online_mode"] = omode
            cmd_net = gui.build_action_command("play", cfg, Path("game.cue"), Path("SLUS_005.62"))
            self.assertNotIn("--roster", cmd_net, f"online mode {omode} must omit --roster")
        self.assertIn('id="roster_dir"', gui.WEB_HTML)
        # Verify build_play.py also omits --option roster=... when online flags are supplied.
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "data").mkdir()
            (root / "data" / "disc-us.json").write_bytes((ROOT / "data" / "disc-us.json").read_bytes())
            (root / "runtime").mkdir()
            (root / "runtime" / "test.h").touch()
            exe = root / "test.exe"
            exe.touch()
            rdir = root / "roster_pack"
            (rdir / "textures").mkdir(parents=True)
            run = mock.Mock(return_value=0)
            with (mock.patch.object(build_play, "ROOT", root),
                  mock.patch.object(build_play.headless, "toolkit", return_value=root),
                  mock.patch.object(build_play.headless, "overlays", return_value=[]),
                  mock.patch.object(build_play.headless, "compile_one", return_value=None),
                  mock.patch.object(build_play.headless, "runner_tools", return_value=mock.Mock(run_guest=run)),
                  mock.patch.object(build_play, "find_sdl", return_value=([], [], None)),
                  mock.patch.object(build_play.subprocess, "run"),
                  mock.patch.object(build_play.sys, "stdout", new=io.StringIO())):
                self.assertEqual(build_play.main([
                    "--run", "--force", "--exe", str(exe), "--cc", "cc", "--jobs", "1",
                    "--roster", str(rdir),
                ]), 0)
                offline_cmd = run.call_args.args[0]
                self.assertIn(f"roster={rdir}", offline_cmd)
                self.assertIn("--texture-pack", offline_cmd)
                self.assertEqual(build_play.main([
                    "--run", "--force", "--exe", str(exe), "--cc", "cc", "--jobs", "1",
                    "--roster", str(rdir), "--join", "127.0.0.1:7845",
                ]), 0)
                online_cmd = run.call_args.args[0]
                self.assertNotIn(f"roster={rdir}", online_cmd)
                self.assertNotIn("--texture-pack", online_cmd)
        # The guide's pictures exist and are in the index of pictures, and the index names no others of the roster.
        roster_doc = (ROOT / "docs" / "roster.md").read_text(encoding="utf-8")
        shot_readme = (ROOT / "docs" / "screenshots" / "README.md").read_text(encoding="utf-8")
        shots = set(re.findall(r"\]\(screenshots/(roster-[a-z0-9-]+\.png)\)", roster_doc))
        self.assertIn("roster-charselect-jkdf2.png", shots)
        self.assertEqual(shots, set(re.findall(r"\]\((roster-[a-z0-9-]+\.png)\)", shot_readme)))
        self.assertEqual(shots, {path.name for path in (ROOT / "docs" / "screenshots").glob("roster-*.png")})

    def test_c11_parser_validation_pagination_and_owsf_compaction(self):
        cc = build_headless.find_cc()
        if not cc:
            self.skipTest("no C11 compiler available")

        kit_rt = build_headless.toolkit() / "runtime"
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            h_src = tmp / "harness.c"
            h_bin = tmp / "harness"
            h_src.write_text(HARNESS_C, encoding="utf-8")
            stubs = tmp / "stubs.c"
            stubs.write_text(STUBS_C, encoding="utf-8")

            # Compile src/roster*.c strictly with -Wall -Wextra -Werror!
            cmd = [
                cc, "-std=c11", "-Wall", "-Wextra", "-Werror", *CRT_FLAGS,
                "-I", str(kit_rt), "-I", str(ROOT / "src"),
                *SOURCES, str(h_src), str(stubs), "-o", str(h_bin), *MATH_LIB,
            ]
            res = subprocess.run(cmd, capture_output=True, text=True)
            self.assertEqual(res.returncode, 0, f"C11 compile failed:\n{res.stdout}{res.stderr}")

            # 1. Roster OFF -> active=0, rejected=0.
            r = subprocess.run([str(h_bin), "init", "--none"], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0)
            self.assertIn("active=0 rejected=0", r.stdout)

            # 2. Valid 30-fighter pack (19 JKDF2 + 11 MOTS -> 6 pages: Retail + 3 JKDF2 + 2 MOTS).
            pack30 = tmp / "pack30"
            rows = []
            for i in range(19):
                slug = f"jk_{i:02d}"
                make_valid_fighter_dir(pack30, slug, with_optionals=(i == 0))
                rows.append((slug, f"JK FIGHTER {i:02d}", "JKDF2", "ls", "141420", "FFE028", "0x5"))
            for i in range(11):
                slug = f"mots_{i:02d}"
                make_valid_fighter_dir(pack30, slug)
                rows.append((slug, f"MOTS UNIT {i:02d}", "MOTS", "hs", "-", "-", "0"))
            write_roster_tsv(pack30, rows)
            r = subprocess.run([str(h_bin), "init", str(pack30)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0)
            self.assertIn("active=1 rejected=0", r.stdout)
            self.assertIn("loaded 30 enhanced fighters across 6 pages", r.stderr)

            # 3. Rejection cases: bad header, path traversal slug, oversized model.bmd, wrong strip.tim bpp, unknown template.
            bad_cases = []
            p_hdr = tmp / "bad_hdr"
            p_hdr.mkdir()
            (p_hdr / "roster.tsv").write_text("# WRONG v2\n", encoding="utf-8")
            bad_cases.append(("bad_hdr", p_hdr))

            p_slug = tmp / "bad_slug"
            p_slug.mkdir()
            write_roster_tsv(p_slug, [("../evil", "EVIL", "JKDF2", "ls", "-", "-", "0")])
            bad_cases.append(("bad_slug", p_slug))

            p_tpl = tmp / "bad_tpl"
            make_valid_fighter_dir(p_tpl, "kyle")
            write_roster_tsv(p_tpl, [("kyle", "KYLE", "JKDF2", "zz", "-", "-", "0")])
            bad_cases.append(("bad_tpl", p_tpl))

            p_big = tmp / "bad_big_bmd"
            fdir = make_valid_fighter_dir(p_big, "kyle")
            (fdir / "model.bmd").write_bytes(bytes(92161))
            write_roster_tsv(p_big, [("kyle", "KYLE", "JKDF2", "ls", "-", "-", "0")])
            bad_cases.append(("bad_big_bmd", p_big))

            p_tim = tmp / "bad_strip_4bpp"
            fdir = make_valid_fighter_dir(p_tim, "kyle")
            (fdir / "strip.tim").write_bytes(make_tim(0, 16, 16, 32))  # 576 B 4bpp must be rejected
            write_roster_tsv(p_tim, [("kyle", "KYLE", "JKDF2", "ls", "-", "-", "0")])
            bad_cases.append(("bad_strip_4bpp", p_tim))

            for label, path in bad_cases:
                r = subprocess.run([str(h_bin), "init", str(path)], capture_output=True, text=True)
                self.assertIn("active=0 rejected=1", r.stdout, f"expected reject for {label}: {r.stdout} {r.stderr}")

            # 4. Virtual .plr patching + OWSF v1 + saber trail + UBSan + rematch/Team regressions!
            v_src = tmp / "voice_harness.c"
            v_bin = tmp / "voice_harness"
            v_src.write_text(HARNESS_VOICE_C, encoding="utf-8")
            ubsan_flags = sanitizers(cc, tmp)
            res = subprocess.run([
                cc, "-std=c11", "-O2", "-Wall", "-Wextra", "-Werror", *CRT_FLAGS, *ubsan_flags,
                "-I", str(kit_rt), "-I", str(ROOT / "src"),
                *SOURCES, str(v_src), str(stubs), "-o", str(v_bin), *MATH_LIB,
            ], capture_output=True, text=True)
            self.assertEqual(res.returncode, 0, f"voice harness compile failed:\n{res.stdout}{res.stderr}")

            p_one = tmp / "pack_one"
            make_valid_fighter_dir(p_one, "kyle_katarn", with_optionals=True)
            write_roster_tsv(p_one, [("kyle_katarn", "KYLE KATARN", "JKDF2", "ls", "141420", "FFE028", "0x7")])
            r = subprocess.run([str(v_bin), str(p_one)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, f"harness failed (rc={r.returncode}):\n{r.stderr}")
            self.assertIn("p1_code=5", r.stdout)
            self.assertIn("spu_tbl=0x800d1200", r.stdout)
            # Slot 0 replaced by 32 B custom ADPCM with 0x0400 normalized -> 11025 Hz; Slot 1 compacted to off=32 keeping 0x5A!
            self.assertIn("s0=0:32:11025", r.stdout)
            self.assertIn("s1=32:48 marker=0x5a", r.stdout)
            self.assertIn("bmd_blocks=2", r.stdout)
            self.assertIn("name=KYLE KATARN", r.stdout)
            # P1 saber swing CLUT redirected to (224,511)=0x7fce with yellow #FFE028 halo; P2 retail untouched!
            self.assertIn("saber_p1=0x7fce:0x7fce", r.stdout)
            self.assertIn("saber_p2=0x780a", r.stdout)
            self.assertIn("pal0=0xffff", r.stdout)
            # (31, 27, 5, stp=1) = 0x8000 | 31 | (27<<5) | (5<<10) = 0x977f
            self.assertIn("pal7=0x977f", r.stdout)
            self.assertIn("pal15=0", r.stdout)
            # Team Mode RANDOM tslot-1 portrait consumed, Page-0 hover untouched, Page-0 cancel/back syncs slots,
            # 0x0406 preserves P1, mismatched template rejected, 0x0403 clears P1!
            self.assertIn("team_rand_q=0xffff", r.stdout)
            self.assertIn("page0_q=0", r.stdout)
            self.assertIn("p0_cancel_sync=2 p0_back_sync=2", r.stdout)
            self.assertIn("rematch_0406=1 mismatch_rej=1 rematch_0403=1", r.stdout)

            # Rebuilding into the same pack with --no-voices clears bit 1.
            # The old file may still be there. It must not replace Luke's samples.
            write_roster_tsv(p_one, [("kyle_katarn", "KYLE KATARN", "JKDF2", "ls", "141420", "FFE028", "0x5")])
            r = subprocess.run([str(v_bin), str(p_one)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn("spu_tbl=0 s0=0:0:0", r.stdout)
            self.assertIn("name=KYLE KATARN", r.stdout)


if __name__ == "__main__":
    unittest.main()
