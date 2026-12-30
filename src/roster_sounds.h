/* OpenTerasKasi: the roster's sounds, played beside the game's own. */
#ifndef MOTK_ROSTER_SOUNDS_H
#define MOTK_ROSTER_SOUNDS_H

#include <stdint.h>

enum { ARENA_SOUNDS = 2 };              /* beside the two fighters' */

/* Optional diagnostics to stderr. Off for ordinary play. */
void motk_sounds_trace(int enabled);

/* Read a side's sounds.bin before the game loads the match; path NULL for a fighter of the game's own. */
void motk_sounds_load(int side, const char *path);

/* One of the sounds that the fighter brings for his weapons and powers; -1 for none. */
void motk_sounds_play(unsigned side, int32_t number);

/* The game wants a sound of the fighter's bank: 1 if there is another in its place, and it plays. */
int motk_sounds_instead(unsigned side, uint32_t slot, int32_t pan, int32_t less);

/* The arena's first `count` sounds go round and round. Called every frame of a match, and with 0 to end them. */
void motk_sounds_around(uint32_t count);

/* Another of the arena's, once, from somewhere. */
void motk_sounds_somewhere(int32_t number, int32_t pan, int32_t less);

#endif
