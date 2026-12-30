/* Independently animated objects in an arena. */
#ifndef OTK_PROPS_H
#define OTK_PROPS_H
#include "stage.h"
#include "render.h"

struct prop {
    union {
        SIZE(140)
        FIELD(0x04, int16_t actor)
        FIELD(0x06, int16_t slot)
        FIELD(0x28, int32_t previous[3])
        FIELD(0x38, int16_t angles[3])
        FIELD(0x40, int32_t position[3])
        FIELD(0x50, int32_t root[3])
        FIELD(0x70, int16_t step[3])
        FIELD(0x78, int16_t last[3])
        FIELD(0x88, ref animator)
    };
};
DATA(8008ac4c, struct prop g_props[3])
DATA(800ab1b8, int32_t g_prop_ticks)
DATA(800ab738, ref g_plane_intersect)

/* 80040528 */ int32_t cast_short(int16_t out[3], const int32_t start[3], const int16_t ray[3], const struct ground_plane *plane);
/* 80040644 */ void plane_init(void);
/* 80042770 */ void props_init(void);
/* 800427b8 */ void prop_load(int32_t index, ref model, ref motion, int32_t loaded, int32_t actor); // index: 0 to 2; actor: 0 to 4
/* 800429dc */ void props_tick(void);
/* 80042af4 */ void floor_place(ref body);
/* 80042b88 */ void prop_play(ref actor, ref motion);
/* 80042bec */ void prop_prime(ref motion);
/* 80042d54 */ void scatter_point(struct psyq_vector *out, const int16_t offset[3], const int32_t origin[3]);
GONE(80053794, "Empty return in an unused prop-loading path")
#endif
