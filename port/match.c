/* Fighter selection, meters and move cues. The HUD stores health and
 * Force power in 4096ths. Move records spend power in units of 1/256. */
#include "fighter.h"
#include "card.h"
#include "sound.h"
#include "timers.h"
#include "port_names.h"

void limit_value(int32_t *v, int32_t low, int32_t high) {
    if (*v < low) *v = low;
    if (*v > high) *v = high;
}

static int32_t meter(int32_t value) {
    return value < 0 ? 0 : value > 4096 ? 4096 : value;
}

int32_t life(int32_t side) { return g_contenders[side].health; }
void life_set(int32_t side, int32_t value) { g_contenders[side].health = meter(value); }
void life_add(int32_t side, int32_t amount) {
    if (g_match_mode != 4) life_set(side, (int32_t)((uint32_t)life(side) + amount));
}

int32_t power(int32_t side) { return g_contenders[side].power / 16; }
int32_t power_set(int32_t side, int32_t value) {
    g_contenders[side].power = meter((int32_t)((uint32_t)value << 4));
    return power(side);
}
int32_t power_add(int32_t side, int32_t amount) {
    struct contender *c = &g_contenders[side];
    c->power = meter((int32_t)(c->power + ((uint32_t)amount << 4)));
    return c->power / 16;
}

uint32_t match_flags(void) { return g_fight_flags; }
uint32_t match_has(uint32_t mask) { return g_fight_flags & mask; }
uint32_t match_set(uint32_t mask) { return g_fight_flags |= mask; }
void match_clear(uint32_t mask) { g_fight_flags &= ~mask; }
int32_t match_mode(void) { return g_match_mode; }
int32_t match_result(void) { return g_match_result; }

static int32_t picked_fighter(unsigned side) {
    const struct contender *c = &g_contenders[side];
    ref selection = ADDRESS(c) + c->picked;
    return *AT(const uint8_t, selection) & 0x3f;
}

void match_sides(int32_t *first, int32_t *second, int32_t *arena) {
    *first = picked_fighter(0);
    *second = picked_fighter(1);
    *arena = (int8_t)g_arena;
}

int32_t fighter_skill(int32_t side) {
    int level = g_contenders[side].cpu;
    if (level <= 0) return level;
    int column = g_difficulty > 9 ? 9 : g_difficulty;
    ref at = ADDRESS_g_skills + (10u * (level - 1) + column) * sizeof(int32_t);
    return *AT(const int32_t, at);
}

void fighter_flags(int32_t side, uint32_t *out) {
    *out = *AT(const uint32_t, ADDRESS_g_fighters + (uint32_t)side * sizeof(struct fighter) + 0x110);
}

uint32_t move_flags(int32_t side) {
    ref command = g_fighters[side].command;
    ref move = *(const ref *)port_ram(command);
    return *(const uint32_t *)port_ram(move);
}

/* High byte on windup, low byte on contact. Positive cues select a
 * particular sample. Negative cues are combinations, in RNG order. */
void move_sound(int32_t side, int32_t impact, uint32_t sounds) {
    int8_t cue = (int8_t)(impact ? sounds : sounds >> 8);
    if (impact && cue == 17) side ^= 1;
    int bank = side + 2, other = (side ^ 1) + 2;
    if (cue > 0) {
        if (cue < 8) sound_play(0, cue - 1, 0, 0);
        else sound_play(bank, cue - 8, 0, 0);
        return;
    }
    switch (cue) {
    case -1:
        sound_play(bank, draw_int(2), 0, 0);
        sound_play(0, draw_int(2) + 3, 0, 0);
        break;
    case -2:
        sound_play(0, draw_int(3), 0, 0);
        break;
    case -3:
        sound_play(0, draw_int(3), 0, 0);
        sound_play(bank, draw_int(2) + 3, 0, 0);
        break;
    case -4:
        sound_play(bank, 8, 0, 0);
        sound_play(bank, draw_int(2), 0, 0);
        break;
    case -5:
        sound_play(other, 9, 0, 0);
        sound_play(bank, draw_int(2) + 3, 0, 0);
        break;
    case -6:
        sound_play(other, 9, 0, 0);
        sound_play(0, draw_int(3), 0, 0);
        break;
    }
}

/* Each controller supplies an active-low, big-endian button word.
 * The returned pair contains rising edges plus requested held buttons. */
uint32_t pad_read(int32_t controller, uint32_t repeat, uint32_t *last) {
    (void)controller;
    uint32_t now = 0;
    for (int i = 0; i < 2; ++i) {
        const uint8_t *data = g_pad_data[i];
        if (data[1] != 0x41 || data[0] == 255) {
            g_fight_flags |= 0x20000u << i;
        } else {
            uint32_t word = data[2] * 256u + data[3];
            now |= (word ^ 0xffffu) << (16 * i);
        }
    }
    uint32_t changed = now ^ *last;
    *last = now;
    return now & (repeat | changed);
}
