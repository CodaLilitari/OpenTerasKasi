#ifndef OTK_LIGHT_H
#define OTK_LIGHT_H
#include "render.h"

struct light_tile { uint8_t u, v; uint16_t palette, page; };
DATA(8008a19c, ref g_light_tiles)
DATA(8008a1a0, ref g_light_packets[2])
DATA(8008a1a8, int16_t g_light_edges[4])
DATA(800abb30, struct psyq_matrix g_light_rotation)
DATA(800c3080, int16_t g_light_sources[3][4])

/* 8003db10 */ void light_hit(int32_t actor, const int16_t source[3]); // actor: 0 to 4
/* 8003dbd0 */ ref light_hit_address(int32_t actor); // actor: 0 to 4
/* 8003dbe4 */ ref light_rgb_address(int32_t actor); // actor: 0 to 4
/* 8003dca8 */ int32_t light_unit(int32_t slot, int16_t out[3]); // slot: 0 to 2
/* 8003dd0c */ void polar_z(const int32_t angle[3], int32_t out[3]);
/* 8003de9c */ void light_source(int32_t slot, const int16_t source[3]); // slot: 0 to 2
/* 8003df4c */ void light_get(int32_t slot, int16_t out[3]); // slot: 0 to 2
GONE(8003df8c, "Copies three shorts to a local that is never read")
/* 8003dfd8 */ void light_setup(ref settings);
/* 8003e214 */ void light_turn(const int16_t angles[3]);
/* 8003e268 */ void light_get_column(int32_t slot, int16_t out[3]); // slot: 0 to 2
/* 8003e30c */ void light_put_column(int32_t slot, const int16_t colour[3]); // slot: 0 to 2
/* 8003e358 */ void light_grid(void);
#endif
