/* OpenTerasKasi: a new display (docs/picture.md).
 *
 * Asked for with `--option hud=...`, and only there where the hardware renderer draws. Without it the calls do nothing.
 */
#ifndef MOTK_HUD_H
#define MOTK_HUD_H

#include "presentation.h"
#include "runtime.h"

int  motk_hud_init(void);                                          /* is it wanted? */
void motk_hud_fight(int begins, uint32_t left, uint32_t right);    /* around the game's own display: both names */

void motk_hud_new_screen(void);                                    /* the game sets up another one */

/* The game has printed a line into one of its two sets of packets, from here to there: the font, the text it came from,
 * the flags for it, and x. `said` is where print has put the line together. */
void motk_hud_printed(unsigned set, uint32_t from, uint32_t to, uint32_t font, uint32_t text, uint32_t flags, int32_t x, uint32_t said);

/* A letter of the last line that has no packet, because it stands outside the console's screen. */
void motk_hud_beyond(unsigned set, float x, float y, uint32_t cell, const uint8_t rgb[3]);

/* The filter begins with a list. Then it asks for each flat command: does the new display show that instead? */
void motk_hud_begin(const psx_render_edit *e, uint32_t triangles);
int  motk_hud_takes(const psx_render_vertex *v, const psx_render_edit *e, uint32_t triangles);

#endif
