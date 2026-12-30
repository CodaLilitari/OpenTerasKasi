/* Option pages and the buttons in the music and effect tests. */
#ifndef OTK_PORT_OPTIONS_H
#define OTK_PORT_OPTIONS_H
#include "port.h"

DATA(800ab330, int32_t g_menu_player)
DATA(800ab3b8, uint8_t g_test_music)       // 0 to 15
DATA(800ab3b9, uint8_t g_test_sound)       // 0 to 63
DATA(800ab3ba, uint8_t g_choice)
DATA(800ab3bc, int32_t g_test_channel)     // -1 to 11
DATA(800ab824, uint32_t g_menu_keys)

/* 8005ef78 */ int32_t options_sound(void);
/* 8005f140 */ int32_t options_sound_test(void);
/* 8005f19c */ int32_t options_stay(void);
/* 8005f1a4 */ int32_t options_more(void);
/* 8005f1dc */ int32_t test_track(void);
/* 8005f228 */ int32_t test_effect(void);
/* 8005f270 */ int32_t options_leave(void);
/* 8005f278 */ int32_t options_ask(void);
/* 800604d4 */ int32_t options_page(uint32_t page, int32_t nested);
#endif
