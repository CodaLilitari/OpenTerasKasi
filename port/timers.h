/* The round clock and the two random distributions. */
#ifndef OTK_PORT_TIMERS_H
#define OTK_PORT_TIMERS_H
#include "port.h"

DATA(80018264, int32_t g_round_times[5])
DATA(800ab758, uint8_t g_timing_mode)
DATA(800ab780, int32_t g_round_time)
DATA(800ac25c, int32_t g_timer_samples)     // 0 to 20
DATA(800c3288, uint32_t g_intervals[20])

/* 8001cc68 */ void timer_sample(void);
/* 8001cd08 */ void timer_start(void);
/* 8001cdcc */ void round_clock(int32_t setting);   // setting: 0 to 4
/* 8001ce4c */ int32_t round_centiseconds(void);
/* 8001cee4 */ int32_t round_tick(void);
/* 8001cf64 */ void timer_flip(void);
/* 8001d6b8 */ int32_t draw_int(int32_t limit);     // limit: 0 to 32767
/* 8001d758 */ int32_t draw_fixed(int32_t limit);   // limit: 1 to 32767

#endif
