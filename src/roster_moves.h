/* OpenTerasKasi: movesets of the roster's fighters (moves.bin of the pack, "OMOV" version 2).
 *
 * A console has 2 MB, and both fighters' files fill what the game sets aside for them. The port has room for
 * more, so a roster fighter's animations and tables live in a second pair of megabytes, where nothing of the
 * game's is. Without a roster the memory stays as large as the console's.
 */
#ifndef MOTK_ROSTER_MOVES_H
#define MOTK_ROSTER_MOVES_H

#include "runtime.h"

enum {
    MOVES_MEMORY      = 0x80200000u,    /* two sides, MOVES_SIDE_SIZE each */
    MOVES_SIDE_SIZE   = 0x00080000u,
    MOVES_SHOTS       = 0x80300000u,    /* what the native routines keep: src/roster_shots.c */
    MOVES_SHOTS_SIDE  = 0x00008000u,
};

void motk_moves_init(void);

/* Read a side's moves.bin before the game loads the match; path NULL for a fighter of the game's own. */
void motk_moves_load(int side, const char *path);

/* For src/roster_shots.c: which of the fighter's shots a running move (its entry) sends out, and whether its
 * animation says "now" on the weapon or a hand. */
uint32_t motk_moves_shot(unsigned side, uint32_t entry);
int motk_moves_mark(unsigned side);

/* What a lightsaber does about a shot that comes to its owner: SENDS_BACK with the move that is there for it, MAY_GLANCE
 * while he stands or walks with the blade lit. `sound` is what a blade sounds like that is hit. */
enum { NO_PARRY, MAY_GLANCE, SENDS_BACK };
int motk_moves_parry(uint32_t player, int32_t *sound);

/* Shared services used by both the native joint code and the wrappers. */
#include "../port/roster_api.h"

/* Wrappers registered in config/slus_00562.json. */
void motk_moves_model(psx_cpu *c, psx_func original, uint32_t pc);      /* 0x80025994: pose an actor */
void motk_moves_fighter(psx_cpu *c, psx_func original, uint32_t pc);    /* 0x8002a36c: a fighter's record set up */
void motk_moves_computer(psx_cpu *c, psx_func original, uint32_t pc);   /* 0x8004f484: the computer's repertoire */
void motk_moves_pressed(psx_cpu *c, psx_func original, uint32_t pc);    /* 0x80036a1c: a frame's keys */
void motk_moves_strikes(psx_cpu *c, psx_func original, uint32_t pc);    /* 0x80041f50: does a blow land? */
void motk_moves_struck(psx_cpu *c, psx_func original, uint32_t pc);     /* 0x80042160: it has */
void motk_moves_part(psx_cpu *c, psx_func original, uint32_t pc);       /* 0x80040e14, 0x80040e80: hide, show a part */

#endif
