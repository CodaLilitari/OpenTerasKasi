/* OpenTerasKasi: optional enhanced fighter roster runtime (OTK-ROSTER v1).
 *
 * Activated strictly by `--option roster=<dir>` (via psx_game_option("roster")).
 * When unset or empty, all wrappers pass directly through to the original guest
 * functions with zero RAM/VRAM/cycle changes so retail behavior and pinned runs
 * stay 100% bit-identical.
 */
#ifndef MOTK_ROSTER_H
#define MOTK_ROSTER_H

#include "runtime.h"
#include "../port/roster_api.h"

void motk_roster_init(psx_cpu *c);
int  motk_roster_active(void);
int  motk_roster_fights(unsigned side);      /* does somebody of the roster stand there in this match, or did in the last one? */
uint32_t motk_roster_blade(unsigned side);   /* the color of a fighter's lightsaber, 0xBBGGRR */
int      motk_roster_is_name(uint32_t text); /* is this one of the game's texts with a fighter's name? */

/* Call-outs from existing wrappers in src/picture.c (zero duplicate JSON keys). */
void motk_roster_before_print(psx_cpu *c);   /* 0x8004fd14: motk_print */
void motk_roster_after_trail(uint32_t it);   /* 0x80020738: motk_trail */

/* Direct wrappers registered in config/slus_00562.json. */
void motk_roster_load_front_spr(psx_cpu *c, psx_func original, uint32_t pc); /* 0x80053140 */
void motk_roster_char_select(psx_cpu *c, psx_func original, uint32_t pc);    /* 0x80056764 */
void motk_roster_char_input(psx_cpu *c, psx_func original, uint32_t pc);     /* 0x80057f9c */
void motk_roster_vram_queue(psx_cpu *c, psx_func original, uint32_t pc);     /* 0x800558f8 */
void motk_roster_confirm_pick(psx_cpu *c, psx_func original, uint32_t pc);   /* 0x80057814 */
void motk_roster_cancel_pick(psx_cpu *c, psx_func original, uint32_t pc);    /* 0x80057568 */
void motk_roster_back_out(psx_cpu *c, psx_func original, uint32_t pc);       /* 0x80057180 */
void motk_roster_char_text(psx_cpu *c, psx_func original, uint32_t pc);      /* 0x80058b54 */
void motk_roster_load_arena(psx_cpu *c, psx_func original, uint32_t pc);     /* 0x80053d7c */
void motk_roster_load_match(psx_cpu *c, psx_func original, uint32_t pc);     /* 0x80053e78 */
void motk_roster_upload_wsf(psx_cpu *c, psx_func original, uint32_t pc);     /* 0x80051fd4 */
void motk_roster_set_ambient(psx_cpu *c, psx_func original, uint32_t pc);    /* 0x80022370 */
void motk_roster_saber_trail(psx_cpu *c, psx_func original, uint32_t pc);    /* 0x8003a3fc */
void motk_roster_vs_screen(psx_cpu *c, psx_func original, uint32_t pc);      /* 0x800627a0 */
void motk_roster_vs_wait(psx_cpu *c, psx_func original, uint32_t pc);        /* 0x80063148 */
void motk_roster_create_sprite(psx_cpu *c, psx_func original, uint32_t pc);  /* 0x800551c4 */
void motk_roster_fight_hud(psx_cpu *c, psx_func original, uint32_t pc);      /* 0x8005a8b4 */
void motk_roster_fight_banner(psx_cpu *c, psx_func original, uint32_t pc);   /* 0x80059fac */
void motk_roster_play_sfx(psx_cpu *c, psx_func original, uint32_t pc);       /* 0x80052258 */

#endif
