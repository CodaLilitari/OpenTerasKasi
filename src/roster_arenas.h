/* OpenTerasKasi: arenas from Jedi Knight's places, a part of the roster (roster_arenas.c). */
#ifndef MOTK_ROSTER_ARENAS_H
#define MOTK_ROSTER_ARENAS_H

#include "runtime.h"

void motk_arenas_load(const char *roster_dir);  /* reads <roster>/arenas.tsv; without one there are no arenas */
void motk_arenas_select_begins(int fresh);      /* the character select, not after a match: any arena may come up */
void motk_arenas_select_ends(void);
void motk_arenas_before_buttons(void);          /* around the character select's reading of the buttons */
void motk_arenas_after_buttons(void);
void motk_arenas_before_text(void);             /* around its text */
void motk_arenas_after_text(void);
uint32_t motk_arenas_ask_for_file(uint32_t number, int of_the_roster, const char *test);     /* a0 = the arena's number */
uint32_t motk_arenas_match_begins(uint32_t number, int of_the_roster, const char *test);     /* a2 = the arena's number */
void motk_arenas_loaded(int demo);              /* the arena's file is in memory and about to be used */
void motk_arenas_match_loaded(void);
void motk_arenas_quiet(void);                   /* another screen begins */

void motk_arenas_faces(psx_cpu *c, psx_func original);                  /* draws a list of faces, a3 = its flags */
void motk_arenas_frame(psx_cpu *c, psx_func original, uint32_t pc);     /* wraps 0x80043f50 */

#endif
