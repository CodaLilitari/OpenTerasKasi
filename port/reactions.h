/* Impact decisions shared by close combat, thrown weapons and projectiles. */
#ifndef OTK_REACTIONS_H
#define OTK_REACTIONS_H
#include "player.h"

struct hit_history {
    uint32_t tick;
    int32_t count, last, total;
    char tags[16];
};
DATA(800835d0, ref g_level_tag[7])
DATA(800835ec, struct hit_history g_hit_history[2])
DATA(800aaf48, int16_t g_hit_color[3])
DATA(800aaf50, ref g_strike)
DATA(800aaf54, int32_t g_hit_time)
DATA(800aaf58, int32_t g_guard_time)
DATA(800aaf5c, int32_t g_impact_type)
DATA(800aaf60, int8_t g_damage)
DATA(800aaf64, int32_t g_ranged)
DATA(800ab108, int32_t g_auto_block)

/* 8002df30 */ void long_recoil(ref fighter);
/* 8002dfa4 */ int32_t guard_hit(ref fighter, ref rival, int32_t damage);
/* 8002e2a0 */ int32_t stagger(ref fighter);
/* 8002e468 */ int32_t reaction_id(ref fighter, ref unused, int32_t lethal);
/* 8002e750 */ void standing_hit(ref fighter);
/* 8002e908 */ void hit_ko(ref fighter, ref rival);
/* 8002ea18 */ void air_hit(ref fighter, ref rival);
/* 8002ebf0 */ void down_hit(ref fighter);
/* 8002edb8 */ void count_nodes(ref fighter);
/* 8002ee30 */ void guard_sparks(ref fighter);
/* 8002f0bc */ void play_impact(ref fighter);
/* 8003d99c */ void hit_light(int32_t side, ref origin, ref target, ref colour); // side: 0 to 1
DATA(8008a14c, int16_t g_hit_direction[5][4])
DATA(8008a174, int16_t g_light_colors[5][4])
DATA(800aae70, int32_t g_impact_delay)
DATA(800aae74, int32_t g_flash_ticks)
DATA(800aae78, uint8_t g_flash_colour[3])
DATA(800ab170, int16_t g_arc_vector[4])
/* 80021cb8 */ void flash_screen(ref colour);
/* 8003646c */ void arc_endpoint(int32_t out[3], const int16_t offset[3], ref origin);
/* 8003a6e8 */ void impact_arc(ref origin, int32_t length);
/* 8003af30 */ int32_t spark_tick(ref item);
DATA(800761fc, int16_t g_skip_player[2])
DATA(800ab10c, int32_t g_regeneration)
DATA(800ab548, struct pad_edges g_sample)
/* 80025284 */ void replay_input(ref pad, int32_t slot); // slot: 0 to 1
/* 80029884 */ void players_tick(void);
/* 8002d578 */ void hits_record(int32_t side, int32_t count, int32_t damage, uint32_t level); // side: 0 to 1; level: 0 to 6
/* 8002d628 */ void hits_touch(int32_t side); // side: 0 to 1
/* 8002d648 */ int32_t hits_count(int32_t side); // side: 0 to 1
/* 8002d660 */ void hits_display(int32_t side); // side: 0 to 1
/* 8003d544 */ void stun_bar(int32_t value, int32_t side); // side: 0 to 1
/* 80029fe4 */ ref fighter_controller(int32_t side); // side: 0 to 1
/* 8002a008 */ int32_t fighter_contacts(int32_t side); // side: 0 to 1
/* 8002a030 */ int32_t fighter_special_hit(int32_t side); // side: 0 to 1
/* 8002a090 */ int32_t players_ready(void);
/* 8002aa14 */ int32_t result_query(void);
/* 8002fad4 */ int32_t both_life(void);
/* 80034124 */ int32_t crouch_offset(ref item);
/* 8003595c */ void fighter_modifiers(ref fighter);
/* 8003bb2c */ void projectiles_clear(ref base, int32_t count); // count: 1 to 12
#endif
