/* Two fighters, their moves and the two records the status bars follow. */
#ifndef OTK_PORT_FIGHTER_H
#define OTK_PORT_FIGHTER_H
#include "object.h"

struct move {
    union {
        SIZE(76)
        uint32_t flags;
        FIELD(0x04, uint8_t clip)
        FIELD(0x05, uint8_t damage)
        FIELD(0x06, uint16_t sounds)
        FIELD(0x08, int16_t response)
        FIELD(0x0a, int16_t reach)
        FIELD(0x0c, int16_t duration)
        FIELD(0x0e, int16_t impact)
        FIELD(0x10, ref effect)
        FIELD(0x14, uint8_t kind)
        FIELD(0x16, int16_t hit_sound)
        FIELD(0x18, uint16_t active)
        FIELD(0x1a, uint8_t level)
        FIELD(0x1b, uint8_t blend)
        FIELD(0x1c, int16_t step)
        FIELD(0x1e, int8_t brake)
        FIELD(0x20, int16_t push)
        FIELD(0x22, uint8_t friction)
        FIELD(0x24, int16_t twist)
        FIELD(0x26, int16_t slow)
        FIELD(0x28, uint16_t window)
        FIELD(0x2a, int16_t alias)
        FIELD(0x2c, char name[32])
    };
};

struct fighter {
    union {
        SIZE(0x2a0)
        struct part part;
        FIELD(0x14, ref rival)
        FIELD(0x18, int32_t controller)
        FIELD(0x1c, uint32_t keys)
        FIELD(0x20, uint32_t actions)
        FIELD(0x24, uint32_t held)
        FIELD(0x28, uint32_t buttons)
        FIELD(0x2c, uint32_t last_direction)
        FIELD(0x30, int32_t sampled[2])
        FIELD(0x38, char presses[32])
        FIELD(0x58, char holding[32])
        FIELD(0x78, int16_t side)
        FIELD(0x7a, int16_t character)
        FIELD(0x7c, int32_t mirrored)
        FIELD(0x80, uint32_t history[17])
        FIELD(0xc8, int32_t since)
        FIELD(0xc4, uint32_t recorded)
        FIELD(0xcc, int16_t cursor)
        FIELD(0xce, int16_t window_end)
        FIELD(0xd0, uint32_t reaction[3])
        FIELD(0xdc, uint32_t hits)
        FIELD(0xe0, ref hit_point)
        FIELD(0xe4, ref hit_normal)
        FIELD(0xe8, ref hit_move)
        FIELD(0xec, uint32_t hit_nodes)
        FIELD(0xf0, uint32_t hit_centers)
        FIELD(0xf4, uint32_t vulnerable)
        FIELD(0xf8, uint32_t vulnerable_low)
        FIELD(0xfc, uint32_t safe_until)
        FIELD(0x100, ref incoming)
        FIELD(0x104, int32_t closest)
        FIELD(0x108, int32_t facing)
        FIELD(0x10c, ref command)
        FIELD(0x110, uint32_t flags)
        FIELD(0x114, int32_t flight_time)
        FIELD(0x118, int32_t ground)
        FIELD(0x11c, int32_t horizontal)
        FIELD(0x120, int32_t falling)
        FIELD(0x124, int32_t flight_extra[2])
        FIELD(0x12c, uint32_t recover_at)
        FIELD(0x130, uint32_t move_count)
        FIELD(0x134, ref moves)
        FIELD(0x138, ref commands)
        FIELD(0x13c, ref rows)
        FIELD(0x140, ref buttons_table)
        FIELD(0x144, ref attacks)
        FIELD(0x148, ref movement)
        FIELD(0x14c, ref blocks)
        FIELD(0x150, ref landings)
        FIELD(0x154, ref jumping)
        FIELD(0x158, ref starts)
        FIELD(0x15c, ref stops)
        FIELD(0x160, int32_t speed)
        FIELD(0x164, ref responses)
        FIELD(0x168, ref ranges)
        FIELD(0x16c, int32_t running)
        FIELD(0x170, int32_t was_running)
        FIELD(0x174, uint32_t air_action)
        FIELD(0x178, int32_t reacting)
        FIELD(0x184, ref tactics)
        FIELD(0x192, int16_t skill)
        FIELD(0x194, int16_t delay)
        FIELD(0x196, int16_t wait)
        FIELD(0x198, int16_t keep_near)
        FIELD(0x19a, int16_t keep_far)
        FIELD(0x1b8, uint32_t deciding)
        FIELD(0x1d0, ref combos)
        FIELD(0x1d4, uint32_t combo_count)
        FIELD(0x1d8, uint32_t combo)
        FIELD(0x1dc, uint32_t step)
        FIELD(0x260, ref decide)
        FIELD(0x26c, uint8_t hits_taken[32])
        FIELD(0x28c, ref stats)
        FIELD(0x290, ref update)
        FIELD(0x294, ref effect)
        FIELD(0x298, ref effect_next)
        FIELD(0x29c, ref effect_end)
    };
};

struct contender {
    uint8_t team[8], picked;
    int8_t cpu;
    uint8_t rounds, bonus;
    int32_t health, power, wins;
};
DATA(800802a0, struct fighter g_fighters[3])
DATA(8008f9e0, int32_t g_skills[10][10])
DATA(800ac268, struct contender g_contenders[2])
DATA(800ac298, int8_t g_match_mode)
DATA(800ac2a4, int8_t g_match_result)
DATA(800ac2b0, int32_t g_difficulty)
DATA(800ab7f4, uint32_t g_distance)

DATA(800c30a0, uint8_t g_pad_data[2][34])
/* 8002267c */ uint32_t pad_read(int32_t controller, uint32_t repeat, uint32_t *last); // controller: 0 to 1
/* 8002a0d0 */ void fighters_reset(void);
/* 8002a158 */ void fighters_start(void);
/* 8002a36c */ ref fighter_add(ref owner, ref entry);
/* 80030820 */ void limit_value(int32_t *v, int32_t low, int32_t high);
/* 80034284 */ void move_sound(int32_t side, int32_t impact, uint32_t sounds); // side: 0 to 1; impact: 0 to 1
/* 800471c8 */ void fighter_flags(int32_t side, uint32_t *out); // side: 0 to 1
/* 80047200 */ uint32_t move_flags(int32_t side); // side: 0 to 1
/* 80059cd0 */ int32_t fighter_skill(int32_t side); // side: 0 to 1
/* 80059d40 */ int32_t life(int32_t side); // side: 0 to 1
/* 80059d60 */ void life_set(int32_t side, int32_t value); // side: 0 to 1
/* 80059d9c */ void life_add(int32_t side, int32_t amount); // side: 0 to 1
/* 80059e08 */ int32_t power(int32_t side); // side: 0 to 1
/* 80059e38 */ int32_t power_set(int32_t side, int32_t value); // side: 0 to 1
/* 80059e84 */ int32_t power_add(int32_t side, int32_t amount); // side: 0 to 1
/* 80059ee4 */ uint32_t match_flags(void);
/* 80059ef4 */ uint32_t match_has(uint32_t mask);
/* 80059f04 */ uint32_t match_set(uint32_t mask);
/* 80059f20 */ void match_clear(uint32_t mask);
/* 80059f3c */ int32_t match_mode(void);
/* 80059f4c */ int32_t match_result(void);
/* 80059f5c */ void match_sides(int32_t *first, int32_t *second, int32_t *arena);
#endif
