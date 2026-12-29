/* OpenTerasKasi: native code linked into the recompiled game. */
#include "runtime.h"

void motk_picture_init(void);

void psx_game_init(psx_cpu *c) {
    (void)c;
    motk_picture_init();
}
