/* OpenTerasKasi: which of the disc's movies play. They all do, on both players, but for these:
 *
 * --option movies=off begins at the title and goes from the last fight to the credits. It is not for online play, where both
 * players see the same.
 * A fighter from Jedi Knight takes the place of one of the game's own, who may have an ending. It is not the newcomer's.
 */
#include <stdio.h>
#include <string.h>

#include "roster.h"

enum { MOVIES = 0x8008BA84u, MOVIE_BYTES = 16, FIRST_ENDING = 2, HUMAN = 0x800AC29Du };    /* the pad in slot 1 or 2 */

static int none;

void motk_movies_init(void) {
    const char *wanted = psx_game_option("movies");
    if (!wanted || !strcmp(wanted, "on")) return;
    if (!strcmp(wanted, "off")) {
        none = 1;
        return;
    }
    fputs("movies: on or off\n", stderr);
    psx_game_option_reject("movies");
}

int motk_movie_wanted(uint32_t movie) {
    uint8_t human;
    if (none) return 0;
    if (movie < MOVIES + FIRST_ENDING * MOVIE_BYTES) return 1;
    psx_guest_read(HUMAN, &human, sizeof human);
    return !motk_roster_fights(human == 2);
}

/* 0x800516f8 of the translated player. The C asks by itself. */
void motk_movie(psx_cpu *c, psx_func original, uint32_t pc) {
    (void)pc;
    if (motk_movie_wanted(c->r[4])) original(c);
}
