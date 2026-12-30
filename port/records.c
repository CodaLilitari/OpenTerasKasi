#include "records.h"
#include "display.h"
#include "library.h"
#include "options.h"
#include "screen.h"
#include "sound.h"
#include "texture.h"
#include "text.h"
#include "port_names.h"

int32_t compare_rank(const struct ranking *first, const struct ranking *second) {
    return (int32_t)((uint32_t)second->key - (uint32_t)first->key);
}

void record_survival(void) {
    int wins = g_difficulty - !g_winning_side;
    if (!wins) return;
    int i = 0;
    while (i < 10 && wins < g_scores[i].wins) ++i;
    /* After the first tie, only time decides the insertion point. */
    if (i < 10 && wins == g_scores[i].wins)
        while (i < 10 && g_scores[i].tenths < g_elapsed_tenths) ++i;
    if (i == 10) return;
    for (int j = 9; j > i; --j) g_scores[j] = g_scores[j - 1];
    struct survival_score *score = &g_scores[i];
    score->initials[0] = score->initials[1] = score->initials[2] = 'A';
    score->fighter = g_code_order[*current_pick(CURRENT_HUMAN) & 63];
    score->wins = wins;
    score->tenths = g_elapsed_tenths;
    g_new_rank = i + 1;
    g_initial = 0;
    g_winning_side |= g_new_rank;
}

void ranks_collect(void) {
    g_rank_count = g_pick_total = 0;
    for (int who = 0; who < 13; ++who) {
        if (who >= 8 && !(g_unlocked & (1 << (who - 8)))) continue;
        int used = (int16_t)g_records[who];
        int wins = (int16_t)g_versus[who][0];
        int played = wins + (int16_t)g_versus[who][1];
        int rate = played ? 1000 * wins / played : 0;
        /* Break ties in roster order. Session results remain in that order. */
        int n = g_rank_count++;
        g_result_rows[4 * n] = who;
        g_popularity[n].who = g_rates[n].who = who;
        g_popularity[n].key = used * 16 + 15 - who;
        g_rates[n].key = rate * 16 + 15 - who;
        g_pick_total += used;
    }
    bios_sort(ADDRESS_g_popularity, g_rank_count, sizeof(struct ranking), FUNCTION(compare_rank));
    bios_sort(ADDRESS_g_rates, g_rank_count, sizeof(struct ranking), FUNCTION(compare_rank));
}

static void heading(int automatic, int page, ref title) {
    if (!automatic) {
        draw_text(8192, 112, 8, 1, 466, 22, SMALL_TYPE, 0x800ab428u - 4 * page);
        draw_text(4096, 112, 8, 0, 466, 23, SMALL_TYPE, 0x800ab4b0u);
        draw_text(8192, 112, 8, 0, 478, 22, SMALL_TYPE, 0x800ab41cu);
    }
    draw_text(4096, 112, 3, 2, 256, 22, LARGE_TYPE, title);
}

static void counts(int side, int y, int light, int colour, const int totals[3]) {
    for (int k = 0; k < 3; ++k)
        draw_text(8192, light, colour, 1, 46 + 360 * side + 42 * k, y,
                  SMALL_TYPE, 0x800ab4b4u, totals[k]);
}

void show_results(int32_t automatic) {
    int totals[2][3] = {{0}};
    heading(automatic, 0, 0x8001b7e4u);
    draw_text(4096, 128, 8, 0, 20, 56, SMALL_TYPE, 0x8001b7f0u);
    draw_text(4096, 128, 8, 1, 490, 56, SMALL_TYPE, 0x8001b7f0u);
    int height = 150 / (g_rank_count + 1);
    for (int i = 0; i < g_rank_count; ++i) {
        int who = g_result_rows[4 * i], y = 70 + i * height;
        draw_text(8192, 128, 2, 2, 256, y, SMALL_TYPE, g_pick_names[who]);
        for (int side = 0; side < 2; ++side) {
            int active = who == g_versus_pair[side], line[3];
            for (int k = 0; k < 3; ++k) {
                line[k] = (int16_t)g_bouts[who].result[side][k];
                totals[side][k] += line[k];
            }
            counts(side, y, active ? 128 : 96, active ? 2 : 3, line);
        }
    }
    int y = 74 + g_rank_count * height;
    draw_text(8192, 112, 8, 2, 256, y, SMALL_TYPE, 0x800ab4b8u);
    counts(0, y, 128, 8, totals[0]);
    counts(1, y, 96, 8, totals[1]);
}

static void percent(int x, int y, int light, int colour, int count, int total) {
    if (!count || !total) {
        draw_text(8192, light, colour, 1, x, y, SMALL_TYPE, 0x800ab4c4u);
        draw_text(8192, light, colour, 0, x, y, SMALL_TYPE, 0x800ab42cu);
    } else {
        draw_text(8192, light, colour, 1, x, y, SMALL_TYPE, 0x800ab4c0u, count * 100 / total);
        draw_text(8192, light, colour, 0, x, y, SMALL_TYPE, 0x800ab4b4u, count * 1000 / total % 10);
    }
}

int32_t show_popularity(int32_t automatic) {
    heading(automatic, 1, 0x8001b800u);
    draw_text(8192, 128, 8, 0, 20, 56, SMALL_TYPE, 0x8001b80cu);
    for (int i = 0; i < g_rank_count; ++i) {
        int y = 70 + i * (150 / g_rank_count);
        int count = g_popularity[i].key >> 4;
        draw_text(8192, 112, 3, 1, 70, y, SMALL_TYPE, g_ranks[i]);
        draw_text(8192, 128, 2, 0, 84, y, SMALL_TYPE, g_pick_names[g_popularity[i].who]);
        percent(380, y, 128, 1, count, g_pick_total);
        draw_text(8192, 112, 3, 1, 486, y, SMALL_TYPE, 0x800ab4b4u, count);
    }
    return 0;
}

int32_t show_rates(int32_t automatic) {
    heading(automatic, 2, 0x8001b834u);
    draw_text(8192, 128, 8, 0, 10, 56, SMALL_TYPE, 0x8001b840u);
    draw_text(8192, 128, 8, 0, 380, 56, SMALL_TYPE, 0x8001b85cu);
    for (int i = 0; i < g_rank_count; ++i) {
        int y = 70 + i * (150 / g_rank_count);
        int who = g_rates[i].who;
        draw_text(8192, 112, 3, 1, 60, y, SMALL_TYPE, g_ranks[i]);
        draw_text(8192, 128, 2, 0, 66, y, SMALL_TYPE, g_pick_names[who]);
        percent(352, y, 112, 3, g_rates[i].key >> 4, 1000);
        draw_text(8192, 128, 1, 1, 432, y, SMALL_TYPE, 0x800ab4b4u, (int16_t)g_versus[who][0]);
        draw_text(8192, 112, 3, 1, 496, y, SMALL_TYPE, 0x800ab4b4u, (int16_t)g_versus[who][1]);
    }
    return 0;
}

int32_t show_survival(int32_t automatic) {
    heading(automatic, 3, 0x8001b868u);
    draw_text(8192, 128, 8, 0, 10, 56, SMALL_TYPE, 0x800ab4c8u);
    draw_text(8192, 128, 8, 0, 300, 56, SMALL_TYPE, 0x8001b874u);
    for (int i = 0; i < 10; ++i) {
        int y = 70 + i * 15, editing = g_new_rank == i + 1;
        int light = !g_new_rank || editing ? 112 : 32;
        const struct survival_score *score = &g_scores[i];
        int t = score->tenths, s = t / 10 % 60;
        if (!editing)
            draw_text(8192, light, 3, 4, 312, y, SMALL_TYPE, ADDRESS_g_scores + 8 * i);
        draw_text(8192, light, 3, 1, 60, y, SMALL_TYPE, g_ranks[i]);
        draw_text(8192, light + 16, 2, 0, 66, y, SMALL_TYPE,
                  g_pick_names[score->fighter < 14 ? score->fighter : 0]);
        draw_text(8192, light + 16, 1, 1, 414, y, SMALL_TYPE, 0x800ab4b4u, score->wins);
        draw_text(8192, light, 3, 1, 482, y, SMALL_TYPE, 0x8001b884u, t / 600, s / 10, s % 10);
        draw_text(8192, light, 3, 0, 482, y, SMALL_TYPE, 0x800ab4b4u, t % 10);
    }
    return 0;
}

static ref page_at(int id) {
    switch (id) {
    case 0: return FUNCTION(show_results);
    case 1: return FUNCTION(show_popularity);
    case 2: return FUNCTION(show_rates);
    case 3: return FUNCTION(show_survival);
    default: return 0;
    }
}

int auto_records(int page) {
    g_slide_stats = 0;
    g_text_edge = 640;
    g_text_direction = 0;
    g_text_sweep = 1;
    banner_set(7, 217, 0, 0);
    ref callback = page_at(page);
    return callback ? stats_view(callback, 1) : 0;
}

int32_t statistics(int32_t slide, ref unused, uint32_t a, uint32_t b) {
    (void)unused;
    banner_set(6, 217, a, b);
    g_slide_stats = slide;
    ranks_collect();
    g_text_sweep = 1;
    for (;;) {
        g_text_edge = 640;
        g_text_direction = 0;
        ref page = page_at(g_stats_page);
        if (!page) return 0;
        int next = stats_view(page, 0);
        if (next <= 0) return next;
        g_stats_page = (g_stats_page + (next == 2 ? 1 : 3)) % 4;
    }
}

static void edit_initials(void) {
    uint32_t keys = g_menu_keys;
    if (!keys) return;
    g_page_time = 10800;
    if (keys & 0xf0 ? ++g_initial >= 3 : (keys & 0x800) != 0) {
        sound_play(0, 23, 0, 0);
        g_stats_letters = g_new_rank = 0;
        return;
    }
    if (!(keys & 0xf0f0)) return;
    sound_play(0, 20, 0, 0);
    if (keys & 0xf0) return;
    if (keys & 0x8000) {
        if (g_initial > 0) --g_initial;
    } else if (keys & 0x2000) {
        if (g_initial < 2) ++g_initial;
    } else {
        uint8_t *ch = &g_scores[g_new_rank - 1].initials[g_initial];
        if (keys & 0x1000) *ch = *ch == 'Z' ? 'A' : *ch + 1;
        else if (keys & 0x4000) *ch = *ch == 'A' ? 'Z' : *ch - 1;
    }
}

static void show_initials(void) {
    int row = g_new_rank - 1;
    for (int k = 0; k < 3; ++k) {
        int light = g_initial == k ? 128 - g_pulse : 112;
        draw_text(8192, light, 3, 0, 312 + 2 * k * g_column_width, 70 + row * 15,
                  SMALL_TYPE, 0x800ab4d4u, g_scores[row].initials[k]);
    }
}

int32_t stats_view(ref callback, int32_t automatic) {
    int result = 0;
    g_column_width = 10;
    g_menu_keys = 0;
    g_old_letters = g_stats_letters;
    g_stats_letters = 0;
    g_page_time = automatic ? 3600 : 10800;
    fade_tone(48);
    while (--g_page_time >= 0 && !result) {
        frame_begin();
        g_text_sweep += 2;
        uint32_t keys = pad_read(0, 0, &g_previous_pad);
        g_menu_keys = (keys >> 16) | keys;
        draw_backdrop();
        if (g_text_edge > 0) g_text_edge -= 16;
        if (g_stats_letters) redraw_text(0, g_stats_letters);
        else CALL(callback, automatic);
        int letters = g_text_count;
        if (g_new_rank) show_initials();
        if (g_slide_stats && g_text_edge) {
            g_text_direction = 1;
            redraw_text(g_stats_letters, g_old_letters);
            g_text_direction = 0;
            g_old_letters = g_text_count;
        }
        int edge = g_text_edge;
        g_text_edge = 0;
        if (automatic) draw_text(4096, g_pulse, 8, 2, 256, 217, SMALL_TYPE, 0x8001b900u);
        else banner_tick();
        g_text_edge = edge;
        g_stats_letters = letters;
        if (!edge) {
            if (g_new_rank) edit_initials();
            else if (g_menu_keys & 0x8f0) result = -1;
            else if (g_menu_keys & 0xa000) {
                result = g_menu_keys & 0x2000 ? 2 : 1;
                break;
            }
        }
        DrawSync(0);
        frame_end();
    }
    if (g_new_rank) g_stats_letters = g_new_rank = g_initial = 0;
    g_slide_stats = 1;
    g_column_width = 10;
    return result;
}
