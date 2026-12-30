/* US Red Book player. The data track is track 1. The last entry the game
 * consults is the lead-out immediately following the final music track. */
#ifndef OTK_PORT_MUSIC_H
#define OTK_PORT_MUSIC_H
#include "port.h"
struct position { uint8_t msf[3], track; };

DATA(80019688, int32_t g_music_levels[9])
DATA(800196ac, char g_repeat_error[20])
DATA(800ab1a8, int32_t g_music_paused)
DATA(800ab1ac, int32_t g_track)
DATA(800ab1b0, int32_t g_music_on)
DATA(800ab1b4, int32_t g_track_report)
DATA(800ab5a0, int32_t g_track_begin)
DATA(800ab5a4, int32_t g_track_end)
DATA(800ab748, int32_t g_track_offset)
DATA(800ab754, ref g_old_data_callback)
DATA(800abb50, struct position g_toc[20])
DATA(800bef5c, uint8_t g_music_enabled)         // 0 to 1
DATA(800bef61, uint8_t g_music_volume)          // 0 to 8

/* 8004223c */ void cd_silence(void);
/* 8004226c */ void music_startup(void);
/* 800422e8 */ void music_shutdown(void);
/* 800423ac */ void music_volume(int32_t fade);   // fade: -1 to 256
/* 80042490 */ void music_play(int32_t track);   // track: 0 to 16
/* 800425e0 */ void music_stop(void);
/* 80042630 */ void music_pause(void);
/* 80042670 */ void music_resume(void);
/* 800426b8 */ int32_t music_repeat(uint8_t event, const uint8_t report[8]);
#endif
