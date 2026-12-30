/* The computer drives the same input and move queues as a human player.
 * An overlay supplies tactics, ranges and fighter-specific combinations. */
#ifndef OTK_PORT_COMPUTER_H
#define OTK_PORT_COMPUTER_H
#include "commands.h"

struct mind {
    union {
        SIZE(0xe4)
        struct pad_edges pad;
        FIELD(0x08, ref tactics)
        FIELD(0x0c, int16_t intent)
        FIELD(0x0e, int16_t distance)
        FIELD(0x10, int16_t state)
        FIELD(0x12, int16_t opponent)
        FIELD(0x14, int16_t threat)
        FIELD(0x16, int16_t skill)
        FIELD(0x18, int16_t delay)
        FIELD(0x1a, int16_t wait)
        FIELD(0x1c, uint16_t close)
        FIELD(0x1e, uint16_t far_range)
        FIELD(0x20, uint16_t margin)
        FIELD(0x22, uint16_t target)
        FIELD(0x24, uint16_t lower)
        FIELD(0x26, uint16_t upper)
        FIELD(0x34, int16_t opponent_angle)
        FIELD(0x36, int16_t angle)
        FIELD(0x38, int16_t center)
        FIELD(0x3a, int16_t bias)
        FIELD(0x3c, uint32_t deciding)
        FIELD(0x4a, int16_t react)
        FIELD(0x4c, uint32_t deadline)
        FIELD(0x54, ref combos)
        FIELD(0x58, uint32_t count)
        FIELD(0x5c, uint32_t first)
        FIELD(0x60, uint32_t end)
        FIELD(0x64, uint32_t input[32])
    };
};
DATA(800ab28c, uint32_t g_ai_end[2])
DATA(8008b384, uint8_t g_skill_frames[10])

/* 8004b25c */ int32_t ai_allowed(uint32_t flags, ref fighter);
/* 8004b53c */ int32_t ai_choose(ref fighter);
/* 8004b864 */ int32_t ai_combo(ref fighter);
/* 8004bcb8 */ int32_t ai_response(int32_t window, ref fighter);
/* 8004c0f4 */ int32_t ai_counter(int32_t window, ref fighter);
/* 8004c784 */ int32_t ai_chain(int32_t window, ref fighter);
/* 8004d0e0 */ int32_t ai_pick(int32_t window, ref fighter);
/* 8004d264 */ uint32_t ai_button(int32_t window, int32_t row, ref unused, ref fighter); // row: 0 to 4
/* 8004d664 */ int32_t ai_attack(ref brain, ref fighter);
/* 8004dc1c */ int32_t ai_defend(ref brain, ref fighter);
/* 8004df54 */ int32_t ai_approach(ref brain, ref fighter);
/* 8004e338 */ void ai_recover(ref brain, ref fighter);
/* 8004e724 */ void ai_wait(uint32_t unused, ref fighter);
/* 8004f068 */ int32_t ai_plan(ref brain, ref fighter);
/* 8004f3bc */ int32_t ai_count(ref brain);
/* 8004f3e4 */ void ai_put(uint32_t buttons, ref brain, int32_t repeats); // repeats: 0 to 33
/* 8004f43c */ uint32_t ai_get(ref brain);
/* 8004f478 */ void ai_empty(ref brain);
/* 8004f5d8 */ int32_t ai_perform(ref previous, ref step, ref fighter);
#endif
