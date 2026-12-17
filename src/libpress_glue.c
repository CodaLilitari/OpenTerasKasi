/* OpenTerasKasi: clean-room direct libpress (MDEC) boundary glue.
 *
 * Routes the 6 hardware-touching libpress entries in SLUS_005.62 directly to
 * psyq-recomp's runtime/libpress.c, bypassing MDEC MMIO (1F801820..1F801827),
 * DMA0 (MDEC in), and DMA1 (MDEC out) completely so `--disable-device mdec` holds.
 */
#include "runtime.h"

void motk_press_dec_dct_reset(psx_cpu *c)    { psx_libpress_dec_dct_reset(c, 0x8006B63Cu); }
void motk_press_dec_dct_in(psx_cpu *c)       { psx_libpress_dec_dct_in(c, 0x8006B76Cu); }
void motk_press_dec_dct_out(psx_cpu *c)      { psx_libpress_dec_dct_out(c, 0x8006B7E8u); }
void motk_press_dec_dct_out_sync(psx_cpu *c) { psx_libpress_dec_dct_out_sync(c, 0x8006B828u); }
void motk_press_dec_dct_in_cb(psx_cpu *c)    { psx_libpress_dec_dct_in_callback(c, 0x8006B848u); }
void motk_press_dec_dct_out_cb(psx_cpu *c)   { psx_libpress_dec_dct_out_callback(c, 0x8006B86Cu); }
