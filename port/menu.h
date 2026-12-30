/* Title, mode picker and transitions between game screens. */
#ifndef OTK_PORT_MENU_H
#define OTK_PORT_MENU_H
#include "port.h"

DATA(8008fa80, ref g_credits[161])
DATA(8008fd04, int32_t g_ending[11])
DATA(800ab800, int32_t g_first_sector)
DATA(800ab81c, int32_t g_boot_state)
DATA(800ab4d0, int32_t g_grid_mode)
DATA(800ab3a8, int32_t g_prior_mode)

/* 80050870 */ void game_main(void);
/* 80059228 */ void front_end(uint32_t route);
/* 8005f4b8 */ void grid_transition(int32_t into_fight, ref message);
/* 80061a18 */ uint32_t title_wait(void);
/* 80061bd8 */ int32_t choose_mode(void);
/* 80063530 */ void credits_roll(void);
/* 800637ac */ void extra_ending(uint32_t code);
/* 800639e4 */ void arcade_ending(void);
#endif
