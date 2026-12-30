/* OpenTerasKasi: native code linked into the recompiled game. */
#include "port.h"
#include "roster.h"
#include "runtime.h"

void motk_picture_init(void);

void psx_game_init(psx_cpu *c) {
    port_cpu = c;
    motk_picture_init();
    motk_roster_init(c);
}
