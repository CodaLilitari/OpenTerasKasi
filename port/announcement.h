/* The messages are queued in a 32-bit word with the current one at
 * the bottom. Bit 7 of a byte arranges a pause before the next. */
#ifndef OTK_ANNOUNCEMENT_H
#define OTK_ANNOUNCEMENT_H
#include "rounds.h"
DATA(8001a0c8, uint8_t g_speaker_code[64])
DATA(800ac3a8, ref g_match_icons[26])
DATA(800ab334, int32_t g_countdown)
DATA(800ab7b4, int32_t g_speech_channel)
DATA(800ab83c, int32_t g_banner_time)
DATA(800ab844, uint32_t g_last_banner)
DATA(800ab860, int32_t g_last_number)

/* 80059fac */ void fight_message(void);
/* 80062088 */ void team_results(void);
/* 800627a0 */ void versus_show(void);
/* 80063148 */ void versus_wait(void);
#endif
