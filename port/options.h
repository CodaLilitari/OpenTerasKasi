/* Option pages and the buttons in the music and effect tests. */
#ifndef OTK_PORT_OPTIONS_H
#define OTK_PORT_OPTIONS_H
#include "port.h"

struct option_row {
    uint8_t limit, pad[3];
    ref label, value, action, choices;
};
struct option_page {
    ref title;
    int32_t rows;
    struct option_row row[16];
};
DATA(8008fe18, struct option_page g_options[16])
DATA(800ab3b4, int32_t g_freeze_menu)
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

/* 80061234 */ int32_t prompt_format(void);
/* 80061290 */ int32_t prompt_load(void);
/* 800612ec */ int32_t prompt_save(void);
/* 80061348 */ int32_t prompt_confirm(void);
/* 800613d8 */ int32_t prompt_full(void);
/* 800614b4 */ int32_t prompt_choice(void);
/* 800614d4 */ int32_t prompt_continue(void);
#endif
