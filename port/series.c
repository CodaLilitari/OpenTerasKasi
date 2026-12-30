#include "announcement.h"
#include "body.h"
#include "display.h"
#include "library.h"
#include "load.h"
#include "movie.h"
#include "music.h"
#include "options.h"
#include "reactions.h"
#include "records.h"
#include "scene.h"
#include "screen.h"
#include "sound.h"
#include "stage.h"
#include "timers.h"
#include "port_names.h"
#include <string.h>

void screen_restore(void) {
    struct psyq_rect saved = {512, 240, 128, 240};
    DrawSync(0);
    MoveImage(&saved, 640, 0);
    DrawSync(0);
}

static void pause_menu(void) {
    g_menu_player = (g_fight_flags >> 12) & 3;
    g_fight_flags &= ~0x3000u;
    sound_stop_all();
    sound_play(0, 23, 0, 0);
    g_pause_settings[0] = (g_fight_flags >> 14) & 1;
    g_pause_settings[1] = (g_fight_flags >> 15) & 1;
    g_pause_settings[2] = g_fight_flags & 1;
    music_pause();
    screen_copy();
    new_screen(1, 512, 240, 0);
    stretch_left();
    fade_tone(64);
    if (options_page(8, 1) < 0) g_fight_flags |= 2;
    screen_restore();
    g_fight_flags &= ~0x3000u;
    for (int side = 0; side < 2; ++side) {
        ref controller = fighter_controller(side);
        if (controller) AT(int32_t, controller)[3] = -1;
    }
    if (!(g_fight_flags & 2)) music_resume();
    g_fight_flags &= ~0xc001u;
    if (g_pause_settings[0]) g_fight_flags |= 0x4000;
    if (g_pause_settings[1]) g_fight_flags |= 0x8000;
    if (g_pause_settings[2]) g_fight_flags |= 1;
    g_menu_player = 0;
    sound_play(0, 23, 0, 0);
    g_fight_flags &= ~0x60000u;
}

/* At the end of an arcade fight START means continue. During it, the
 * other controller can ask to join. Two simultaneous pauses alternate
 * priority with the display buffer. */
void fight_start_button(void) {
    if (!(g_fight_flags & 0x60000)) {
        unsigned pressed = (g_fight_flags >> 12) & 3;
        if (g_match_mode == 7) {
            g_fight_flags |= 2;
            return;
        }
        if (g_countdown) {
            if (pressed & g_human) {
                g_break_round = g_continuing = 1;
                if (!g_reselect) g_series_over = 0;
                sound_play(0, 23, 0, 0);
                return;
            }
        } else if (!(g_fight_flags & 0x80) && !g_match_mode && g_human_count == 1 && (pressed & (g_human ^ 3))) {
            g_joining = g_series_over = g_break_round = g_bout_over = 1;
            g_winning_side = 0;
            sound_play(0, 23, 0, 0);
            return;
        }
    }
    if (((g_fight_flags & 0x10100) || g_break_round) && !g_countdown) {
        g_fight_flags &= ~0x63000u;
        return;
    }
    g_fight_flags |= (g_fight_flags >> 5) & 0x3000;
    if (g_human_count == 1) g_fight_flags &= ~((g_human ^ 3u) << 12);
    if ((g_fight_flags & 0x3000) == 0x3000) g_fight_flags &= ~(0x1000u << g_buffer);
    if (g_fight_flags & 0x3000) pause_menu();
}

static void start_series(void) {
    g_speech_channel = -1;
    g_joining = 0;
    switch (g_match_mode) {
    case 0: case 1:
        g_round_goal = g_first_option + 1;
        g_time_setting = g_clock_option;
        break;
    case 2:
        g_round_goal = g_time_setting = 1;
        g_elapsed_tenths = 0;
        g_contenders[0].health = g_contenders[1].health = 4096;
        break;
    case 3: case 8:
        g_elapsed_tenths = 0;
        g_round_goal = 1;
        g_time_setting = g_clock_option;
        break;
    case 4:
        g_round_goal = 1;
        g_time_setting = 0;
        break;
    case 7: g_time_setting = 3; break;
    }
    g_contenders[0].picked = g_contenders[1].picked = 0;
    g_series_over = 0;
    g_fight_flags &= 0xfffff671;
}

static void next_pair(void) {
    if (g_continuing && !g_reselect) {
        scene_visibility(1);
        versus_show();
        versus_wait();
        return;
    }
    scene_reset();
    ++g_fights_played;
    for (int side = 0; side < 2; ++side) {
        uint8_t *pick = current_pick(side);
        if ((*pick & 15) == 9) {
            int choice = choose_random(side);
            if ((unsigned)choice < 32) *pick = g_choices[choice];
        }
    }
    if (g_match_mode != 1 && g_match_mode != 7 && g_match_mode != 4) {
        if ((unsigned)g_difficulty < 13) {
            g_ladder[0][g_difficulty] = *current_pick(0);
            g_ladder[1][g_difficulty] = *current_pick(1);
            g_ladder_arenas[g_difficulty] = g_arena;
        }
        ++g_difficulty;
    }
    match_load(*current_pick(0), *current_pick(1), g_arena);
    for (int side = 0; side < 2; ++side) {
        unsigned code = *current_pick(side);
        g_hud_names[side] = code < 64 && g_code_order[code] < 14 ? g_pick_names[g_code_order[code]] : 0;
    }
}

static void start_bout(void) {
    next_pair();
    scene_visibility(g_match_mode == 7);
    frame_setup(512, 240, 512, 1);
    for (int side = 0; side < 2; ++side) {
        struct contender *p = &g_contenders[side];
        memset(p->team + 4, 0, 4);
        p->rounds = 0;
        p->power = 0;
    }
    g_match_result = 0;
    g_bout_over = g_countdown = 0;
    music_play(g_arena_track[g_arena] + 2);
    g_continuing = 0;
}

/* Survivor gets a quarter bar. A new team member starts at full life. */
static void refill(void) {
    int side = -1;
    switch (g_match_mode) {
    case 2: side = CURRENT_HUMAN; break;
    case 3: case 8:
        if (g_difficulty >= 2 && g_difficulty <= 14) {
            int first = g_contenders[0].picked == g_ladder[0][g_difficulty - 2];
            int second = g_contenders[1].picked == g_ladder[1][g_difficulty - 2];
            if (first != second) side = second;
        }
        break;
    case 0: case 1: case 4: case 7: break;
    default: return;
    }
    for (int i = 0; i < 2; ++i) {
        struct contender *p = &g_contenders[i];
        p->health = i == side && p->health < 3072 ? p->health + 1024 : 4096;
    }
}

static void start_round(void) {
    refill();
    g_fight_flags &= 0x180000;
    g_announcements = g_match_mode == 4 ? 13 : 0x0b02;
    round_clock(g_time_setting);
    g_contenders[0].bonus = g_contenders[1].bonus = 0;
    body_start(0);
    body_start(1);
    fighters_start();
    g_fight_flags |= 0x100;
    g_break_round = 0;
    g_sync_mode = 2;
    g_quit_hold = 0;
}

static void play_frame(void) {
    advance_scene();
    if (g_human_count != 2) {
        uint32_t other = g_human ^ 3u;
        g_fight_flags &= ~((other << 21) | (other << 17));
    }
    if (g_fight_flags & 0x60000) {
        if (g_match_mode != 7) fight_start_button();
        g_fight_flags &= ~0x60000u;
    }
    if (g_fight_flags & 0x3000) {
        if (!((g_fight_flags >> 9) & g_fight_flags & 0x3000)) {
            g_quit_hold = 0;
            fight_start_button();
        } else if (++g_quit_hold >= 91) g_fight_flags |= 2;
        g_fight_flags &= ~0x3000u;
    } else g_quit_hold = 0;
    g_fight_flags &= ~0x600000u;
    if (g_fight_flags & 2) {
        g_series_over = g_bout_over = g_break_round = 1;
        sound_play(0, 23, 0, 0);
    }
    if (!(g_fight_flags & 0x80)) round_judge();
    if (g_match_mode == 7) {
        ref pad = fighter_controller(0);
        if (pad && AT(uint32_t, pad)[6]) g_fight_flags |= 2;
    }
}

int32_t series_run(void) {
    start_series();
    do {
        start_bout();
        while (!g_bout_over) {
            start_round();
            do play_frame(); while (!g_break_round);
            g_sync_mode = 0;
            ++g_match_result;
        }
        g_auto_block = g_regeneration = 0;
        g_fight_flags &= ~0x180000u;
        music_stop();
        if (!g_joining && !g_continuing) g_arena = choose_random(2);
    } while (!g_series_over);
    int quit = g_fight_flags & 2;
    switch (g_match_mode) {
    case 0: return quit ? 64 : g_continuing || g_joining ? 16 : 1;
    case 1: return quit ? 96 : 2;
    case 2:
        if (!quit) record_survival();
        return quit ? 96 : 1;
    case 3: case 8: return quit ? 96 : 1;
    case 4: return 64;
    case 7: return quit ? 64 : 0;
    default: return 1;
    }
}
