/* Routes between the title, character selection, combat and the screens
 * that follow a match. The return value of series_run selects a route. */
#include "menu.h"
#include "angles.h"
#include "announcement.h"
#include "archive.h"
#include "display.h"
#include "geometry.h"
#include "library.h"
#include "load.h"
#include "music.h"
#include "options.h"
#include "props.h"
#include "records.h"
#include "screen.h"
#include "sound.h"
#include "stage.h"
#include "storage.h"
#include "timers.h"
#include "port_names.h"
#include <string.h>

enum {
    SEEN_TITLE = 1, PLAY_AGAIN = 2, FIRST_START = 8,
    RESUME = 16, SKIP_RESULTS = 32, PICK_MODE = 64
};

static ref reward(int bit, ref notice, ref repeat) {
    ref message = g_unlocked & bit ? repeat : notice;
    g_unlocked |= bit;
    return message;
}

static ref arcade_reward(void) {
    ref finish = 0x8001a778u;
    int eligible = g_cpu_level && !g_reselect;
    switch (g_character_codes[*current_pick(CURRENT_HUMAN) & 63] & 15) {
    case 0: if (eligible) return reward(8, 0x8001a7a8u, finish); break;
    case 1: case 3: case 5: case 7: case 11: case 12:
        return 0x8001a7d8u;
    case 2:
        if (eligible && !g_choose_arena) {
            g_choose_arena = 1;
            g_arena = 0;
            return 0x8001a7c0u;
        }
        break;
    case 6: if (eligible) return reward(1, 0x8001a760u, finish); break;
    case 8: if (eligible && g_cpu_level == 2) return reward(2, 0x8001a790u, finish); break;
    case 9: return 0x8001a7f0u;
    }
    return finish;
}

static ref result_title(void) {
    if (g_match_mode == 7 || g_continuing) return 0;
    if (g_joining) return 0x8001a6e4u;
    if (g_fight_flags & 2) return 0x8001a6f4u;
    if (!g_winning_side) return g_match_mode == 1 ? 0 : 0x8001a808u;
    switch (g_match_mode) {
    case 0: return arcade_reward();
    case 2:
        if (g_new_rank == 1) return reward(4, 0x8001a73cu, 0x8001a750u);
        return g_new_rank ? 0x8001a750u : 0x8001a730u;
    case 3: return g_winning_side == 1 ? 0x8001a704u : 0x8001a710u;
    case 8: return reward(16, 0x8001a71cu, 0x8001a730u);
    default: return 0;
    }
}

static void results(uint32_t route) {
    ref message = 0;
    if (!(route & FIRST_START)) {
        message = result_title();
        sound_play(0, 25, 0, 0);
    }
    grid_transition(0, message);
    if (!(route & (FIRST_START | SKIP_RESULTS))) {
        switch (g_match_mode) {
        case 1: ranks_collect(); auto_records(0); break;
        case 2: auto_records(3); break;
        case 3: case 8: team_results(); break;
        }
        if (g_winning_side) arcade_ending();
    }
    DrawSync(0);
    if (!(route & FIRST_START) && g_match_mode != 4 && g_match_mode != 7 &&
        !g_continuing && g_auto_save) save_if_enabled();
}

static int title(uint32_t route) {
#ifdef PSYQ_PORT_ONLY
    (void)route;
#else
    if (!(route & SEEN_TITLE)) CALL(0x800516f8u, 0x8008ba94u);
#endif
    new_screen(1, 480, 96, 0x80010704u);
    frame_setup(512, 240, 512, 1);
    if (g_no_space) {
        g_no_space = 0;
        g_freeze_menu = 1;
        fade_tone(48);
        options_page(28, 0);
        g_freeze_menu = 0;
    }
    while (!title_wait()) {
        ranks_collect();
        int pressed = auto_records(g_stats_page);
        if (++g_stats_page >= 4) g_stats_page = 0;
        if (!pressed) {
            demo_choose();
            return 1;
        }
    }
    return 0;
}

static int select_arcade(int flags) {
    for (int i = 0; i < 2; ++i)
        g_saved_pick[i] = g_character_codes[*current_pick(i) & 63];
    int join = g_joining;
    int rematch = join || g_continuing;
    if (join) flags = 3;
    if (rematch) flags |= 0x400;
    int result = selection_run(flags, 0, 0, 0);
    if (rematch && !g_joining && (!join || (g_selection_flags & 0x400))) ladder_restore();
    return result;
}

static void reset_mode(void) {
    g_final_choice = -1;
    g_joining = g_continuing = g_winning_side = g_difficulty = 0;
    g_last_opponent = g_extra_opponent = 0;
}

static int start_mode(void) {
    unsigned flags = g_human | ((3u - g_human) << 2);
    switch (g_match_mode) {
    case 0: return select_arcade(flags);
    case 1: return selection_run(3, 0, 0, 0);
    case 2: {
        int result = selection_run(g_human, 0, 0, 0);
        g_extra_opponent = 9;
        return result;
    }
    case 3: return selection_run(flags | 0x40, 0, 0, 0);
    case 4: return selection_run(g_human | 0x80, 0, 0, 0);
    case 8: return selection_run(0x243, 0, 0, 0);
    default: return 0;
    }
}

void front_end(uint32_t route) {
    uint32_t frame = VSync(-1);
    bios_seed((frame << (frame & 7)) ^ (frame * frame));
    g_fight_flags &= ~0x80u;
    results(route);
    for (;;) {
        int demo = !(route & (PLAY_AGAIN | RESUME | PICK_MODE)) && title(route);
        music_play(1);
        g_menu_timeout = 3600;
        route = (route & ~PICK_MODE) | SEEN_TITLE;
        if (demo) return;
        while (g_menu_timeout) {
            if (!(route & RESUME)) {
                reset_mode();
                if (route & PLAY_AGAIN) route &= ~PLAY_AGAIN;
                else {
                    int mode = choose_mode();
                    if (mode < 0) {
                        g_match_mode = ~mode;
                        break;
                    }
                    g_match_mode = mode;
                    choices_reset(2);
                }
                memset(g_ladder, 0, sizeof g_ladder);
                memset(g_ladder_arenas, 0, sizeof g_ladder_arenas);
            }
            route &= ~RESUME;
            if (g_match_mode == 5) {
                if (!statistics(0, 0, 0, 0)) break;
            } else if (g_match_mode == 6) {
                if (!options_page(0, 1)) break;
            } else if (start_mode()) return;
        }
    }
}

/* The mixed comparison build has the disc movie player. Standalone
 * play begins at the title and keeps the results and credit roll. */
void game_main(void) {
    runtime_start();
    g_track_offset = 1;
    g_boot_state = 0;
    g_first_sector = 23;
    ResetCallback();
    PadInit(0);
    InitPAD(ADDRESS_g_pad_data, 34, ADDRESS_g_pad_data + 34, 34);
    StartPAD();
    critical_enter();
    ResetGraph(0);
    SetGraphDebug(0);
    InitGeom();
    audio_start();
    CdInit();
    critical_leave();
    music_startup();
    archive_open(g_first_sector);
    sound_init();
    cards_start();
    options_startup();
    timer_start();
    angle_operators();
    plane_init();
    prepare_screen();
    scene_reset();
    pool_open(0x80131800u, 126, 0);
    pool_open(0x800f0000u, 126, 1);
    pool_open(0x800d1800u, 122, 2);
    pool_open(0x80113800u, 120, 3);
    front_load();
#ifndef PSYQ_PORT_ONLY
    CALL(0x800516f8u, 0x8008ba84u);
#endif
    uint32_t route = FIRST_START;
    for (;;) {
        front_end(route);
        route = series_run();
    }
}
