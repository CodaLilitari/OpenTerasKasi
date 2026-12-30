"""The new display without the game: src/hud.c and src/hud_draw.c compiled with stand-ins. The fight, its display and the
font are made up."""
from __future__ import annotations

import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from made_up_fighter import ROOT
from test_roster_runtime import build_headless

HARNESS = r"""
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "devices.h"
#include "hud.h"
#include "hud_draw.h"
#include "roster.h"

uint8_t psx_ram[PSX_RAM_MAX_SIZE];
uint32_t psx_ram_mask = PSX_RAM_SIZE - 1u;
uint64_t psx_frames = 1000;
static const psx_gpu_hw_sink sink;
const psx_gpu_hw_sink *psx_gpu_hw = &sink;
uint32_t (*psx_render_overlay)(const psx_overlay_view *view, const psx_overlay_vertex **vertices);
static const char *wanted;
const char *psx_picture_option(const char *name) { return !strcmp(name, "hud") ? wanted : NULL; }
void psx_gte_get_widescreen(int *num, int *den) { *num = 3; *den = 4; }
void psx_guest_read(uint32_t a, void *out, uint32_t size) { memcpy(out, psx_ram + (a & psx_ram_mask), size); }
static int of_the_roster = 1;
uint32_t motk_roster_blade(unsigned side) { return !of_the_roster ? 0xFFFFFFu : side ? 0x0000FFu : 0x00FF00u; }        /* red, green */
int motk_roster_is_name(uint32_t text) { return text == 0x80100000u; }

static const uint32_t SMALL = 0x8008B390u, LARGE = 0x8008B818u;
enum { TABLE = 0x800C2FF0u, PIECE = 0x80110000u, FIGHTER = 0x800AC26Cu,
       NAMES = 0x80100000u, SAID = 0x80101000u, LETTERS = 0x80120000u, SET = 0x4000u, FLAT = 0x80130000u };

static void put(uint32_t a, uint32_t word) { memcpy(psx_ram + (a & psx_ram_mask & ~3u), &word, 4); }

/* ---- a list of drawing commands ---- */
static psx_render_vertex v[3 * 4096];
static psx_render_edit e[4096];
static uint32_t triangles;
static int buffer;

static void quad(uint32_t packet, float x, float y, float w, float h, float tu, float tv, uint32_t page, uint32_t clut, uint8_t light) {
    static const uint8_t corner[6] = {0, 1, 2, 1, 2, 3};
    for (unsigned i = 0; i < 6; i++) {
        unsigned k = corner[i];
        v[3 * triangles + i] = (psx_render_vertex){.x = x + (float)(k & 1) * w, .y = y + (float)(k >> 1) * h + (float)(240 * buffer),
            .u = tu + (float)(k & 1) * w, .v = tv + (float)(k >> 1) * h, .r = light, .g = light, .b = light, .tpage = page, .clut = clut, .flags = 1, .w = 1};
    }
    for (unsigned i = 0; i < 2; i++) e[triangles + i] = (psx_render_edit){.packet = packet, .area = {0, (int16_t)(240 * buffer), 511, (int16_t)(240 * buffer + 239)}};
    triangles += 2;
}
static unsigned submit(void) {                          /* how many commands the display takes for itself */
    unsigned taken = 0;
    motk_hud_begin(e, triangles);
    for (uint32_t i = 0; i < triangles; i += 2) taken += motk_hud_takes(&v[3 * i], &e[i], 2) != 0;
    triangles = 0;
    return taken;
}

/* ---- the game ---- */
static void font(void) {                                /* every sign 8 wide in the small font, 24 in the large one */
    for (uint32_t i = 1; i < 200; i++) {
        const uint8_t small[6] = {(uint8_t)(i % 25 * 10), (uint8_t)(i / 25 * 12), 8, 10, 0, 0}, large[6] = {(uint8_t)(i % 10 * 25), (uint8_t)(100 + i / 10 * 7), 24, 29, 2, 0};
        memcpy(psx_ram + ((SMALL + 6 * i) & psx_ram_mask), small, 6);
        memcpy(psx_ram + ((LARGE + 6 * i) & psx_ram_mask), large, 6);
    }
}
static uint32_t next_letter;
static uint32_t text_at(uint32_t a, const char *text) { memcpy(psx_ram + (a & psx_ram_mask), text, strlen(text) + 1); return a; }
static void letters(uint32_t from, uint32_t f, const char *text, float x, float y) {      /* packets, as print makes them */
    int large = f == LARGE;
    for (const char *c = text; *c; c++) {
        uint32_t i = (uint8_t)*c - 32u, cell = f + 6 * i;
        if (*c != ' ') {
            uint8_t at[4];
            memcpy(at, psx_ram + (cell & psx_ram_mask), 4);
            put(from + 4, 0x2C808080u);
            put(from + 8, (uint32_t)(uint16_t)(int16_t)y << 16 | (uint16_t)(int16_t)x);
            put(from + 12, at[0] | (uint32_t)at[1] << 8);
            quad(from + 4, x, y, at[2], at[3], at[0], at[1], 0x1F, large ? 0x7FFD : 0x7FFC, 224);
            from += 40;
        }
        x += large ? 26 : 8;
    }
    next_letter = from;
}
static void print(uint32_t f, uint32_t text, const char *said, float x, float y, uint32_t flags, int32_t given) {
    uint32_t from = next_letter;
    text_at(SAID, said);
    letters(from, f, said, x, y);
    motk_hud_printed((unsigned)buffer, from, next_letter, f, text, flags, given, SAID);
}
static void begin_text(void) { next_letter = LETTERS + SET * (uint32_t)buffer; }

static int32_t life[2] = {4096, 4096}, power_of[2] = {0, 0};
static void fight(int demo) {                           /* one picture of a fight */
    static const float x0[24] = {10, 286, 97, 416, 97, 416, 20, 476, 0, 296, 13, 62, 111, 160, 13, 435, 386, 337, 288, 275, 28, 484, -3, 299};
    begin_text();
    motk_hud_fight(1, NAMES, NAMES + 32);
    if (!demo) {
        print(SMALL, NAMES, "KYLE KATARN", 16, 38, 0, 16);
        print(SMALL, NAMES + 32, "MAW", 472, 38, 1, 496);
        print(LARGE, 0x80102000u, "57", 232, 20, 5, 260);
        print(SMALL, 0x80102000u, "4", 262, 20, 1, 270);
        print(SMALL, 0x80102000u, "6", 270, 20, 1, 278);
    }
    motk_hud_fight(0, 0, 0);
    for (int side = 0; side < 2; side++) {
        put(FIGHTER + 24u * (unsigned)side + 8, (uint32_t)life[side]);
        put(FIGHTER + 24u * (unsigned)side + 12, (uint32_t)power_of[side]);
    }
    for (uint32_t i = 0; i < 24; i++) {
        put(TABLE + 4 * i, PIECE + 0x100 * i);
        float w = i == 2 || i == 3 ? (float)(life[i & 1] * 126 >> 12) : i < 2 ? 216 : 20;
        quad(PIECE + 0x100 * i + 8 + 40 * (uint32_t)buffer, x0[i] - (i == 3 ? w : 0), 20, w, 13, 0, 202, 0x1F, 0x7FFE, 240);
    }
}

/* ---- what comes out ---- */
static const psx_overlay_vertex *out;
static uint32_t drawn;
static void show_at(int32_t x, int32_t y) {
    psx_overlay_view view = {480 * 16.0f / 9, 480, 0.5f, x, y};
    drawn = psx_render_overlay(&view, &out);
}
static void show(void) { show_at(0, 240 * buffer); }
static void frames(int n, int demo) {                   /* two for each picture, like the game */
    for (int i = 0; i < n; i++) {
        if (!(i & 1)) { buffer ^= 1; fight(demo); submit(); }
        psx_frames++;
        show();
    }
}
/* The blade's white part: how far it goes from the hilt, for the left and the right half. */
static void blades(float tip[2]) {
    tip[0] = 0;
    tip[1] = 1e9f;
    for (uint32_t i = 0; i < drawn; i++) {
        const psx_overlay_vertex *p = &out[i];
        if (p->a != 255 || p->r < 230 || p->g < 230 || p->b < 230 || p->y < 36 || p->y > 42 || fabsf(p->x - 426) < 40) continue;
        if (p->x < 426 && p->x > tip[0]) tip[0] = p->x;
        if (p->x > 426 && p->x < tip[1]) tip[1] = p->x;
    }
}
static unsigned within(float x0, float y0, float x1, float y1) {  /* corners in this box */
    unsigned n = 0;
    for (uint32_t i = 0; i < drawn; i++) n += out[i].x > x0 && out[i].x < x1 && out[i].y > y0 && out[i].y < y1;
    return n;
}

static float lit(float beyond) {                        /* how far it still glows on the left where no blade is any more */
    float far = 0;
    for (uint32_t i = 0; i < drawn; i++)
        if (out[i].x > beyond && out[i].x < 380 && out[i].y > 36 && out[i].y < 42 && out[i].g > 200 && out[i].a > 200) far = fmaxf(far, out[i].x);
    return far;
}

static uint32_t dice_state = 1;
static uint32_t dice(uint32_t n) { dice_state = dice_state * 1664525u + 1013904223u; return (dice_state >> 8) % n; }

int main(int argc, char **argv) {
    wanted = argc > 2 ? argv[2] : NULL;
    int on = motk_hud_init();
    font();
    text_at(NAMES, "KYLE KATARN");
    text_at(NAMES + 32, "MAW");
    text_at(FIGHTER, "");
    if (!strcmp(argv[1], "off")) {
        fight(0);
        printf("on %d overlay %d taken %u\n", on, psx_render_overlay != NULL, submit());
    } else if (!strcmp(argv[1], "flat-text")) {
        psx_overlay_vertex corners[512];
        hand h = {.alphabet = READABLE, .narrow = 1, .fill = ramp_of(solid(1, 1, 1, 1), solid(0, 0, 0, 1))};
        draw_begin(corners, 512, 1);
        write_text(&h, "A", 10, 180, 0);
        h.high = 1e-7f;            /* base - height rounds to base */
        write_text(&h, "A", 10, 180, 0);
        printf("flat %u\n", draw_end());
        h.high = 12;
        draw_begin(corners, 512, 1);
        write_text(&h, "A", 10, 180, 0);
        printf("visible %d\n", draw_end() > 0);
    } else if (!strcmp(argv[1], "pieces")) {
        fight(0);
        quad(PIECE + 0x4000 + 8, 0, 0, 512, 240, 0, 0, 0x1C, 0x7800, 128);             /* lightning over the whole screen */
        quad(FLAT, 100, 100, 50, 50, 0, 0, 0x0A, 0x7900, 128);
        uint32_t commands = triangles / 2;
        printf("taken %u of %u\n", submit(), commands);
        psx_frames += 9;                                /* the fight is over, and its table is still there */
        quad(PIECE + 8, 100, 100, 50, 50, 0, 0, 0x1F, 0x7FFE, 240);
        printf("after %u\n", submit());
    } else if (!strcmp(argv[1], "blades")) {
        float tip[2];
        frames(2, 0);
        blades(tip);
        printf("%.1f %.1f\n", tip[0], tip[1]);
        frames(60, 0);
        blades(tip);
        printf("%.1f %.1f\n", tip[0], tip[1]);
        life[0] = 2048;
        life[1] = 1024;
        frames(2, 0);
        blades(tip);
        printf("%.1f %.1f\n", tip[0], tip[1]);
        float trail = lit(tip[0] + 25);
        frames(18, 0);
        float still = lit(tip[0] + 25);
        frames(200, 0);
        printf("%.1f %.1f %.1f\n", trail, still, lit(tip[0] + 25));
    } else if (!strcmp(argv[1], "colors")) {
        static const char *const who[] = {"KYLE KATARN", "LUKE SKYWALKER", "MARA JADE", "DARTH VADER", "HAN SOLO", "STORMTROOPER", "BOBA FETT"};
        for (unsigned i = 0; i < sizeof who / sizeof *who; i++) {
            of_the_roster = !i;
            text_at(NAMES, who[i]);
            frames(40, 0);
            const psx_overlay_vertex *best = NULL;      /* the strongest color at the left blade's tip */
            int most = -1;
            for (uint32_t k = 0; k < drawn; k++) {
                const psx_overlay_vertex *p = &out[k];
                int high = p->r > p->g ? p->r : p->g, low = p->r < p->g ? p->r : p->g;
                if (p->b > high) high = p->b;
                if (p->b < low) low = p->b;
                if (p->x < 330 || p->x > 380 || p->y < 30 || p->y > 48 || high - low <= most) continue;
                most = high - low;
                best = p;
            }
            printf("%s %d %d %d\n", who[i], best->r, best->g, best->b);
        }
    } else if (!strcmp(argv[1], "names")) {
        frames(4, 0);
        unsigned all = drawn;
        frames(4, 1);
        printf("%u without %u\n", all, drawn);
    } else if (!strcmp(argv[1], "text")) {
        begin_text();
        print(SMALL, 0x80103000u, "PRESS @ START", 200, 100, 0, 200);
        quad(LETTERS + SET * (uint32_t)buffer + 0x3000 + 4, 320, 100, 8, 10, 250, 250, 0x1F, 0x7FFC, 224);      /* not in the font */
        uint32_t commands = triangles / 2;
        printf("taken %u of %u\n", submit(), commands);
        show();
        float lo = 1e9f, hi = 0, top = 1e9f, low = 0;
        for (uint32_t i = 0; i < drawn; i++) {
            lo = fminf(lo, out[i].x); hi = fmaxf(hi, out[i].x);
            top = fminf(top, out[i].y); low = fmaxf(low, out[i].y);
        }
        printf("%.0f %.0f %.0f %.0f\n", lo, hi, top, low);
        /* The other buffer has nothing yet. */
        buffer ^= 1;
        show();
        printf("other %u\n", drawn);
        buffer ^= 1;
        show_at(320, 240 * buffer);                     /* nor has any other place in video memory */
        printf("elsewhere %u", drawn);
        show_at(0, 240 * buffer + 8);
        printf(" %u\n", drawn);
        show();
        printf("again %u\n", drawn != 0);
        psx_frames += 10;                               /* a movie */
        show();
        printf("after a movie %u\n", drawn);
    } else if (!strcmp(argv[1], "copied")) {
        /* The seconds of a clock were printed. Then the game copies another page into the same packets. */
        begin_text();
        uint32_t from = next_letter;
        motk_hud_fight(1, NAMES, NAMES + 32);
        print(LARGE, 0x80102000u, "57", 232, 20, 5, 260);
        motk_hud_fight(0, 0, 0);
        submit();
        show();
        printf("clock %d\n", within(380, 15, 473, 63) > 100);
        letters(from, LARGE, "HANS", 200, 150);
        printf("taken %u\n", submit());
        show();
        printf("clock %u text %d\n", within(380, 15, 473, 63), within(340, 290, 520, 370) > 100);
    } else if (!strcmp(argv[1], "memory")) {
        static uint8_t before[PSX_RAM_SIZE];
        for (int i = 0; i < 40; i++) {
            buffer ^= 1;
            life[0] -= 100;
            fight(0);
            memcpy(before, psx_ram, sizeof before);
            submit();
            psx_frames++;
            show();
            if (memcmp(before, psx_ram, sizeof before)) { printf("changed\n"); return 0; }
        }
        printf("the same\n");
    } else if (!strcmp(argv[1], "anything")) {
        uint32_t most = 0;
        for (int round = 0; round < 1500; round++) {
            buffer = (int)dice(2);
            if (dice(2)) fight((int)dice(2));
            else begin_text();
            for (uint32_t n = dice(6); n; n--) {
                char said[40];
                uint32_t length = dice(sizeof said);
                for (uint32_t i = 0; i < length; i++) said[i] = (char)(32 + dice(dice(4) ? 95 : 190));
                said[length] = 0;
                uint32_t f = dice(3) ? SMALL : LARGE;
                if (dice(8) == 0) f = dice(1 << 21);
                if (f != SMALL && f != LARGE) { motk_hud_printed(dice(3), dice(1 << 21), dice(1 << 21), f, dice(1 << 21), dice(64), (int32_t)dice(600), dice(1 << 21)); continue; }
                print(f, dice(3) ? 0x80104000u : NAMES + 32 * dice(2), said, (float)dice(700) - 100, (float)dice(300) - 30, dice(64), (int32_t)dice(600));
                const uint8_t rgb[3] = {(uint8_t)dice(256), (uint8_t)dice(256), (uint8_t)dice(256)};
                if (!dice(4)) motk_hud_beyond((unsigned)buffer, (float)dice(900) - 200, (float)dice(240), f + 6 * dice(100), rgb);
            }
            for (uint32_t n = dice(40); n; n--)
                quad(dice(4) ? LETTERS + 40 * dice(900) + 4 : dice(1u << 31), (float)dice(600) - 50, (float)dice(260) - 10, (float)dice(300), (float)dice(100), (float)dice(256),
                     (float)dice(256), dice(4) ? 0x1F : dice(0x20), 0x7FFC + dice(4), (uint8_t)dice(256));
            for (unsigned side = 0; side < 2; side++) { life[side] = (int32_t)dice(5000) - 400; power_of[side] = (int32_t)dice(5000) - 400; }
            if (!dice(9)) put(TABLE + 4 * dice(24), dice(1u << 31));
            if (!dice(30)) motk_hud_new_screen();
            submit();
            psx_frames += dice(4) ? 1 : dice(200);
            show();
            if (drawn % 3) printf("no triangles: %u\n", drawn);
            if (drawn > most) most = drawn;
            for (uint32_t i = 0; i < drawn; i++)
                if (!(fabsf(out[i].x) < 5000 && fabsf(out[i].y) < 5000)) { printf("a corner at %g, %g\n", out[i].x, out[i].y); return 0; }
        }
        printf("played, %s\n", most > 20000 ? "much drawn" : "little drawn");
    }
    return 0;
}
"""


class TheDisplay(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cc = build_headless.find_cc()
        if not cc:
            raise unittest.SkipTest("needs a C11 compiler")
        cls.folder = tempfile.TemporaryDirectory()
        source = Path(cls.folder.name) / "display.c"
        source.write_text(HARNESS, encoding="utf-8")
        cls.program = Path(cls.folder.name) / ("display.exe" if sys.platform == "win32" else "display")
        math_lib = [] if sys.platform == "win32" else ["-lm"]
        command = [cc, "-std=c11", "-O1", "-g", "-Wall", "-Wextra", "-Werror", "-I", str(ROOT / "src"), "-I", str(build_headless.toolkit() / "runtime"),
                   str(source), str(ROOT / "src" / "hud.c"), str(ROOT / "src" / "hud_draw.c"), *math_lib, "-o", str(cls.program)]
        checked = subprocess.run([*command, "-fsanitize=address,undefined", "-fno-sanitize-recover=all"], capture_output=True, text=True)
        built = checked if checked.returncode == 0 else subprocess.run(command, capture_output=True, text=True)
        if built.returncode:
            raise AssertionError(built.stdout + built.stderr)
        cls.test_env = None
        if sys.platform == "win32" and checked.returncode == 0:
            # The Windows LLVM installer keeps Clang's dynamic ASan runtime
            # under its resource directory rather than beside the compiler.
            info = subprocess.run([cc, "-print-resource-dir"], capture_output=True, text=True, timeout=15)
            if info.returncode == 0 and info.stdout.strip():
                runtime = Path(info.stdout.strip()) / "lib" / "windows"
                if runtime.is_absolute() and runtime.is_dir():
                    cls.test_env = dict(os.environ, PATH=str(runtime) + os.pathsep + os.environ.get("PATH", ""))

    @classmethod
    def tearDownClass(cls) -> None:
        cls.folder.cleanup()

    def run_it(self, what: str, option: str | None = "both") -> list[str]:
        result = subprocess.run([str(self.program), what, *([option] if option is not None else [])], capture_output=True, text=True, timeout=300, env=self.test_env)
        self.assertEqual(result.returncode, 0, result.stdout[-500:] + result.stderr[-3000:])
        return result.stdout.splitlines()

    def test_collapsed_color_bands_leave_no_triangles(self) -> None:
        self.assertEqual(self.run_it("flat-text"), ["flat 0", "visible 1"])

    def test_only_when_it_is_wanted(self) -> None:
        for option in (None, "", "0"):
            self.assertEqual(self.run_it("off", option), ["on 0 overlay 0 taken 0"], option)
        self.assertRegex(self.run_it("off", "1")[0], r"^on 1 overlay 1 taken [1-9]")

    def test_what_it_replaces(self) -> None:
        """All 24 pieces of the game's display and its 17 letters, but nothing else. After the fight none of the pieces."""
        self.assertEqual(self.run_it("pieces"), ["taken 41 of 43", "after 0"])

    def test_a_blade_is_as_long_as_the_life(self) -> None:
        started, full, hit, trail = self.run_it("blades")
        left, right = (float(x) for x in full.split())
        self.assertAlmostEqual(left, 853.33 - right, delta=0.3)
        hilt = 24 + 82 - 3
        self.assertLess(float(started.split()[0]) - hilt, 0.3 * (left - hilt), "it is switched on first")
        half, quarter = (float(x) for x in hit.split())
        whole = left - (24 + 82)
        self.assertAlmostEqual((half - 106) / whole, 0.5, delta=0.02)
        self.assertAlmostEqual((853.33 - 106 - quarter) / whole, 0.25, delta=0.02)
        glows, still, later = (float(x) for x in trail.split())
        self.assertAlmostEqual(glows, left, delta=4, msg="what was lost")
        self.assertEqual(still, glows, "it stays for a moment")
        self.assertEqual(later, 0)

    def test_the_colors_of_the_blades(self) -> None:
        """The roster knows its own. The game's fighters have theirs, and those without a lightsaber go by side."""
        found = {}
        for line in self.run_it("colors"):
            name, red, green, blue = re.fullmatch(r"(.+) (\d+) (\d+) (\d+)", line).groups()
            found[name] = int(red), int(green), int(blue)
        self.assertEqual({name: "red green blue".split()[c.index(max(c))] for name, c in found.items()}, {
            "KYLE KATARN": "green", "LUKE SKYWALKER": "blue", "MARA JADE": "blue", "DARTH VADER": "red", "HAN SOLO": "blue",
            "STORMTROOPER": "red", "BOBA FETT": "red"})
        self.assertGreater(found["MARA JADE"][0], 2 * found["MARA JADE"][1], "violet")
        self.assertGreater(found["BOBA FETT"][1], 2 * found["STORMTROOPER"][1], "orange")

    def test_names(self) -> None:
        """In two alphabets, or in one. The game's demo has none."""
        found = {}
        for option in ("both", "aurebesh", "basic"):
            with_names, without = map(int, re.findall(r"\d+", self.run_it("names", option)[0]))
            self.assertGreater(with_names, without, option)
            found[option] = with_names
        self.assertGreater(found["both"], found["aurebesh"])
        self.assertGreater(found["both"], found["basic"])
        self.assertNotEqual(found["aurebesh"], found["basic"])

    def test_text_stays_in_its_place(self) -> None:
        """What the letters lack is left to the game. A text belongs to its own picture, and a movie ends it."""
        taken, place, *rest = self.run_it("text")
        self.assertEqual(taken, "taken 11 of 12")
        left, right, top, bottom = map(int, place.split())
        # columns 200 to 304 of 512, each 1.25 wide, beginning at 106.7; lines 100 to 110, each 2 high
        self.assertTrue(350 <= left <= 362 and 480 <= right <= 494, place)
        self.assertTrue(195 <= top < 210 < bottom <= 225, place)
        self.assertEqual(rest, ["other 0", "elsewhere 0 0", "again 1", "after a movie 0"])

    def test_a_copied_page(self) -> None:
        """Packets with other letters than were printed there are not that line any more."""
        self.assertEqual(self.run_it("copied"), ["clock 1", "taken 4", "clock 0 text 1"])

    def test_the_game_does_not_notice(self) -> None:
        self.assertEqual(self.run_it("memory"), ["the same"])

    def test_whatever_the_game_draws(self) -> None:
        self.assertEqual(self.run_it("anything"), ["played, much drawn"])


class TheLetters(unittest.TestCase):
    def test_tables(self) -> None:
        text = (ROOT / "src" / "hud_font.h").read_text(encoding="utf-8")

        text = re.sub(r"/\*.*?\*/", "", text)

        def numbers(name: str) -> list[int]:
            return [int(n) for n in re.findall(r"-?\d+", re.search(name + r"\[[^=]*= \{(.*?)\n\};", text, re.S).group(1))]

        points, threes, rings = len(numbers("hud_points")) // 2, numbers("hud_threes"), numbers("hud_rings")
        first, letters = (int(re.search(name + r" = (\d+)", text).group(1)) for name in ("HUD_FIRST", "HUD_LETTERS"))
        both = numbers("hud_glyphs")
        self.assertEqual(len(both), 2 * 7 * letters)
        for alphabet, needed in ((0, "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-.,:!'/+?()[]%&<>#$@*\\^_`"), (1, "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-")):
            table = both[7 * letters * alphabet:][:7 * letters]
            glyphs = {chr(first + i // 7): table[i:i + 7] for i in range(0, len(table), 7)}
            for sign in needed:
                self.assertTrue(glyphs[sign][0], f"{alphabet} has no {sign}")
            for sign, (wide, point, count, three, corners, ring, loops) in glyphs.items():
                if not wide:
                    continue
                self.assertLessEqual(point + count, points)
                self.assertEqual(corners % 3, 0)
                self.assertLess(max(threes[three:three + corners]), count, f"{alphabet} {sign}")
                self.assertEqual(sum(rings[ring:ring + loops]), count, f"{alphabet} {sign}")
                self.assertLessEqual(count, 256)


if __name__ == "__main__":
    unittest.main()
