#include "menu.h"
#include "archive.h"
#include "display.h"
#include "library.h"
#include "music.h"
#include "records.h"
#include "screen.h"
#include "scene.h"
#include "sound.h"
#include "stage.h"
#include "text.h"
#include "port_names.h"

uint32_t title_wait(void) {
    music_play(0);
    g_text_sweep = 339;
    fade_tone(128);
    g_previous_pad = UINT32_MAX;
    uint32_t start = 0;
    for (int i = 0; i < 1800 && !start; ++i) {
        frame_begin();
        start = pad_read(0, 0xf7fff7ffu, &g_previous_pad) & 0x08000800u;
        draw_backdrop();
        draw_text(8192, g_pulse, 2, 2, 256, 50, SMALL_TYPE, 0x8001ba20u);
        draw_text(7936, 128, 2, 2, 256, 214, SMALL_TYPE, 0x8001ba2cu);
        DrawSync(0);
        frame_end();
    }
    g_stats_letters = g_text_count;
    if (start) sound_play(0, 18, 0, 0);
    for (int tone = 126; tone >= 48; tone -= 6) {
        frame_begin();
        fade_tone(tone);
        draw_backdrop();
        redraw_text(0, g_stats_letters);
        DrawSync(0);
        frame_end();
    }
    fade_tone(48);
    return start;
}

static int both_pads(void) {
    for (int i = 0; i < 2; ++i)
        if (g_pad_data[i][1] != 65 || g_pad_data[i][0] == 255) return 0;
    return 1;
}

int32_t choose_mode(void) {
    static const ref labels[7] = {
        0x8001ba4cu, 0x800ab4d8u, 0x8001ba58u, 0x8001ba68u,
        0x8001ba74u, 0x800ab4e0u, 0x800ab4a8u
    };
    g_text_sweep = 0;
    fade_tone(48);
    int mode = g_match_mode;
    if (mode == 7) mode = g_prior_mode;
    else if (mode == 8) mode = 3;
    SetDispMask(1);
    int confirmed = 0;
    for (int ticks = 1800; ticks > 0 && !confirmed; --ticks) {
        frame_begin();
        draw_backdrop();
        uint32_t keys = pad_read(0, 0xa7bfa7bfu, &g_previous_pad);
        keys |= keys >> 16;
        if (keys & 0x5000) {
            mode += keys & 0x1000 ? -1 : 1;
            if (mode < 0) mode = 6;
            sound_play(0, 20, 0, 0);
            ticks = 1801;
        }
        if (mode >= 7) mode = 0;
        if (keys & 0x840) {
            if (mode == 1 && !both_pads()) sound_play(0, 19, 0, 0);
            else {
                g_human = keys & 0x08400000u ? 2 : 1;
                confirmed = 1;
                if (mode == 3 && (keys & 15) == 13 && g_cpu_level == 2) mode = 8;
            }
        }
        for (int i = 0; i < 7; ++i) {
            int colour = i == 1 && !both_pads() ? 7 : mode == i ? 3 : 2;
            draw_text(mode == i ? 8192 : 4096, 128, colour, 2, 256, 64 + i * 16,
                      SMALL_TYPE, labels[i]);
        }
        while (DrawSync(1)) {}
        frame_end();
    }
    g_prior_mode = mode;
    g_stats_letters = g_text_count;
    if (!confirmed) return ~mode;
    sound_play(0, 18, 0, 0);
    return mode;
}

void credits_roll(void) {
    frame_setup(512, 240, 512, 1);
    music_play(14);
    int speed = 4, top = 240 * 16;
    do {
        frame_begin();
        stars_queue(star_field(g_star_points, g_star_packets[g_buffer], 3795));
        uint32_t keys = pad_read(0, 0x5000, &g_previous_pad);
        keys |= keys >> 16;
        if (keys & 0x1000) --speed;
        else if (keys & 0x4000) ++speed;
        else if (speed > 8) speed -= 2;
        else if (speed < 8) speed += 2;
        limit_value(&speed, -95, 95);
        ++g_text_sweep;
        draw_text(4096, 128, 2, 2, 256, 32, LARGE_TYPE, 0x8001bad4u);
        int sweep = g_text_sweep;
        g_text_sweep = 0;
        for (int i = 0; i < 161; ++i) {
            int y = (top >> 4) + 20 * i;
            if (y >= 240) break;
            if (y < 0) continue;
            int fade = 2 * (y > 140 ? y - 140 : 140 - y) - 40;
            limit_value(&fade, 0, 128);
            draw_text(4096, 128 - fade, 3, 2, 256, y, SMALL_TYPE, g_credits[i]);
        }
        g_text_sweep = sweep;
        top -= speed;
        if (top > 240 * 16) top = 240 * 16;
        frame_end();
        if (keys & 0x800) break;
    } while (top > -161 * 20 * 16);
    g_text_sweep = 0;
    music_play(1);
}

void extra_ending(uint32_t code) {
    static const ref stories[] = {0x80091298u, 0x8009136cu, 0x80091438u};
    static const int tracks[] = {11, 13, 12};
    unsigned who = code & 15;
    if (who < 11 || who > 13) return;
    frame_setup(512, 240, 512, 1);
    music_play(tracks[who - 11]);
    ref sprite = sprite_icon(0, 510, 512, 128, 80, 128, 1);
    sprite_move(sprite, 176, 20, 160, 127, 50, 0);
    unsigned picture = g_icon_order[who] + (code & 16 ? 14 : 0);
    picture_load(g_picture_end + picture * 10784, 0, 510, 512, 128);
    for (;;) {
        frame_begin();
        uint32_t pressed = pad_read(0, 0, &g_previous_pad);
        draw_text(4096, 128, 2, 2, 256, 150, SMALL_TYPE, stories[who - 11]);
        draw_text(4096, g_pulse, 8, 2, 256, 217, SMALL_TYPE, 0x8001b900u);
        effects_tick();
        quads_tick();
        frame_end();
        if (pressed) break;
    }
    quad_discard(sprite);
    music_stop();
}

void arcade_ending(void) {
    unsigned code = g_character_codes[*current_pick(CURRENT_HUMAN) & 63];
    if (!g_match_mode && g_cpu_level) {
        unsigned who = code & 15;
        if (who >= 11) extra_ending(code);
#ifndef PSYQ_PORT_ONLY
        else CALL(0x800516f8u, 0x8008ba84u + 16u * g_ending[who]);
#endif
    }
    if (!g_match_mode) credits_roll();
    g_winning_side = 0;
}
