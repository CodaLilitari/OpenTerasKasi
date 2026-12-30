/* The controller and the computer both end up choosing from a fighter's
 * ordered command list. Imported OMOV packs fill the same tables. */
#ifndef OTK_COMMANDS_H
#define OTK_COMMANDS_H
#include "fighter.h"

struct pad_edges { uint32_t pressed, down; };
struct command {
    int16_t count, move;
    uint32_t flags, style;
    char keys[32];
    int16_t earliest, latest;
    uint32_t condition[2], after;
};
struct combination {
    ref steps;
    int32_t count, chance;
};
struct combo_step {
    int32_t move;
    uint8_t action, after, first, last;
    int16_t length, command;
};

DATA(8008373c, ref g_control_names[16])
/* 8002f8e8 */ void take_moves(ref fighter);
/* 8002f98c */ int32_t count_moves(ref fighter, uint32_t flags, int32_t count); // count: 0 to 8
/* 8002f9dc */ void take_commands(ref fighter);
/* 8002fafc */ int32_t lowest_bit(uint32_t word);
/* 8002fb30 */ int32_t first_button(uint32_t buttons);
/* 8002fb68 */ void record_pressed(ref fighter, ref pad);
/* 80030088 */ void record_down(ref fighter, ref pad);
/* 800301e8 */ uint32_t elapsed_stamp(uint32_t previous, uint32_t limit);
/* 80036a1c */ void fighter_controls(ref pad, ref fighter);
/* 8004f484 */ void take_combos(ref fighter);
/* 80030210 */ uint32_t held_ticks(uint32_t stamp);
/* 800368f0 */ void held_buttons(ref pad, ref fighter, uint32_t mask);
/* 800369cc */ uint32_t held_for(ref fighter, uint32_t buttons);
/* 80036c58 */ int32_t keep_suffix(ref owner, ref fighter);
#endif
