/* OpenTerasKasi: libapi's root counters, answered by psyq-recomp's runtime/libapi.c.
 *
 * The game sets a counter up once (0x8001CD30), restarts it at the end of each frame (0x8001E848) and reads it
 * in five places. With these the timers' registers are not touched, so they can stay switched off
 * (--disable-device timers, with libetc_glue.c for irq).
 */
#include "runtime.h"

void motk_libapi_set_rcnt(psx_cpu *c)   { psx_libapi_set_rcnt(c, 0x8006C814u); }
void motk_libapi_get_rcnt(psx_cpu *c)   { psx_libapi_get_rcnt(c, 0x8006C8B4u); }
void motk_libapi_start_rcnt(psx_cpu *c) { psx_libapi_start_rcnt(c, 0x8006C8ECu); }
void motk_libapi_stop_rcnt(psx_cpu *c)  { psx_libapi_stop_rcnt(c, 0x8006C920u); }
void motk_libapi_reset_rcnt(psx_cpu *c) { psx_libapi_reset_rcnt(c, 0x8006C954u); }
