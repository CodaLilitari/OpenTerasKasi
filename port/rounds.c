#include "rounds.h"
#include "scene.h"
#include "stage.h"
#include "display.h"
#include "sound.h"
#include "timers.h"
#include "port_names.h"

uint8_t *current_pick(int side) {
    struct contender *p = &g_contenders[side];
    return &p->team[p->picked & 7];
}

static int standing(int side) {
    uint8_t code = *current_pick(side);
    return code < 64 ? g_code_order[code] : 255;
}

void versus_record(int32_t winner) {
    if (g_human_count != 2) return;
    for (int side = 0; side < 2; ++side) {
        int who = standing(side);
        if (who >= 13) continue;
        int outcome = winner == 3 ? 1 : (winner == 1) == (side == 0) ? 0 : 2;
        ++g_bouts[who].result[side][outcome];
        if (outcome != 1) ++g_versus[who][outcome == 2];
    }
}

/* A human challenger interrupted an arcade ladder. Resume the held
 * position, or start the challenger's new ladder with the former
 * player as the computer opponent. */
static void arcade_challenge(int winner) {
    if (winner == 3) winner = g_human;
    if (winner == g_human) {
        if (g_difficulty > 0) --g_difficulty;
        ladder_restore();
        if (*current_pick(0) != *current_pick(1)) return;
        *current_pick(CURRENT_HUMAN) ^= 16;
    } else {
        int side = CURRENT_HUMAN;
        g_contenders[side].cpu = g_cpu_level + 1;
        g_final_choice = -1;
        g_difficulty = g_last_opponent = 0;
        g_selection_flags = 0;
        choices_reset(side);
        choices_reset(2);
        *current_pick(side) = 9;
        g_human_count = 1;
        g_human ^= 3;
    }
    hold_opponent();
}

static void ladder_won(int side) {
    if (g_last_opponent) {
        g_series_over = g_winning_side = 1;
    } else {
        int other = !side;
        int next = choose_random(other);
        if ((unsigned)next < 32) *current_pick(other) = g_choices[next];
    }
}

static int next_member(int side) {
    unsigned slot = ++g_contenders[side].picked;
    return slot < 4 && g_contenders[side].team[slot] != 255;
}

static void team_result(int winner) {
    if (g_difficulty > 0 && g_difficulty <= 13)
        for (int side = 0; side < 2; ++side)
            g_ladder[side][g_difficulty - 1] = g_contenders[side].picked;
    if (!winner) return;
    if (winner == 3) {
        int left = next_member(0);
        int right = next_member(1);
        if (left && right) return;
    } else {
        if (next_member(2 - winner)) return;
        if (g_human_count == 2 || winner == g_human) g_winning_side = winner;
    }
    g_series_over = 1;
    g_announcements |= 0x000f0000;
}

void bout_finish(void) {
    int winner = (g_contenders[0].rounds == g_round_goal) | ((g_contenders[1].rounds == g_round_goal) << 1);
    versus_record(winner);
    switch (g_match_mode) {
    case 0: /* Arcade */
        if (!winner) break;
        if (g_human_count != 1) arcade_challenge(winner);
        else if (winner == g_human) ladder_won(CURRENT_HUMAN);
        else {
            g_series_over = 1;
            g_announcements |= 0x0f0c0000;
        }
        break;
    case 1: /* Versus */
        g_versus_pair[0] = standing(0);
        g_versus_pair[1] = standing(1);
        g_series_over = 1;
        break;
    case 2: /* Time attack */
        if (winner == g_human) {
            g_elapsed_tenths += 300 - round_centiseconds() / 10;
            ladder_won(CURRENT_HUMAN);
        } else {
            g_series_over = 1;
            g_announcements |= 0xf0000;
        }
        break;
    case 3: case 8:
        team_result(winner);
        break;
    }
    g_bout_over = 1;
}

/* Four slots after the team's character codes contain the marks
 * displayed for individual round wins. */
static void point_for(int side, uint8_t mark) {
    struct contender *p = &g_contenders[side];
    if (p->rounds < 4) p->team[4 + p->rounds] = mark;
    ++p->rounds;
}

void round_judge(void) {
    if (g_fight_flags & 0x100) return;
    int winner;
    uint8_t mark;
    if (round_tick()) {
        g_announcements = 5;
        int left = g_contenders[0].health, right = g_contenders[1].health;
        winner = left == right ? 3 : left > right ? 1 : 2;
        mark = 127;
    } else if (g_fight_flags & 0xc) {
        winner = (g_fight_flags & 0xc) == 12 ? 3 : g_fight_flags & 4 ? 2 : 1;
        g_announcements = winner == 3 ? 14 : 3;
        mark = 129;
    } else if (g_fight_flags & 0x60) {
        winner = (g_fight_flags & 0x60) == 0x60 ? 3 : g_fight_flags & 0x40 ? 1 : 2;
        int perfect = winner != 3 && g_contenders[winner - 1].health == 4096;
        g_announcements = winner == 3 ? 1 : perfect ? 16 : 4;
        mark = perfect ? 124 : 123;
    } else return;

    if (winner & 1) point_for(0, winner == 3 ? 128 : mark);
    if (winner & 2) point_for(1, winner == 3 ? 128 : mark);
    g_fight_flags |= 0x80;
    if (g_match_mode == 7) {
        g_series_over = g_bout_over = g_break_round = 1;
    } else if (g_match_mode == 4) {
        for (int side = 0; side < 2; ++side)
            g_contenders[side].rounds = g_contenders[side].team[4] = 0;
    } else {
        unsigned result = winner == 3 ? 6 : g_human_count == 2 ? 6 + winner : winner == g_human ? 9 : 10;
        g_announcements |= 0x8000 | result << 8;
        if (g_contenders[0].rounds == g_round_goal || g_contenders[1].rounds == g_round_goal)
            bout_finish();
    }
}

void wait_for_start(void) {
    uint32_t pad;
    do {
        pad = pad_read(0, 0xa7ffa7ff, &g_previous_pad);
        frame_begin();
        frame_end();
    } while (!(pad & 0x08000800));
}

void advance_scene(void) {
    scene_frame();
    camera_follow();
}
