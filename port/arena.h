/* The last body in the scene is the animated arena. The match's arena
 * number selects the ambience and props once per update. */
#ifndef OTK_PORT_ARENA_H
#define OTK_PORT_ARENA_H
#include "port.h"

struct particle_spec {
    int32_t type, delay;
    int16_t speed[4], acceleration[4];
    int32_t shade, fade, change, shade_limit;
    int32_t scale, growth, mode, scale_limit;
};

DATA(800ab150, int32_t g_particle_counts[2])
DATA(800ab1bc, int32_t g_arena_frame)
DATA(800ab1c0, int16_t g_chamber_light[4])
DATA(800ab1d0, int16_t g_chamber_drift[4])
DATA(800ab1e0, int32_t g_hoth_wait[3])
DATA(800ab1ec, int32_t g_fog_tick)
DATA(800ab1f4, int32_t g_light_step)
DATA(800ab1f8, int32_t g_drift_step)
DATA(800ab1fc, int16_t g_endor_delta[4])
DATA(800ab204, int32_t g_endor_step)
DATA(800ab208, int32_t g_endor_phase)
DATA(800ab20c, int32_t g_cave_fire)
DATA(800ab210, int32_t g_cave_glow)
DATA(800ab214, int32_t g_cave_call)
DATA(800ab218, int32_t g_throne_tick)
DATA(8008ae48, ref g_cave_posts[4])
DATA(8008ab3c, int32_t g_mist_sites[17][4])

/* 8002a098 */ ref fighter_slot(int32_t side);
/* 80038cb0 */ int32_t particle_count(void);
/* 80039b20 */ ref particles(ref pattern, int32_t count, ref location, int32_t mirror); // count: 1 to 3; mirror: -1 to 1
/* 80039d1c */ ref joint_particles(ref pattern, int32_t count, int32_t side, int32_t joint); // side: 0 to 1; joint: 0 to 20
/* 80039d6c */ void particle_tick(ref effect);
/* 8003adec */ void particle_fall(ref effect);
/* 80042e5c */ ref scatter(int32_t chance, int32_t limit, ref pattern, int32_t count, int32_t range, int32_t y);
/* 80043100 */ void bespin_tick(void);
/* 80043258 */ void hoth_tick(void);
/* 800434f0 */ void dagobah_tick(void);
/* 800438fc */ void chamber_tick(void);
/* 80043a08 */ void endor_tick(void);
/* 80043b90 */ void cave_tick(void);
/* 80043e54 */ void tusken_tick(void);
/* 80043f50 */ void arena_frame(ref body);
#endif
