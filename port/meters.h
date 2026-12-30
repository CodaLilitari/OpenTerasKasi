/* Two mirrored HUDs. Each Force meter has four charge segments and
 * a fifth plate used once the complete bar is lit. */
#ifndef OTK_METERS_H
#define OTK_METERS_H
#include "effect_lists.h"

DATA(8008982c, struct cycling_clut g_bar_cycles[6])
DATA(800ab188, uint8_t g_bar_glint)
DATA(800ab18c, int32_t g_bar_fade[2])
DATA(800ab198, uint8_t g_bar_pulse[2])
DATA(800ab19a, uint8_t g_bar_speed)
DATA(800ab588, uint32_t g_bar_full)
DATA(800ab58c, uint32_t g_bar_fill)

/* 8003bfec */ void meters_init(void);
/* 8003cef8 */ void force_segment(int32_t value, int32_t side, int32_t slot); // value: 0 to 4096; side: 0 to 1; slot: 0 to 4
/* 8003cff0 */ void force_meter(int32_t value, int32_t pulse, int32_t side); // value: 0 to 4096; side: 0 to 1
/* 8003d4f0 */ void power_spent(int32_t side, int32_t before); // side: 0 to 1
/* 8003d5bc */ void health_meter(int32_t value, int32_t unused, int32_t side); // value: 0 to 4096; side: 0 to 1
/* 8003d69c */ void power_pulse(uint32_t light, int32_t side); // side: 0 to 1
#endif
