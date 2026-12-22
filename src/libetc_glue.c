/* OpenTerasKasi: libetc's callbacks, interrupt masks and VSync, answered by psyq-recomp's runtime/libetc.c.
 *
 * These are the entry points of SLUS_005.62 (intr.c v1.73). The library's own interrupt handler never runs, so
 * the interrupt controller can stay switched off (--disable-device irq), and the vertical blank count is the
 * runtime's own. Nothing here depends on the library's data. probes/ compares them with the originals.
 */
#include "runtime.h"

void motk_libetc_vsync(psx_cpu *c)              { psx_libetc_vsync(c, 0x8006CBE4u); }
void motk_libetc_reset_callback(psx_cpu *c)     { psx_libetc_reset_callback(c, 0x8006CDD8u); }
void motk_libetc_interrupt_callback(psx_cpu *c) { psx_libetc_interrupt_callback(c, 0x8006CE08u); }
void motk_libetc_dma_callback(psx_cpu *c)       { psx_libetc_dma_callback(c, 0x8006CE38u); }
void motk_libetc_vsync_callback(psx_cpu *c) {   /* this version's sets the first slot; later ones have a slot of its own */
    c->r[5] = c->r[4];
    c->r[4] = 0;
    psx_libetc_vsync_callbacks(c, 0x8006CE68u);
}
void motk_libetc_vsync_callbacks(psx_cpu *c)    { psx_libetc_vsync_callbacks(c, 0x8006CE9Cu); }
void motk_libetc_stop_callback(psx_cpu *c)      { psx_libetc_stop_callback(c, 0x8006CECCu); }
void motk_libetc_restart_callback(psx_cpu *c)   { psx_libetc_restart_callback(c, 0x8006CEFCu); }
void motk_libetc_check_callback(psx_cpu *c)     { psx_libetc_check_callback(c, 0x8006CF2Cu); }
void motk_libetc_get_intr_mask(psx_cpu *c)      { psx_libetc_get_intr_mask(c, 0x8006CF3Cu); }
void motk_libetc_set_intr_mask(psx_cpu *c)      { psx_libetc_set_intr_mask(c, 0x8006CF54u); }
