/* Versus and loading screens. The order in which the portraits are
 * allocated is also the order seen by roster packs. */
#include "announcement.h"
#include "archive.h"
#include "display.h"
#include "library.h"
#include "options.h"
#include "scene.h"
#include "sound.h"
#include "specials.h"
#include "stage.h"
#include "text.h"
#include "roster_api.h"
#include "port_names.h"
#include <string.h>

static ref head_icon(unsigned code) {
    unsigned index = g_code_order[code & 63] + (code & 16 ? 14 : 0);
    return sprite_icon((index & 1) << 8, 496 + (index >> 1),
                       640 + (index & 7) * 16, 384 + (index >> 3) * 32, 32, 32, 1);
}

static void small_icon(int slot, unsigned code, int x, int y, int defeated, int dim_cross) {
    ref icon = head_icon(code);
    g_match_icons[slot] = icon;
    quad_size(icon, 64, 32);
    quad_place(icon, x, y, 10);
    int light = defeated ? 56 : 128;
    quad_tint(icon, light, light, light);
    if (defeated) {
        ref cross = sprite_icon(256, 509, 688, 480, 32, 32, 1);
        g_match_icons[slot + 1] = cross;
        quad_size(cross, 64, 32);
        quad_place(cross, x, y, 9);
        if (dim_cross) quad_tint(cross, 96, 96, 96);
    }
}

static void clear_icons(void) {
    for (int i = 0; i < 26; ++i) {
        if (g_match_icons[i]) quad_discard(g_match_icons[i]);
        g_match_icons[i] = 0;
    }
}

static void portraits(void) {
    memset(g_match_icons, 0, sizeof g_match_icons);
    frame_setup(512, 240, 256, 1);
    for (int i = 0; i < 2; ++i) g_match_icons[i] = head_icon(*current_pick(i));
    for (int i = 0; i < 2; ++i) quad_size(g_match_icons[i], 64, 32);
    for (int i = 0; i < 2; ++i) quad_tint(g_match_icons[i], 128, 128, 128);
    if ((g_match_mode == 0 || g_match_mode == 2) && g_human_count == 1) {
        for (int i = 0; i < g_difficulty - 1 && i < 12; ++i) {
            int x = g_difficulty < 10 ? 256 - 32 * (g_difficulty - 1) : 0;
            int y = g_difficulty < 10 ? 180 : 172;
            if (i >= 8) {
                x = 32 - 32 * g_difficulty;
                y += 32;
            }
            small_icon(2 + 2 * i, g_ladder[!CURRENT_HUMAN][i], x + 64 * i, y, 1, 1);
        }
    } else if (g_match_mode == 3 || g_match_mode == 8) {
        int seen[2] = {0}, slot = 2;
        for (int member = 0; member < 4; ++member) {
            for (int side = 0; side < 2; ++side) {
                const struct contender *p = &g_contenders[side];
                if (p->team[member] == 255 || member == p->picked) continue;
                int x = side ? 276 + 64 * seen[side] : 172 - 64 * seen[side];
                int defeated = member < p->picked;
                small_icon(slot, p->team[member], x, 180, defeated, 1);
                slot += 1 + defeated;
                ++seen[side];
            }
        }
    }
}

static ref fighter_label(int side) {
    unsigned order = g_code_order[*current_pick(side) & 63];
    return order < 14 ? g_pick_names[order] : 0;
}

static void show_pair(int distance, int depth) {
    draw_text(4096, 128, 2, 2, 256 + distance, 44, LARGE_TYPE, fighter_label(0));
    draw_text(4096, 128 - distance / 6, 3, 2, 256, 84, LARGE_TYPE, 0x800ab4e8);
    draw_text(4096, 128, 2, 2, 256 - distance, 124, LARGE_TYPE, fighter_label(1));
    quad_place(g_match_icons[0], 128, 84 - distance / 5, depth);
    quad_place(g_match_icons[1], 320, 84 + distance / 5, depth);
}

static void loading(void) {
    draw_text(8192, 128, 3, 2, 256, 160, SMALL_TYPE, 0x8001bac8);
}

static void draw_icons(void) {
    effects_tick();
    quads_tick();
    frame_end();
}

static int name_sound(int side) {
    return sound_play(0, 52 + g_speaker_code[*current_pick(side) & 63], 0, 0);
}

void versus_show(void) {
#ifndef SPY_REPLAY
    motk_vs_begin();
#endif
    int rest = g_read_pending ? 2 : 122;
    int step = 0, channel = -1, distance = 768;
    portraits();
    g_text_sweep = 1;
    while ((g_read_pending && CdReadSync(1, NULL)) || step < 3 || rest || distance) {
        frame_begin();
        if (distance) distance -= 16;
        else if (rest) --rest;
        g_text_sweep += 4;
        if (!step) {
            step = 1;
            channel = name_sound(0);
        } else if (channel < 0 || !sound_playing(channel)) {
            if (step == 1) {
                channel = sound_play(0, 48, 0, 0);
                step = 2;
            } else if (step == 2) {
                step = 3;
                name_sound(1);
            }
        }
        show_pair(distance, 8);
        if (!g_read_pending || !CdReadSync(1, NULL)) loading();
        draw_icons();
    }
    g_read_pending = 0;
#ifndef SPY_REPLAY
    motk_vs_end();
#endif
}

void versus_wait(void) {
#ifndef SPY_REPLAY
    motk_vs_wait(1);
#endif
    int phase = g_text_sweep, start = phase;
    while (g_read_pending) {
        int left = CdReadSync(1, NULL);
        if (!left) break;
        frame_begin();
        g_text_sweep = start;
        show_pair(0, 10);
        phase += 4;
        g_text_sweep = phase;
        loading();
        draw_text(8192, 128, 3, 1, 332, 160, SMALL_TYPE, 0x800ab4b4, left / 30);
        draw_icons();
    }
    clear_icons();
    g_text_sweep = 0;
    g_read_pending = 0;
#ifndef SPY_REPLAY
    motk_vs_wait(0);
#endif
}

void team_results(void) {
    memset(g_match_icons, 0, sizeof g_match_icons);
    frame_setup(512, 240, 256, 1);
    /* The line packets are still in use while frame_end consumes the
     * ordering table. Keep them in the game's two buffers until then. */
    struct port_room room = port_room_begin();
    uint8_t (*lines)[8][16] = port_room_for(&room, 0x178);
    int bouts = g_difficulty;
    limit_value(&bouts, 0, 8);
    for (int i = 0; i < 8; ++i) {
        for (int b = 0; b < 2; ++b) {
            uint8_t *line = lines[b][i];
            SetLineF2(line);
            line[4] = 48;
            line[5] = 80;
            line[6] = 128;
            if (i < bouts) {
                int16_t *ends = (int16_t *)(line + 8);
                for (int side = 0; side < 2; ++side) {
                    ends[2 * side] = side ? 348 : 164;
                    ends[2 * side + 1] = 76 + 40 * g_ladder[side][i];
                }
            }
        }
    }
    int slot = 0;
    for (int i = 0; i < 4; ++i) {
        if (g_contenders[0].team[i] == 255 && g_contenders[1].team[i] == 255) break;
        for (int side = 0; side < 2; ++side) {
            struct contender *p = &g_contenders[side];
            if (p->team[i] == 255) continue;
            int defeated = i < p->picked;
            small_icon(slot, p->team[i], side ? 348 : 100, 60 + 40 * i, defeated, 0);
            slot += !side || defeated ? 2 : 1;
        }
    }
    g_text_sweep = 1;
    for (int n = 0; n < 7200; ++n) {
        frame_begin();
        stars_queue(star_field(g_star_points, g_star_packets[g_buffer], 3795));
        uint32_t keys = pad_read(0, 0, &g_previous_pad);
        g_menu_keys = keys | (keys >> 16);
        g_text_sweep += 4;
        draw_text(4096, 128, 2, 2, 256, 24, LARGE_TYPE, 0x8001baa4u);
        draw_text(4096, g_pulse, 8, 2, 256, 217, SMALL_TYPE, 0x8001bab4u);
        for (int i = 0; i < bouts; ++i)
            AddPrim(AT(uint32_t, g_order + 4), ADDRESS(lines[g_buffer][i]));
        effects_tick();
        quads_tick();
        frame_end();
        if (g_menu_keys & 0x850) break;
    }
    clear_icons();
    port_room_end(&room);
}
