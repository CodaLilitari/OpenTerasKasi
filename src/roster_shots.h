/* OpenTerasKasi: Jedi Knight's weapons and Force powers for the roster's fighters, in native code. */
#ifndef MOTK_ROSTER_SHOTS_H
#define MOTK_ROSTER_SHOTS_H

#include "runtime.h"

void motk_shots_init(void);

/* Read a side's arms.bin before the game loads the match; path NULL for a fighter that has none. */
void motk_shots_load(int side, const char *path);

/* The address a move's +0x10 gets for one of our routines (ROUTINES in tools/jk_roster/moves.py). */
uint32_t motk_shots_routine(unsigned number);

#endif
