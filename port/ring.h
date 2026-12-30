/* Position resolution and the ledges around the nine bases.
 * The mod loader substitutes its chosen ring's entry at match start. */
#ifndef OTK_PORT_RING_H
#define OTK_PORT_RING_H
#include "port.h"
#include "psyq.h"

struct ring {
    int16_t half, round;
    int32_t floor;
};
DATA(8008adf0, struct ring g_rings[9])
/* 8002a530 */ int32_t near_throw_end(ref fighter);
/* 8003fabc */ void scale_step(int16_t step[3], int32_t amount);
/* 8003fb08 */ int32_t radius3(const int32_t v[3]);
/* 8003fcf4 */ int32_t unit_vector(const int32_t in[3], int32_t out[3]);
/* 80042c2c */ void ring_bounds(int16_t *half, int16_t *round, int32_t arena); // arena: 0 to 8
/* 80042c58 */ void fall_height(int32_t *height, const int32_t at[3]);
/* 80049394 */ void keep_in_ring(ref fighter, ref body, int16_t velocity[3]);
/* 8004a84c */ void rotate_steps(ref body);
#endif
