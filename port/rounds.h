/* A bout may have several rounds. In team and ladder modes, winning
 * a bout can also lead straight to a new opponent. */
#ifndef OTK_ROUNDS_H
#define OTK_ROUNDS_H
#include "selection.h"

struct bout_record { uint16_t result[2][3]; };
DATA(8008ab18, int32_t g_arena_track[9])
DATA(800ab32c, int32_t g_fights_played)
DATA(800ab33c, uint8_t g_pause_settings[3])
DATA(800ab688, int32_t g_quit_hold)
DATA(800bed58, uint8_t g_ladder_arenas[13])
DATA(800bef5a, uint8_t g_clock_option)
DATA(800bef5d, uint8_t g_reselect)
DATA(800ab348, int32_t g_winning_side)
DATA(800ab3ac, int32_t g_versus_pair[2])
DATA(800ab700, int32_t g_bout_over)
DATA(800ab830, int32_t g_series_over)
DATA(800ab87c, int32_t g_break_round)
DATA(800ab888, ref g_hud_names[2])
DATA(800ac29a, uint8_t g_round_goal)
DATA(800ac29e, int16_t g_time_setting)
DATA(800ac2a8, uint32_t g_announcements)
DATA(800ac2ac, int32_t g_elapsed_tenths)
DATA(800c3198, struct bout_record g_bouts[13])

/* 8005aeb8 */ void versus_record(int32_t winner); // winner: 1 to 3
/* 8005b1fc */ void bout_finish(void);
/* 8005b790 */ void round_judge(void);
/* 8005bbf8 */ void fight_start_button(void);
/* 8005bfe8 */ int32_t series_run(void);
/* 8006340c */ void screen_restore(void);
/* 8005c984 */ void wait_for_start(void);
/* 8005ca0c */ void advance_scene(void);

uint8_t *current_pick(int side);
#endif
