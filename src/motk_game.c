/* OpenTerasKasi: the common runtime entry for the native and translated players. */
#include "port.h"
#include "roster.h"
#include "runtime.h"

void motk_picture_init(void);
void motk_movies_init(void);

#ifdef PSYQ_PORT_ONLY
#include "../port/menu.h"
#include "net.h"
#include <stdio.h>

/* The loader already clears RAM before loading the executable's data.
 * Match the state observed at the US game_main entry and the InitHeap
 * call on a fresh boot. The top of the stack is in mirrored memory. */
static void start_game(psx_cpu *c, uint32_t address, uint32_t pc) {
    (void)pc;
    c->r[28] = 0x800aae04u;
    c->r[29] = c->r[30] = 0x807ffff8u;
    c->r[4] = 0x800c4bbcu;
    c->r[5] = 0x00733440u;
    c->r[9] = 0x39;
    psx_call(c, 0xa0, address);
    game_main();
}
#endif

void psx_game_init(psx_cpu *c) {
#ifdef PSYQ_PORT_ONLY
    /* C gameplay can change while its entry addresses stay fixed. Bump
     * the final number on changes to simulation or input timing. */
    psx_net_extension(0x544b434e00000002ull, NULL);
    fputs("OpenTerasKasi: standalone C player\n", stderr);
    psx_register_native(0x80065a44u, start_game);
#endif
    port_cpu = c;
    motk_picture_init();
    motk_movies_init();
    motk_roster_init(c);
}
